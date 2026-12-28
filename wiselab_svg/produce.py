"""End-to-end: narration -> (brain) plan -> SVG frames -> MP4 with optional audio. Needs ffmpeg with librsvg
(or any rasterizer you wire into your existing pipeline: use render_frames() and take the SVG/PNG frames)."""
import json
import os
import shutil
import subprocess
import tempfile

from .audio import write_soundscape
from .brain import Brain, GeminiLLM, GroqLLM, OpenRouterLLM, HuggingFaceLoRALLM, LLMError
from .output import render_frames, render_layer_frames, rasterize_available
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


def _enabled(start, end):
    return "between(t\\,%.3f\\,%.3f)" % (float(start), float(end))


def _visual_filter_graph(project, layered):
    """Build a raster finishing graph; keep the original authored camera untouched."""
    filters = []
    width, height = project.w, project.h
    if layered:
        # Each depth plane is oversized then gently drifted at a different rate.
        # This creates actual raster parallax rather than another SVG zoom instruction.
        filters.extend([
            "[0:v]format=rgba,scale=%d:%d,crop=%d:%d:x='(in_w-out_w)/2+2.0*sin(n/73)':y='(in_h-out_h)/2+1.2*cos(n/91)',gblur=sigma=0.35[wl_back]" % (width + 34, height + 34, width, height),
            "[1:v]format=rgba,scale=%d:%d,crop=%d:%d:x='(in_w-out_w)/2+4.0*sin(n/59)':y='(in_h-out_h)/2+2.2*cos(n/77)'[wl_mid]" % (width + 24, height + 24, width, height),
            "[2:v]format=rgba,scale=%d:%d,crop=%d:%d:x='(in_w-out_w)/2+7.0*sin(n/47)':y='(in_h-out_h)/2+3.2*cos(n/63)'[wl_front]" % (width + 48, height + 48, width, height),
            "[wl_back][wl_mid]overlay=0:0:shortest=1:format=auto[wl_tmp]",
            "[wl_tmp][wl_front]overlay=0:0:shortest=1:format=auto[wl_base]",
        ])
        current = "wl_base"
    else:
        filters.append("[0:v]null[wl_base]")
        current = "wl_base"

    serial = 0
    for style, treatment in (
        ("comic_panels", "comic"),
        ("motion_graphics", "graphics"),
        ("atmospheric_cinema", "atmosphere"),
    ):
        for start, end in project.style_spans(style):
            enable = _enabled(start, end)
            if treatment == "comic":
                chain = (
                    "drawbox=x=0:y=0:w=iw:h=ih:color=black@0.92:t=12:enable='%s',"
                    "drawbox=x=iw*0.56-6:y=0:w=12:h=ih*0.64:color=white@0.96:t=fill:enable='%s',"
                    "drawbox=x=0:y=ih*0.64-6:w=iw:h=12:color=white@0.96:t=fill:enable='%s'"
                    % (enable, enable, enable)
                )
            elif treatment == "graphics":
                chain = "eq=contrast=1.035:saturation=1.10:enable='%s',unsharp=5:5:0.22:5:5:0:enable='%s'" % (enable, enable)
            else:
                chain = "noise=alls=1.25:allf=t+u:enable='%s',vignette=angle=PI/5:enable='%s'" % (enable, enable)
            label = "wl_style_%d" % serial
            filters.append("[%s]%s[%s]" % (current, chain, label))
            current = label
            serial += 1
    return filters, current


def make_video(project, out_path, audio=None, fps=None, crf=20, workers=1, captions=False,
               keep_frames=None, music=True, sound_effects=True):
    ff = shutil.which("ffmpeg")
    if not ff or rasterize_available() != "ffmpeg-librsvg" and not rasterize_available():
        raise RuntimeError("ffmpeg with librsvg (or another rasterizer) is required to encode video")
    fps = fps or project.fps
    work = keep_frames or tempfile.mkdtemp(prefix="wiselab_")
    audio_temp = tempfile.TemporaryDirectory(prefix="wiselab_audio_")
    layered = "parallax_2_5d" in project.animation_styles
    try:
        if layered:
            layer_dirs = render_layer_frames(project, os.path.join(work, "layers"), fps=fps, captions=captions)
        else:
            render_frames(project, work, fps=fps, captions=captions, workers=workers)
            layer_dirs = None

        soundscape = os.path.join(audio_temp.name, "wise-lab-soundscape.wav")
        write_soundscape(project, soundscape, music=music, sound_effects=sound_effects)

        cmd = [ff, "-hide_banner", "-loglevel", "error", "-y"]
        if layered:
            for name in ("back", "mid", "front"):
                cmd += ["-framerate", str(fps), "-start_number", "0",
                        "-i", os.path.join(layer_dirs[name], "frame_%06d.svg")]
            audio_input = 3
        else:
            cmd += ["-framerate", str(fps), "-i", os.path.join(work, "frame_%06d.svg")]
            audio_input = 1

        filters, video_label = _visual_filter_graph(project, layered)
        if audio:
            cmd += ["-i", audio, "-i", soundscape]
            filters.extend([
                "[%d:a]aresample=44100,volume=1.0[voice]" % audio_input,
                "[%d:a]aresample=44100,volume=1.0[bed]" % (audio_input + 1),
                "[voice][bed]amix=inputs=2:duration=first:dropout_transition=0:normalize=0[aout]",
            ])
            cmd += ["-filter_complex", ";".join(filters), "-map", "[%s]" % video_label, "-map", "[aout]"]
        else:
            cmd += ["-i", soundscape]
            filters.append("[%d:a]anull[aout]" % audio_input)
            cmd += ["-filter_complex", ";".join(filters), "-map", "[%s]" % video_label, "-map", "[aout]"]

        cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", str(crf),
                "-r", str(fps), "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart"]
        if audio:
            cmd += ["-shortest"]
        cmd.append(out_path)
        subprocess.run(cmd, check=True)
    finally:
        audio_temp.cleanup()
        if not keep_frames:
            shutil.rmtree(work, ignore_errors=True)
    return out_path
