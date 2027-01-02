"""截图读取与 OCR 后端(V3.1)。

纯标准库实现:
    * PNG / JPEG 的格式识别与尺寸解析(读文件头, 不需要 Pillow);
    * 纯 Python PNG 解码(zlib + 反滤波), 支持区域裁剪, 用于图像区域识别;
    * 截图存档: 原图只读保存, 生成唯一 observation_id, 记录 SHA256 与采集时间。

OCR 是**可选**能力:
    * NullOcrBackend      —— 没有 OCR 时使用, 返回空结果并提示手动录入;
    * SidecarOcrBackend   —— 读取同名 .txt 旁车文件(任何 OCR 工具的输出都可以);
    * TesseractOcrBackend —— 运行时探测, 没有 tesseract 就不启用;
    * CallableOcrBackend  —— 测试注入合成识别结果。
任何后端都不会把截图发到第三方。
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import zlib
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional, Tuple

PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
JPEG_MAGIC = b"\xff\xd8\xff"

SUPPORTED_FORMATS = ("png", "jpeg")
SUPPORTED_EXTENSIONS = (".png", ".jpg", ".jpeg")


class ScreenshotError(Exception):
    """截图读取失败(格式不支持 / 文件损坏 / 找不到)。"""


def _now() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def detect_format(data: bytes) -> str:
    """按文件头判断图片格式: png / jpeg / unknown。"""
    if data.startswith(PNG_MAGIC):
        return "png"
    if data.startswith(JPEG_MAGIC):
        return "jpeg"
    return "unknown"


def png_size(data: bytes) -> Optional[Tuple[int, int]]:
    """从 PNG 的 IHDR 读宽高。"""
    if not data.startswith(PNG_MAGIC) or len(data) < 24:
        return None
    if data[12:16] != b"IHDR":
        return None
    width = int.from_bytes(data[16:20], "big")
    height = int.from_bytes(data[20:24], "big")
    return width, height


def jpeg_size(data: bytes) -> Optional[Tuple[int, int]]:
    """从 JPEG 的 SOF 段读宽高。"""
    if not data.startswith(JPEG_MAGIC):
        return None
    i = 2
    n = len(data)
    while i + 3 < n:
        if data[i] != 0xFF:
            i += 1
            continue
        marker = data[i + 1]
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
            i += 2
            continue
        if i + 4 > n:
            break
        seg_len = int.from_bytes(data[i + 2:i + 4], "big")
        if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB,
                      0xCD, 0xCE, 0xCF):
            if i + 9 > n:
                break
            height = int.from_bytes(data[i + 5:i + 7], "big")
            width = int.from_bytes(data[i + 7:i + 9], "big")
            return width, height
        i += 2 + seg_len
    return None


def read_image_size(data: bytes) -> Tuple[int, int, str]:
    """返回 (宽, 高, 格式); 读不出就抛 ScreenshotError。"""
    fmt = detect_format(data)
    if fmt == "png":
        size = png_size(data)
    elif fmt == "jpeg":
        size = jpeg_size(data)
    else:
        raise ScreenshotError("不支持的图片格式(仅支持 PNG / JPG / JPEG)")
    if not size:
        raise ScreenshotError("图片头损坏, 读不出尺寸")
    return size[0], size[1], fmt


@dataclass
class PngImage:
    """纯 Python 解码出来的 PNG(RGB8)。"""

    width: int
    height: int
    pixels: bytes          # 每像素 3 字节 RGB

    def pixel(self, x: int, y: int) -> Tuple[int, int, int]:
        if not (0 <= x < self.width and 0 <= y < self.height):
            raise IndexError("像素坐标越界: ({}, {})".format(x, y))
        offset = (y * self.width + x) * 3
        return (self.pixels[offset], self.pixels[offset + 1], self.pixels[offset + 2])

    def crop(self, x: int, y: int, width: int, height: int) -> "PngImage":
        """裁剪一个矩形区域(坐标越界会报错, 不做静默填充)。"""
        if x < 0 or y < 0 or width <= 0 or height <= 0:
            raise ScreenshotError("裁剪区域参数非法")
        if x + width > self.width or y + height > self.height:
            raise ScreenshotError("裁剪区域超出图片范围")
        out = bytearray()
        for row in range(y, y + height):
            start = (row * self.width + x) * 3
            out += self.pixels[start:start + width * 3]
        return PngImage(width=width, height=height, pixels=bytes(out))


def decode_png(data: bytes) -> PngImage:
    """纯 Python 解码 PNG(8 位, 非隔行)。"""
    if not data.startswith(PNG_MAGIC):
        raise ScreenshotError("不是 PNG 文件")
    pos = 8
    width = height = 0
    bit_depth = color_type = interlace = 0
    palette = b""
    idat = bytearray()
    n = len(data)
    while pos + 8 <= n:
        length = int.from_bytes(data[pos:pos + 4], "big")
        ctype = data[pos + 4:pos + 8]
        chunk = data[pos + 8:pos + 8 + length]
        pos += 12 + length
        if ctype == b"IHDR":
            width = int.from_bytes(chunk[0:4], "big")
            height = int.from_bytes(chunk[4:8], "big")
            bit_depth = chunk[8]
            color_type = chunk[9]
            interlace = chunk[12]
        elif ctype == b"PLTE":
            palette = chunk
        elif ctype == b"IDAT":
            idat += chunk
        elif ctype == b"IEND":
            break
    if not width or not height:
        raise ScreenshotError("PNG 缺少 IHDR, 无法解码")
    if bit_depth != 8:
        raise ScreenshotError("暂只支持 8 位深度的 PNG(实际 {})".format(bit_depth))
    if interlace != 0:
        raise ScreenshotError("暂不支持隔行 PNG")
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}.get(color_type)
    if channels is None:
        raise ScreenshotError("不支持的 PNG 颜色类型: {}".format(color_type))
    try:
        raw = zlib.decompress(bytes(idat))
    except zlib.error as exc:
        raise ScreenshotError("PNG 数据损坏(zlib 解压失败): {}".format(exc))
    stride = width * channels
    if len(raw) < (stride + 1) * height:
        raise ScreenshotError("PNG 像素数据不足")
    out = bytearray(stride * height)
    prev = bytearray(stride)
    src = 0
    for row in range(height):
        ftype = raw[src]
        src += 1
        line = bytearray(raw[src:src + stride])
        src += stride
        if ftype == 1:
            for i in range(channels, stride):
                line[i] = (line[i] + line[i - channels]) & 0xFF
        elif ftype == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 0xFF
        elif ftype == 3:
            for i in range(stride):
                left = line[i - channels] if i >= channels else 0
                line[i] = (line[i] + ((left + prev[i]) >> 1)) & 0xFF
        elif ftype == 4:
            for i in range(stride):
                a = line[i - channels] if i >= channels else 0
                b = prev[i]
                c = prev[i - channels] if i >= channels else 0
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pred = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                line[i] = (line[i] + pred) & 0xFF
        elif ftype != 0:
            raise ScreenshotError("未知的 PNG 行过滤类型: {}".format(ftype))
        out[row * stride:(row + 1) * stride] = line
        prev = line
    if color_type == 2:
        return PngImage(width=width, height=height, pixels=bytes(out))
    rgb = bytearray(width * height * 3)
    for i in range(width * height):
        if color_type == 0:
            g = out[i]
            rgb[i * 3:i * 3 + 3] = bytes((g, g, g))
        elif color_type == 4:
            g = out[i * 2]
            rgb[i * 3:i * 3 + 3] = bytes((g, g, g))
        elif color_type == 3:
            idx = out[i] * 3
            rgb[i * 3:i * 3 + 3] = palette[idx:idx + 3]
        else:
            base = i * 4
            rgb[i * 3:i * 3 + 3] = out[base:base + 3]
    return PngImage(width=width, height=height, pixels=bytes(rgb))


@dataclass
class OcrBlock:
    """一段 OCR 文本(带位置与置信度)。"""

    text: str
    x: int = 0
    y: int = 0
    width: int = 0
    height: int = 0
    confidence: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class OcrResult:
    """一次 OCR 的结果。"""

    blocks: List[OcrBlock] = field(default_factory=list)
    backend: str = "null"
    note: str = ""

    @property
    def text_lines(self) -> List[str]:
        return [b.text for b in self.blocks if b.text]

    def to_dict(self) -> Dict[str, Any]:
        return {"backend": self.backend, "note": self.note,
                "blocks": [b.to_dict() for b in self.blocks]}


class OcrBackend:
    """OCR 后端接口。"""

    name = "base"

    def available(self) -> bool:
        return False

    def read(self, data: bytes, hint: str = "") -> OcrResult:
        raise NotImplementedError


class NullOcrBackend(OcrBackend):
    """没有 OCR 能力时的占位后端: 明确说明"需要手动录入"。"""

    name = "null"

    def available(self) -> bool:
        return True

    def read(self, data: bytes, hint: str = "") -> OcrResult:
        return OcrResult(blocks=[], backend=self.name,
                         note="当前环境没有可用的 OCR 引擎, 请手动录入或导入 OCR 文本")


class CallableOcrBackend(OcrBackend):
    """测试用: 由外部函数给出识别结果。"""

    name = "callable"

    def __init__(self, fn: Callable[[bytes, str], OcrResult]):
        self._fn = fn

    def available(self) -> bool:
        return True

    def read(self, data: bytes, hint: str = "") -> OcrResult:
        return self._fn(data, hint)


class SidecarOcrBackend(OcrBackend):
    """旁车文件后端: 读取与截图同名的 .txt(任意 OCR 工具的输出)。"""

    name = "sidecar"

    def __init__(self, directory: str = ""):
        self.directory = directory

    def available(self) -> bool:
        return True

    def read(self, data: bytes, hint: str = "") -> OcrResult:
        if not hint or not os.path.isfile(hint):
            return OcrResult(blocks=[], backend=self.name,
                             note="没有旁车 OCR 文本文件: {}".format(hint or "(未提供路径)"))
        with open(hint, encoding="utf-8", errors="replace") as fh:
            text = fh.read()
        blocks = [OcrBlock(text=line.strip(), confidence=0.9)
                  for line in text.splitlines() if line.strip()]
        return OcrResult(blocks=blocks, backend=self.name,
                         note="来自旁车 OCR 文本文件")


class TesseractOcrBackend(OcrBackend):
    """可选后端: 调用本机 tesseract。没有安装就不可用。"""

    name = "tesseract"

    def __init__(self, executable: str = "", lang: str = "chi_sim+eng"):
        self.executable = executable or shutil.which("tesseract") or ""
        self.lang = lang

    def available(self) -> bool:
        return bool(self.executable) and os.path.isfile(self.executable)

    def read(self, data: bytes, hint: str = "") -> OcrResult:
        if not self.available():
            return OcrResult(blocks=[], backend=self.name, note="未安装 tesseract")
        import tempfile
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
            tmp.write(data)
            path = tmp.name
        try:
            proc = subprocess.run([self.executable, path, "stdout", "-l", self.lang],
                                  capture_output=True, timeout=60)
            text = proc.stdout.decode("utf-8", "replace")
        except Exception as exc:
            return OcrResult(blocks=[], backend=self.name, note="tesseract 调用失败: {}".format(exc))
        finally:
            try:
                os.remove(path)
            except OSError:
                pass
        blocks = [OcrBlock(text=line.strip(), confidence=0.8)
                  for line in text.splitlines() if line.strip()]
        return OcrResult(blocks=blocks, backend=self.name, note="tesseract")


def available_backends() -> Dict[str, bool]:
    """各后端在本机的可用情况。"""
    return {
        "null": NullOcrBackend().available(),
        "sidecar": SidecarOcrBackend().available(),
        "tesseract": TesseractOcrBackend().available(),
    }


def default_backend() -> OcrBackend:
    """默认后端: 有 tesseract 用 tesseract, 否则用 null(手动录入)。"""
    tess = TesseractOcrBackend()
    if tess.available():
        return tess
    return NullOcrBackend()


@dataclass
class Screenshot:
    """一张截图的存档信息。"""

    observation_id: str
    filename: str
    format: str
    width: int
    height: int
    sha256: str
    bytes: int
    captured_at: str
    path: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class ObservationStore:
    """截图存档(原图只读保存, 不修改原文件)。"""

    def __init__(self, root: str = "", index_name: str = "index.json"):
        self.root = root or os.path.join("data", "observations")
        self.index_path = os.path.join(self.root, index_name)

    def _index(self) -> Dict[str, Any]:
        if os.path.isfile(self.index_path):
            try:
                with open(self.index_path, encoding="utf-8") as fh:
                    return json.load(fh)
            except (OSError, ValueError):
                return {}
        return {}

    def _write_index(self, data: Dict[str, Any]) -> None:
        os.makedirs(self.root, exist_ok=True)
        with open(self.index_path, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=2)

    def make_observation_id(self, captured_at: str = "") -> str:
        stamp = (captured_at or _now()).replace("-", "").replace(":", "")
        stamp = stamp.split("+")[0].replace("T", "_")
        return "obs_{}_{}".format(stamp, hashlib.sha256(
            os.urandom(16)).hexdigest()[:8])

    def save(self, data: bytes, filename: str, captured_at: str = "",
             observation_id: str = "") -> Screenshot:
        """保存原图(不改内容), 返回存档信息。"""
        width, height, fmt = read_image_size(data)
        obs_id = observation_id or self.make_observation_id(captured_at)
        folder = os.path.join(self.root, obs_id)
        os.makedirs(folder, exist_ok=True)
        ext = ".png" if fmt == "png" else ".jpg"
        safe = "".join(ch for ch in os.path.basename(filename) if ch.isalnum() or ch in "._-")
        safe = safe or ("shot" + ext)
        path = os.path.join(folder, safe if safe.lower().endswith((".png", ".jpg", ".jpeg"))
                            else safe + ext)
        with open(path, "wb") as fh:
            fh.write(data)
        shot = Screenshot(observation_id=obs_id, filename=os.path.basename(path),
                          format=fmt, width=width, height=height,
                          sha256=hashlib.sha256(data).hexdigest().upper(),
                          bytes=len(data), captured_at=captured_at or _now(),
                          path=path)
        index = self._index()
        index[obs_id] = shot.to_dict()
        self._write_index(index)
        return shot

    def get(self, observation_id: str) -> Screenshot:
        entry = self._index().get(observation_id)
        if not entry:
            raise ScreenshotError("找不到观测: {}".format(observation_id))
        return Screenshot(**entry)

    def read_bytes(self, observation_id: str) -> bytes:
        shot = self.get(observation_id)
        with open(shot.path, "rb") as fh:
            return fh.read()

    def list(self) -> List[Screenshot]:
        out = []
        for entry in self._index().values():
            out.append(Screenshot(**entry))
        return sorted(out, key=lambda s: s.captured_at)

    def delete(self, observation_id: str) -> bool:
        """删除一次识别结果(连同原图)。"""
        index = self._index()
        if observation_id not in index:
            return False
        entry = index.pop(observation_id)
        folder = os.path.join(self.root, observation_id)
        if os.path.isdir(folder):
            shutil.rmtree(folder, ignore_errors=True)
        self._write_index(index)
        return True


__all__ = ["ScreenshotError", "Screenshot", "ObservationStore", "OcrBlock", "OcrResult",
           "OcrBackend", "NullOcrBackend", "CallableOcrBackend", "SidecarOcrBackend",
           "TesseractOcrBackend", "PngImage", "decode_png", "detect_format",
           "png_size", "jpeg_size", "read_image_size", "available_backends",
           "default_backend", "SUPPORTED_FORMATS", "SUPPORTED_EXTENSIONS"]
