"""End-to-end: narration -> (brain) plan -> SVG frames -> MP4 with optional audio. Needs ffmpeg with librsvg
(or any rasterizer you wire into your existing pipeline: use render_frames() and take the SVG/PNG frames)."""
import json
import os
import shutil
import subprocess
import tempfile

from .audio import build_audio_bed
from .brain import Brain, GeminiLLM, GroqLLM, OpenRouterLLM, LLMError
from .output import render_frames, rasterize_available
from .scene import Project


def load_narration(path, duration=None):
    """JSON {"segments":[{text,start,end}]} / list of segments, or a .txt script (+ duration seconds)."""
    with open(path, encoding="utf-8") as fh:
        raw = fh.read()
    if path.lower().endswith(".json"):
        d = json.loads(raw)
        return d["segments"] if isinstance(d, dict) else d, d.get("duration", duration) if isinstance(d, dict) else duration
    return raw, duration


def get_brain(kind="gemini", model=None, api_key=None):
    if kind == "rules":
        return Brain(llm=None)
    # AI-directed production must never silently switch to the repetitive
    # legacy rules storyboard. A failed AI plan should fail visibly so the
    # provider/model can be corrected instead of shipping a misleading video.
    if kind == "groq":
        return Brain(llm=GroqLLM(api_key=api_key, model=model), max_tries=2, fallback=False)
    if kind == "gemini":
        return Brain(llm=GeminiLLM(api_key=api_key, model=model), max_tries=2, fallback=False)
    if kind == "openrouter":
        return Brain(llm=OpenRouterLLM(api_key=api_key, model=model), max_tries=2, fallback=False)
    raise ValueError("unknown brain provider: %s" % kind)


def make_video(project, out_path, audio=None, fps=None, crf=20, workers=1, captions=False, keep_frames=None):
    ff = shutil.which("ffmpeg")
    if not ff or rasterize_available() != "ffmpeg-librsvg" and not rasterize_available():
        raise RuntimeError("ffmpeg with librsvg (or another rasterizer) is required to encode video")
    fps = fps or project.fps
    work = keep_frames or tempfile.mkdtemp(prefix="wiselab_")
    os.makedirs(work, exist_ok=True)
    bed_path = os.path.join(work, "wise-lab-original-audio-bed.wav")
    try:
        render_frames(project, work, fps=fps, captions=captions, workers=workers)
        events = build_audio_bed(project, bed_path)
        print("audio: original ambient score + %d scene-matched sound effects" % len(events))
        video_input = ["-framerate", str(fps), "-i", os.path.join(work, "frame_%06d.svg")]
        cmd = [ff, "-hide_banner", "-loglevel", "error", "-y"] + video_input
        if audio:
            cmd += ["-i", audio, "-i", bed_path]
            # Voice drives the side-chain compressor so music gently ducks under narration.
            cmd += ["-filter_complex",
                    "[1:a]volume=0.72[voice];"
                    "[2:a]volume=1.0[bed];"
                    "[bed][voice]sidechaincompress=threshold=0.025:ratio=8:attack=25:release=420[ducked];"
                    "[voice][ducked]amix=inputs=2:duration=longest:weights='1 0.32':normalize=0,"
                    "alimiter=limit=0.95[outa]",
                    "-map", "0:v", "-map", "[outa]"]
        else:
            cmd += ["-i", bed_path, "-map", "0:v", "-map", "1:a"]
        cmd += ["-t", str(project.duration), "-c:v", "libx264", "-pix_fmt", "yuv420p",
                "-crf", str(crf), "-r", str(fps), "-c:a", "aac", "-b:a", "192k", out_path]
        subprocess.run(cmd, check=True)
    finally:
        if not keep_frames:
            shutil.rmtree(work, ignore_errors=True)
    return out_path
