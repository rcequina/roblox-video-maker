from __future__ import annotations
import math
import subprocess
from pathlib import Path
from PIL import Image
from src.tts_engine import AudioSegment


def _is_mouth_open(t: float, windows: list[tuple[float, float]]) -> bool:
    for start, end in windows:
        if start <= t <= end:
            return True
    return False


def _load_bg(assets_dir: Path, bg_name: str, width: int, height: int) -> Image.Image:
    bg_path = assets_dir / "backgrounds" / f"{bg_name}.png"
    if not bg_path.exists():
        fallback = next((assets_dir / "backgrounds").glob("*.png"))
        bg_path = fallback
    img = Image.open(bg_path).convert("RGBA")
    # Scale to cover target aspect then crop center
    scale = max(width / img.width, height / img.height)
    nw, nh = int(img.width * scale), int(img.height * scale)
    img = img.resize((nw, nh), Image.Resampling.BICUBIC)
    left = (nw - width) // 2
    top = (nh - height) // 2
    return img.crop((left, top, left + width, top + height))


def _load_character_parts(assets_dir: Path, speaker: str, emotion: str) -> dict[str, Image.Image | None]:
    char_dir = assets_dir / "characters" / speaker
    if not char_dir.exists():
        char_dir = assets_dir / "characters" / "narrator"

    def opt(name: str) -> Image.Image | None:
        p = char_dir / name
        return Image.open(p).convert("RGBA") if p.exists() else None

    eyes = opt(f"eyes_{emotion}.png") or opt("eyes_normal.png")
    return {
        "body": opt("body.png"),
        "eyes": eyes,
        "mouth_open": opt("mouth_open.png"),
        "mouth_closed": opt("mouth_closed.png"),
    }


def build_scene_video(
    scene: dict,
    segment: AudioSegment,
    assets_dir: Path,
    out_mp4: Path,
    width: int,
    height: int,
    fps: int = 24,
) -> Path:
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    bg_base = _load_bg(assets_dir, scene.get("background", "dark_hallway"), width, height)
    parts = _load_character_parts(assets_dir, scene.get("speaker", "narrator"), scene.get("emotion", "normal"))

    total_frames = max(1, int(math.ceil(segment.duration_sec * fps)))
    camera = scene.get("camera", "zoom_in")

    cmd = [
        "ffmpeg", "-y",
        "-f", "image2pipe",
        "-vcodec", "png",
        "-r", str(fps),
        "-i", "-",
        "-i", str(segment.audio_path),
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-crf", "20",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "192k",
        "-shortest",
        str(out_mp4),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None

    try:
        for f_idx in range(total_frames):
            t = f_idx / fps
            progress = f_idx / max(1, total_frames - 1)

            frame = bg_base.copy()
            if camera == "zoom_in":
                zoom = 1.0 + 0.08 * progress
                zw, zh = int(width * zoom), int(height * zoom)
                zoomed = bg_base.resize((zw, zh), Image.Resampling.BILINEAR)
                frame = zoomed.crop(((zw - width) // 2, (zh - height) // 2, (zw + width) // 2, (zh + height) // 2))
            elif camera == "shake":
                jx = int(7 * math.sin(t * 28.0))
                jy = int(5 * math.cos(t * 34.0))
                frame.paste(bg_base, (jx, jy))

            body = parts["body"]
            if body is not None:
                mouth_open = _is_mouth_open(t, segment.mouth_open_windows)
                bob = int(6 * abs(math.sin(t * 9.0))) if mouth_open else 0
                target_h = int(height * 0.56)
                scale = target_h / body.height
                body_scaled = body.resize((int(body.width * scale), target_h), Image.Resampling.BICUBIC)
                cx = (width - body_scaled.width) // 2
                cy = int(height * 0.78) - body_scaled.height - bob
                frame.alpha_composite(body_scaled, (cx, cy))

                eyes = parts["eyes"]
                if eyes is not None:
                    ew = int(body_scaled.width * 0.50)
                    eh = int(eyes.height * (ew / eyes.width))
                    eyes_scaled = eyes.resize((ew, eh), Image.Resampling.BICUBIC)
                    frame.alpha_composite(eyes_scaled, (cx + (body_scaled.width - ew) // 2, cy + int(body_scaled.height * 0.16)))

                mouth = parts["mouth_open"] if mouth_open else parts["mouth_closed"]
                if mouth is not None:
                    mw = int(body_scaled.width * 0.30)
                    mh = int(mouth.height * (mw / mouth.width))
                    mouth_scaled = mouth.resize((mw, mh), Image.Resampling.BICUBIC)
                    frame.alpha_composite(mouth_scaled, (cx + (body_scaled.width - mw) // 2, cy + int(body_scaled.height * 0.30)))

            buf = io.BytesIO()
            frame.save(buf, format="PNG")
            proc.stdin.write(buf.getvalue())
    finally:
        proc.stdin.close()
        ret = proc.wait()
        if ret != 0:
            raise RuntimeError(f"FFmpeg scene render failed with exit code {ret}")

    return out_mp4
