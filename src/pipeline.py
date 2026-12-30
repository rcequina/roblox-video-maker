from __future__ import annotations
from pathlib import Path
from src.captions import build_srt
from src.renderer import render_video
from src.story_parser import parse_story_to_storyboard, save_storyboard
from src.tts_engine import synthesize_scenes


def generate_video_from_script(
    script_text: str,
    title: str = "Roblox Story",
    aspect: str = "9:16",
    output_path: Path = Path("output/final_video.mp4"),
    root_dir: Path | None = None,
) -> Path:
    root = root_dir or Path(__file__).resolve().parent.parent
    storyboard = parse_story_to_storyboard(script_text, title=title, aspect=aspect)
    save_storyboard(storyboard, root / "output" / "storyboard.json")

    scene_dicts = [s.model_dump() for s in storyboard.scenes]
    segments = synthesize_scenes(
        scenes=scene_dicts,
        voices_path=root / "config" / "voices.json",
        work_dir=root / "output" / "_tts",
    )
    srt_path = build_srt(
        scenes=scene_dicts,
        durations=[seg.duration_sec for seg in segments],
        out_srt=root / "output" / "captions.srt",
    )
    return render_video(
        scenes=scene_dicts,
        segments=segments,
        srt_path=srt_path,
        assets_dir=root / "assets",
        output_path=output_path,
        aspect=aspect,
    )
