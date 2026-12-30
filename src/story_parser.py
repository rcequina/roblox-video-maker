from __future__ import annotations
import json
import re
from pathlib import Path
from pydantic import BaseModel, Field


class Scene(BaseModel):
    scene_id: int
    speaker: str = "narrator"
    narration: str
    emotion: str = "normal"
    background: str = "dark_hallway"
    camera: str = "zoom_in"
    tags: list[str] = Field(default_factory=list)
    sfx: str | None = None


class Storyboard(BaseModel):
    title: str
    aspect: str = "9:16"
    scenes: list[Scene]


TAG_KEYWORDS = {
    "chase": ["run", "escape", "chase", "faster", "behind", "elevator"],
    "horror": ["dark", "shadow", "whisper", "door", "creepy", "scream", "midnight"],
    "reveal": ["suddenly", "truth", "secret", "discovered", "opened", "never"],
    "dialogue": ["said", "asked", "shouted", "replied"],
}


def parse_story_to_storyboard(
    story_text: str,
    title: str = "Roblox Story",
    aspect: str = "9:16",
) -> Storyboard:
    raw_lines = [ln.strip() for ln in story_text.splitlines() if ln.strip()]
    scenes: list[Scene] = []

    for idx, line in enumerate(raw_lines, start=1):
        speaker = "narrator"
        text = line
        match = re.match(r"^([A-Za-z0-9_ -]{1,20}):\s*(.+)$", line)
        if match:
            speaker = match.group(1).strip().lower()
            text = match.group(2).strip()

        lowered = text.lower()
        tags = ["intro"] if idx == 1 else []
        for tag, words in TAG_KEYWORDS.items():
            if any(w in lowered for w in words):
                tags.append(tag)
        if not tags:
            tags.append("dialogue")

        if "horror" in tags:
            background, camera, emotion = "dark_hallway", "shake", "scared"
        elif "chase" in tags:
            background, camera, emotion = "lobby", "zoom_in", "angry" if speaker == "villain" else "scared"
        else:
            background, camera, emotion = "classroom", "zoom_in", "angry" if speaker == "villain" else "normal"

        sfx = "whoosh.wav" if "chase" in tags else ("stinger.wav" if "reveal" in tags else None)
        scenes.append(
            Scene(
                scene_id=idx,
                speaker=speaker,
                narration=text,
                emotion=emotion,
                background=background,
                camera=camera,
                tags=tags,
                sfx=sfx,
            )
        )

    return Storyboard(title=title, aspect=aspect, scenes=scenes)


def save_storyboard(sb: Storyboard, out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(sb.model_dump_json(indent=2), encoding="utf-8")
