"""网页战局面板(V3.1) —— 纯标准库 HTTP 服务。

页面包含 8 个区域: 截图上传 / 识别结果 / 我方面板 / 敌方面板 / 天气环境 /
战斗事件 / 人工确认修改 / BattleState JSON。

安全与隐私:
    * 截图只存在本地 data/observations/(默认不进版本库);
    * 不上传任何第三方服务;
    * 访问日志不记录请求体与查询串(避免把截图内容/个人信息写进日志);
    * 账号、密码等个人信息一律不写进日志。
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, Optional, Tuple
from urllib.parse import urlparse

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from knowledge.pet_database import PetDatabase
from knowledge.skill_database import SkillDatabase
from knowledge.status_database import CLIENT_STATUS_NAMES
from knowledge.weather_database import WeatherDatabase
from observation.battle_parser import parse_observation
from observation.battle_session import BattleSession, BattleSessionStore
from observation.field_confidence import ObservedField
from observation.manual_input import manual_observation, manual_spirit
from observation.observation_validator import check_conflicts, validate_battle_state, validate_observation
from observation.screenshot_reader import (ObservationStore, ScreenshotError,
                                         available_backends, default_backend)

STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")


class DashboardContext:
    """服务端共享上下文(目录、知识库、会话存储)。"""

    def __init__(self, root: str = "", observations_dir: str = "",
                 sessions_dir: str = ""):
        base = root or os.path.dirname(os.path.dirname(os.path.dirname(
            os.path.abspath(__file__))))
        self.base = base
        self.pets = PetDatabase()
        self.skills = SkillDatabase()
        self.weather = WeatherDatabase()
        self.observations = ObservationStore(
            observations_dir or os.path.join(base, "data", "observations"))
        self.sessions = BattleSessionStore(
            sessions_dir or os.path.join(base, "data", "observations", "sessions"))

    def parse(self, blocks, observation_id: str, image_height: int = 0):
        return parse_observation(blocks, observation_id, self.pets, self.skills,
                                 CLIENT_STATUS_NAMES, self.weather.names(),
                                 image_height=image_height)


def _blocks_from_text(text: str, backend: str = "manual-text"):
    """把一段文本当成 OCR 文本块(用于导入 OCR 文本 / 手动输入)。"""
    from observation.screenshot_reader import OcrBlock, OcrResult
    blocks = [OcrBlock(text=line.strip(), confidence=0.9)
              for line in (text or "").splitlines() if line.strip()]
    return OcrResult(blocks=blocks, backend=backend, note="外部导入的 OCR 文本")


def _session_payload(ctx: DashboardContext, session: BattleSession) -> Dict[str, Any]:
    state = session.build_state(ctx.pets, ctx.skills)
    return {
        "session_id": session.session_id,
        "created_at": session.created_at,
        "updated_at": session.updated_at,
        "observations": [o.to_dict() for o in session.observations],
        "overrides": {k: v.to_dict() for k, v in session.overrides.items()},
        "events": [e.to_dict() for e in session.events],
        "battle_state": state.to_dict(),
        "battle_state_observation": state.to_observation_dict(),
        "issues": [i.to_dict() for i in validate_battle_state(state.to_dict())],
    }


def _handle_api(ctx: DashboardContext, method: str, path: str, body: bytes,
                 query: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
    parts = [p for p in path.split("/") if p]
    if not parts:
        return 200, {"service": "rocky-ai-dashboard", "api": [
            "/api/backends", "/api/sessions", "/api/sessions/<id>",
            "/api/sessions/<id>/observations", "/api/sessions/<id>/confirm",
            "/api/sessions/<id>/clear", "/api/sessions/<id>/state",
            "/api/sessions/<id>/manual", "/api/preview"]}
    tail = parts
    if tail == ["backends"]:
        return 200, {"backends": available_backends(),
                     "default": default_backend().name}
    if tail == ["preview"]:
        return _handle_preview(ctx, body)
    if tail == ["sessions"]:
        if method == "GET":
            return 200, {"sessions": ctx.sessions.list_sessions()}
        if method == "POST":
            session = ctx.sessions.create()
            return 200, _session_payload(ctx, session)
    if tail and tail[0] == "sessions" and len(tail) >= 2:
        session_id = tail[1]
        try:
            session = ctx.sessions.load(session_id)
        except FileNotFoundError:
            return 404, {"error": "找不到会话: {}".format(session_id)}
        if len(tail) == 2:
            if method == "GET":
                return 200, _session_payload(ctx, session)
            if method == "DELETE":
                ctx.sessions.delete(session_id)
                return 200, {"deleted": session_id}
        action = tail[2] if len(tail) > 2 else ""
        if action == "observations" and method == "POST":
            return _handle_observation(ctx, session, body)
        if action == "confirm" and method == "POST":
            data = json.loads(body or b"{}")
            path = data.get("path")
            if not path:
                return 400, {"error": "缺少 path"}
            session.confirm(path, data.get("value"))
            ctx.sessions.save(session)
            return 200, _session_payload(ctx, session)
        if action == "clear" and method == "POST":
            data = json.loads(body or b"{}")
            path = data.get("path")
            if not path:
                return 400, {"error": "缺少 path"}
            session.clear_field(path)
            ctx.sessions.save(session)
            return 200, _session_payload(ctx, session)
        if action == "state" and method == "GET":
            state = session.build_state(ctx.pets, ctx.skills)
            return 200, {"battle_state": state.to_dict(),
                         "battle_state_observation": state.to_observation_dict()}
        if action == "manual" and method == "POST":
            data = json.loads(body or b"{}")
            obs = _manual_from_payload(data, session)
            session.add_observation(obs)
            ctx.sessions.save(session)
            return 200, _session_payload(ctx, session)
    return 404, {"error": "未知接口: {}".format(path)}


def _manual_from_payload(data: Dict[str, Any], session: BattleSession) -> Any:
    """由前端提交的手动录入内容构造观测。"""
    obs_id = data.get("observation_id") or ("manual_" + session.session_id[-6:])
    self_spirit = None
    enemy_spirit = None
    if data.get("self"):
        self_spirit = manual_spirit("self", obs_id, **data["self"])
    if data.get("enemy"):
        enemy_spirit = manual_spirit("enemy", obs_id, **data["enemy"])
    return manual_observation(obs_id, self_spirit, enemy_spirit,
                              weather=data.get("weather"), scene=data.get("scene"))


def _handle_preview(ctx: DashboardContext, body: bytes) -> Tuple[int, Dict[str, Any]]:
    """识别一张截图(不挂到会话上), 用于上传后的即时预览。"""
    try:
        data = json.loads(body or b"{}")
    except ValueError:
        return 400, {"error": "请求体不是合法 JSON"}
    raw = data.get("image_base64") or ""
    if not raw:
        return 400, {"error": "缺少 image_base64"}
    try:
        blob = base64.b64decode(raw)
    except Exception:
        return 400, {"error": "image_base64 解码失败"}
    try:
        shot = ctx.observations.save(blob, data.get("filename") or "shot.png",
                                    captured_at=data.get("captured_at") or "")
    except ScreenshotError as exc:
        return 400, {"error": str(exc)}
    if data.get("ocr_text"):
        blocks = _blocks_from_text(data["ocr_text"]).blocks
        note = "外部导入的 OCR 文本"
    else:
        result = default_backend().read(ctx.observations.read_bytes(shot.observation_id))
        blocks = result.blocks
        note = result.note
    obs = ctx.parse(blocks, shot.observation_id, shot.height)
    obs.notes.append(note)
    return 200, {"screenshot": shot.to_dict(), "observation": obs.to_dict(),
                 "issues": [i.to_dict() for i in validate_observation(obs)]}


def _handle_observation(ctx: DashboardContext, session: BattleSession,
                         body: bytes) -> Tuple[int, Dict[str, Any]]:
    try:
        data = json.loads(body or b"{}")
    except ValueError:
        return 400, {"error": "请求体不是合法 JSON"}
    raw = data.get("image_base64") or ""
    ocr_text = data.get("ocr_text") or ""
    if not raw and not ocr_text:
        return 400, {"error": "需要 image_base64 或 ocr_text"}
    observation_id = data.get("observation_id") or ""
    height = 0
    if raw:
        try:
            blob = base64.b64decode(raw)
        except Exception:
            return 400, {"error": "image_base64 解码失败"}
        try:
            shot = ctx.observations.save(blob, data.get("filename") or "shot.png",
                                        captured_at=data.get("captured_at") or "")
        except ScreenshotError as exc:
            return 400, {"error": str(exc)}
        observation_id = shot.observation_id
        height = shot.height
    if not observation_id:
        observation_id = "manual_" + session.session_id[-6:]
    if ocr_text:
        blocks = _blocks_from_text(ocr_text).blocks
    else:
        result = default_backend().read(
            ctx.observations.read_bytes(observation_id))
        blocks = result.blocks
    obs = ctx.parse(blocks, observation_id, height)
    events = session.add_observation(obs)
    ctx.sessions.save(session)
    payload = _session_payload(ctx, session)
    payload["new_events"] = [e.to_dict() for e in events]
    payload["issues"] = ([i.to_dict() for i in validate_observation(obs)]
                         + payload["issues"])
    payload["conflicts"] = [i.to_dict() for i in check_conflicts(
        session.observations[-2] if len(session.observations) > 1 else None, obs)]
    return 200, payload


def make_handler(ctx: DashboardContext):
    """生成绑定上下文的请求处理类。"""

    class DashboardHandler(BaseHTTPRequestHandler):
        server_version = "RockyAIDashboard/3.1"

        def log_message(self, fmt, *args):  # noqa: A003
            """不记录请求体与查询串, 避免把截图内容/个人信息写进日志。"""
            sys.stderr.write("[dashboard] {} {}\n".format(
                              self.command, urlparse(self.path).path))

        def _send(self, code: int, payload: Dict[str, Any]) -> None:
            data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def _send_static(self, name: str) -> None:
            path = os.path.normpath(os.path.join(STATIC_DIR, name))
            if not path.startswith(STATIC_DIR) or not os.path.isfile(path):
                self.send_error(404, "not found")
                return
            ctype = {".html": "text/html; charset=utf-8",
                     ".js": "application/javascript; charset=utf-8",
                     ".css": "text/css; charset=utf-8"}.get(
                        os.path.splitext(path)[1], "application/octet-stream")
            with open(path, "rb") as fh:
                data = fh.read()
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):  # noqa: N802
            parsed = urlparse(self.path)
            path = parsed.path
            if path.startswith("/api/"):
                code, payload = _handle_api(ctx, "GET", path[len("/api/"):], b"", {})
                self._send(code, payload)
                return
            if path in ("/", "/index.html"):
                self._send_static("index.html")
                return
            if path.startswith("/static/"):
                self._send_static(path[len("/static/"):])
                return
            self.send_error(404, "not found")

        def do_POST(self):  # noqa: N802
            parsed = urlparse(self.path)
            path = parsed.path
            length = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(length) if length else b""
            if path.startswith("/api/"):
                code, payload = _handle_api(ctx, "POST", path[len("/api/"):], body, {})
                self._send(code, payload)
                return
            self.send_error(404, "not found")

        def do_DELETE(self):  # noqa: N802
            parsed = urlparse(self.path)
            path = parsed.path
            if path.startswith("/api/"):
                code, payload = _handle_api(ctx, "DELETE", path[len("/api/"):], b"", {})
                self._send(code, payload)
                return
            self.send_error(404, "not found")

    return DashboardHandler


def serve(host: str = "127.0.0.1", port: int = 8765, root: str = "") -> None:
    """启动面板服务。"""
    ctx = DashboardContext(root=root)
    httpd = ThreadingHTTPServer((host, port), make_handler(ctx))
    print("ROCKY AI 战局面板: http://{}:{}/".format(host, port))
    print("  截图保存在: {}".format(ctx.observations.root))
    print("  可用 OCR 后端: {}".format(available_backends()))
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止")
    finally:
        httpd.server_close()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="ROCKY AI 战局面板")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8765)
    args = ap.parse_args(argv)
    serve(args.host, args.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
