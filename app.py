from __future__ import annotations

import os
import platform
import queue
import re
import subprocess
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, scrolledtext, ttk

from src.pipeline import generate_video_from_script


ROOT = Path(__file__).resolve().parent
DEFAULT_SCRIPT = """NARRATOR: At midnight, the server lights went dead.
HERO: We have to run before the elevator locks!
VILLAIN: You never should have opened that door."""


class VideoMakerApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Roblox Video Maker")
        self.root.geometry("860x700")
        self.root.minsize(680, 560)
        self.events: queue.Queue[tuple[str, object]] = queue.Queue()
        self.video_path: Path | None = None

        self._build_ui()
        self.root.after(100, self._process_events)

    def _build_ui(self) -> None:
        container = ttk.Frame(self.root, padding=18)
        container.pack(fill="both", expand=True)
        container.columnconfigure(0, weight=1)
        container.rowconfigure(3, weight=1)

        ttk.Label(
            container,
            text="Roblox Video Maker",
            font=("Segoe UI", 20, "bold"),
        ).grid(row=0, column=0, sticky="w")
        ttk.Label(
            container,
            text="Write or import a script, then generate a narrated video.",
        ).grid(row=1, column=0, sticky="w", pady=(2, 14))

        settings = ttk.Frame(container)
        settings.grid(row=2, column=0, sticky="ew", pady=(0, 12))
        settings.columnconfigure(1, weight=1)

        ttk.Label(settings, text="Video title").grid(row=0, column=0, sticky="w")
        self.title_var = tk.StringVar(value="Midnight Escape")
        ttk.Entry(settings, textvariable=self.title_var).grid(
            row=0, column=1, sticky="ew", padx=(10, 20)
        )
        ttk.Label(settings, text="Aspect ratio").grid(row=0, column=2, sticky="w")
        self.aspect_var = tk.StringVar(value="9:16")
        ttk.Combobox(
            settings,
            textvariable=self.aspect_var,
            values=("9:16", "16:9"),
            state="readonly",
            width=8,
        ).grid(row=0, column=3, sticky="w", padx=(10, 0))

        script_frame = ttk.Frame(container)
        script_frame.grid(row=3, column=0, sticky="nsew")
        script_frame.rowconfigure(1, weight=1)
        script_frame.columnconfigure(0, weight=1)

        ttk.Label(script_frame, text="Script (SPEAKER: line)").grid(
            row=0, column=0, sticky="w"
        )
        self.script_box = scrolledtext.ScrolledText(
            script_frame, wrap="word", height=12, undo=True
        )
        self.script_box.grid(row=1, column=0, sticky="nsew", pady=(6, 8))
        self.script_box.insert("1.0", DEFAULT_SCRIPT)

        toolbar = ttk.Frame(script_frame)
        toolbar.grid(row=2, column=0, sticky="ew")
        ttk.Button(toolbar, text="Import script…", command=self._import_script).pack(
            side="left"
        )
        self.generate_button = ttk.Button(
            toolbar, text="Generate video", command=self._generate
        )
        self.generate_button.pack(side="right")

        self.progress = ttk.Progressbar(container, mode="indeterminate")
        self.progress.grid(row=4, column=0, sticky="ew", pady=(14, 6))
        self.status_var = tk.StringVar(value="Ready")
        ttk.Label(container, textvariable=self.status_var).grid(
            row=5, column=0, sticky="w"
        )

        self.output_var = tk.StringVar(value="Generated video will be saved in output/")
        ttk.Label(
            container,
            textvariable=self.output_var,
            wraplength=800,
        ).grid(row=6, column=0, sticky="w", pady=(6, 10))

        output_actions = ttk.Frame(container)
        output_actions.grid(row=7, column=0, sticky="w")
        self.open_video_button = ttk.Button(
            output_actions,
            text="Open video",
            command=self._open_video,
            state="disabled",
        )
        self.open_video_button.pack(side="left")
        self.open_folder_button = ttk.Button(
            output_actions,
            text="Open output folder",
            command=self._open_output_folder,
        )
        self.open_folder_button.pack(side="left", padx=(8, 0))

    def _import_script(self) -> None:
        selected = filedialog.askopenfilename(
            title="Import script",
            filetypes=(("Text files", "*.txt"), ("All files", "*.*")),
        )
        if not selected:
            return
        try:
            script = Path(selected).read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            messagebox.showerror("Could not import script", str(exc), parent=self.root)
            return
        self.script_box.delete("1.0", "end")
        self.script_box.insert("1.0", script)

    def _generate(self) -> None:
        script_text = self.script_box.get("1.0", "end").strip()
        if not script_text:
            messagebox.showerror(
                "Script required", "Please enter or import a script first.", parent=self.root
            )
            return

        title = self.title_var.get().strip() or "Roblox Story"
        aspect = self.aspect_var.get()
        safe_name = re.sub(r"[^A-Za-z0-9_-]", "_", title).strip("_").lower()
        safe_name = safe_name or "roblox_story"
        output_path = ROOT / "output" / f"{safe_name}_{aspect.replace(':', 'x')}.mp4"

        self.generate_button.configure(state="disabled")
        self.open_video_button.configure(state="disabled")
        self.video_path = None
        self.output_var.set("Rendering video…")
        self.status_var.set("Generating video. This may take a few minutes.")
        self.progress.start(12)

        threading.Thread(
            target=self._generate_in_background,
            args=(script_text, title, aspect, output_path),
            daemon=True,
        ).start()

    def _generate_in_background(
        self, script_text: str, title: str, aspect: str, output_path: Path
    ) -> None:
        try:
            result = generate_video_from_script(
                script_text=script_text,
                title=title,
                aspect=aspect,
                output_path=output_path,
                root_dir=ROOT,
            )
        except Exception as exc:
            self.events.put(("error", exc))
        else:
            self.events.put(("success", result))

    def _process_events(self) -> None:
        try:
            event, payload = self.events.get_nowait()
        except queue.Empty:
            pass
        else:
            self.progress.stop()
            self.generate_button.configure(state="normal")
            if event == "error":
                self.status_var.set("Video generation failed.")
                self.output_var.set("Check the error details and try again.")
                messagebox.showerror(
                    "Video generation failed", str(payload), parent=self.root
                )
            else:
                self.video_path = Path(payload)
                self.status_var.set("Video generated successfully.")
                self.output_var.set(f"Saved to: {self.video_path}")
                self.open_video_button.configure(state="normal")
        self.root.after(100, self._process_events)

    def _open_video(self) -> None:
        if self.video_path is not None:
            self._open_path(self.video_path)

    def _open_output_folder(self) -> None:
        output_dir = ROOT / "output"
        output_dir.mkdir(parents=True, exist_ok=True)
        self._open_path(output_dir)

    def _open_path(self, path: Path) -> None:
        try:
            if os.name == "nt":
                os.startfile(path)  # type: ignore[attr-defined]
            elif platform.system() == "Darwin":
                subprocess.Popen(["open", str(path)])
            else:
                subprocess.Popen(["xdg-open", str(path)])
        except OSError as exc:
            messagebox.showerror("Could not open file", str(exc), parent=self.root)


def main() -> None:
    root = tk.Tk()
    VideoMakerApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
