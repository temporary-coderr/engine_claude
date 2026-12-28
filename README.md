# WISE-LAB Hybrid Animation Engine (Gemini-planned)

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
| `character.py` | Articulated SVG rig with composable poses, procedural gestures, two-joint arm IK, grip states, timed actions, held-item anchors, ground-pinned feet, blinking/breathing |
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

## Cinematic story direction (v2): story-specific worlds

The director now classifies the narration into a visual-world brief (for example money/status, social pressure,
education, health, memory/attention, experiments, workplace power, relationships or inner conflict). The brief
changes the recommended locations, supporting cast, objects, staging and dominant shot language. It explicitly
allows object-led, environment-led and character-free scenes where those communicate the story better than a
person walking through another generic room.

A scene may include an optional `custom_background`: an AI-authored, full-frame SVG environment rendered behind
the actors and props. Use it when none of the registered environments fits the actual story location. The
separate `custom_svg` prop remains available for an original hero object or illustration. Both are sanitized
against a strict SVG element/attribute allowlist; custom backgrounds must cover the full world-space canvas.
The planner is budgeted for up to three original environments per video, favoring a few distinctive, detailed
sets over repeated or decorative filler. Keep the established WISE-LAB vector/comic art direction consistent,
while allowing each story to have different architecture, palette, object language and visual metaphors.

These are original vector illustrations authored in the scene plan, not downloaded stock imagery or generated
photorealistic bitmap images. The MP4 still needs visual inspection: a valid custom SVG proves it renders, not
that every model-authored scene is artistically strong.

## Known limits (honest)
* Fonts are a fallback stack (Inter → Segoe → Helvetica → Arial → DejaVu); no embedded fonts, so text metrics vary slightly by renderer.
* The character is stylised (3/4 side view); no lip-sync (narration is voice-over).
* Gemini REST client follows the public `generateContent` API but was **not exercised against the live service** in development (no key/network); the brain logic is tested with fake LLMs including malformed output.


## Character action rig

The character rig now supports a second layer beyond pose labels: timed, composable body actions. An actor can keep its established identity and base pose while its arms, hands, torso and head perform a sequence.

Supported actor action types are exposed in the generated catalog. The interaction set includes `reach`, `point`, `grasp`, `pick_up`, `carry`, `put_down`, `release`, `handoff`, `push`, `pull`, `open`, `turn_handle`, `wave`, `gesture`, `explain`, `shrug`, `nod`, `write`, `clap`, `cross_arms`, `hand_on_hip`, `sit_down`, `stand_up`. Reach targets use scene world coordinates and the arm solver calculates shoulder/elbow angles with a two-segment 2D IK chain. The hand rig changes between open and curled grip silhouettes.

Example: reach for a phone, close the hand, lift it, carry it, then place it on a table:

```json
{
  "actors": [{
    "id": "maya",
    "look": "ava",
    "x": -100,
    "poses": [[0, "stand"]],
    "actions": [
      {"type": "reach", "start": 0.2, "duration": 0.55, "target": [20, 560]},
      {"type": "grasp", "start": 0.8, "duration": 0.18},
      {"type": "pick_up", "start": 1.0, "duration": 0.7, "target": [20, 560]},
      {"type": "carry", "start": 1.7, "duration": 0.2},
      {"type": "put_down", "start": 2.1, "duration": 0.65, "target": [210, 650]}
    ]
  }],
  "props": [{
    "type": "asset",
    "asset_id": "smartphone",
    "x": 20,
    "y": 690,
    "attach_to": "maya",
    "attach_hand": "right",
    "attach_window": [0.8, 2.8],
    "attach_offset": [0, -14],
    "release_to": [210, 650]
  }]
}
```

Props with `attach_to` follow the selected actor hand during `attach_window`. The optional `attach_offset` places the object's grip point in the palm; `release_to` moves it to a final world position when released. The director prompt and capability catalog now describe this contract, so generated plans can request these actions rather than relying on a static `phone` or `think` pose.

This is a deterministic 2D rig upgrade, not a full 3D skeleton or unrestricted physical simulator. It adds arm IK and hand attachment for believable stylized interactions; complex contact, collisions and finger-by-finger manipulation remain outside the current engine.

## Cinematic visual director v2
The OpenRouter director backend defaults to `google/gemma-4-26b-a4b-it:free` and uses the explicit `nvidia/nemotron-3.5-super-vl:free` fallback instead of the random `openrouter/free` router. Both routes request JSON output. The OpenRouter request caps hidden reasoning with `OPENROUTER_REASONING_MAX_TOKENS` (default 512) and sets a bounded completion budget with `OPENROUTER_MAX_TOKENS` (default 32768). Set `OPENROUTER_MODEL` or `OPENROUTER_FALLBACK_MODEL` to override either model. Production OpenRouter renders now fail clearly if both AI routes fail rather than silently publishing a rules-only video; set `OPENROUTER_ALLOW_RULES_FALLBACK=1` only when you deliberately want a quick, lower-quality rules preview.


The v2 branch strengthens both the director's shot planning and the deterministic renderer:

- **Cinematic camera grammar:** establishing wide holds, push/pull and dolly moves, lateral truck/pan, crane moves, character focus and coordinate-targeted hero-object focus. Camera shake is opt-in and smooth moves use eased timing.
- **2.5D parallax:** background and foreground depth layers respond at different zoom and camera-travel rates, creating a stronger sense of space while preserving the flat-vector comic identity.
- **Dimensional hero props:** curated library objects gain a restrained contact shadow, offset extrusion edge and highlight. Assets can be tilted with the optional `tilt` parameter.
- **More creative planning:** cloud LLM defaults use a higher sampling temperature, and the prompt asks for story-specific visual metaphors, shot scale, hero-object inserts, coherent lighting and primary/secondary motion.
- **Composition diversity:** repeated visual signatures and consecutive same-location/same-camera setups are redirected to different shot grammar. Authored camera keyframe tracks are preserved.
- **Cross-video identity:** the Leo mascot is no longer assigned as the default story protagonist. Named leads receive a stable, story-seeded cast look so different stories do not all reuse the same host character.
- **Story-specific film grammar:** each narration receives one of four deterministic composition profiles (environment-led, character-blocking, hero-object or psychology-metaphor). The profile changes the dominant shot language while preserving the WISE-LAB 2D vector/comic identity.
- **Larger environment library:** living room, library, store, hospital, gym and bus interior join the original sets. The AI and offline rule director can now select these locations from the narration rather than repeatedly falling back to office/cafe/abstract scenes.
- **No forced creator intro:** creator/social-media stories are no longer rewritten into the same bedroom + phone + workstation opening. The model's script-specific opening composition is preserved.
- **Safety:** the camera and asset changes are covered by renderer tests; narration timing, voice/audio integration and existing output APIs are unchanged.

Example camera and object settings:

```json
{
  "camera": {"preset": "focus", "target": [260, 610], "zoom": 1.4, "ramp": 1.2},
  "props": [
    {"type": "asset", "asset_id": "smartphone", "x": 260, "y": 690,
     "scale": 1.2, "tilt": -8, "motion": "still"}
  ]
}
```

The visual director upgrade is **not** a trained LoRA. LoRA training remains a separate optional step and must use a curated, reviewed dataset of successful story-plan/render pairs; do not treat the prompt/renderer changes as evidence that model training has occurred.

## Train a WISE-LAB director LoRA (optional)

The SVG renderer, scene validation, narration timing and existing OpenRouter video workflow remain unchanged. LoRA is an optional local scene-director backend: it adapts a frozen open model to WISE-LAB scene-plan examples and returns the same JSON plan contract consumed by the existing renderer.

1. Curate reviewed examples in `training/data/director_train.jsonl` using the schema in `training/data/README.md`. Do not use failed or unreviewed plans as labels. Aim for 100+ varied, approved examples; the trainer's minimum of 8 is only a guard against an empty dataset.
2. Run `python training/train_lora.py --data training/data/director_train.jsonl --output artifacts/wiselab-director-lora` on a CUDA-enabled Linux GPU. The default base is `Qwen/Qwen2.5-3B-Instruct`; override with `--base-model` or `WISELAB_LORA_BASE_MODEL`.
3. Set `WISELAB_LORA_ADAPTER` to the saved adapter directory and optionally `WISELAB_LORA_BASE_MODEL` to the exact same base model.
4. Generate a video with `python -m wiselab_svg make test_inputs/the_last_seat_on_the_bus_40s.txt out.mp4 --brain local_lora --format 16:9 --duration 40 --plan-out scene-plan.json`.

The manual `Train WISE-LAB Director LoRA` Actions workflow requires a CUDA-enabled **self-hosted Linux runner** labelled `gpu`. Standard GitHub-hosted runners do not supply the GPU needed for this QLoRA job. The workflow uploads the adapter as an Actions artifact; it does not replace or alter the normal video-render workflow. Training dependencies are isolated in `training/requirements.txt` and are not added to the renderer's default runtime.

The adapter only learns from the quality and diversity of the curated examples. Keep a held-out validation set and compare generated plans against the unadapted base model before making the adapter your default.

## Hybrid animation styles (visual director v3)

The super prompt now chooses a treatment for each scene using the narration, rather than forcing every beat through one visual template:

| Scene style | What the renderer does |
|---|---|
| `vector_cinematic` | Existing articulated 2D character rig, detailed props, vector environments and authored camera movement. |
| `parallax_2_5d` | Exports transparent background, midground and foreground planes, then composites them as raster video with different scale/drift rates for real parallax. |
| `comic_panels` | Encourages contrasting/simultaneous compositions; the raster finish adds an ink frame and panel gutters. Use a real split scene when two different viewpoints are needed. |
| `motion_graphics` | Focuses the scene on a topic-specific diagram, process, comparison or causal model; the raster finish sharpens and slightly boosts editorial contrast. |
| `object_macro` | Requires a hero-object close-up and a focus/rack-focus camera target. |
| `atmospheric_cinema` | Uses environment, negative space and restrained weather/light cues; the raster finish adds subtle grain and vignette. |

The new `Project.svg_layers_at()` path preserves the established camera animation and physical character rig. At scene boundaries it falls back to a complete frame so crossfades do not produce transparent gaps. During 2.5D shots, FFmpeg combines the three authored planes with restrained differential movement; it does not replace the story direction or invent props. Other scenes continue to use the existing vector path, with style-specific raster finishing where appropriate.

No Blender install, paid animation API, stock footage or remote image dependency is required for this first hybrid pass. The pipeline remains deterministic and works with the current GitHub Actions FFmpeg/librsvg setup. The super prompt can choose the style automatically; scenes with enough beats are expected to use multiple styles where they genuinely help the narration.

The default workflow test story is now `examples/the_woman_who_got_better_with_sugar_pills.txt`. It is a fictionalized placebo-effect illustration, not a claim about a documented patient or a substitute for clinical evidence.

