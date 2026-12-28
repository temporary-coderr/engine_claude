"""End-to-end: narration -> (brain) plan -> SVG frames -> MP4 with optional audio. Needs ffmpeg with librsvg
(or any rasterizer you wire into your existing pipeline: use render_frames() and take the SVG/PNG frames)."""
import json
import os
import shutil
import subprocess
import tempfile

from .brain import Brain, GeminiLLM, GroqLLM, OpenRouterLLM, HuggingFaceLoRALLM, LLMError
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
    if kind == "groq":
        return Brain(llm=GroqLLM(api_key=api_key, model=model), max_tries=1, fallback=False)
    if kind == "gemini":
        return Brain(llm=GeminiLLM(api_key=api_key, model=model), max_tries=2, fallback=False)
    if kind == "openrouter":
        # Never silently publish a rules-only video when the production AI director
        # is unavailable. Set OPENROUTER_ALLOW_RULES_FALLBACK=1 only for previews.
        allow_rules_fallback = os.environ.get("OPENROUTER_ALLOW_RULES_FALLBACK", "0").strip().lower() in ("1", "true", "yes")
        return Brain(llm=OpenRouterLLM(api_key=api_key, model=model), max_tries=2,
                      fallback=allow_rules_fallback)
    if kind == "local_lora":
        return Brain(llm=HuggingFaceLoRALLM(model=model), max_tries=2, fallback=False)
    raise ValueError("unknown brain provider: %s" % kind)


def make_video(project, out_path, audio=None, fps=None, crf=20, workers=1, captions=False, keep_frames=None):
    ff = shutil.which("ffmpeg")
    if not ff or rasterize_available() != "ffmpeg-librsvg" and not rasterize_available():
        raise RuntimeError("ffmpeg with librsvg (or another rasterizer) is required to encode video")
    fps = fps or project.fps
    work = keep_frames or tempfile.mkdtemp(prefix="wiselab_")
    try:
        render_frames(project, work, fps=fps, captions=captions, workers=workers)
        cmd = [ff, "-hide_banner", "-loglevel", "error", "-y", "-framerate", str(fps), "-i", os.path.join(work, "frame_%06d.svg")]
        if audio:
            cmd += ["-i", audio]
        cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", str(crf), "-r", str(fps)]
        if audio:
            cmd += ["-c:a", "aac", "-shortest"]
        cmd.append(out_path)
        subprocess.run(cmd, check=True)
    finally:
        if not keep_frames:
            shutil.rmtree(work, ignore_errors=True)
    return out_path
