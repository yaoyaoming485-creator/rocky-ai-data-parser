"""V3.1 真实战局输入测试: 截图读取 / OCR / 解析 / 置信度 / 校验 / 会话 / 面板接口。

全部离线运行: 合成 PNG/JPEG + 合成 OCR 文本 + 本地 HTTP 服务。
不依赖真实游戏账号, 不依赖外网。
"""
from __future__ import annotations

import base64
import json
import os
import shutil
import struct
import tempfile
import threading
import unittest
import urllib.request
import zlib
from http.server import ThreadingHTTPServer

from knowledge.pet_database import PetDatabase
from knowledge.skill_database import SkillDatabase
from knowledge.status_database import CLIENT_STATUS_NAMES
from knowledge.weather_database import WeatherDatabase
from observation.battle_parser import (extract_buffs, extract_hp, extract_level, extract_pp,
                                       extract_status, match_skill_candidates,
                                       match_spirit_candidates, parse_observation)
from observation.battle_session import (BattleSession, BattleSessionStore, detect_changes)
from observation.field_confidence import (STATUS_CONFIRMED, STATUS_CONFLICT, STATUS_OBSERVED,
                                         STATUS_UNKNOWN, ObservedField)
from observation.manual_input import manual_observation, manual_spirit
from observation.observation_validator import (ERROR, WARNING, check_conflicts,
                                               validate_battle_state, validate_observation)
from observation.screenshot_reader import (CallableOcrBackend, NullOcrBackend,
                                           ObservationStore, OcrBlock, OcrResult,
                                           PngImage, ScreenshotError, SidecarOcrBackend,
                                           TesseractOcrBackend, available_backends,
                                           decode_png, detect_format, default_backend,
                                           jpeg_size, png_size, read_image_size)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def make_png(width: int = 40, height: int = 20,
             pixels: dict = None, color=(240, 245, 255)) -> bytes:
    """合成一张 PNG(纯标准库)。"""
    raw = bytearray()
    for y in range(height):
        raw.append(0)
        for x in range(width):
            rgb = pixels.get((x, y), color) if pixels else color
            raw += bytes(rgb)
    comp = zlib.compress(bytes(raw), 6)

    def chunk(tag: bytes, data: bytes) -> bytes:
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
            chunk(b"IDAT", comp) + chunk(b"IEND", b""))


def make_jpeg_header(width: int = 64, height: int = 32) -> bytes:
    """合成一个带 SOF0 的 JPEG 头(用于格式与尺寸识别)。"""
    sof = (b"\xff\xc0" + struct.pack(">H", 17) + b"\x08" +
           struct.pack(">HH", height, width) + b"\x03" +
           b"\x01\x11\x00\x02\x11\x01\x03\x11\x01")
    app0 = (b"\xff\xe0" + struct.pack(">H", 16) +
            b"JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00")
    return b"\xff\xd8" + app0 + sof + b"\xff\xd9"


def make_jpeg() -> bytes:
    """一个最小的 JPEG 文件(只保证头可解析)。"""
    return make_jpeg_header()


def blocks_for(lines, y_positions=None):
    """把若干行文本变成 OCR 文本块。

    给了 y_positions -> 带坐标(可以按画面上下分侧);
    没给 -> 不带坐标(模拟直接粘贴的文本), 高度为 0。
    """
    out = []
    for i, line in enumerate(lines):
        if y_positions is None:
            out.append(OcrBlock(text=line, x=0, y=0, width=0, height=0,
                                 confidence=0.9))
            continue
        y = y_positions.get(i, i * 15)
        out.append(OcrBlock(text=line, x=5, y=y, width=120, height=14,
                             confidence=0.9))
    return out


class ImageInputTest(unittest.TestCase):
    """截图输入。"""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="v31-img-")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_png_accepted(self):
        data = make_png()
        self.assertEqual(detect_format(data), "png")
        w, h, fmt = read_image_size(data)
        self.assertEqual((w, h, fmt), (40, 20, "png"))

    def test_jpeg_accepted(self):
        data = make_jpeg()
        self.assertEqual(detect_format(data), "jpeg")
        w, h, fmt = read_image_size(data)
        self.assertEqual((w, h, fmt), (64, 32, "jpeg"))

    def test_unsupported_format_rejected(self):
        for blob in [b"GIF89a" + b"\x00" * 20, b"BM" + b"\x00" * 20, b"not an image at all"]:
            with self.assertRaises(ScreenshotError) as ctx:
                read_image_size(blob)
            self.assertIn("不支持", str(ctx.exception))

    def test_corrupt_png_reports_error(self):
        data = bytearray(make_png())
        data[30:60] = b"\x00" * 30
        with self.assertRaises(ScreenshotError):
            decode_png(bytes(data))

    def test_size_helpers(self):
        self.assertEqual(png_size(make_png(8, 4)), (8, 4))
        self.assertEqual(jpeg_size(make_jpeg()), (64, 32))
        self.assertIsNone(png_size(b"nope"))

    def test_store_saves_and_keeps_original_bytes(self):
        store = ObservationStore(self.tmp)
        data = make_png(10, 6)
        shot = store.save(data, "shot.png")
        self.assertTrue(shot.observation_id.startswith("obs_"))
        self.assertEqual(shot.width, 10)
        self.assertEqual(shot.height, 6)
        self.assertEqual(store.read_bytes(shot.observation_id), data)

    def test_store_observation_ids_unique(self):
        store = ObservationStore(self.tmp)
        a = store.save(make_png(), "a.png")
        b = store.save(make_png(), "b.png")
        self.assertNotEqual(a.observation_id, b.observation_id)

    def test_store_delete(self):
        store = ObservationStore(self.tmp)
        shot = store.save(make_png(), "a.png")
        self.assertTrue(store.delete(shot.observation_id))
        self.assertFalse(store.delete(shot.observation_id))
        with self.assertRaises(ScreenshotError):
            store.get(shot.observation_id)

    def test_png_decode_and_crop(self):
        pixels = {(0, 0): (10, 20, 30), (1, 0): (40, 50, 60)}
        img = decode_png(make_png(4, 3, pixels))
        self.assertIsInstance(img, PngImage)
        self.assertEqual(img.width, 4)
        self.assertEqual(img.pixel(0, 0), (10, 20, 30))
        crop = img.crop(0, 0, 2, 2)
        self.assertEqual(crop.width, 2)
        self.assertEqual(crop.pixel(1, 0), (40, 50, 60))
        with self.assertRaises(ScreenshotError):
            img.crop(0, 0, 99, 99)


class OcrBackendTest(unittest.TestCase):
    """OCR 后端(可插拔, 非硬依赖)。"""

    def test_null_backend_is_available_but_empty(self):
        backend = NullOcrBackend()
        self.assertTrue(backend.available())
        result = backend.read(make_png())
        self.assertEqual(result.blocks, [])
        self.assertIn("手动录入", result.note)

    def test_callable_backend_injects_synthetic_result(self):
        def fake(data, hint):
            return OcrResult(blocks=[OcrBlock(text="喵喵", confidence=0.9)], backend="fake")

        backend = CallableOcrBackend(fake)
        result = backend.read(make_png())
        self.assertEqual(result.text_lines, ["喵喵"])
        self.assertEqual(result.backend, "fake")

    def test_sidecar_backend_reads_text_file(self):
        tmp = tempfile.mkdtemp(prefix="v31-side-")
        try:
            path = os.path.join(tmp, "shot.txt")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write("喵喵 Lv.30\nHP: 90/120\n")
            result = SidecarOcrBackend(tmp).read(make_png(), path)
            self.assertEqual(len(result.blocks), 2)
            self.assertIn("喵喵", result.text_lines[0])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_tesseract_backend_is_optional(self):
        backend = TesseractOcrBackend()
        self.assertIsInstance(backend.available(), bool)
        if not backend.available():
            result = backend.read(make_png())
            self.assertEqual(result.blocks, [])
            self.assertIn("tesseract", result.note)

    def test_available_backends_and_default(self):
        info = available_backends()
        self.assertIn("null", info)
        self.assertTrue(info["null"])
        self.assertIn(default_backend().name, ("null", "tesseract"))


class ParsingTest(unittest.TestCase):
    """OCR 文本 -> 结构化观测。"""

    @classmethod
    def setUpClass(cls):
        cls.pets = PetDatabase()
        cls.skills = SkillDatabase()
        cls.weather = WeatherDatabase()

    def _parse(self, lines, height=400):
        """默认把文本放在画面下半屏(我方)。"""
        blocks = blocks_for(lines, {i: 220 + i * 15 for i in range(len(lines))})
        return parse_observation(blocks, "obs_test", self.pets, self.skills,
                                 CLIENT_STATUS_NAMES, self.weather.names(),
                                 image_height=height)

    def _parse_unpositioned(self, lines):
        """没有坐标的 OCR 文本(例如直接粘贴的文本)。"""
        blocks = blocks_for(lines)
        return parse_observation(blocks, "obs_test", self.pets, self.skills,
                                 CLIENT_STATUS_NAMES, self.weather.names(),
                                 image_height=400)

    def _parse_both(self, enemy_lines, self_lines, height=400):
        blocks = blocks_for(enemy_lines, {i: 10 + i * 15 for i in range(len(enemy_lines))})
        blocks += blocks_for(self_lines, {i: 220 + i * 15 for i in range(len(self_lines))})
        return parse_observation(blocks, "obs_test", self.pets, self.skills,
                                 CLIENT_STATUS_NAMES, self.weather.names(),
                                 image_height=height)

    def test_exact_spirit_name_matched(self):
        cands = match_spirit_candidates("糯米剑客", self.pets)
        self.assertTrue(cands)
        self.assertEqual(cands[0].name, "糯米剑客")
        self.assertGreaterEqual(cands[0].score, 0.98)

    def test_fuzzy_name_only_gives_candidates(self):
        obs = self._parse(["糯米剑1"])
        name = obs.self_spirit.name
        self.assertIsNone(name.value)
        self.assertTrue(name.candidates)
        self.assertTrue(name.needs_user_confirmation())

    def test_skill_candidates(self):
        cands = match_skill_candidates("光刺炮", self.skills)
        self.assertTrue(cands)
        self.assertEqual(cands[0].name, "光刺炮")

    def test_hp_parsing(self):
        hp, max_hp, conf = extract_hp("HP: 90/120")
        self.assertEqual((hp, max_hp), (90, 120))
        self.assertGreater(conf, 0)
        self.assertEqual(extract_hp("没有血量"), (None, None, 0.0))

    def test_pp_parsing(self):
        pp, max_pp, conf = extract_pp("PP 3/10")
        self.assertEqual((pp, max_pp), (3, 10))
        self.assertEqual(extract_pp("无 PP")[0], None)

    def test_level_parsing(self):
        self.assertEqual(extract_level("Lv.30")[0], 30)
        self.assertEqual(extract_level("等级 42")[0], 42)
        self.assertEqual(extract_level("没有等级")[0], None)

    def test_status_only_from_known_list(self):
        name, conf = extract_status("喵喵 中毒", CLIENT_STATUS_NAMES)
        self.assertEqual(name, "中毒")
        self.assertEqual(extract_status("喵喵 怒气值", CLIENT_STATUS_NAMES)[0], None)

    def test_buffs_parsing(self):
        value, conf = extract_buffs("攻击+2 速度-1")
        self.assertIsNotNone(value)
        self.assertEqual(extract_buffs("无强化")[0], None)

    def test_observation_splits_sides(self):
        obs = self._parse_both(["喵喵 Lv.31", "HP: 200/300"],
                              ["喵喵 Lv.30", "HP: 90/120"])
        self.assertIsNotNone(obs.self_spirit)
        self.assertIsNotNone(obs.enemy_spirit)
        self.assertEqual(obs.self_spirit.side, "self")
        self.assertEqual(obs.enemy_spirit.side, "enemy")

    def test_enemy_skills_not_guessed_from_name(self):
        obs = self._parse(["喵喵 Lv.30", "HP: 90/120"])
        self.assertEqual(obs.self_spirit.skills, [])
        self.assertTrue(obs.enemy_spirit is None or obs.enemy_spirit.skills == [])

    def test_skills_recorded_when_visible(self):
        obs = self._parse(["喵喵 Lv.30", "HP: 90/120", "光刺炮 PP 3/10"])
        self.assertEqual(len(obs.self_spirit.skills), 1)
        self.assertTrue(obs.self_spirit.skills[0].observed)

    def test_pasted_text_without_position_goes_to_self_with_note(self):
        """粘贴的文本没有坐标: 全部按我方解析, 敌方面板留空并写明原因。"""
        obs = self._parse_unpositioned(["喵喵 Lv.30", "HP: 90/120"])
        self.assertIsNotNone(obs.self_spirit)
        self.assertIsNone(obs.enemy_spirit)
        self.assertTrue(any("敌方" in n for n in obs.notes))

    def test_text_side_hint_routes_to_enemy(self):
        obs = self._parse_unpositioned(["对方 火花 Lv.42", "HP: 120/300"])
        self.assertIsNotNone(obs.enemy_spirit)
        self.assertEqual(obs.enemy_spirit.side, "enemy")

    def test_weather_matched_from_known_names(self):
        obs = self._parse(["暴晒天气", "喵喵 Lv.30", "HP: 90/120"])
        self.assertTrue(obs.weather.is_known)
        self.assertIn("暴晒", str(obs.weather.value))


class FieldConfidenceTest(unittest.TestCase):
    """观测字段的置信度与冲突。"""

    def test_unknown_is_explicit(self):
        f = ObservedField.unknown("没有证据")
        self.assertEqual(f.status, STATUS_UNKNOWN)
        self.assertFalse(f.is_known())

    def test_observed_needs_confirmation_when_low(self):
        f = ObservedField.observed("喵喵", 0.4, source={"type": "screenshot"})
        self.assertTrue(f.needs_user_confirmation())

    def test_confirmed_does_not_need_confirmation(self):
        f = ObservedField.confirmed("喵喵")
        self.assertFalse(f.needs_user_confirmation())
        self.assertEqual(f.status, STATUS_CONFIRMED)

    def test_clear_marks_unknown(self):
        f = ObservedField.confirmed("喵喵")
        f.clear()
        self.assertEqual(f.status, STATUS_UNKNOWN)
        self.assertIsNone(f.value)

    def test_merge_same_value_keeps_higher_confidence(self):
        a = ObservedField.observed("喵喵", 0.6)
        b = ObservedField.observed("喵喵", 0.95)
        a.merge(b)
        self.assertEqual(a.value, "喵喵")
        self.assertFalse(a.conflict)
        self.assertEqual(a.confidence, 0.95)

    def test_merge_different_values_marks_conflict(self):
        a = ObservedField.observed("喵喵", 0.9)
        a.merge(ObservedField.observed("火花", 0.8))
        self.assertTrue(a.conflict)
        self.assertEqual(a.status, STATUS_CONFLICT)
        self.assertIsNone(a.value)
        self.assertEqual(sorted(a.conflict_values), ["喵喵", "火花"])

    def test_user_confirmed_value_survives_new_observation(self):
        a = ObservedField.confirmed("喵喵")
        a.merge(ObservedField.observed("火花", 0.9))
        self.assertEqual(a.value, "喵喵")
        self.assertTrue(a.confirmed_by_user)
        self.assertTrue(a.conflict)

    def test_confirmed_promotes_on_merge(self):
        a = ObservedField.observed("喵喵", 0.6)
        a.merge(ObservedField.confirmed("喵喵"))
        self.assertEqual(a.status, STATUS_CONFIRMED)

    def test_to_battle_field_keeps_legacy_shape(self):
        f = ObservedField.observed("喵喵", 0.9, source={"type": "screenshot",
                                                       "observation_id": "obs_1"})
        bf = f.to_battle_field()
        self.assertEqual(sorted(bf.to_dict()), ["note", "provenance", "value"])
        self.assertEqual(bf.provenance, "observation:obs_1")


class ValidatorTest(unittest.TestCase):
    """观测校验。"""

    @classmethod
    def setUpClass(cls):
        cls.pets = PetDatabase()
        cls.skills = SkillDatabase()

    def _obs(self):
        obs = parse_observation(blocks_for(["喵喵 Lv.30", "HP: 200/100"]), "obs_x",
                               self.pets, self.skills, CLIENT_STATUS_NAMES)
        return obs

    def test_hp_greater_than_max_is_error(self):
        issues = validate_observation(self._obs())
        self.assertTrue(any(i.level == ERROR and i.field == "hp" for i in issues))

    def test_missing_name_is_reported(self):
        obs = parse_observation(blocks_for(["HP: 10/20"]), "obs_x", self.pets, self.skills,
                               CLIENT_STATUS_NAMES)
        issues = validate_observation(obs)
        self.assertTrue(any(i.field == "name" for i in issues))

    def test_conflict_between_two_observations(self):
        ya = {i: 220 + i * 15 for i in range(2)}
        a = parse_observation(blocks_for(["喵喵 Lv.30", "HP: 90/120"], ya), "obs_a",
                             self.pets, self.skills, CLIENT_STATUS_NAMES)
        b = parse_observation(blocks_for(["火花 Lv.30", "HP: 90/120"], ya), "obs_b",
                             self.pets, self.skills, CLIENT_STATUS_NAMES)
        issues = check_conflicts(a, b)
        self.assertTrue(any(i.field == "name" for i in issues))


class SessionTest(unittest.TestCase):
    """战斗会话。"""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="v31-session-")
        self.pets = PetDatabase()
        self.skills = SkillDatabase()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _obs(self, obs_id, lines):
        pos = {i: 220 + i * 15 for i in range(len(lines))}
        return parse_observation(blocks_for(lines, pos), obs_id, self.pets, self.skills,
                                 CLIENT_STATUS_NAMES)

    def test_sessions_are_isolated(self):
        a = BattleSessionStore(self.tmp).create()
        b = BattleSessionStore(self.tmp).create()
        self.assertNotEqual(a.session_id, b.session_id)
        a.add_observation(self._obs("obs_a", ["喵喵 Lv.30", "HP: 90/120"]))
        self.assertEqual(len(a.observations), 1)
        self.assertEqual(len(b.observations), 0)

    def test_change_detection(self):
        prev = self._obs("obs_1", ["喵喵 Lv.30", "HP: 90/120", "光刺炮 PP 3/10"])
        cur = self._obs("obs_2", ["火花 Lv.30", "HP: 60/120", "光刺炮 PP 2/10", "F088重炮"])
        events = detect_changes(prev, cur)
        kinds = {e.kind for e in events}
        self.assertIn("spirit_changed", kinds)
        self.assertIn("hp_changed", kinds)
        self.assertIn("skill_observed", kinds)

    def test_no_events_without_evidence(self):
        prev = self._obs("obs_1", ["喵喵 LLv.30"])
        cur = self._obs("obs_2", ["喵喵 Lv.31"])
        self.assertEqual(detect_changes(prev, cur), [])

    def test_confirmed_value_used_in_state(self):
        session = BattleSession()
        session.add_observation(self._obs("obs_1", ["喵喵 Lv.30", "HP: 90/120"]))
        session.confirm("self.name", "火花")
        state = session.build_state(self.pets, self.skills)
        self.assertEqual(state.side("self").spirits[0].name.value, "火花")
        self.assertTrue(state.side("self").spirits[0].name.is_confirmed)

    def test_state_validates_against_schema(self):
        session = BattleSession()
        session.add_observation(self._obs("obs_1", ["喵喵 Lv.30", "HP: 90/120"]))
        state = session.build_state(self.pets, self.skills)
        self.assertEqual(validate_battle_state(state.to_dict()), [])

    def test_export_contains_everything(self):
        session = BattleSession()
        session.add_observation(self._obs("obs_1", ["喵喵 Lv.30", "HP: 90/120"]))
        data = session.export(self.pets, self.skills)
        self.assertIn("observations", data)
        self.assertIn("events", data)
        self.assertIn("battle_state", data)
        self.assertIn("battle_state_observation", data)

    def test_store_roundtrip(self):
        store = BattleSessionStore(self.tmp)
        session = store.create()
        session.add_observation(self._obs("obs_1", ["喵喵 Lv.30", "HP: 90/120"]))
        session.confirm("self.name", "喵喵")
        store.save(session)
        loaded = store.load(session.session_id)
        self.assertEqual(len(loaded.observations), 1)
        self.assertIn("self.name", loaded.overrides)

    def test_observation_dict_has_status_shape(self):
        session = BattleSession()
        session.add_observation(self._obs("obs_1", ["喵喵 Lv.30", "HP: 90/120"]))
        state = session.build_state(self.pets, self.skills)
        data = state.to_observation_dict()
        name = data["sides"]["self"]["spirits"][0]["name"]
        for key in ("value", "status", "confidence", "confirmed_by_user", "source"):
            self.assertIn(key, name)


class ManualInputTest(unittest.TestCase):
    """没有 OCR 时的手动录入。"""

    def test_manual_spirit_is_confirmed(self):
        spirit = manual_spirit("self", "manual_1", name="喵喵", level=30, hp=90, max_hp=120)
        self.assertEqual(spirit.name.status, STATUS_CONFIRMED)
        self.assertTrue(spirit.name.confirmed_by_user)
        self.assertEqual(spirit.name.confidence, 1.0)

    def test_manual_observation_builds_both_sides(self):
        obs = manual_observation("manual_1",
                                 self_spirit=manual_spirit("self", "manual_1", name="喵喵"),
                                 enemy_spirit=manual_spirit("enemy", "manual_1", name="火花"))
        self.assertEqual(obs.self_spirit.name.value, "喵喵")
        self.assertEqual(obs.enemy_spirit.name.value, "火花")


class DashboardApiTest(unittest.TestCase):
    """面板 HTTP 接口(本地回环)。"""

    @classmethod
    def setUpClass(cls):
        from ui.dashboard.server import DashboardContext, make_handler
        cls.tmp = tempfile.mkdtemp(prefix="v31-api-")
        cls.ctx = DashboardContext(observations_dir=os.path.join(cls.tmp, "obs"),
                                   sessions_dir=os.path.join(cls.tmp, "sessions"))
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(cls.ctx))
        cls.port = cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def _url(self, path):
        return "http://127.0.0.1:{}{}".format(self.port, path)

    def _post(self, path, payload):
        req = urllib.request.Request(self._url(path),
                                     data=json.dumps(payload).encode("utf-8"),
                                     headers={"Content-Type": "application/json"},
                                     method="POST")
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))

    def _get(self, path):
        with urllib.request.urlopen(self._url(path), timeout=30) as resp:
            return resp.status, resp.read()

    def test_create_session(self):
        status, data = self._post("/api/sessions", {})
        self.assertEqual(status, 200)
        self.assertTrue(data["session_id"])

    def test_backends_endpoint(self):
        status, body = self._get("/api/backends")
        self.assertEqual(status, 200)
        self.assertIn("null", json.loads(body.decode("utf-8"))["backends"])

    def test_upload_observation_and_confirm(self):
        _, session = self._post("/api/sessions", {})
        sid = session["session_id"]
        status, data = self._post("/api/sessions/{}/observations".format(sid), {
            "ocr_text": "喵喵 Lv.30\nHP: 90/120\n",
        })
        self.assertEqual(status, 200)
        self.assertEqual(len(data["observations"]), 1)
        status, data = self._post("/api/sessions/{}/confirm".format(sid),
                                  {"path": "self.name", "value": "火花"})
        self.assertEqual(status, 200)
        name = data["battle_state_observation"]["sides"]["self"]["spirits"][0]["name"]
        self.assertEqual(name["value"], "火花")
        self.assertTrue(name["confirmed_by_user"])

    def test_unsupported_image_rejected(self):
        _, session = self._post("/api/sessions", {})
        sid = session["session_id"]
        bad = base64.b64encode(b"GIF89a" + b"\x00" * 30).decode("ascii")
        with self.assertRaises(Exception) as ctx:
            self._post("/api/sessions/{}/observations".format(sid),
                       {"image_base64": bad})
        self.assertIn("400", str(ctx.exception))

    def test_png_upload_accepted(self):
        _, session = self._post("/api/sessions", {})
        sid = session["session_id"]
        b64 = base64.b64encode(make_png(12, 8)).decode("ascii")
        status, data = self._post("/api/sessions/{}/observations".format(sid),
                                  {"image_base64": b64, "filename": "shot.png",
                                   "ocr_text": "喵喵 Lv.30\nHP: 90/120\n"})
        self.assertEqual(status, 200)
        self.assertEqual(len(data["observations"]), 1)

    def test_index_page_served(self):
        status, body = self._get("/")
        self.assertEqual(status, 200)
        self.assertIn("战局面板", body.decode("utf-8"))

    def test_missing_session_returns_404(self):
        with self.assertRaises(Exception) as ctx:
            self._get("/api/sessions/does-not-exist")
        self.assertIn("404", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
