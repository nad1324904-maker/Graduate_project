"""Live USB-camera preview with a movable PCB placement guide.

This tool is intentionally independent from the inspection pipeline.  It does
not capture an inspection result, change camera controls, or write config
files.  Use it to physically position the camera and the conveyor guide.

Examples
--------
On Raspberry Pi::

    python3 camera_guide.py --camera /dev/video0 --rotate 90

On Windows::

    .\\.venv\\Scripts\\python.exe camera_guide.py --camera 0

Controls
--------
Arrow keys move the guide.  ``+``/``-`` resize it uniformly.  Individual
edges can be adjusted with ``a``/``d`` (left), ``j``/``l`` (right), ``w``/``x``
(top), and ``i``/``k`` (bottom).  ``r`` resets the guide to the center.  ``s``
prints the current coordinates for later use with
``inspection_pipeline/live.py --guide X Y W H``.  ``q`` or Escape exits.

Use ``--guide X Y W H`` to start from a previously saved guide. In that case,
``r`` resets to the supplied guide instead of the centered default.
"""

import argparse
import sys

import cv2
import numpy as np


def rotate(frame, degrees):
    """Rotate in clockwise 90-degree steps without resampling."""
    if degrees == 0:
        return frame
    if degrees == 90:
        return cv2.rotate(frame, cv2.ROTATE_90_CLOCKWISE)
    if degrees == 180:
        return cv2.rotate(frame, cv2.ROTATE_180)
    return cv2.rotate(frame, cv2.ROTATE_90_COUNTERCLOCKWISE)


def centered_guide(width, height, fraction):
    guide_width = max(40, int(width * fraction))
    guide_height = max(40, int(height * fraction))
    return [(width - guide_width) // 2, (height - guide_height) // 2,
            guide_width, guide_height]


def clamp_guide(guide, width, height, minimum=40):
    x, y, guide_width, guide_height = guide
    guide_width = max(minimum, min(guide_width, width))
    guide_height = max(minimum, min(guide_height, height))
    x = max(0, min(x, width - guide_width))
    y = max(0, min(y, height - guide_height))
    return [x, y, guide_width, guide_height]


def draw(frame, guide):
    x, y, width, height = guide
    view = frame.copy()
    cv2.rectangle(view, (x, y), (x + width, y + height), (0, 255, 0), 3)
    cv2.putText(view, "Dat PCB nam gon trong khung", (18, 35),
                cv2.FONT_HERSHEY_SIMPLEX, 0.75, (0, 255, 0), 2, cv2.LINE_AA)
    cv2.putText(view, "Mui ten: di chuyen | +/-: doi deu | A/D trai | J/L phai | W/X tren | I/K duoi",
                (18, max(65, view.shape[0] - 42)), cv2.FONT_HERSHEY_SIMPLEX,
                0.48, (255, 255, 255), 1, cv2.LINE_AA)
    cv2.putText(view, "s: in toa do | r: dat lai | q: thoat",
                (18, max(88, view.shape[0] - 20)), cv2.FONT_HERSHEY_SIMPLEX,
                0.48, (255, 255, 255), 1, cv2.LINE_AA)
    return view


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--camera", default="/dev/video0" if sys.platform.startswith("linux") else "0",
                        help="V4L2 path on Pi, or camera index such as 0 on Windows")
    parser.add_argument("--rotate", type=int, choices=(0, 90, 180, 270), default=0,
                        help="Clockwise rotation applied to the preview")
    parser.add_argument("--width", type=int, default=1920,
                        help="Requested camera width (default: 1920)")
    parser.add_argument("--height", type=int, default=1080,
                        help="Requested camera height (default: 1080)")
    parser.add_argument("--fraction", type=float, default=0.72,
                        help="Initial guide width and height as a fraction of the frame")
    parser.add_argument("--guide", nargs=4, type=int, metavar=("X", "Y", "W", "H"),
                        help="Start from a saved guide: X Y WIDTH HEIGHT")
    args = parser.parse_args()
    if not 0.1 <= args.fraction <= 0.95:
        parser.error("--fraction must be between 0.1 and 0.95")
    if args.width < 320 or args.height < 240:
        parser.error("--width and --height are too small")
    if args.guide is not None and (args.guide[2] < 40 or args.guide[3] < 40):
        parser.error("--guide width and height must be at least 40")

    source = int(args.camera) if args.camera.isdigit() else args.camera
    camera = (cv2.VideoCapture(source, cv2.CAP_V4L2)
              if sys.platform.startswith("linux") else cv2.VideoCapture(source))
    if not camera.isOpened():
        parser.error("Khong mo duoc camera: " + str(args.camera))
    # This webcam needs an explicit MJPG Full-HD mode before OpenCV can read
    # frames reliably on the Pi.  The same setup is used by live.py.
    camera.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
    camera.set(cv2.CAP_PROP_FRAME_WIDTH, args.width)
    camera.set(cv2.CAP_PROP_FRAME_HEIGHT, args.height)
    camera.set(cv2.CAP_PROP_FPS, 30)
    camera.set(cv2.CAP_PROP_BUFFERSIZE, 1)

    guide = None
    saved_guide = list(args.guide) if args.guide is not None else None
    window = "PCB Camera Guide"
    cv2.namedWindow(window, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(window, 1100, 700)
    try:
        while True:
            ok, frame = camera.read()
            if not ok or frame is None:
                print("Khong doc duoc frame tu camera.", file=sys.stderr)
                break
            frame = rotate(frame, args.rotate)
            height, width = frame.shape[:2]
            if guide is None:
                print(f"Preview camera: {width}x{height}", flush=True)
            if guide is None:
                guide = (saved_guide.copy() if saved_guide is not None
                         else centered_guide(width, height, args.fraction))
                guide = clamp_guide(guide, width, height)

            cv2.imshow(window, draw(frame, guide))
            key = cv2.waitKeyEx(1)
            step = max(4, min(width, height) // 80)
            resize_step = step * 2
            if key in (27, ord("q"), ord("Q")):
                break
            if key == ord("s"):
                print("Guide cho live.py: --guide", *guide, flush=True)
            elif key == ord("r"):
                guide = (saved_guide.copy() if saved_guide is not None
                         else centered_guide(width, height, args.fraction))
            elif key in (81, 2424832, 65361):  # left, Windows/X11 codes
                guide[0] -= step
            elif key in (82, 2490368, 65362):  # up
                guide[1] -= step
            elif key in (83, 2555904, 65363):  # right
                guide[0] += step
            elif key in (84, 2621440, 65364):  # down
                guide[1] += step
            elif key in (ord("+"), ord("=")):
                guide[0] -= resize_step // 2
                guide[1] -= resize_step // 2
                guide[2] += resize_step
                guide[3] += resize_step
            elif key in (ord("-"), ord("_")):
                guide[0] += resize_step // 2
                guide[1] += resize_step // 2
                guide[2] -= resize_step
                guide[3] -= resize_step
            elif key == ord("a"):
                # Move only the left edge; keep the right edge fixed.
                guide[0] -= step
                guide[2] += step
            elif key == ord("d"):
                guide[0] += step
                guide[2] -= step
            elif key == ord("j"):
                # Move only the right edge; keep the left edge fixed.
                guide[2] -= step
            elif key == ord("l"):
                guide[2] += step
            elif key == ord("w"):
                # Move only the top edge; keep the bottom edge fixed.
                guide[1] -= step
                guide[3] += step
            elif key == ord("x"):
                guide[1] += step
                guide[3] -= step
            elif key == ord("i"):
                # Move only the bottom edge; keep the top edge fixed.
                guide[3] -= step
            elif key == ord("k"):
                guide[3] += step
            guide = clamp_guide(guide, width, height)
    finally:
        camera.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
