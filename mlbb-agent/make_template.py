"""Cut a kill banner out of your own recording.
Usage: python make_template.py input/match.mp4 5:23 double
"""
import sys

import cv2

from common import ROOT, frame_at, load_config, require_ffmpeg, roi_box, write_image


def main():
    if len(sys.argv) != 4:
        sys.exit("Пример: python make_template.py input/match.mp4 5:23 double")
    require_ffmpeg()
    video, stamp, label = sys.argv[1:]
    seconds = 0.0
    for part in stamp.split(":"):
        seconds = seconds * 60 + float(part)
    cfg = load_config()
    frame = frame_at(video, seconds, cfg["analysis_height"])
    x, y, w, h = roi_box(frame.shape[1], frame.shape[0], cfg["roi"])
    area = frame[y:y + h, x:x + w]
    print("Выделите мышью только надпись и нажмите Enter (Esc или C - отмена).")
    bx, by, bw, bh = cv2.selectROI("banner", area, showCrosshair=False)
    cv2.destroyAllWindows()
    if bw < 10 or bh < 10:
        sys.exit("Ничего не выделено.")
    number = 1
    while (path := ROOT / "templates" / f"{label.lower()}_{number}.png").exists():
        number += 1
    write_image(path, cv2.cvtColor(area[by:by + bh, bx:bx + bw], cv2.COLOR_BGR2GRAY))
    print(f"Сохранено: {path.name}")


if __name__ == "__main__":
    main()
