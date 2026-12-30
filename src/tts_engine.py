from __future__ import annotations
import asyncio
import json
import math
import subprocess
import wave
from dataclasses import dataclass, field
from pathlib import Path
import edge_tts


@dataclass
class AudioSegment:
    scene_id: int
    audio_path: Path
    duration_sec: float
    mouth_open_windows: list[tuple[float, float]] = field(default_factory=list)


def probe_duration(media_path: Path) -> float:
    cmd = [
        "ffprobe",
        "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(media_path),
    ]
    out = subprocess.check_output(cmd, text=True).strip()
    return max(0.6, float(out))


def compute_mouth_windows(audio_path: Path, work_dir: Path, duration_sec: float) -> list[tuple[float, float]]:
    wav_path = work_dir / f"{audio_path.stem}.wav"
    cmd = [
        "ffmpeg", "-y",
        "-i", str(audio_path),
        "-ac", "1", "-ar", "16000",
        str(wav_path),
    ]
    try:
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        with wave.open(str(wav_path), "rb") as wf:
            sr = wf.getframerate()
            samples = wf.readframes(wf.getnframes())
        import struct
        vals = struct.unpack(f"<{len(samples)//2}h", samples)
        step = max(1, int(sr * 0.12))
        windows: list[tuple[float, float]] = []
        active_start: float | None = None
        for i in range(0, len(vals), step):
            chunk = vals[i:i + step]
            rms = math.sqrt(sum(v * v for v in chunk) / max(1, len(chunk)))
            t0 = i / sr
            t1 = min(duration_sec, (i + step) / sr)
            if rms > 900:
                if active_start is None:
                    active_start = t0
            else:
                if active_start is not None:
                    windows.append((active_start, t0))
                    active_start = None
        if active_start is not None:
            windows.append((active_start, duration_sec))
        if windows:
            return windows
    except Exception:
        pass

    # Fallback alternating windows if ffmpeg/wav fails
    windows = []
    t = 0.0
    while t < duration_sec:
        windows.append((t, min(duration_sec, t + 0.25)))
        t += 0.42
    return windows


async def _synth_one(text: str, voice_cfg: dict, out_file: Path) -> None:
    communicate = edge_tts.Communicate(
        text=text,
        voice=voice_cfg["voice"],
        rate=voice_cfg.get("rate", "+0%"),
        pitch=voice_cfg.get("pitch", "+0Hz"),
    )
    await communicate.save(str(out_file))


def synthesize_scenes(
    scenes: list[dict],
    voices_path: Path,
    work_dir: Path,
) -> list[AudioSegment]:
    voices = json.loads(voices_path.read_text(encoding="utf-8"))
    fallback = voices.get("narrator", {"voice": "en-US-GuyNeural"})
    work_dir.mkdir(parents=True, exist_ok=True)

    segments: list[AudioSegment] = []

    async def _run_all() -> None:
        tasks = []
        targets = []
        for scene in scenes:
            speaker = scene["speaker"]
            cfg = voices.get(speaker, fallback)
            out_file = work_dir / f"scene_{scene['scene_id']:03d}.mp3"
            targets.append((scene["scene_id"], out_file))
            tasks.append(_synth_one(scene["narration"], cfg, out_file))
        await asyncio.gather(*tasks)

        for scene_id, out_file in targets:
            dur = probe_duration(out_file)
            windows = compute_mouth_windows(out_file, work_dir, dur)
            segments.append(
                AudioSegment(
                    scene_id=scene_id,
                    audio_path=out_file,
                    duration_sec=dur,
                    mouth_open_windows=windows,
                )
            )

    asyncio.run(_run_all())
    return segments
