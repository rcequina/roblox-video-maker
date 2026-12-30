from __future__ import annotations
from pathlib import Path


def _format_srt_time(seconds: float) -> str:
    ms = int(round(seconds * 1000))
    hrs, rem = divmod(ms, 3_600_000)
    mins, rem = divmod(rem, 60_000)
    secs, millis = divmod(rem, 1000)
    return f"{hrs:02d}:{mins:02d}:{secs:02d},{millis:03d}"


def build_srt(scenes: list[dict], durations: list[float], out_srt: Path) -> Path:
    cursor = 0.0
    blocks: list[str] = []
    for i, (scene, dur) in enumerate(zip(scenes, durations), start=1):
        start = _format_srt_time(cursor)
        end = _format_srt_time(cursor + dur)
        speaker = scene["speaker"].upper()
        line = scene["narration"]
        text = f"[{speaker}] {line}" if speaker != "NARRATOR" else line
        blocks.append(f"{i}\n{start} --> {end}\n{text}\n")
        cursor += dur
    out_srt.parent.mkdir(parents=True, exist_ok=True)
    out_srt.write_text("\n".join(blocks), encoding="utf-8")
    return out_srt
