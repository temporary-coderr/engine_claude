import argparse
import json
import sys

from .brain import Brain
from .director import plan_from_narration
from .output import render_frames, write_preview_html, rasterize_available
from .produce import load_narration, get_brain, make_video
from .scene import Project
from .validate import validate_svg


def _plan_from_args(a):
    seg, dur = load_narration(a.narration, getattr(a, "duration", None))
    hint = open(a.hint, encoding="utf-8").read() if getattr(a, "hint", None) else None
    brain = get_brain(a.brain, a.model)
    plan, rep = brain.plan(seg, fmt=a.format, fps=a.fps, total=dur, hint=hint)
    print("brain=%s tries=%d warnings=%d%s" % (rep["source"], rep["tries"], len(rep["warnings"]),
          (" errors=%s" % "; ".join(map(str, rep["errors"][-3:]))[:1800]) if rep["errors"] else ""), file=sys.stderr)
    for w in rep["warnings"]:
        print("  warn:", w, file=sys.stderr)
    return plan


def main(argv=None):
    ap = argparse.ArgumentParser(prog="wiselab_svg", description="WISE-LAB SVG animation engine")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def common(p):
        p.add_argument("narration", help="segments .json ({text,start,end}) or plain .txt script")
        p.add_argument("--format", default="16:9", choices=["16:9", "9:16"]); p.add_argument("--fps", type=int, default=30)
        p.add_argument("--brain", default="openrouter", choices=["openrouter", "groq", "gemini", "local_lora", "rules"], help="openrouter needs OPENROUTER_API_KEY; groq needs GROQ_API_KEY; gemini needs GEMINI_API_KEY")
        p.add_argument("--model"); p.add_argument("--hint", help="text file with the writer's scene plan notes")
        p.add_argument("--duration", type=float, help="total seconds for a plain .txt script")

    t = sub.add_parser("think", help="narration -> scene plan JSON (Gemini brain, repaired + verified)")
    common(t); t.add_argument("--out", default="-")
    m = sub.add_parser("make", help="narration (+audio) -> MP4, fully automatic")
    common(m); m.add_argument("out"); m.add_argument("--audio"); m.add_argument("--workers", type=int, default=1)
    m.add_argument("--plan-out", help="also save the plan used"); m.add_argument("--captions", action="store_true")
    m.add_argument("--no-music", action="store_true", help="disable the original background music")
    m.add_argument("--no-sfx", action="store_true", help="disable narration-synced sound effects")
    r = sub.add_parser("render", help="scene plan -> SVG frames")
    r.add_argument("plan"); r.add_argument("--out", required=True); r.add_argument("--fps", type=int)
    r.add_argument("--start", type=float, default=0.0); r.add_argument("--end", type=float)
    r.add_argument("--captions", action="store_true", help="burn preview captions (off by default)")
    r.add_argument("--validate", action="store_true"); r.add_argument("--workers", type=int, default=1)
    v = sub.add_parser("preview", help="write a self-contained HTML player")
    v.add_argument("plan"); v.add_argument("--out", default="preview.html"); v.add_argument("--fps", type=int, default=12)
    c = sub.add_parser("check", help="validate sampled frames of a plan")
    c.add_argument("plan"); c.add_argument("--step", type=float, default=0.5)
    a = ap.parse_args(argv)

    if a.cmd == "think":
        txt = json.dumps(_plan_from_args(a), indent=1, ensure_ascii=False)
        sys.stdout.write(txt) if a.out == "-" else open(a.out, "w", encoding="utf-8").write(txt)
    elif a.cmd == "make":
        plan = _plan_from_args(a)
        if a.plan_out:
            json.dump(plan, open(a.plan_out, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
        print(make_video(Project(plan), a.out, a.audio, workers=a.workers, captions=a.captions,
                          music=not a.no_music, sound_effects=not a.no_sfx))
    else:
        pr = Project.from_file(a.plan)
        if a.cmd == "render":
            paths = render_frames(pr, a.out, a.fps, a.start, a.end, a.captions, a.validate, a.workers)
            print("wrote %d frames to %s (rasterizer: %s)" % (len(paths), a.out, rasterize_available()))
        elif a.cmd == "preview":
            print(write_preview_html(pr, a.out, a.fps))
        elif a.cmd == "check":
            n, t0 = 0, 0.0
            while t0 < pr.duration:
                validate_svg(pr.svg_at(t0)); n += 1; t0 += a.step
            print("ok: %d frames valid" % n)
    return 0
