from __future__ import annotations
import subprocess
from pathlib import Path
from src.scene_builder import build_scene_video
from src.tts_engine import AudioSegment


def render_video(
    scenes: list[dict],
    segments: list[AudioSegment],
    srt_path: Path,
    assets_dir: Path,
    output_path: Path,
    aspect: str = "9:16",
    music_file: str | None = "bg_loop.mp3",
) -> Path:
    width, height = (1080, 1920) if aspect == "9:16" else (1920, 1080)
    work_dir = output_path.parent / "_build"
    work_dir.mkdir(parents=True, exist_ok=True)

    scene_videos: list[Path] = []
    for scene, seg in zip(scenes, segments):
        out_scene = work_dir / f"part_{scene['scene_id']:03d}.mp4"
        build_scene_video(
            scene=scene,
            segment=seg,
            assets_dir=assets_dir,
            out_mp4=out_scene,
            width=width,
            height=height,
            fps=24,
        )
        scene_videos.append(out_scene)

    concat_list = work_dir / "concat.txt"
    concat_list.write_text(
        "\n".join(f"file '{p.resolve().as_posix()}'" for p in scene_videos),
        encoding="utf-8",
    )

    stitched = work_dir / "stitched.mp4"
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-f", "concat", "-safe", "0", "-i", str(concat_list),
            "-c", "copy",
            str(stitched),
        ],
        check=True,
    )

    escaped_srt = str(srt_path.resolve()).replace("\\", "/").replace(":", "\\:")
    music_path = (assets_dir / "music" / music_file) if music_file else None
    output_path.parent.mkdir(parents=True, exist_ok=True)

    if music_path and music_path.exists():
        cmd = [
            "ffmpeg", "-y",
            "-i", str(stitched),
            "-stream_loop", "-1", "-i", str(music_path),
            "-filter_complex",
            f"[0:v]subtitles='{escaped_srt}':force_style='FontSize=20,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,Outline=2'[v];"
            f"[1:a]volume=0.12[bgm];"
            f"[0:a][bgm]amix=inputs=2:duration=first:dropout_transition=2[a]",
            "-map", "[v]", "-map", "[a]",
            "-c:v", "libx264", "-preset", "fast", "-crf", "19",
            "-c:a", "aac", "-b:a", "192k",
            str(output_path),
        ]
    else:
        cmd = [
            "ffmpeg", "-y",
            "-i", str(stitched),
            "-vf", f"subtitles='{escaped_srt}':force_style='FontSize=20,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,Outline=2'",
            "-c:v", "libx264", "-preset", "fast", "-crf", "19",
            "-c:a", "copy",
            str(output_path),
        ]

    subprocess.run(cmd, check=True)
    return output_path
