"""Frame export, browser preview, and optional rasterizer hooks (all stdlib)."""
import copy
import json
import os
import shutil
import subprocess
from concurrent.futures import ProcessPoolExecutor

from .scene import Project
from .validate import validate_svg


def _write_range(args):
    plan, out_dir, fps, a, b, captions, validate, pattern = args
    pr = Project(copy.deepcopy(plan))
    paths = []
    for n in range(a, b):
        svg = pr.svg_for_frame(n, fps, captions)
        if validate:
            validate_svg(svg)
        p = os.path.join(out_dir, pattern % n)
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(svg)
        paths.append(p)
    return paths


def render_frames(project, out_dir, fps=None, start=0.0, end=None, captions=False, validate=False,
                  workers=1, pattern="frame_%06d.svg"):
    """Write deterministic SVG frames. Frame numbering is absolute (frame n == n/fps seconds)."""
    os.makedirs(out_dir, exist_ok=True)
    fps = fps or project.fps
    a = int(start * fps)
    b = project.frame_count(fps) if end is None else min(project.frame_count(fps), int(round(end * fps)))
    if workers <= 1 or b - a < 8:
        return _write_range((project.plan, out_dir, fps, a, b, captions, validate, pattern))
    step = (b - a + workers - 1) // workers
    jobs = [(project.plan, out_dir, fps, i, min(b, i + step), captions, validate, pattern) for i in range(a, b, step)]
    with ProcessPoolExecutor(workers) as ex:
        return [p for chunk in ex.map(_write_range, jobs) for p in chunk]



def render_layer_frames(project, out_dir, fps=None, captions=False):
    """Write transparent SVG sequences for the back, middle and front depth planes."""
    os.makedirs(out_dir, exist_ok=True)
    fps = fps or project.fps
    layer_dirs = {}
    for name in ("back", "mid", "front"):
        folder = os.path.join(out_dir, name)
        os.makedirs(folder, exist_ok=True)
        layer_dirs[name] = folder
    total = project.frame_count(fps)
    for n in range(total):
        layers = project.svg_layers_at(n / float(fps), captions=captions)
        for name, svg in layers.items():
            path = os.path.join(layer_dirs[name], "frame_%06d.svg" % n)
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(svg)
    return layer_dirs


def write_preview_html(project, path, fps=12, start=0.0, end=None, captions=True):
    """Self-contained HTML player (play/pause/scrub) for QA without any rasterizer."""
    end = project.duration if end is None else min(end, project.duration)
    n = int((end - start) * fps)
    frames = [project.svg_at(start + i / fps, captions) for i in range(n)]
    data = json.dumps(frames).replace("<", "\\u003c")
    html = """<!doctype html><meta charset="utf-8"><title>WISE-LAB preview</title>
<style>body{margin:0;background:#0b1020;color:#fff;font:14px system-ui}#s{max-width:min(96vw,calc(92vh*%(ar)s));margin:12px auto}
#s svg{width:100%%;height:auto;display:block;border-radius:10px}#c{display:flex;gap:12px;align-items:center;max-width:900px;margin:0 auto 16px;padding:0 12px}
input{flex:1}button{padding:6px 14px;border-radius:8px;border:0;background:#16A3A0;color:#fff;font-weight:700}</style>
<div id="s"></div><div id="c"><button id="b">Pause</button><input id="r" type="range" min="0" max="%(n)d" value="0"><span id="t">0.0s</span></div>
<script id="d" type="application/json">%(data)s</script>
<script>const F=JSON.parse(document.getElementById('d').textContent),fps=%(fps)d,s=document.getElementById('s'),r=document.getElementById('r'),b=document.getElementById('b'),t=document.getElementById('t');
let i=0,play=true,last=performance.now();function show(k){i=k;s.innerHTML=F[k];r.value=k;t.textContent=(%(start)s+k/fps).toFixed(1)+'s'}
b.onclick=()=>{play=!play;b.textContent=play?'Pause':'Play'};r.oninput=()=>{play=false;b.textContent='Play';show(+r.value)};
function loop(n){if(play&&n-last>=1000/fps){last=n;show((i+1)%%F.length)}requestAnimationFrame(loop)}show(0);requestAnimationFrame(loop);</script>""" % dict(
        ar="%.4f" % (project.w / project.h), n=max(0, n - 1), data=data, fps=fps, start=start)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(html)
    return path


def rasterize_available():
    """Name of the first usable SVG rasterizer on this machine, or None."""
    try:
        import cairosvg  # noqa: F401
        return "cairosvg"
    except Exception:
        pass
    for exe in ("resvg", "rsvg-convert"):
        if shutil.which(exe):
            return exe
    if shutil.which("ffmpeg"):
        try:
            out = subprocess.run(["ffmpeg", "-hide_banner", "-decoders"], capture_output=True, text=True).stdout
            if "librsvg" in out:
                return "ffmpeg-librsvg"
        except Exception:
            pass
    return None


def rasterize(svg_path, png_path, width=None, height=None):
    be = rasterize_available()
    if be is None:
        raise RuntimeError("no SVG rasterizer found (cairosvg, resvg, rsvg-convert or ffmpeg+librsvg)")
    if be == "cairosvg":
        import cairosvg
        cairosvg.svg2png(url=svg_path, write_to=png_path, output_width=width, output_height=height)
    elif be == "resvg":
        subprocess.run(["resvg", svg_path, png_path] + (["-w", str(width)] if width else []), check=True)
    elif be == "rsvg-convert":
        subprocess.run(["rsvg-convert", "-o", png_path, svg_path] + (["-w", str(width)] if width else []), check=True)
    else:
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", svg_path, png_path], check=True)
    return png_path
