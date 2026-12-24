import subprocess
import shutil
import math
import uuid
import tempfile
import threading
import time
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .config import WIDTH, HEIGHT, ASCII_CHARS, CRF, PRESET


class ConversionCancelledError(Exception):
    """Raised when the user requests cancellation of an active conversion."""



CHARSETS = {
    "Standard": ASCII_CHARS,
    "Dense": "`1234567890-=~!@#$%^&*()_+qwertyuiop[]asdfghjkl;'zxcvbnm,./ZXCVBNM<>?ASDFGHJKL:QWERTYUIOP}{\|`",
    "Minimal": " .:-=+*#%@",
    "Binary": " 01",
    "Blocks": " ░▒▓█",
}


def find_font():
    candidates = [
        # Windows
        "C:/Windows/Fonts/consola.ttf",
        "C:/Windows/Fonts/cour.ttf",
        # Linux (Arch, Debian, Ubuntu, Fedora)
        "/usr/share/fonts/TTF/DejaVuSansMono.ttf",
        "/usr/share/fonts/dejavu/DejaVuSansMono.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
        # macOS (kept as a low-cost future compatibility path)
        "/System/Library/Fonts/Menlo.ttc",
    ]

    for path in candidates:
        if Path(path).exists():
            return path

    raise FileNotFoundError(
        "A monospace font was not found. Install DejaVu Sans Mono on Linux "
        "or ensure Consolas/Courier New is available on Windows."
    )


def enhance_saturation_adaptive(rgb, strength=0.5):
    """Boost less-saturated colors while preserving hue and value."""
    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV).astype(np.float32)

    saturation = hsv[:, :, 1] / 255.0
    hsv[:, :, 1] = np.clip(
        saturation * (1.0 + strength * (1.0 - saturation)),
        0.0,
        1.0,
    ) * 255.0

    return cv2.cvtColor(
        hsv.astype(np.uint8),
        cv2.COLOR_HSV2RGB,
    )


def render_ascii_frame(frame, columns, charset, font):
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

    cell_width = WIDTH / columns
    cell_height = cell_width * 2.0

    rows = max(1, int(HEIGHT / cell_height))

    small = cv2.resize(
        rgb,
        (columns, rows),
        interpolation=cv2.INTER_AREA,
    )

    gray = cv2.cvtColor(small, cv2.COLOR_RGB2GRAY)

    indices = np.clip(
        gray.astype(np.float32) / 255 * (len(charset) - 1),
        0,
        len(charset) - 1,
    ).astype(np.int32)

    color_small = enhance_saturation_adaptive(small, strength=0.5)

    font_size = max(5, int(cell_height * 0.78))
    selected_font = ImageFont.truetype(font, font_size)

    canvas = Image.new("RGB", (WIDTH, HEIGHT), (0, 0, 0))
    draw = ImageDraw.Draw(canvas)

    for y in range(rows):
        for x in range(columns):
            char = charset[indices[y, x]]
            color = tuple(int(c) for c in color_small[y, x])

            draw.text(
                (round(x * cell_width), round(y * cell_height)),
                char,
                fill=color,
                font=selected_font,
            )

    return np.asarray(canvas, dtype=np.uint8)


def convert_video(
    input_path,
    output_path,
    columns=120,
    fps=24,
    charset_name="Standard",
    progress_callback=None,
    cancel_event=None,
):
    """Convert a source video to a color ASCII MP4.

    The output is written to a temporary file first. The destination is only
    replaced after FFmpeg succeeds, so an interrupted/failed conversion does
    not leave a truncated final video behind.
    """
    input_path = Path(input_path).expanduser().resolve()
    output_path = Path(output_path).expanduser().resolve()

    if not input_path.is_file():
        raise FileNotFoundError(f"Video tidak ditemukan: {input_path}")
    if input_path == output_path:
        raise ValueError("File sumber dan output tidak boleh sama.")
    if not isinstance(columns, int) or not 20 <= columns <= 500:
        raise ValueError("Character density harus berada pada rentang 20–500.")
    if not isinstance(fps, int) or not 1 <= fps <= 120:
        raise ValueError("FPS harus berada pada rentang 1–120.")
    if charset_name not in CHARSETS:
        raise ValueError(f"Character set tidak dikenal: {charset_name}")

    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("FFmpeg tidak ditemukan. Instal FFmpeg dan pastikan tersedia di PATH.")

    charset = CHARSETS[charset_name]
    font_path = find_font()
    cap = cv2.VideoCapture(str(input_path))
    if not cap.isOpened():
        cap.release()
        raise RuntimeError("Gagal membuka video sumber. Format mungkin tidak didukung atau file rusak.")

    source_fps = cap.get(cv2.CAP_PROP_FPS)
    if not math.isfinite(source_fps) or source_fps <= 0:
        source_fps = 30.0
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    target_fps = min(fps, max(1, round(source_fps)))
    frame_interval = source_fps / target_fps

    output_path.parent.mkdir(parents=True, exist_ok=True)
    temp_output = output_path.with_name(
        f".{output_path.stem}.{uuid.uuid4().hex}.partial{output_path.suffix or '.mp4'}"
    )

    command = [
        ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{WIDTH}x{HEIGHT}", "-r", str(target_fps), "-i", "-",
        "-an", "-c:v", "libx264", "-preset", PRESET, "-crf", str(CRF),
        "-pix_fmt", "yuv420p", str(temp_output),
    ]

    process = None
    stderr_file = tempfile.TemporaryFile()
    frame_index = 0
    output_count = 0
    next_sample = 0.0

    try:
        process = subprocess.Popen(
            command,
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=stderr_file,
        )

        while True:
            if cancel_event is not None and cancel_event.is_set():
                raise ConversionCancelledError("Konversi dibatalkan oleh pengguna.")

            success, frame = cap.read()
            if not success:
                break

            if frame_index >= next_sample:
                if cancel_event is not None and cancel_event.is_set():
                    raise ConversionCancelledError("Konversi dibatalkan oleh pengguna.")
                ascii_frame = render_ascii_frame(frame, columns, charset, font_path)
                try:
                    process.stdin.write(ascii_frame.tobytes())
                except (BrokenPipeError, OSError) as exc:
                    raise RuntimeError("FFmpeg berhenti saat menerima frame video.") from exc
                output_count += 1
                next_sample += frame_interval

                if progress_callback and total_frames > 0:
                    percent = min(99, int((frame_index + 1) * 100 / total_frames))
                    progress_callback(percent)
            frame_index += 1

        if cancel_event is not None and cancel_event.is_set():
            raise ConversionCancelledError("Konversi dibatalkan oleh pengguna.")

        process.stdin.close()
        while process.poll() is None:
            if cancel_event is not None and cancel_event.is_set():
                raise ConversionCancelledError("Konversi dibatalkan oleh pengguna.")
            time.sleep(0.1)
        return_code = process.returncode
        stderr_file.seek(0)
        stderr_output = stderr_file.read().decode("utf-8", errors="replace")

        if return_code != 0:
            detail = stderr_output.strip() or f"FFmpeg exit code: {return_code}"
            raise RuntimeError(f"FFmpeg gagal membuat video output: {detail}")
        if output_count == 0 or not temp_output.is_file() or temp_output.stat().st_size == 0:
            raise RuntimeError("Tidak ada frame yang berhasil dikonversi.")

        temp_output.replace(output_path)
        if progress_callback:
            progress_callback(100)
        return output_path

    except Exception:
        if process is not None and process.poll() is None:
            # Terminate FFmpeg cleanly first; force-kill only if it does not exit.
            process.terminate()
            try:
                process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
        raise
    finally:
        cap.release()
        if process is not None:
            if process.stdin and not process.stdin.closed:
                process.stdin.close()
        stderr_file.close()
        temp_output.unlink(missing_ok=True)
