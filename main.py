from __future__ import annotations
import argparse
from pathlib import Path
from src.pipeline import generate_video_from_script


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate original Roblox-style video from script.")
    parser.add_argument("--story-file", type=Path, required=True)
    parser.add_argument("--title", type=str, default="Roblox Story")
    parser.add_argument("--aspect", choices=["9:16", "16:9"], default="9:16")
    parser.add_argument("--output", type=Path, default=Path("output/final_video.mp4"))
    args = parser.parse_args()

    script_text = args.story_file.read_text(encoding="utf-8")
    out = generate_video_from_script(
        script_text=script_text,
        title=args.title,
        aspect=args.aspect,
        output_path=args.output,
    )
    print(f"Rendered: {out}")


if __name__ == "__main__":
    main()
