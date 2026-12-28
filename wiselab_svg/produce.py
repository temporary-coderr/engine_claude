"""End-to-end: narration -> (brain) plan -> SVG frames -> MP4 with optional audio. Needs ffmpeg with librsvg
(or any rasterizer you wire into your existing pipeline: use render_frames() and take the SVG/PNG frames)."""
import json
import math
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


def _audio_fit_filter(audio_duration, target_duration):
    """Return pitch-preserving atempo filters to fit narration to the scene timeline."""
    audio_duration = float(audio_duration)
    target_duration = float(target_duration)
    if not math.isfinite(audio_duration) or not math.isfinite(target_duration) or audio_duration <= 0 or target_duration <= 0:
        raise ValueError("audio and video durations must be finite positive numbers")
    speed = audio_duration / target_duration
    if abs(speed - 1.0) <= 0.005:
        return None
    parts = []
    while speed < 0.5:
        parts.append("atempo=0.5")
        speed /= 0.5
    while speed > 2.0:
        parts.append("atempo=2.0")
        speed /= 2.0
    parts.append("atempo=%.6f" % speed)
    return ",".join(parts)


def _probe_duration(path):
    """Read an input audio duration using ffprobe from the ffmpeg package."""
    probe = shutil.which("ffprobe")
    if not probe:
        raise RuntimeError("ffprobe is required to synchronize narration with scene timings")
    result = subprocess.run(
        [probe, "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", path],
        capture_output=True, text=True, check=True
    )
    try:
        duration = float(result.stdout.strip())
    except ValueError as exc:
        raise RuntimeError("ffprobe returned an invalid audio duration") from exc
    if not math.isfinite(duration) or duration <= 0:
        raise RuntimeError("audio file has no usable duration")
    return duration


def make_video(project, out_path, audio=None, fps=None, crf=20, workers=1, captions=False, keep_frames=None):
    ff = shutil.which("ffmpeg")
    if not ff or rasterize_available() != "ffmpeg-librsvg" and not rasterize_available():
        raise RuntimeError("ffmpeg with librsvg (or another rasterizer) is required to encode video")
    fps = fps or project.fps
    audio_filter = None
    if audio:
        audio_duration = _probe_duration(audio)
        audio_filter = _audio_fit_filter(audio_duration, project.duration)
        if audio_filter:
            print("Synchronizing narration %.3fs to scene timeline %.3fs (%s)" %
                  (audio_duration, project.duration, audio_filter))
    work = keep_frames or tempfile.mkdtemp(prefix="wiselab_")
    try:
        render_frames(project, work, fps=fps, captions=captions, workers=workers)
        cmd = [ff, "-hide_banner", "-loglevel", "error", "-y", "-framerate", str(fps), "-i", os.path.join(work, "frame_%06d.svg")]
        if audio:
            cmd += ["-i", audio]
        cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", str(crf), "-r", str(fps)]
        if audio:
            if audio_filter:
                cmd += ["-filter:a", audio_filter]
            cmd += ["-c:a", "aac"]
        # Keep the full authored story, including the final CTA/end card.
        # Narration is fitted to this duration above; -shortest would truncate it.
        cmd += ["-t", "%.6f" % project.duration]
        cmd.append(out_path)
        subprocess.run(cmd, check=True)
    finally:
        if not keep_frames:
            shutil.rmtree(work, ignore_errors=True)
    return out_path
