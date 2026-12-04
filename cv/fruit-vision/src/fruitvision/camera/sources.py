"""Frame sources yielding RGB PIL images: image file, video, USB camera, Pi camera."""
from pathlib import Path
from typing import Iterator

from PIL import Image

from ..core.errors import CameraError
from ..preprocessing.image import load_image

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


def _opencv_frames(target: int | str) -> Iterator[Image.Image]:
    try:
        import cv2
    except ImportError as exc:
        raise CameraError("OpenCV is not installed: pip install -e '.[camera]'") from exc
    capture = cv2.VideoCapture(target)
    try:
        if not capture.isOpened():
            raise CameraError(f"Camera/video unavailable: {target}")
        count = 0
        while True:
            ok, frame = capture.read()
            if not ok:
                if count == 0 or isinstance(target, int):
                    raise CameraError(f"Failed to read from: {target}")
                return
            count += 1
            yield Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
    finally:
        capture.release()


def _picamera_frames() -> Iterator[Image.Image]:
    try:
        from picamera2 import Picamera2
        camera = Picamera2()
        camera.start()
    except Exception as exc:
        raise CameraError(f"Raspberry Pi camera unavailable: {exc}") from exc
    try:
        while True:
            yield camera.capture_image("main").convert("RGB")
    finally:
        camera.stop()


def open_source(source: str) -> Iterator[Image.Image]:
    """'picamera', a camera index like '0', an image path, or a video path."""
    if source == "picamera":
        return _picamera_frames()
    if source.isdigit():
        return _opencv_frames(int(source))
    if not Path(source).is_file():
        raise CameraError(f"Source not found: {source}")
    if Path(source).suffix.lower() in IMAGE_EXTENSIONS:
        return iter([load_image(source)])
    return _opencv_frames(source)
