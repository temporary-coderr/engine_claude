# WISE-LAB SVG Animation Engine (Gemini-planned)

Narration + timings in → animated 2D explainer video out.
**Gemini is the creative "brain"; the engine is the deterministic "hands".**

```
narration segments ──► Brain (Gemini) ──► scene plan JSON ──► repair ──► verify (real render)
   (your TTS timings)        │ retry with error feedback            │
                             └── fallback: rule-based director ◄────┘
scene plan ──► Project.svg_at(t) ──► SVG frames ──► ffmpeg ──► MP4 (+ your narration audio)
```

Gemini never writes SVG. It picks backgrounds, poses, props, camera, transitions and key terms from a
catalog generated from the code itself, so it can only request things that really exist. Its output is
repaired (unknown names dropped, times clamped/snapped to your narration boundaries), then *actually
rendered and validated* on sampled frames; failures are sent back to Gemini, and after N tries the
rule-based director takes over. A bad LLM answer can never produce a broken or blank video.

## Quick start (zero dependencies, Python 3.9+)
```bash
export GEMINI_API_KEY=...            # optional; without it the offline rule director is used
export GEMINI_MODEL=gemini-2.5-flash # optional, any Gemini model you have access to

python -m wiselab_svg make examples/narration.json out.mp4 --audio narration.wav --format 9:16 --workers 4
python -m wiselab_svg think examples/narration.json --out plan.json   # inspect/edit the plan first
python -m wiselab_svg preview plan.json --out preview.html            # browser player, no encoder needed
python -m wiselab_svg render plan.json --out frames/ --validate       # raw SVG frames for your own pipeline
python -m unittest discover -s tests -v
```
Narration input: `{"segments":[{"text","start","end"}...]}` from your TTS/alignment step (timings are
authoritative and never altered), or a plain `.txt` with `--duration`. `--hint notes.txt` passes the
writer's scene-plan notes to Gemini.

## Use from Python
```python
import wiselab_svg as w
plan, report = w.Brain(w.GeminiLLM()).plan(segments, fmt="9:16")   # any callable(system,user)->str works
project = w.Project(plan)
svg = project.svg_at(7.25)                      # deterministic: same t -> identical SVG
w.render_frames(project, "frames/", workers=4)  # or w.make_video(project, "out.mp4", audio="vo.wav")
```

## Integration with the existing pipeline
* Narration, voice system, music and SFX are untouched; the engine only consumes timings.
* Frame-accurate and deterministic (`frame n == n/fps`), so it can be re-rendered or parallelised freely.
* Captions are **off by default** (`captions=False`); `project.safe_zone` and `plan["cues"]` are exposed so
  your caption renderer can sit below the artwork. A preview caption layer exists behind `--captions`.
* Only stdlib. Rasterising needs any one of: ffmpeg+librsvg, resvg, rsvg-convert, cairosvg.

## What is in the box
| Module | Role |
|---|---|
| `character.py` | Articulated rig (18 joints + face), composable poses (`sit+worry`), walk/wave cycles, held items, ground-pinned feet, blinking/breathing |
| `backgrounds.py` | 9 environments with parallax layers + mood grading (bedroom, office, classroom, café, park, street, social, abstract, corridor) |
| `props.py` | Story props incl. spotlight(+dim), mirror, door, thought/speech bubbles, watchers, diagrams, object assets, and animated editorial banners |
| `scene.py` | Plan model, camera presets/keys, parallax, 5 transitions, split-screen, 16:9 + 9:16 with per-format overrides |
| `brain.py` | Gemini client, system prompt, repair, verification, retry, fallback |
| `director.py` | Offline rule-based planner (also the safety net) |
| `validate.py` | Strict per-frame validation (XML, ids, references, NaN, external resources, blank frames) |

## Plan format (what Gemini writes, you can hand-edit)
See `examples/showcase_plan.json`. Times inside a scene are scene-local seconds; any numeric prop param can be
a constant or keyframes `[[t, value], ...]`; `"portrait": {...}` overrides fields in 9:16.

## Extending
Add a prop: write `fn(ctx, t, P, age, rem)`, register it in `PROPS`, add one line each to `PROP_DOCS` and
`PROP_EXAMPLES` in `catalog.py`. Gemini's prompt and the test-suite pick it up automatically (a test fails if you forget).

## Cinematic story direction (v1)
The AI director is not locked to a permanent on-camera host. It should preserve the actual story cast across scenes,
use object-led/environment-led shots when people are unnecessary, vary shot scale and camera language, and build
foreground/midground/background depth with narration-relevant objects. The new `banner` prop supports one short
editorial ribbon for a meaningful chapter beat or factual reveal; it is not a subtitle system. The existing asset
library remains the source of registered story objects, and the catalog prompt exposes the banner to the AI planner.

## Known limits (honest)
* Fonts are a fallback stack (Inter → Segoe → Helvetica → Arial → DejaVu); no embedded fonts, so text metrics vary slightly by renderer.
* The character is stylised (3/4 side view); no lip-sync (narration is voice-over).
* Gemini REST client follows the public `generateContent` API but was **not exercised against the live service** in development (no key/network); the brain logic is tested with fake LLMs including malformed output.
