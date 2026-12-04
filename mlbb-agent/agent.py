"""Stage 1: full match recording -> vertical highlight clips."""
import csv
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

from common import ROOT, load_config, probe, require_ffmpeg
from detect import build_clips, load_templates, scan_audio, scan_banners
from render import render


def process(video, cfg, templates):
    print(f"\n=== {video.name}")
    duration, has_audio = probe(video)
    events = []
    if templates:
        print("Ищу надписи по шаблонам...")
        events = scan_banners(video, cfg, templates)
        print(f"Найдено кадров с надписями: {len(events)}")
    if has_audio:
        # Loud moments are kept next to banners, so plays without a banner are not lost.
        # Peaks close to a banner are dropped: that moment is already covered.
        loud = scan_audio(video, cfg)
        gap = cfg["merge_gap"]
        loud = [e for e in loud if all(abs(e["time"] - b["time"]) > gap for b in events)]
        if loud:
            print(f"Громких моментов без надписей: {len(loud)} (менее точно)")
        events += loud
    clips = build_clips(events, duration, cfg)
    if not clips:
        print("Моментов не найдено. Проверьте шаблоны и звук в записи.")
        return
    out_dir = ROOT / "output" / f"{video.stem}_{datetime.now():%Y%m%d_%H%M%S}"
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for number, clip in enumerate(clips, 1):
        out = out_dir / f"{number:02d}_{clip['label']}.mp4"
        print(f"Монтирую {out.name}: {clip['start']:.0f}-{clip['end']:.0f} сек")
        render(video, clip, out, cfg, has_audio)
        found = ", ".join(f"{k} x{v}" for k, v in Counter(e["label"] for e in clip["events"]).items())
        rows.append([out.name, round(clip["start"], 1), round(clip["end"], 1), round(clip["hit"], 1),
                     clip["label"], clip["score"], found])
    with open(out_dir / "report.csv", "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f, delimiter=";")
        writer.writerow(["file", "start_sec", "end_sec", "hit_sec", "type", "score", "events_in_clip"])
        writer.writerows(rows)
    print(f"Готово: {out_dir}")


def main():
    require_ffmpeg()
    cfg = load_config()
    for name in ("input", "output", "templates", "music"):
        (ROOT / name).mkdir(exist_ok=True)
    if len(sys.argv) > 1:
        videos = [Path(a) for a in sys.argv[1:]]
    else:
        videos = sorted(p for p in (ROOT / "input").iterdir() if p.suffix.lower() in (".mp4", ".mov", ".mkv"))
    if not videos:
        sys.exit("Положите запись матча (mp4) в папку input и запустите снова.")
    templates = load_templates()
    print(f"Шаблонов надписей: {len(templates)}")
    failed = 0
    for video in videos:
        try:
            process(video, cfg, templates)
        except Exception as error:  # one broken file must not stop the others
            failed += 1
            print(f"Ошибка в {video.name}: {error}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
