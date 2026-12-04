"""Render one vertical 9:16 clip with blurred background, title and optional music."""
import random
import subprocess
from functools import lru_cache

import cv2
import numpy as np

from common import ROOT, write_image

TITLES = {"savage": "SAVAGE!", "maniac": "MANIAC!", "triple": "TRIPLE KILL",
          "double": "DOUBLE KILL", "kill": "KILL", "audio": "EPIC MOMENT"}
HOOKS = {"savage": "SAVAGE! Five down", "maniac": "MANIAC! Almost a Savage",
         "triple": "Triple Kill", "double": "Double Kill", "kill": "Clean kill",
         "audio": "Wait for it"}
HASHTAGS = "#mlbb #mobilelegends #mobilelegendsbangbang #mlbbhighlights #gaming #reels"


@lru_cache(maxsize=1)
def video_encoder():
    """NVIDIA encoder if it really works on this PC, otherwise CPU."""
    test = subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=s=640x360:d=0.2",
         "-c:v", "h264_nvenc", "-f", "null", "-"], capture_output=True)
    if test.returncode == 0:
        return ("-c:v", "h264_nvenc", "-preset", "p5", "-cq", "23", "-b:v", "0")
    return ("-c:v", "libx264", "-preset", "veryfast", "-crf", "21")


def title_image(path, text):
    font, thick = cv2.FONT_HERSHEY_TRIPLEX, 5
    (w, h), _ = cv2.getTextSize(text, font, 3.0, thick)
    scale = 3.0 * min(1.0, 980 / w)
    (w, h), _ = cv2.getTextSize(text, font, scale, thick)
    mask = np.zeros((220, 1080), np.uint8)
    cv2.putText(mask, text, ((1080 - w) // 2, (220 + h) // 2), font, scale, 255, thick, cv2.LINE_AA)
    # The outline is built from the mask: putText thickness differs between OpenCV versions.
    outline = cv2.dilate(mask, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15)))
    canvas = np.zeros((220, 1080, 4), np.uint8)
    canvas[..., :3] = (np.array([0, 215, 255]) * (mask[..., None] / 255.0)).astype(np.uint8)
    canvas[..., 3] = outline
    write_image(path, canvas)


AUDIO_TYPES = (".mp3", ".m4a", ".wav", ".ogg")


def pick(folder):
    files = [p for p in folder.glob("*") if p.suffix.lower() in AUDIO_TYPES] if folder.is_dir() else []
    return random.choice(files) if files else None


def render(video, clip, out_path, cfg, has_audio):
    length = clip["end"] - clip["start"]
    title = out_path.with_suffix(".title.png")
    title_image(title, TITLES.get(clip["label"], "HIGHLIGHT"))
    music = pick(ROOT / "music")
    effect = pick(ROOT / "sfx" / clip["label"]) or pick(ROOT / "sfx" / "common")
    hit = min(max(0.0, clip["hit"] - clip["start"]), max(0.0, length - 0.5))
    zoom = cfg["punch_zoom"]

    cmd = ["ffmpeg", "-v", "error", "-y", "-ss", f"{clip['start']:.2f}", "-t", f"{length:.2f}",
           "-i", str(video), "-i", str(title)]
    graph = (
        "[0:v]fps=30,split[a][b];"
        "[a]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=20:4[bg];"
        f"[b]crop='min(iw,ih*{cfg['crop_aspect']})':ih,scale=1080:-2,split[fg][z];"
        f"[z]scale=iw*{zoom}:-2,crop=iw/{zoom}:ih/{zoom}[zoomed];"
        # punch-in zoom and a short flash at the moment of the kill
        f"[fg][zoomed]overlay=(W-w)/2:(H-h)/2:enable='between(t,{hit:.2f},{hit + 0.7:.2f})'[fx];"
        "[bg][fx]overlay=(W-w)/2:(H-h)/2[v0];"
        f"[v0]eq=brightness='if(between(t,{hit:.2f},{hit + 0.12:.2f}),0.3,0)':eval=frame[v1];"
        f"[v1][1:v]overlay=0:260:enable='between(t,{hit:.2f},{hit + 3:.2f})',"
        f"fade=t=in:d=0.3,fade=t=out:st={max(0, length - 0.4):.2f}:d=0.4,setsar=1,format=yuv420p[v]"
    )
    layers, index = (["[0:a:0]"] if has_audio else []), 2
    if music:
        cmd += ["-stream_loop", "-1", "-i", str(music)]
        graph += f";[{index}:a]volume={cfg['music_volume']}[m]"
        layers.append("[m]")
        index += 1
    if effect:
        cmd += ["-i", str(effect)]
        graph += (f";[{index}:a]aresample=48000,aformat=channel_layouts=stereo,"
                  f"volume={cfg['sfx_volume']},adelay={int(hit * 1000)}:all=1[s]")
        layers.append("[s]")
    audio_map = []
    if layers:
        # apad keeps the sound as long as the video when there is only a short effect
        mix = f"amix=inputs={len(layers)}:duration=longest:normalize=0," if len(layers) > 1 else ""
        graph += f";{''.join(layers)}{mix}apad,atrim=0:{length:.2f},alimiter=limit=0.95[a_out]"
        audio_map = ["-map", "[a_out]"]
    cmd += ["-filter_complex", graph, "-map", "[v]", *audio_map, *video_encoder(),
            "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "2",
            "-t", f"{length:.2f}", "-movflags", "+faststart", str(out_path)]
    try:
        subprocess.run(cmd, check=True)
    finally:
        title.unlink(missing_ok=True)

    out_path.with_suffix(".txt").write_text(
        f"{HOOKS.get(clip['label'], 'Highlight')} 🔥\n\n{HASHTAGS}\n", encoding="utf-8")
