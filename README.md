# Roblox Scratch Video Studio

1. Install Python 3.10+ and FFmpeg (on PATH).
2. Install the Python packages: `python -m pip install -r requirements.txt`
3. Launch the desktop app: `python app.py`
4. Enter or import a script, choose the title and aspect ratio, then click **Generate video**.

The generated MP4 is saved under `output/`. The desktop app can open the finished video
or the output folder. Edge TTS requires an internet connection.

You can also generate a video from the command line:

```powershell
python main.py --story-file story.txt --aspect 9:16 --output output/midnight_escape.mp4
```
