"""Shared helpers: ffmpeg access and unicode-safe image files."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent


def load_config():
    return json.loads((ROOT / "config.json").read_text(encoding="utf-8"))


def require_ffmpeg():
    for tool in ("ffmpeg", "ffprobe"):
        if not shutil.which(tool):
            sys.exit(f"Не найден {tool}. Установите FFmpeg (см. README) и откройте новое окно.")


def probe(video):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type",
         "-of", "json", str(video)], capture_output=True, check=True).stdout
    data = json.loads(out)
    has_audio = any(s["codec_type"] == "audio" for s in data["streams"])
    return float(data["format"]["duration"]), has_audio


def read_image(path, flags=cv2.IMREAD_GRAYSCALE):
    return cv2.imdecode(np.fromfile(str(path), dtype=np.uint8), flags)


def write_image(path, image):
    ok, buf = cv2.imencode(".png", image)
    if not ok:
        raise RuntimeError(f"Не удалось сохранить {path}")
    buf.tofile(str(path))


def frame_at(video, seconds, height):
    """One frame at the given time, scaled to the analysis height."""
    out = subprocess.run(
        ["ffmpeg", "-v", "error", "-ss", str(seconds), "-i", str(video), "-frames:v", "1",
         "-vf", f"scale=-2:{height}", "-f", "image2pipe", "-c:v", "png", "-"],
        capture_output=True, check=True).stdout
    if not out:
        raise ValueError("В этот момент нет кадра (время больше длины видео?)")
    return cv2.imdecode(np.frombuffer(out, np.uint8), cv2.IMREAD_COLOR)


def roi_box(width, height, roi):
    x, y = int(width * roi["x"]), int(height * roi["y"])
    w, h = int(width * roi["w"]), int(height * roi["h"])
    return x, y, w, h
