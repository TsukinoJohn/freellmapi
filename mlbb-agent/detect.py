"""Find interesting moments: kill banners (templates) or loud audio peaks."""
import subprocess

import cv2
import numpy as np

from common import ROOT, frame_at, read_image, roi_box


def load_templates():
    templates = []
    for path in sorted((ROOT / "templates").glob("*.png")):
        image = read_image(path)
        if image is None:
            continue
        label = path.stem.split("_")[0].lower()   # savage_1.png -> savage
        templates.append((label, image))
    return templates


def scan_banners(video, cfg, templates):
    height = cfg["analysis_height"]
    first = frame_at(video, 0, height)
    x, y, w, h = roi_box(first.shape[1], first.shape[0], cfg["roi"])
    fps = cfg["scan_fps"]
    # The fps filter follows timestamps, so variable-frame-rate phone recordings stay in sync.
    proc = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-i", str(video),
         "-vf", f"fps={fps},scale={first.shape[1]}:{height},format=gray,crop={w}:{h}:{x}:{y}:exact=1",
         "-f", "rawvideo", "-pix_fmt", "gray", "-"], stdout=subprocess.PIPE)
    events, index = [], 0
    while True:
        raw = proc.stdout.read(w * h)
        if len(raw) < w * h:
            break
        frame = np.frombuffer(raw, np.uint8).reshape(h, w)
        best = None
        for label, tpl in templates:
            if tpl.shape[0] > h or tpl.shape[1] > w:
                continue
            score = float(cv2.matchTemplate(frame, tpl, cv2.TM_CCOEFF_NORMED).max())
            if np.isfinite(score) and score >= cfg["match_threshold"]:
                rank = (cfg["priority"].get(label, 20), score)
                if best is None or rank > best[0]:
                    best = (rank, label, score)
        if best:
            events.append({"time": index / fps, "label": best[1], "score": round(best[2], 3)})
        index += 1
    if proc.wait() != 0:
        raise RuntimeError("FFmpeg не смог прочитать видео")
    return events


def scan_audio(video, cfg):
    """Fallback without templates: the loudest moments of the match."""
    rate, window = 8000, 0.5
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(video), "-vn", "-ac", "1", "-ar", str(rate),
         "-f", "s16le", "-"], capture_output=True, check=True).stdout
    samples = np.frombuffer(raw, np.int16).astype(np.float32)
    step = int(rate * window)
    count = len(samples) // step
    if count == 0:
        return []
    rms = np.sqrt((samples[: count * step].reshape(count, step) ** 2).mean(axis=1))
    floor = np.median(rms) * 1.5
    chosen = []
    for i in np.argsort(rms)[::-1]:
        if rms[i] <= floor or len(chosen) >= cfg["max_clips"]:
            break
        t = i * window
        if all(abs(t - c["time"]) > cfg["max_clip_seconds"] for c in chosen):
            chosen.append({"time": float(t), "label": "audio", "score": round(float(rms[i] / rms.max()), 3)})
    return sorted(chosen, key=lambda e: e["time"])


def build_clips(events, duration, cfg):
    groups = []
    for event in sorted(events, key=lambda e: e["time"]):
        if groups and event["time"] - groups[-1][-1]["time"] <= cfg["merge_gap"]:
            groups[-1].append(event)
        else:
            groups.append([event])
    prio = cfg["priority"]
    clips = []
    for group in groups:
        top = max(group, key=lambda e: (prio.get(e["label"], 20), e["score"]))
        start = max(0.0, group[0]["time"] - cfg["seconds_before"])
        end = min(duration, group[-1]["time"] + cfg["seconds_after"])
        if end - start > cfg["max_clip_seconds"]:
            # Keep the best event inside the window, with its ending.
            end = min(end, top["time"] + cfg["seconds_after"] + 2)
            start = max(start, end - cfg["max_clip_seconds"])
        hit = min(e["time"] for e in group if e["label"] == top["label"])
        hit = min(max(hit, start), end)
        clips.append({"start": start, "end": end, "hit": hit, "label": top["label"],
                      "score": top["score"], "rank": prio.get(top["label"], 20), "events": group})
    clips.sort(key=lambda c: (-c["rank"], -c["score"]))
    return clips[: cfg["max_clips"]]
