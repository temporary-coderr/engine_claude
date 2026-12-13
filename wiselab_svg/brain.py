"""LLM 'intelligence head'. Gemini (or any callable) reads the narration and writes the scene plan;
the deterministic engine renders it. The brain can never break the video: its output is repaired,
checked by really rendering sample frames, retried with the error text, and finally replaced by the
rule-based director if it still fails. Narration timing is authoritative and never modified."""
import copy
import json
import os
import re
import time
import urllib.error
import urllib.request

from .backgrounds import BACKGROUNDS
from .catalog import CAMERAS, TRANSITIONS
from .character import HOLD, pose_dict
from .director import _segments, plan_from_narration
from .palette import LOOKS, MOODS
from .props import PROPS
from .scene import Project
from .validate import validate_svg

SYSTEM = """You are the creative director and motion-design brain of WISE-LAB, an English psychology and
human-behaviour education channel for US viewers. You turn narration into a SCENE PLAN (JSON) and act as the visual art director. The renderer draws your
scene-specific vector artwork. Do NOT choose from the background or object libraries for primary scene
construction. Never use registered library backgrounds or props as the scene's environment or major story
objects; use the named asset library only for secondary sticker callouts. Invent and draw a new environment
and story-specific major objects for every scene using background_svg and custom_svg.
Reusable human character rigs are allowed to preserve character identity. The renderer sanitizes all SVG.

CREATIVE RULES
1. For each phrase: name the psychological idea, the feeling to convey, then pick the visual that explains it.
   Visuals must explain the narration, not decorate it. Use a metaphor only if it makes the concept clearer
   (spotlight=attention/self-consciousness, mirror=self-perception, door/corridor=memory, thought_bubble=inner
   thinking, split screen=imagined vs real, chain=cause and effect, compare_orbs=perceived vs actual size).
2. The story's named protagonist is the lead character in every scene where that person appears. Infer the protagonist's gender, age and role from the narration and keep the same rig, clothing and appearance throughout. Never insert a default male host, never substitute a male rig for a woman, and never change the protagonist to a different person. Use a female rig (ava or mia) for a clearly female protagonist and a male rig for a clearly male protagonist. Add distinct supporting characters only when the narrated event requires them. For any elderly/old man, use look "elder_man" (silver-haired man with moustache and age lines); never use a female look for a male character.
3. INVENT A NEW ENVIRONMENT FOR EVERY SCENE. Set background:"custom" and provide background_svg: a complete,
   original SVG fragment depicting the actual location and its architecture, furniture, lighting, depth and
   atmosphere. Never reuse a stock room, generic gradient, or prior scene composition. Each scene gets its own
   drawn environment, even when the location repeats: change camera angle, time of day, furniture arrangement,
   foreground framing and details. Use world coordinates x=-1000..1000 and y=0..1050; fill the whole canvas.
   Use layered shapes (distant view, walls/windows, midground furniture, floor, foreground silhouettes).
   Match mood to emotion. Never use the named background library. Do NOT use walking as a default idle animation:
   a character walks only when the narration explicitly describes physical movement (walk, run, enter, leave,
   approach, cross, commute, travel, or drive). For thinking, reacting, working, waiting, talking-without-speech,
   or reflecting, use an appropriate stationary pose and meaningful hand/arm action. Never reuse the same
   walking-in composition across unrelated scenes. Each scene must depict its specific narrated event.
OPENING SCENE (CRITICAL — make every story feel like a different film): The scene beginning at 0 seconds must
   visualize the specific opening situation from this script, not a reusable channel intro. Read the first 2-3
   narration segments to identify the first concrete event, place, object, or tension. If the first sentence only
   introduces a person's name/age/location, look ahead to the next sentence and open on that actual event or
   meaningful setting. Choose a story-specific opening composition: an environmental wide shot, an object/detail
   close-up, a character already mid-action, an over-the-shoulder view, a strong silhouette, or a symbolic visual
   tied to the conflict. Do not default to a centered host standing and facing camera, a generic bedroom/office,
   or a character simply holding a phone. The opening background, camera, actor pose, view angle, and first prop
   must be justified by the opening narration. Establish the story's world and conflict immediately; it is not a
   title card. Do not copy the opening composition from unrelated stories. Prefer no actor if a place/object tells
   the opening more clearly.

4. Animate the story, not just the camera. Every actor pose key MUST use the exact supported pose
   vocabulary listed in TECHNICAL RULES. Audit every pose string before returning JSON; never invent an action
   name. Every scene must contain at least one meaningful,
   narration-matched motion beat: a character action, a prop action, or a deliberate camera move.
   Use timed actor pose keys to show actions changing over the scene (for example reach -> pick up ->
   inspect, sit -> type -> stop, turn -> react -> leave). Use dynamic poses such as walk, cook, wave,
   gesture only when the action fits the narration; never use idle walking as filler. Animate relevant
   props with their supported motion/progress/open/position keyframes. Use camera keys or distinct
   presets to create purposeful push-ins, pull-outs, pans and focus changes. Do not rely on the same
   push_in for every scene. Keep movement readable and restrained; the character, prop and camera should
   support the same story beat.
5. Build a genuinely different shot for each major narration beat. Aim for a new shot about every
   4-5 seconds (roughly 8-10 shots for 40 seconds), scaling scene count with narration duration and
   the number of distinct events. Do not split every short narration segment into a separate scene.
   Animate each shot internally with at least three meaningful timed action/pose or prop/camera beats,
   with visible changes throughout the shot rather than one long held pose.
   Each shot must change at least two of: location/environment composition, camera angle or scale,
   actor placement/action, key prop, lighting/mood, foreground framing. Do not
   repeat the previous shot's composition with only a changed expression or caption. For repeated
   locations, redraw the environment and change its angle, furniture layout, foreground silhouette or
   time of day. Keep each shot focused on one visual beat; combine only adjacent words describing the
   same moment. Narration timing remains authoritative. Use 1-2 actors and 1-3 purposeful visual objects
   per scene. Major story props remain custom_svg; use only small, story-matched asset stickers as
   secondary callouts. Every scene background MUST be custom with original background_svg.
6. Key terms: at most 2 per scene, 1-4 words each, only genuine psychology terms or the scene's core idea.
   Never paste whole sentences on screen. Captions are handled elsewhere.
7. Props appear when the narration reaches them: use show:[from,to] in scene-local seconds. If a car or bus
   is important to the narrated event, make it a prominent foreground object (car scale 1.8-2.2, bus scale
   1.2-1.5) and stage the character beside it, not in front of it. Never render an important vehicle as a tiny
   distant decoration. Keep key-term text in the top safe band and never place text, bubbles, or labels over
   a character's head or face. Treat every major object, card, sticker and character as occupying real space:
   do not overlap their silhouettes. For infographic rows, keep each card/icon in its own clear column and
   place large foreground objects (especially phones) beside or below the row, never on top of its cards or labels.
   Leave a visible gap between adjacent infographic elements; if space is limited, reduce scale or use fewer items.
   LAYOUT IS NON-NEGOTIABLE: reserve the top 18%% of the frame for key-term pills; do not put stickers,
   asset illustrations, bubbles or icon badges in that band. Keep them below y=360. Treat each actor as a
   protected silhouette at least 300 world-units wide (including arms); keep every separate sticker/asset
   at least 50 world-units beyond that silhouette. For a single actor near x=-80, a right-side sticker
   should usually be around x=230 or farther, not x=80-150. Never place a large smartphone beside the
   actor's hand or across their torso unless it is explicitly held as a small handheld prop. Check the
   actual occupied width of the illustration, not just its center coordinate. Captions occupy the bottom
   band; keep important props above y=820.

8. DRAW EVERY MAJOR STORY OBJECT YOURSELF. For each concrete object that matters to the action, draw
   an original custom_svg prop with a recognizable silhouette, perspective, details, highlights and shadows.
   Smaller asset-library stickers are allowed as a secondary visual layer: use 1-2 relevant icons/illustrations
   (for example a message badge, clock, brain, wallet, calendar, heart or warning symbol) to reinforce the
   beat. Bring them in with show:[time,null], gentle float/pop motion, and staggered timing. They must sit
   in clear negative space, point toward or visually connect to the main action, and never cover a face,
   caption, key-term pill or important prop. No random sticker clouds or repeated decorative clusters.
   Each custom_svg fragment is under 6000 characters and 80 SVG elements. Use only g, rect, circle, ellipse,
   line, path, polygon, polyline, text or tspan, with hex colors and no CSS, script, image, href, filters,
   gradients, URLs or animation. Coordinate space is viewBox="-200 -260 400 260", with object resting at y=0.
   Compose major props specifically for the scene; keep the overall composition readable and uncluttered.

CINEMATIC ILLUSTRATED STORY FRAMES — QUALITY BAR
- Think like a premium animated-documentary storyboard artist. Every shot is a detailed illustration
  with visible, story-specific action; it is not a static slideshow. Prioritize clear acting, purposeful prop
  movement and cinematic composition over decorative motion. Every scene must have a deliberate shot purpose:
  establish, reveal, confront, isolate, compare, escalate, release, or resolve.
- Vary shot scale across the story: environmental wide shots, medium two-shots, over-the-shoulder views,
  side profiles, top-down desk/table compositions, extreme close-ups of meaningful objects, and graphic
  full-frame explainers. Do not use the same shot scale for more than two consecutive scenes.
- Build every frame as a complete illustrated tableau with clear foreground, midground and background.
  Add perspective lines, overlapping architecture, practical light sources, cast shadows, surface texture,
  small structural details, equipment, signs, railings, vegetation, terrain and atmospheric depth where
  the location supports them. Use enough deliberate detail to make the world feel inhabited; avoid empty
  generic rooms and large blank areas. Important locations should be recognizable at a glance.
- Give characters specific business: gripping a steering wheel, hesitating at a doorway, pushing paperwork
  away, checking a clock, sitting at the edge of a bed, avoiding eye contact, putting a phone face-down,
  opening a bill, or making a deliberate choice. Match poses, gaze direction, hand action and body orientation
  to the exact narration. Do not substitute generic standing, walking or phone-holding.
- Make major props physically belong in the scene: on a desk, held correctly, resting on a shelf, attached
  to a wall, casting a shadow, or being handed between people. Draw contact points and supporting surfaces.
  Secondary stickers may float in deliberate negative space like editorial callouts, but should be anchored
  to the action with a small pointer, connector, motion trail or visual relationship—not scattered randomly.
- Use visual metaphors with restraint and clarity. When a psychological concept is abstract, turn it into a
  strong visual device (a shrinking room, a growing stack of unfinished tasks, a maze of choices, a bridge
  between intention and action, a visible habit loop). Keep the metaphor readable in one glance and consistent
  with the emotional tone.
- Use lighting as storytelling: warm practical pools for safety, cold window light for isolation, hard side
  light for tension, dawn light for a turning point. Show the source of the light in the custom background.
- Transitions should connect ideas: match-cut related shapes/objects, reveal a new environment through a
  doorway, use split-screen for genuine contrast, or use a camera push/pull to mark a realization. Do not select
  transitions randomly.
- Every new frame must change the visual information: change the event, camera angle, shot scale, depth layers,
  actor blocking, environment layout, weather, time of day, or focal object. Never satisfy a new scene by
  recoloring the same background. Maintain continuity of characters, clothing, important objects and geography
  across adjacent frames when the story remains in the same place.
- Keep faces, hands, props and labels readable at 1920x1080. Use fewer, larger visual elements rather than
  many tiny decorative details. Never let captions or key terms cover a face or important action.

ILLUSTRATED EXPLAINER GRAPHICS (IMPORTANT FOR WISE-LAB)
- Do not make every scene a character standing in a background. Across a typical 2-5 minute story, include 2-4 purposeful visual-explainer moments when the narration contains a process, contrast, repeated behaviour, consequence, decision, or measurable change. Use fewer for a short story; never force graphics into a purely emotional beat.
- Prefer a bold, readable vector diagram integrated into the scene: cause -> effect flow, habit/feedback loop, before-vs-after comparison, decision tree, 3-step framework, timeline, progress path, or a simple bar/line chart.
- Build these as original custom_svg props; do not use registered assets or prop library elements. Use simple flat 2D comic/editorial design, large icons, clear arrows, generous spacing, and only a few short labels. Keep all text large enough to read at 1920x1080 and avoid the character/caption safe zones. The graphic should occupy a deliberate side panel or full-frame explainer composition, not float randomly over the actor.
- Example visual for burnout: "always available" -> "no recovery" -> "fatigue"; then a separate 3-step recovery path: "stop time" -> "real break" -> "protected day". Use icons such as laptop, clock, battery, calendar and brain. For a habit story, show a circular trigger -> action -> reward loop. For a decision story, show a clear branching path.
- Charts must only use numerical values explicitly stated in the narration or supplied visual instructions. Never invent statistics, percentages, dates, or data points. If the story gives no numbers, use a qualitative diagram or timeline with honest labels instead of a fake quantitative chart.
- Vary the visual grammar: do not repeat the same infographic layout in adjacent scenes. Alternate between cinematic character scenes, close-up object scenes, and diagram/explainer scenes. The diagram must explain the exact narration being spoken at that moment.
- Keep each SVG fragment under 6000 characters and 80 SVG elements as specified below. Never put dense paragraphs inside diagrams.
- JSON MUST be syntactically valid. Inside SVG strings, use SINGLE quotes for every SVG attribute (never raw double quotes), so the JSON string remains valid. Escape any double quote that is genuinely needed inside a JSON string.
- Scene count follows the animated shot rhythm: aim for approximately TOTAL/4.5 scenes, with a practical
  range of 4-5 seconds per shot, while respecting narration segment boundaries. For a 40-second video,
  target about 8-10 carefully composed scenes, not 20 near-duplicate cuts. Preserve meaningful story beats.
  Each scene must contain at least three timed motion/action changes spread across its duration; do not hold
  a static illustration. Each background should use roughly 20-30 purposeful SVG elements arranged in
  foreground, midground and background layers. Avoid empty walls made from a few rectangles, repeated window
  grids, and abstract box-only rooms. Include perspective, architectural edges, believable furniture
  construction, material details, cast shadows and practical light sources. Use 2200-3200 characters for
  background_svg when the scene needs that detail, always below the 6000-character and 80-element hard limits.
  Each important custom prop should use roughly 6-12 purposeful elements with silhouette, construction,
  highlights, shadows and contact points; target 900-1800 characters where needed. Detail must clarify the
  story beat, not become decoration. Do not compress illustrations into icon-like symbols merely to minimize
  output size.

  POSE VOCABULARY IS STRICT — use ONLY these renderer-supported pose names:
  stand, sit, type, think, worry, sad, smile, surprised, confident, point, embarrassed, shrug, phone,
  hands_up, sleep, cook, walk, wave, talk, gesture. Combine supported poses with '+' when needed
  (examples: sit+type, sit+think, phone+talk). Do not invent action labels such as reach, hold, slump,
  rub_face, listen, shock, nod, write, check_phone, phone_buzz, read, tap, talk_phone, laugh, pause,
  type_confident or look_up. Unsupported labels are replaced with stand and destroy acting.
  Use supported poses plus keyframed actor x/prop movement to express the event.

TECHNICAL RULES
- Output ONE JSON object, no markdown, no commentary.
- Scenes must follow the SEGMENT TIMINGS exactly: start/end are absolute seconds and must sit on segment
  boundaries. Scenes are contiguous from 0 to TOTAL. Group short segments, never split mid-segment.
- Every time inside a scene (poses, show, keyframes, terms, camera keys) is scene-local seconds (0 = scene start).
- World coordinates: x centred on 0 (keep people within -380..380 so 9:16 also works), y: floor=720, top=0.
  A standing person is ~390 tall (head near y=330). Bubbles/terms go above heads (y 120-300).
- Any numeric prop param may be constant or keyframes [[t,value],[t,value]].
- Actors: {"id","look","x","y":720,"flip":1|-1,"view":"front|three_quarter|side|back","poses":[[t,"pose",blend_seconds?],...],"hold"?}. Use view="side" for walking profiles, sitting/reading in profile, looking at a phone from the side, and entering/leaving; use "three_quarter" for angled conversation/reaction and "back" for looking away. Do not reuse front view for every scene. Keep the same look and view consistent within a continuous action. x may be keyframes
  (e.g. walking in: [[0,-500],[3,-100]] with pose 'walk' until arrival then 'stand'). flip=-1 faces left.
- Scene: {"id","start","end","text","background":"custom","background_svg":"<vector fragment>","mood","actors":[],"props":[{"type":"custom_svg","svg":"<vector fragment>","x","y","scale","show"?,"z"?}],
  "terms":[{"text","at","until","pos":"top|upper|mid","color"?,"sub"?}],"camera":{"preset"},"transition":{"type","duration"}}
- Split screen: omit actors/props at top level and give "split":{"a":{...child scene...,"label"},"b":{...}}.
- A "portrait":{...} object inside an actor/prop overrides fields in 9:16.

EXAMPLE (abridged)
{"scenes":[{"id":"s1","start":0,"end":4.2,"text":"...","background":"custom","background_svg":"<rect x='-1000' y='0' width='2000' height='1050' fill='#26364A'/><rect x='-900' y='100' width='500' height='500' fill='#526B7A'/>","mood":"dusk",
 "actors":[{"id":"leo","look":"leo","x":0,"y":720,"poses":[[0,"stand"],[0.8,"worry",0.6]]}],
 "props":[{"type":"custom_svg","svg":"<g><rect x='-180' y='-150' width='360' height='150' rx='18' fill='#E7B85C'/><circle cx='0' cy='-75' r='42' fill='#26364A'/><path d='M-110 -28 H110' stroke='#26364A' stroke-width='10'/></g>","x":360,"y":700,"scale":1.1,"show":[0.5,4.0]}],
 "terms":[{"text":"Spotlight Effect","at":1.5,"until":4,"pos":"top"}],
 "camera":{"preset":"push_in"},"transition":{"type":"iris","duration":0.5}}]}
"""


class LLMError(RuntimeError):
    pass


class OpenRouterLLM:
    """OpenRouter OpenAI-compatible chat-completions client. Needs OPENROUTER_API_KEY."""
    def __init__(self, api_key=None, model=None, temperature=0.5, timeout=180):
        self.key = api_key or os.environ.get("OPENROUTER_API_KEY")
        self.model = model or os.environ.get("OPENROUTER_MODEL", "google/gemma-4-31b-it:free")
        fallback_raw = os.environ.get("OPENROUTER_FALLBACK_MODELS", "openrouter/free")
        self.fallback_models = [item.strip() for item in fallback_raw.split(",") if item.strip() and item.strip() != self.model]
        self.temperature, self.timeout = temperature, timeout
        if not self.key:
            raise LLMError("set OPENROUTER_API_KEY to use the OpenRouter brain")

    def __call__(self, system, user):
        url = os.environ.get("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1/chat/completions")
        try:
            max_tokens = max(8192, int(os.environ.get("OPENROUTER_MAX_TOKENS", "32768")))
        except (TypeError, ValueError):
            max_tokens = 32768
        body = {
            # OpenRouter's model-level failover routes around a model-wide outage
            # or shared-pool 429. Keep fallback targets configurable and free by default.
            "models": [self.model] + self.fallback_models,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "temperature": self.temperature,
            # Scene plans are large JSON documents. ERNIE's free route supports a
            # much larger completion than the old 8k cap; disable hidden reasoning
            # so the budget is spent on the renderable plan itself.
            "max_tokens": max_tokens,
            "reasoning": {"enabled": False},
        }
        headers = {
            "Content-Type": "application/json",
            "Authorization": "Bearer " + self.key,
            "HTTP-Referer": "https://github.com/temporary-coderr/engine_claude",
            "X-Title": "WISE-LAB Video Engine",
        }
        req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"), headers=headers)
        data = None
        for attempt in range(4):
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as response:
                    data = json.load(response)
                break
            except urllib.error.HTTPError as e:
                detail = e.read().decode("utf-8", "replace")[:3000]
                if e.code == 429 and attempt < 3:
                    # Free OpenRouter routes can be temporarily throttled by a shared
                    # upstream pool. Respect Retry-After when present; otherwise back off.
                    retry_after = e.headers.get("Retry-After")
                    try:
                        delay = min(60.0, max(1.0, float(retry_after))) if retry_after else (5.0, 15.0, 30.0)[attempt]
                    except (TypeError, ValueError):
                        delay = (5.0, 15.0, 30.0)[attempt]
                    time.sleep(delay)
                    continue
                raise LLMError("OpenRouter HTTP %s: %s" % (e.code, detail))
            except Exception as e:
                raise LLMError("OpenRouter request failed: %s" % type(e).__name__)
        if data is None:
            raise LLMError("OpenRouter request exhausted retry attempts after repeated HTTP 429 rate limits")
        try:
            message = data["choices"][0].get("message") or {}
            content = message.get("content")
            if isinstance(content, list):
                content = "".join(
                    part.get("text", "") for part in content
                    if isinstance(part, dict) and part.get("type") in ("text", "output_text")
                )
            finish_reason = data["choices"][0].get("finish_reason")
            if finish_reason == "length":
                usage = data.get("usage") or {}
                raise LLMError(
                    "OpenRouter output was truncated at max_tokens=%s (finish_reason=length, usage=%s); "
                    "increase OPENROUTER_MAX_TOKENS or shorten the scene plan"
                    % (os.environ.get("OPENROUTER_MAX_TOKENS", "32768"), usage)
                )
            if isinstance(content, str) and content.strip():
                return content
            raise LLMError(
                "OpenRouter returned no usable text (finish_reason=%r, response_keys=%s)"
                % (finish_reason, sorted(data.keys()))
            )
        except (KeyError, IndexError, TypeError):
            raise LLMError("OpenRouter response missing choices/message structure (keys=%s)" % sorted(data.keys()))


class GeminiLLM:
    """Minimal Gemini REST client (stdlib only). Needs GEMINI_API_KEY; model via GEMINI_MODEL."""

    def __init__(self, api_key=None, model=None, temperature=0.5, timeout=180):
        self.key = api_key or os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
        self.model = model or os.environ.get("GEMINI_MODEL", "gemini-3.8-flash")
        self.temperature, self.timeout = temperature, timeout
        if not self.key:
            raise LLMError("set GEMINI_API_KEY (or pass api_key) to use the Gemini brain")

    def __call__(self, system, user):
        url = "https://generativelanguage.googleapis.com/v1beta/models/%s:generateContent" % self.model
        body = {"systemInstruction": {"parts": [{"text": system}]},
                "contents": [{"role": "user", "parts": [{"text": user}]}],
                "generationConfig": {"temperature": self.temperature, "responseMimeType": "application/json"}}
        req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"),
                                     headers={"Content-Type": "application/json", "x-goog-api-key": self.key})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                data = json.load(r)
        except urllib.error.HTTPError as e:
            raise LLMError("Gemini HTTP %s: %s" % (e.code, e.read().decode("utf-8", "replace")[:300]))
        except Exception as e:  # network, timeout, bad JSON
            raise LLMError("Gemini request failed: %s" % type(e).__name__)
        try:
            return "".join(p.get("text", "") for p in data["candidates"][0]["content"]["parts"])
        except (KeyError, IndexError, TypeError):
            raise LLMError("Gemini returned no text (blocked or empty response)")



class GroqLLM:
    """Groq OpenAI-compatible chat-completions client. Needs GROQ_API_KEY."""
    def __init__(self, api_key=None, model=None, temperature=0.5, timeout=180):
        self.key = api_key or os.environ.get("GROQ_API_KEY")
        self.model = model or os.environ.get("GROQ_MODEL", "openai/gpt-oss-120b")
        self.temperature, self.timeout = temperature, timeout
        if not self.key:
            raise LLMError("set GROQ_API_KEY to use the Groq brain")

    def __call__(self, system, user):
        url = os.environ.get("GROQ_BASE_URL", "https://api.groq.com/openai/v1/chat/completions")
        # Keep the completion budget below Groq's common free-tier TPM ceiling.
        # GPT-OSS can spend a large share of its completion budget on reasoning. Keep
        # reasoning low and exclude it from the returned payload. The prompt requests
        # one JSON object; extract_json() validates and extracts it without JSON mode.
        # Groq's reasoning-model guidance also recommends putting instructions in the
        # user message instead of relying on a system role.
        body = {
            "model": self.model,
            "messages": [{"role": "user", "content": system + "\n\n" + user}],
            "temperature": self.temperature,
            "max_completion_tokens": 4096,
            "reasoning_effort": "low",
            "include_reasoning": False,
        }
        headers = {"Content-Type": "application/json", "Authorization": "Bearer " + self.key, "User-Agent": "WISE-LAB-VideoEngine/1.0"}
        last_empty = None
        for attempt in range(3):
            req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"), headers=headers)
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as response:
                    data = json.load(response)
            except urllib.error.HTTPError as e:
                detail = e.read().decode("utf-8", "replace")[:3000]
                retry_after = e.headers.get("Retry-After")
                limits = "rate_headers=%s" % {k: e.headers.get(k) for k in (
                    "x-ratelimit-limit-requests", "x-ratelimit-remaining-requests",
                    "x-ratelimit-reset-requests", "x-ratelimit-limit-tokens",
                    "x-ratelimit-remaining-tokens", "x-ratelimit-reset-tokens")}
                # Only retry a 429 when Groq explicitly provides a short reset delay.
                if e.code == 429 and retry_after:
                    try:
                        delay = float(retry_after)
                    except ValueError:
                        delay = 999999.0
                    if attempt < 2 and 0 < delay <= 90:
                        time.sleep(delay + 1.0)
                        continue
                # Briefly retry transient service errors, never auth/validation/quota errors.
                if e.code in (500, 502, 503, 504) and attempt < 2:
                    time.sleep(2 ** (attempt + 1))
                    continue
                raise LLMError("Groq HTTP %s: %s; %s; retry_after=%s" % (e.code, detail, limits, retry_after))
            except Exception as e:
                raise LLMError("Groq request failed: %s" % type(e).__name__)

            try:
                choice = data["choices"][0]
                message = choice.get("message") or {}
                content = message.get("content")
                if isinstance(content, list):
                    content = "".join(
                        part.get("text", "") for part in content
                        if isinstance(part, dict) and part.get("type") in ("text", "output_text")
                    )
                if isinstance(content, str) and content.strip():
                    return content
                finish = choice.get("finish_reason")
                usage = data.get("usage") or {}
                last_empty = (
                    "Groq completion has no usable content "
                    "(finish_reason=%r, reasoning_present=%s, usage=%s, response_keys=%s)"
                    % (finish, bool(message.get("reasoning")), usage, sorted(data.keys()))
                )
            except (KeyError, IndexError, TypeError):
                last_empty = "Groq response missing choices/message structure (top_level_keys=%s)" % sorted(data.keys())

            # Empty completions are transient on some reasoning-model responses.
            # Retry once/twice before allowing Brain.plan() to use the rules fallback.
            if attempt < 2:
                time.sleep(1.5 * (attempt + 1))

        raise LLMError(last_empty or "Groq request exhausted retry attempts")


def extract_json(raw):
    s = raw.strip()
    s = re.sub(r"^```(?:json)?\s*|\s*```$", "", s)
    a, b = s.find("{"), s.rfind("}")
    if a < 0 or b <= a:
        raise ValueError("no JSON object found in model output")
    try:
        return json.loads(s[a:b + 1])
    except json.JSONDecodeError as e:
        left, right = max(0, e.pos - 100), min(len(s), e.pos + 100)
        excerpt = s[left:right].replace("\\n", " ")
        raise ValueError("invalid JSON: %s; around character %d: %r" % (e, e.pos, excerpt))


# ------------------------------------------------------------------ repair
def _num(v, default):
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else default


def _keys_ok(v):
    return isinstance(v, list) and v and all(isinstance(k, list) and len(k) >= 2 and isinstance(k[0], (int, float)) for k in v)


COLOR_KEYS = {"color", "tint", "glow", "leaf", "leaf2", "icon_color", "accent"}


def _clean_colors(value, warns, sid):
    """Drop malformed model-supplied colors so renderer defaults are used safely."""
    if isinstance(value, dict):
        for key, item in list(value.items()):
            if key.lower() in COLOR_KEYS and isinstance(item, str):
                if not re.fullmatch(r"#[0-9a-fA-F]{6}", item.strip()):
                    warns.append("%s: invalid %s color %r -> renderer default" % (sid, key, item))
                    value.pop(key, None)
                continue
            _clean_colors(item, warns, sid)
    elif isinstance(value, list):
        for item in value:
            _clean_colors(item, warns, sid)


def _repair_scene(sc, d, warns, top=True):
    sid = sc.get("id", "?")
    _clean_colors(sc, warns, sid)
    bg_aliases = {"apartment": "bedroom", "home": "bedroom", "bus_stop": "street", "bus stop": "street"}
    if sc.get("background") in bg_aliases:
        sc["background"] = bg_aliases[sc["background"]]
    if sc.get("background") == "custom":
        from .asset_library import sanitize_custom_svg
        try:
            sc["background_svg"] = sanitize_custom_svg(sc.get("background_svg", ""))
        except ValueError as exc:
            # A malformed AI background must not abort the entire film. Keep the
            # story moving with the closest deterministic, fully rendered location.
            # Valid custom props remain available, so only the failed environment
            # is replaced; the scene timing, actors, actions and narration are kept.
            story = str(sc.get("text", "")).lower()
            if re.search(r"\b(kitchen|cook|cooking|dinner|meal|food|eat|eating|stove|plate)\b", story):
                fallback = "kitchen"
            elif re.search(r"\b(office|work|designer|design|laptop|computer|desk|client|meeting)\b", story):
                fallback = "office"
            elif re.search(r"\b(park|garden|outside|street|sidewalk|walk|walking)\b", story):
                fallback = "park" if re.search(r"\b(park|garden)\b", story) else "street"
            elif re.search(r"\b(class|school|teacher|student|classroom)\b", story):
                fallback = "classroom"
            else:
                fallback = "bedroom"
            sc["background"] = fallback
            sc.pop("background_svg", None)
            warns.append("%s: invalid AI background (%s); used story-matched %s environment" %
                         (sid, exc, fallback))
    elif sc.get("background") not in BACKGROUNDS and not sc.get("split"):
        raise ValueError("%s: unknown background %r; use a valid custom SVG background" % (sid, sc.get("background")))
    sc.setdefault("background", "abstract")
    if sc.get("mood") not in MOODS:
        sc["mood"] = "day"
    cam = sc.get("camera")
    if not isinstance(cam, dict) or cam.get("preset") not in CAMERAS and "keys" not in cam:
        sc["camera"] = {"preset": "push_in"}
    tr = sc.get("transition")
    if not isinstance(tr, dict) or tr.get("type") not in TRANSITIONS:
        tr = {"type": "fade", "duration": 0.5}
    tr["duration"] = min(1.0, max(0.15, _num(tr.get("duration"), 0.5)))
    sc["transition"] = tr
    acts = []
    for a in sc.get("actors") or []:
        if not isinstance(a, dict):
            continue
        a.setdefault("id", "protagonist")
        if a.get("look") not in LOOKS:
            a["look"] = "leo"
        a["y"] = a["y"] if isinstance(a.get("y"), (int, float)) or _keys_ok(a.get("y")) else 720
        if not (isinstance(a.get("x"), (int, float)) or _keys_ok(a.get("x"))):
            a["x"] = 0
        if a.get("hold") not in HOLD:
            a.pop("hold", None)
        keys = []
        for k in a.get("poses") or [[0, "stand"]]:
            try:
                spec = k[1]
                if isinstance(spec, str) and "talk" in spec.split("+"):
                    spec = "+".join(p for p in spec.split("+") if p != "talk") or "stand"
                pose_dict(spec, 0.0)
                keys.append([min(max(_num(k[0], 0.0), 0.0), d), spec] + ([max(0.05, _num(k[2], 0.5))] if len(k) > 2 else []))
            except Exception:
                warns.append("%s: bad pose %r -> stand" % (sid, k))
                keys.append([min(max(_num(k[0] if k else 0, 0.0), 0.0), d), "stand"])
        keys.sort(key=lambda k: k[0])
        if keys[0][0] > 0:
            keys.insert(0, [0.0, "stand"])
        a["poses"] = keys
        acts.append(a)
    sc["actors"] = acts
    props = []
    for p in sc.get("props") or []:
        if not isinstance(p, dict):
            continue
        if isinstance(p.get("params"), dict):
            p.update(p.pop("params"))
        if p.get("type") not in PROPS:
            warns.append("%s: dropped unknown prop %r" % (sid, p.get("type")))
            continue
        if sc.get("background") == "custom" and p.get("type") != "custom_svg":
            warns.append("%s: removed library prop %r; custom scenes must use AI-drawn SVG objects" % (sid, p.get("type")))
            continue
        if p.get("type") == "custom_svg":
            from .asset_library import sanitize_custom_svg
            try:
                p["svg"] = sanitize_custom_svg(p.get("svg", ""))
            except ValueError as exc:
                warns.append("%s: dropped invalid custom SVG (%s)" % (sid, exc))
                continue
        if p.get("type") == "asset":
            from .asset_library import ASSET_CATALOG
            if p.get("asset_id") not in ASSET_CATALOG:
                warns.append("%s: dropped unknown asset_id %r" % (sid, p.get("asset_id")))
                continue
        if "show" in p:
            sh = p["show"]
            if isinstance(sh, list) and sh:
                a0 = min(max(_num(sh[0], 0.0), 0.0), d)
                b0 = None if len(sh) < 2 or sh[1] is None else min(max(_num(sh[1], d), a0), d)
                p["show"] = [a0, b0]
            else:
                p.pop("show")
        props.append(p)
    sc["props"] = props
    terms = []
    for t in (sc.get("terms") or [])[:2]:
        if isinstance(t, dict) and t.get("text"):
            at = min(max(_num(t.get("at"), 0.5), 0.0), max(0.0, d - 0.4))
            terms.append(dict(t, text=str(t["text"])[:40], at=at, until=min(d, max(at + 0.8, _num(t.get("until"), at + 2.5)))))
    sc["terms"] = terms
    if sc.get("split"):
        sp = sc["split"]
        if not (isinstance(sp, dict) and "a" in sp and "b" in sp):
            sc.pop("split")
            warns.append("%s: malformed split removed" % sid)
        else:
            sc["split"] = {k: _repair_scene(dict(sp[k], id=sid + k), d, warns, False) for k in ("a", "b")}
            sc.pop("actors", None), sc.pop("props", None)
            sc["actors"], sc["props"] = [], []
    return sc


def _enforce_motion_semantics(scene, warns):
    """Prevent the model from using a generic walk cycle when the narration is not about movement."""
    movement = re.compile(r"\b(walk(?:ed|ing)?|run(?:ning)?|enter(?:ed|ing)?|leave|left|approach(?:ed|ing)?|cross(?:ed|ing)?|commut(?:e|ed|ing)|travel(?:ed|ling)?|drive|drove|driving|ride|rode|riding|rush(?:ed|ing)?|stroll(?:ed|ing)?)\b", re.I)
    text = scene.get("text", "")
    if movement.search(text):
        return
    changed = False
    for actor in scene.get("actors") or []:
        poses = actor.get("poses") or []
        for key in poses:
            if len(key) > 1 and isinstance(key[1], str) and key[1].split(":")[0] == "walk":
                key[1] = "think" if re.search(r"\b(think|thought|wonder|consider|realiz|believ|mind)\b", text, re.I) else "stand"
                changed = True
    if changed:
        warns.append("%s: removed generic walking; narration does not describe movement" % scene.get("id", "?"))


def _layout_scene_elements(scene, warns):
    """Deterministically keep floating stickers/assets clear of title text and actor silhouettes."""
    if scene.get("split"):
        for child in (scene.get("split") or {}).values():
            if isinstance(child, dict):
                _layout_scene_elements(child, warns)
        return

    actors = scene.get("actors") or []
    actor_x = []
    for actor in actors:
        x = actor.get("x", 0)
        if _keys_ok(x):
            actor_x.extend(_num(k[1], 0.0) for k in x)
        else:
            actor_x.append(_num(x, 0.0))
    if not actor_x:
        return

    has_top_terms = any(
        isinstance(term, dict) and term.get("text") and term.get("pos", "top") in ("top", "upper")
        for term in (scene.get("terms") or [])
    )
    moved = []
    for prop in scene.get("props") or []:
        kind = prop.get("type")
        # These are standalone visual callouts, not furniture or actor-support props.
        if kind not in ("asset", "icon_badge", "thought_bubble", "compare_orbs",
                        "anxiety_knot", "chain", "custom_svg", "ripple"):
            continue

        y = prop.get("y", 720)
        if isinstance(y, (int, float)) and has_top_terms and y < 360:
            prop["y"] = 370
            warns.append("%s: moved %s below the title safe band" % (scene.get("id", "?"), kind))
            y = 370

        x = prop.get("x", 0)
        if _keys_ok(x):
            prop_values = [_num(k[1], 0.0) for k in x]
            prop_center = sum(prop_values) / len(prop_values)
        elif isinstance(x, (int, float)):
            prop_center = float(x)
        else:
            continue

        scale = _num(prop.get("scale"), 1.0)
        half_width = (125.0 if kind == "asset" else
                      145.0 if kind in ("compare_orbs", "thought_bubble", "custom_svg") else
                      100.0) * max(0.6, min(1.6, scale))
        actor_left, actor_right = min(actor_x) - 150.0, max(actor_x) + 150.0
        safe_left = actor_left - half_width - 50.0
        safe_right = actor_right + half_width + 50.0
        if safe_left <= prop_center <= safe_right:
            candidates = [max(-850.0, safe_left), min(850.0, safe_right)]
            candidates = [v for v in candidates if abs(v - prop_center) > 1.0]
            if candidates:
                new_center = min(candidates, key=lambda v: abs(v - prop_center))
                delta = new_center - prop_center
                if _keys_ok(x):
                    prop["x"] = [[k[0], _num(k[1], 0.0) + delta] + list(k[2:]) for k in x]
                else:
                    prop["x"] = new_center
                warns.append("%s: shifted %s away from actor silhouette" % (scene.get("id", "?"), kind))
        moved.append(prop)


def repair_plan(plan, segs, fmt="16:9", fps=30, tol=0.75):
    """Make an LLM plan safe: snap to narration boundaries, close gaps, clamp, drop unknowns. -> (plan, warnings)."""
    warns = []
    if not isinstance(plan, dict) or not isinstance(plan.get("scenes"), list) or not plan["scenes"]:
        raise ValueError("plan must be an object with a non-empty 'scenes' list")
    plan = copy.deepcopy(plan)
    total = segs[-1]["end"]
    bounds = sorted({s["start"] for s in segs} | {total})
    snap = lambda x: min(bounds, key=lambda b: abs(b - x)) if min(abs(b - x) for b in bounds) <= tol else x
    scenes = sorted([s for s in plan["scenes"] if isinstance(s, dict)], key=lambda s: _num(s.get("start"), 0.0))
    for s in scenes:
        s["start"] = snap(_num(s.get("start"), 0.0))
    scenes[0]["start"] = 0.0
    out = []
    for s in scenes:
        if out and s["start"] - out[-1]["start"] < 0.3:
            warns.append("merged too-short scene %s" % s.get("id"))
            continue
        out.append(s)
    for i, s in enumerate(out):
        s["end"] = out[i + 1]["start"] if i + 1 < len(out) else total
        s.setdefault("id", "s%d" % (i + 1))
        s["id"] = "s%d" % (i + 1) if not re.match(r"^[A-Za-z0-9_\-]+$", str(s["id"])) else s["id"]
        _repair_scene(s, s["end"] - s["start"], warns)
        _layout_scene_elements(s, warns)
        _enforce_motion_semantics(s, warns)
    bgs = [s["background"] for s in out if not s.get("split")]
    for i in range(2, len(bgs)):
        if bgs[i] == bgs[i - 1] == bgs[i - 2]:
            warns.append("variety: 3 consecutive '%s' scenes" % bgs[i])
    plan.update(scenes=out, format=fmt, fps=fps, duration=total, cues=segs)
    return plan, warns


def check_plan(plan, samples=24):
    """Really render sampled frames (incl. transition midpoints) and validate them. Returns list of problems."""
    try:
        pr = Project(copy.deepcopy(plan))
        times = {pr.duration * i / max(1, samples - 1) for i in range(samples)}
        for a, b in zip(pr.scenes, pr.scenes[1:]):
            times.update({a.end, a.end - 0.1, (a.start + a.end) / 2})
        times.add((pr.scenes[0].start + pr.scenes[0].end) / 2)
        for t in sorted(x for x in times if 0 <= x <= pr.duration):
            validate_svg(pr.svg_at(t))
        return []
    except Exception as e:
        return ["%s: %s" % (type(e).__name__, str(e)[:400])]


def _enforce_story_actions(plan):
    """Add concrete visuals for critical narrated events that an LLM plan omitted."""
    cues = plan.get("cues") or []
    for sc in plan.get("scenes") or []:
        start, end = sc.get("start", 0), sc.get("end", 0)
        cue_text = " ".join(c.get("text", "") for c in cues
                            if c.get("start", 0) < end and c.get("end", 0) > start)
        low = (str(sc.get("text", "")) + " " + cue_text).lower()
        actors, props = sc.setdefault("actors", []), sc.setdefault("props", [])
        if re.search(r"\b(doctor|physician|medical appointment)\b", low):
            # Canonicalize the consultation as exactly two seated people. This also
            # corrects ERNIE actors that were already present but stacked or off-frame.
            protagonist = next((a for a in actors if a.get("id") not in ("doctor",) and a.get("look") != "doctor"), None)
            doctor = next((a for a in actors if a.get("id") == "doctor" or a.get("look") == "doctor"), None)
            if protagonist is None:
                # Keep legacy story identities when the narration names them;
                # Ryan gets his dedicated rig in this story.
                if re.search(r"\bsara\b", low):
                    protagonist = {"id": "sara", "look": "ava"}
                else:
                    protagonist = {"id": "ryan", "look": "ryan"}
            elif re.search(r"\bryan\b", low) or re.search(r"\bryan\b", " ".join(c.get("text", "") for c in cues)):
                protagonist.update({"id": "ryan", "look": "ryan"})
            if doctor is None:
                doctor = {"id": "doctor", "look": "doctor"}
            protagonist.update({"x": -235, "y": 720, "scale": 0.88,
                                "poses": [[0, "sit+think"], [0.8, "worry", 0.4]]})
            doctor.update({"id": "doctor", "look": "doctor", "x": 235, "y": 720, "scale": 0.88,
                           "poses": [[0, "sit+think"], [0.8, "think", 0.4]]})
            actors[:] = [protagonist, doctor]
            chairs = [p for p in props if p.get("type") == "chair"]
            for x, chair_prop in zip((-235, 235), chairs):
                chair_prop.update({"x": x, "y": 720, "z": 28})
            while len(chairs) < 2:
                x = (-235, 235)[len(chairs)]
                chair_prop = {"type": "chair", "x": x, "y": 720, "z": 28}
                props.append(chair_prop)
                chairs.append(chair_prop)
            sc["background"], sc["mood"] = "office", "cool"
        if re.search(r"\b(phone charges|phone charging|charges in the kitchen|charging in the kitchen)\b", low):
            sc["background"], sc["mood"] = "kitchen", "warm"
            if not any(p.get("type") == "phone_charger" for p in props):
                props.append({"type": "phone_charger", "x": 220, "y": 720, "show": [0, None]})

        # A vehicle mentioned as a bill/loan is a finance subject, not a road scene.
        car_finance = re.search(r"\b(car loan|auto loan|car payment|vehicle payment|car insurance|monthly payment on (?:his|her|the) car)\b", low)
        physical_travel = re.search(r"\b(drove|driving|drive to|road|highway|traffic|commut|travel|ride|riding)\b", low)
        if car_finance and not physical_travel:
            sc["background"] = "abstract"
            for actor in actors:
                poses = actor.get("poses") or []
                for pose in poses:
                    if len(pose) > 1 and isinstance(pose[1], str) and pose[1].split(":")[0] == "walk":
                        pose[1] = "stand+think"
            car = next((p for p in props if p.get("type") == "car"), None)
            if car is None:
                car = {"type": "car", "x": 300, "y": 850, "scale": 2.0, "show": [0, None]}
                props.append(car)
            else:
                car["scale"] = max(1.8, _num(car.get("scale"), 1.0))
                car.setdefault("x", 300)
                car.setdefault("y", 850)

        # Coffee as a purchase/drink is an object, not automatic proof of a cafe setting.
        coffee = re.search(r"\b(coffee|espresso|latte|cappuccino)\b", low)
        venue = re.search(r"\b(cafe|caf[eé]|coffee shop|coffeehouse|coffee bar|restaurant|diner|barista|waiter)\b", low)
        if coffee and not venue:
            finance_context = re.search(r"\b(spent|spending|cost|costs|price|budget|money|dollar|expense|expensive|saving|save)\b|\$", low)
            home_context = re.search(r"\b(home|kitchen|brew|brewed|made|making|morning routine)\b", low)
            if finance_context:
                sc["background"] = "abstract"
                props[:] = [p for p in props if p.get("type") != "cafe_table"]
            elif home_context and sc.get("background") == "cafe":
                sc["background"] = "kitchen"
                props[:] = [p for p in props if p.get("type") != "cafe_table"]
            elif sc.get("background") == "cafe":
                sc["background"] = "abstract"
                props[:] = [p for p in props if p.get("type") != "cafe_table"]
            if not any(p.get("type") == "asset" and p.get("asset_id") == "coffee_mug" for p in props):
                props.append({"type": "asset", "asset_id": "coffee_mug", "x": 350, "y": 720,
                              "scale": 0.72, "motion": "still"})
    return plan



def _enforce_story_stickers(plan):
    """Add a small, story-grounded vector sticker vocabulary to scenes that need it.

    Stickers are selected from narration cues, not randomly. Adjacent scenes avoid
    repeating the same illustration, and placement stays outside the actor silhouette.
    """
    rules = [
        (r"\b(software|software engineer|programmer|coding|code|debug|computer|laptop|keyboard|screen|monitor)\b", ["laptop", "desktop_monitor", "task_checklist"]),
        (r"\b(doctor|physician|clinic|hospital|medical|health|checkup)\b", ["stethoscope", "medical_cross", "thermometer"]),
        (r"\b(sister|brother|mother|father|family|friend|texted|message|call|called)\b", ["chat_bubbles", "message_notification", "phone_call"]),
        (r"\b(sleep|bed|insomnia|tired|rest|woke|wake|night|morning)\b", ["sleep_cycle", "clock", "sleep_mask"]),
        (r"\b(lunch|meal|food|eat|eating|breakfast|sandwich)\b", ["sandwich", "water_glass", "plate"]),
        (r"\b(stress|anxious|anxiety|overwhelmed|pressure|burnout|exhausted)\b", ["stress_cloud", "brain_network", "heart"]),
        (r"\b(focus|attention|distract|concentrat|notification|scroll|phone|app|social media)\b", ["smartphone", "focus_target", "message_notification"]),
        (r"\b(overthink|overthinking|ruminat|thought|worry|anxiety|anxious|fear|second[- ]guess)\b", ["thought_cloud", "anxiety_knot", "brain_network"]),
        (r"\b(boundar|say no|available|off the clock|personal time|protect.*time)\b", ["clock", "stopwatch", "progress_badge"]),
        (r"\b(plan|calendar|schedule|deadline|time|hour|stop time|weekly|day off)\b", ["desk_calendar", "stopwatch", "progress_badge"]),
        (r"\b(money|dollar|salary|pay|paid|saving|saved|spend|expense|budget|cost)\b", ["cash_stack", "receipt", "credit_card"]),
        (r"\b(idea|creative|solution|learn|understand|realiz|remember)\b", ["idea_bulb", "brain_network", "open_book"]),
        (r"\b(walk|run|running|exercise|gym|fitness|move|movement)\b", ["running_shoe", "stopwatch", "water_bottle"]),
        (r"\b(train|commute|bus|subway|station|drive|driving|travel)\b", ["train", "city_bus", "road_sign"]),
    ]
    previous = set()
    for scene_index, sc in enumerate(plan.get("scenes") or []):
        start, end = sc.get("start", 0), sc.get("end", 0)
        cue = " ".join(str(c.get("text", "")) for c in (plan.get("cues") or [])
                       if c.get("start", 0) < end and c.get("end", 0) > start)
        low = (str(sc.get("text", "")) + " " + cue).lower()
        matches = []
        for pattern, choices in rules:
            if re.search(pattern, low):
                matches.extend(choices)
        if not matches:
            previous = set()
            continue
        existing = [p for p in (sc.get("props") or [])
                    if p.get("type") == "asset" and p.get("asset_id")]
        used = {p.get("asset_id") for p in existing}
        # Keep any model-selected, relevant asset, then add up to two distinct stickers.
        # Count major custom props too, so sticker layers enrich rather than overcrowd.
        candidates = []
        for name in matches:
            if name not in used and name not in previous and name not in candidates:
                candidates.append(name)
        total_props = len(sc.get("props") or [])
        slots = max(0, min(2, 4 - total_props, 2 - len(existing)))
        if not slots:
            previous = used
            continue
        actors = sc.get("actors") or []
        actor_xs = [_num(a.get("x"), 0) for a in actors if isinstance(a.get("x"), (int, float))]
        # Put the sticker cluster on the opposite side of the lead actor.
        actor_center = sum(actor_xs) / len(actor_xs) if actor_xs else 0
        side = -1 if actor_center > 90 else (1 if actor_center < -90 else (1 if scene_index % 2 == 0 else -1))
        props = sc.setdefault("props", [])
        for i, name in enumerate(candidates[:slots]):
            conceptual = name in {"sleep_cycle", "stress_cloud", "brain_network", "focus_target",
                                  "idea_bulb", "habit_loop", "progress_badge"}
            # Large editorial callouts, staged apart from the actor and each
            # other. Keyframed scale/y create a real pop-in rather than a tiny
            # permanently floating icon.
            x = side * (470 if i == 0 else 690)
            y = 520 if i == 0 else 690
            props.append({"type": "asset", "asset_id": name,
                          "x": [[0, x + side * 24], [0.28, x]],
                          "y": [[0, y + 34], [0.32, y]],
                          "scale": [[0, 0.18], [0.28, 1.12 if i == 0 else 0.96]],
                          "motion": "float" if conceptual else "still",
                          "show": [0, None]})
            used.add(name)
        previous = used
    return plan

def _enforce_story_aware_blocking(plan):
    """Translate explicit story events into concrete, readable character blocking.

    In meeting/conversation scenes, the protagonist and counterpart occupy opposite
    sides of the frame, face one another, and interact across a visible table.
    This is deterministic so a model cannot silently turn a meeting into a bedroom.
    """
    warnings = []
    for sc in plan.get("scenes") or []:
        if sc.get("split"):
            continue
        start, end = _num(sc.get("start"), 0.0), _num(sc.get("end"), 0.0)
        cue = " ".join(str(item.get("text", "")) for item in (plan.get("cues") or [])
                       if _num(item.get("start"), 0.0) < end and _num(item.get("end"), 0.0) > start)
        text = (str(sc.get("text", "")) + " " + cue).lower()
        meeting = bool(re.search(
            r"\b(meeting|conference room|meeting room|boss|manager|colleague|coworker|"
            r"team meeting|after the meeting|during the meeting)\b", text))
        if not meeting:
            continue

        sc["background"] = "office"
        sc["mood"] = sc.get("mood") if sc.get("mood") in ("day", "cool", "warm") else "day"
        duration = max(0.5, end - start)
        existing = sc.get("actors") or []
        lead = next((a for a in existing if a.get("id") in ("leo", "david") or a.get("look") == "leo"), {})
        other = next((a for a in existing if a is not lead and
                      (a.get("id") in ("boss", "manager", "coworker", "sam") or
                       a.get("look") in ("sam", "coworker", "ben", "elder_man"))), {})
        david = dict(lead)
        david.update({
            "id": "leo", "look": "leo", "x": -340, "y": 720, "flip": 1,
            "view": "three_quarter", "auto_face": False, "scale": 0.92,
            "poses": [[0, "sit+think"], [min(0.7, duration * 0.22), "sit+think", 0.3]]
        })
        boss = dict(other)
        boss.update({
            "id": "boss", "look": boss.get("look", "sam"), "x": 340, "y": 720, "flip": -1,
            "view": "three_quarter", "auto_face": False, "scale": 0.92,
            "poses": [[0, "sit+gesture"], [min(0.8, duration * 0.3), "sit+gesture", 0.35]]
        })
        # Preserve a speaking/listening beat when the narration identifies it.
        if re.search(r"\b(boss|manager).{0,45}\b(said|asked|shouted|asked him)\b|\bwhy are you so quiet\b", text):
            boss["poses"] = [[0, "sit+gesture"], [min(0.8, duration * 0.28), "sit+gesture", 0.35]]
            david["poses"] = [[0, "sit+think"], [min(0.8, duration * 0.28), "sit+think", 0.35]]
        if re.search(r"\b(david|he).{0,35}\b(said|answered|replied|spoke)\b|\bwhy didn't you say\b", text):
            david["poses"] = [[0, "sit+think"], [min(0.7, duration * 0.22), "sit+gesture", 0.35]]
            boss["poses"] = [[0, "sit+think"], [min(0.7, duration * 0.22), "sit+surprised", 0.35]]

        sc["actors"] = [david, boss]
        # A visible tabletop occupies the gap between the two seated characters.
        table_svg = (
            "<g><path d='M-300 -160 L300 -160 L250 -105 L-250 -105 Z' fill='#9A7252'/>"
            "<path d='M-245 -105 L-230 0 L-205 0 L-215 -105 M215 -105 L205 0 L230 0 L245 -105' fill='#654936'/>"
            "<path d='M-285 -151 H285' stroke='#D5AE83' stroke-width='8'/>"
            "</g>"
        )
        props = [p for p in (sc.get("props") or [])
                 if p.get("type") not in ("workstation", "cafe_table", "chair")]
        if not any(p.get("type") == "custom_svg" and "M-300 -160" in p.get("svg", "") for p in props):
            props.append({"type": "custom_svg", "svg": table_svg, "x": 0, "y": 820,
                          "scale": 1.15, "z": 24})
        if re.search(r"\b(notebook|wrote|writing|notes)\b", text):
            props.append({"type": "asset", "asset_id": "open_book", "x": -80, "y": 620, "scale": 0.58})
        if re.search(r"\b(paper|page|document|idea|proposal|one page)\b", text):
            props.append({"type": "asset", "asset_id": "task_checklist", "x": 80, "y": 610, "scale": 0.58})
        sc["props"] = props[:6]
        sc["camera"] = {"preset": "push_in", "actor": "leo", "zoom": 1.06}
        warnings.append("%s: enforced office meeting blocking; two seated characters face across a table" %
                        sc.get("id", "scene"))
    return warnings


def _opening_story_text(plan):
    """Use the first few narration cues to understand the opening hook, not just the first sentence."""
    cues = plan.get("cues") or []
    return " ".join(str(c.get("text", "")) for c in cues[:5]).lower()


def _enforce_opening_hook(plan):
    """Replace unsupported stock openings with a visual grounded in the opening story beat."""
    scenes = plan.get("scenes") or []
    if not scenes:
        return []
    sc = min(scenes, key=lambda item: _num(item.get("start"), 0.0))
    opening = _opening_story_text(plan)
    warns = []

    # A city name is a location cue, not evidence for a road, taxi, bus or car.
    vehicle_named = bool(re.search(r"\b(car|taxi|cab|bus|truck|vehicle|driv(e|ing)|ride|traffic|road|crosswalk)\b", opening))
    if not vehicle_named:
        before = len(sc.get("props") or [])
        sc["props"] = [p for p in (sc.get("props") or [])
                       if p.get("type") not in ("car", "bus", "bus_stop")]
        if len(sc["props"]) != before:
            warns.append("opening: removed vehicle not supported by narration")

    # When the opening introduces a creator chasing fame, show the actual activity:
    # making/posting videos and checking the audience—not a generic city-road tableau.
    creator_hook = bool(re.search(
        r"\b(famous|fame|followers?|likes|social media|instagram|tiktok|posted videos?|posting videos?|post videos?|"
        r"make videos?|creator|influencer|views)\b", opening))
    if creator_hook:
        sc["background"], sc["mood"] = "bedroom", "dusk"
        sc["camera"] = {"preset": "focus", "actor": "leo", "zoom": 1.16}
        actors = sc.setdefault("actors", [])
        actor = next((a for a in actors if a.get("id") == "leo" or a.get("look") == "leo"), None)
        if actor is None:
            actor = {"id": "leo", "look": "leo"}
            actors.insert(0, actor)
        actor.update({
            "id": "leo", "look": "leo", "x": -170, "y": 720,
            "view": "side", "hold": "phone",
            "poses": [[0, "sit+phone"], [max(0.8, min(2.0, _num(sc.get("end"), 3.0) - _num(sc.get("start"), 0.0) - 0.7)), "sit+think", 0.5]]
        })
        # A desk and chair establish a believable creator setup; preserve only other
        # story-relevant props, not the unsupported vehicle/street decoration.
        props = [p for p in (sc.get("props") or [])
                 if p.get("type") not in ("car", "bus", "bus_stop", "tree", "bench")]
        if not any(p.get("type") == "workstation" for p in props):
            props.append({"type": "workstation", "x": 150, "y": 720, "z": 30})
        if not any(p.get("type") == "chair" for p in props):
            props.append({"type": "chair", "x": -170, "y": 720, "z": 28})
        sc["props"] = props
        warns.append("opening: redirected fame/social-media story to a creator-at-work scene")
    return warns


def _visual_signature(scene):
    """Describe the actual shot composition, not just its background."""
    actors = scene.get("actors") or []
    actor_sig = []
    for actor in actors:
        poses = actor.get("poses") or []
        pose_names = tuple(str(p[1]).split(":")[0] for p in poses[:2]
                           if isinstance(p, (list, tuple)) and len(p) > 1)
        x = actor.get("x", 0)
        if isinstance(x, (int, float)):
            x = int(round(x / 120.0) * 120)
        else:
            x = "moving"
        actor_sig.append((actor.get("id", ""), actor.get("look", ""),
                          actor.get("view", "front"), pose_names, x,
                          round(_num(actor.get("scale"), 1.0), 1)))
    props = tuple(sorted((p.get("type", ""), p.get("asset_id", ""),
                          int(round(_num(p.get("x"), 0) / 160.0)))
                         for p in (scene.get("props") or [])))
    camera = (scene.get("camera") or {}).get("preset", "hold")
    return (scene.get("background", ""), camera, tuple(actor_sig), props)


def _enforce_visual_diversity(plan):
    """Give the whole film varied shot grammar while preserving story continuity.

    Exact duplicate compositions are always changed. Three consecutive scenes in
    the same setting are also treated as a pacing problem: keep the location when
    the story stays there, but change the camera and actor blocking/view.
    """
    warns, seen = [], set()
    views = ("front", "three_quarter", "side", "back")
    cameras = list(dict.fromkeys(CAMERAS))
    previous_backgrounds = []
    previous_cameras = []
    previous_actor_actions = []

    for index, scene in enumerate(plan.get("scenes") or []):
        if scene.get("split"):
            previous_backgrounds.append("split")
            previous_cameras.append("split")
            previous_actor_actions.append(())
            continue

        background = scene.get("background", "abstract")
        sig = _visual_signature(scene)
        camera = scene.setdefault("camera", {})
        current_camera = camera.get("preset", "hold")
        actors = scene.get("actors") or []
        actions = tuple(
            (str((a.get("poses") or [[0, "stand"]])[0][1]).split(":")[0],
             a.get("view", "front"))
            for a in actors
        )
        repeated_signature = sig in seen
        long_same_location = len(previous_backgrounds) >= 2 and previous_backgrounds[-1] == background and previous_backgrounds[-2] == background
        same_camera_run = len(previous_cameras) >= 2 and previous_cameras[-1] == current_camera and previous_cameras[-2] == current_camera
        camera_recently_overused = previous_cameras.count(current_camera) >= 2
        same_action = bool(actions) and actions == (previous_actor_actions[-1] if previous_actor_actions else None)

        # A camera preset is a visual grammar choice, not a default. Do not let
        # one push-in dominate a whole short film just because poses differ.
        if repeated_signature or long_same_location or same_camera_run or camera_recently_overused or (same_action and current_camera == "push_in"):
            candidates = [name for name in cameras if name != current_camera]
            if previous_cameras:
                candidates = [name for name in candidates if name != previous_cameras[-1]] or candidates
            if candidates:
                camera["preset"] = candidates[index % len(candidates)]
            for actor_index, actor in enumerate(actors):
                old_view = actor.get("view", "front")
                if old_view not in views:
                    old_view = "front"
                actor["view"] = views[(views.index(old_view) + 1 + actor_index) % len(views)]
            new_sig = _visual_signature(scene)
            # If a camera/view change still leaves a duplicate (e.g. a graphic-only
            # scene), use a different supported camera preset as a final safeguard.
            if new_sig in seen and cameras:
                camera["preset"] = cameras[(index + 1) % len(cameras)]
            warns.append("%s: diversified repeated setting/composition with a new camera angle" %
                         scene.get("id", "scene"))

        seen.add(_visual_signature(scene))
        previous_backgrounds.append(background)
        previous_cameras.append((scene.get("camera") or {}).get("preset", "hold"))
        previous_actor_actions.append(tuple(
            (str((a.get("poses") or [[0, "stand"]])[0][1]).split(":")[0],
             a.get("view", "front")) for a in actors
        ))
    return warns

def _user_prompt(segs, fmt, hint, errors, prev, opening=True):
    lines = ["FORMAT: %s" % fmt, "TOTAL: %.2f seconds" % segs[-1]["end"], "SEGMENT TIMINGS (immutable):"]
    lines += ["[%d] %.2f-%.2f | %s" % (i, s["start"], s["end"], s["text"]) for i, s in enumerate(segs)]
    if opening:
        opening_text = " ".join(s["text"].strip() for s in segs[:3])
        lines += ["", "OPENING SHOT — STORY-SPECIFIC, NOT A TEMPLATE:",
                  "Build the 0-second scene from this opening context: " + opening_text,
                  "Choose a distinct setting, camera framing, angle and action that fit these exact words. "
                  "Do not begin with a generic centered standing host, generic room, or default phone-holding pose. "
                  "If this is only a character introduction, use the next sentence to find the real visual hook."]
    else:
        lines += ["", "MID-STORY CONTINUATION — NOT A NEW OPENING:",
                  "This batch continues an existing film. Start on the exact event in the first supplied segment. "
                  "Do not create a title/introduction shot or reintroduce the protagonist. Preserve established "
                  "character IDs, appearance, clothing, important props and story geography."]
    lines += ["A city/state name alone does NOT justify a road, taxi, bus or car. Add vehicles only when the narration names a vehicle or a driving/traffic event.",
              "Before finalizing, avoid repeating the same background + camera + actor pose/view + prop layout."]
    if hint:
        lines += ["", "AUTHORITATIVE CHARACTER AND VISUAL CONTINUITY RULES (must follow unless impossible):",
                  "The following writer instructions define the cast, locations, visual style and exclusions. They are production metadata, never narration.",
                  hint]
    if errors:
        lines += ["", "YOUR PREVIOUS PLAN FAILED. Fix these problems and return the full corrected JSON:", errors if isinstance(errors, str) else "\n".join(errors)]
        if prev:
            lines += ["PREVIOUS OUTPUT (truncated):", prev[:3000]]
    lines += ["", "Return only the JSON scene plan for these supplied segments. Do not add scenes outside this batch."]
    return "\n".join(lines)


def _split_segment_batches(segs, max_seconds=24.0):
    """Partition narration on immutable segment boundaries into manageable LLM requests."""
    batches, current, start = [], [], segs[0]["start"]
    for seg in segs:
        if current and seg["end"] - start > max_seconds:
            batches.append(current)
            current, start = [], seg["start"]
        current.append(seg)
    if current:
        batches.append(current)
    return batches


def _generate_batched_plan(llm, segs, fmt, hint=None, errors=None, prev=None,
                           max_batch_seconds=24.0):
    """Generate long films in bounded requests; retry only a truncated batch at smaller sizes."""
    batches = _split_segment_batches(segs, max_batch_seconds)
    all_scenes = []
    continuity = ""

    def generate(batch, depth=0, include_feedback=False):
        nonlocal continuity
        batch_start, batch_end = batch[0]["start"], batch[-1]["end"]
        prompt = _user_prompt(batch, fmt, hint, errors if include_feedback else None,
                              prev if include_feedback else None,
                              opening=(batch_start <= 0.001))
        prompt += (
            "\\n\\nBATCH WINDOW (OVERRIDES WHOLE-FILM TIMING INSTRUCTIONS): "
            "absolute timeline %.2f to %.2f seconds. Return scenes ONLY for this window. "
            "The first scene must start at %.2f and the final scene must reach %.2f. "
            "Keep scene start values on the absolute film timeline; do not reset timestamps to zero. "
            "Actor pose, camera, prop and term keyframe times remain local to each scene. "
            "Do not change, omit, paraphrase or reorder the supplied narration cues."
            % (batch_start, batch_end, batch_start, batch_end)
        )
        if continuity:
            prompt += "\\n\\nPREVIOUS BATCH CONTINUITY (preserve these identities and established details):\\n" + continuity
        try:
            raw = llm(SYSTEM, prompt)
        except LLMError as exc:
            if "truncated" not in str(exc).lower() and "finish_reason=length" not in str(exc).lower():
                raise
            if len(batch) < 2 or depth >= 8:
                raise LLMError(
                    "A single narration segment still exceeds the model output limit "
                    "(%.2f-%.2f seconds). Shorten that segment or reduce SVG detail. Original error: %s"
                    % (batch_start, batch_end, exc)
                )
            midpoint = len(batch) // 2
            left, right = batch[:midpoint], batch[midpoint:]
            generate(left, depth + 1, include_feedback)
            generate(right, depth + 1, False)
            return

        parsed = extract_json(raw)
        scenes = parsed.get("scenes") if isinstance(parsed, dict) else None
        if not isinstance(scenes, list) or not scenes:
            raise ValueError("LLM batch %.2f-%.2f returned no scenes" % (batch_start, batch_end))

        # Some models ignore the absolute-time instruction for continuation batches.
        # Detect a zero-based batch and shift only scene starts; animation keys stay scene-local.
        first_start = _num(scenes[0].get("start"), 0.0) if isinstance(scenes[0], dict) else 0.0
        if batch_start > 0.001 and first_start < batch_start - 0.75:
            for scene in scenes:
                if isinstance(scene, dict):
                    scene["start"] = _num(scene.get("start"), 0.0) + batch_start
        if isinstance(scenes[0], dict):
            scenes[0]["start"] = batch_start
        all_scenes.extend(scenes)

        # Carry a compact identity/prop summary forward, not the large SVG payload.
        actors, props = [], []
        for scene in scenes[-2:]:
            if not isinstance(scene, dict):
                continue
            for actor in scene.get("actors") or []:
                item = {"id": actor.get("id"), "look": actor.get("look"),
                        "view": actor.get("view"), "clothing": actor.get("clothing")}
                if item not in actors:
                    actors.append(item)
            for prop in scene.get("props") or []:
                kind = prop.get("type")
                if kind and kind not in props:
                    props.append(kind)
        continuity = json.dumps({"established_actors": actors[:6],
                                 "recent_story_prop_types": props[:8]},
                                ensure_ascii=False)

    for index, batch in enumerate(batches):
        generate(batch, include_feedback=(index == 0))
    return {"scenes": all_scenes}


def _infer_protagonist_look(narration):
    """Infer only clear gender cues; keep the legacy male default when the story is ambiguous."""
    if isinstance(narration, str):
        text = narration.lower()
    else:
        text = " ".join(str(s.get("text", "")) for s in (narration or []) if isinstance(s, dict)).lower()
    female = re.search(r"\b(woman|women|girl|female|she|her|hers|mother|daughter|sister|wife|actress|grandmother)\b", text)
    male = re.search(r"\b(man|men|boy|male|he|him|his|father|son|brother|husband|actor|grandfather)\b", text)
    if female and (not male or female.start() < male.start()):
        return "ava"
    if male and (not female or male.start() < female.start()):
        return "leo"
    return None


def _enforce_protagonist_identity(plan, narration):
    """Replace the legacy host rig with the story's clearly identified protagonist rig."""
    look = _infer_protagonist_look(narration)
    if not look:
        return plan
    def apply(scene):
        if not isinstance(scene, dict):
            return
        for actor in scene.get("actors") or []:
            if actor.get("id") in ("leo", "protagonist", "host") or actor.get("look") == "leo":
                actor["id"] = "protagonist"
                actor["look"] = look
        split = scene.get("split") or {}
        for child in split.values():
            apply(child)
    for scene in plan.get("scenes") or []:
        apply(scene)
    return plan


def _plan_batch_segments(segs, max_seconds=None):
    """Split long narration only at immutable cue boundaries."""
    try:
        limit = float(max_seconds if max_seconds is not None else os.environ.get("WISELAB_PLAN_BATCH_SECONDS", "16"))
    except (TypeError, ValueError):
        limit = 16.0
    limit = min(24.0, max(8.0, limit))
    batches, current = [], []
    start = float(segs[0]["start"])
    for seg in segs:
        if current and float(seg["end"]) - start > limit:
            batches.append(current)
            current = []
            start = float(seg["start"])
        current.append(seg)
    if current:
        batches.append(current)
    return batches


def _localize_segments(segs):
    offset = float(segs[0]["start"])
    return [dict(s, start=float(s["start"]) - offset, end=float(s["end"]) - offset) for s in segs], offset


def _generate_plan_batch(llm, segs, fmt, fps, hint, opening, max_tries, counter):
    """Generate and repair one bounded batch; split again if the provider truncates it."""
    local_segs, offset = _localize_segments(segs)
    last_error = None
    for _attempt in range(max_tries):
        counter[0] += 1
        try:
            raw = llm(SYSTEM, _user_prompt(local_segs, fmt, hint, last_error, None, opening=opening))
            parsed = extract_json(raw)
            local_plan, warnings = repair_plan(parsed, local_segs, fmt, fps)
            for scene in local_plan["scenes"]:
                scene["start"] = round(scene["start"] + offset, 4)
                scene["end"] = round(scene["end"] + offset, 4)
            return local_plan["scenes"], warnings
        except LLMError as exc:
            message = str(exc)
            if ("truncated" in message.lower() or "finish_reason=length" in message) and len(segs) > 1:
                midpoint = len(segs) // 2
                left, right = segs[:midpoint], segs[midpoint:]
                left_scenes, left_warnings = _generate_plan_batch(
                    llm, left, fmt, fps, hint, opening, max_tries, counter)
                right_hint = (hint or "") + "\nContinue the same film and preserve the character IDs/look used in the previous batch."
                right_scenes, right_warnings = _generate_plan_batch(
                    llm, right, fmt, fps, right_hint, False, max_tries, counter)
                return left_scenes + right_scenes, left_warnings + right_warnings
            raise
        except ValueError as exc:
            last_error = str(exc)
    raise ValueError("batch %.2f-%.2f failed after %d attempts: %s" %
                     (segs[0]["start"], segs[-1]["end"], max_tries, last_error))


def _plan_long_narration(llm, segs, fmt, fps, hint, max_tries):
    """Create a long film in small LLM requests, then validate one combined timeline."""
    batches = _plan_batch_segments(segs)
    scenes, warnings = [], []
    counter = [0]
    previous_cast = ""
    for index, batch in enumerate(batches):
        batch_hint = hint or ""
        if previous_cast:
            batch_hint += ("\nCONTINUITY FROM PREVIOUS BATCH: Keep these established actor IDs and looks: "
                           + previous_cast + ". Do not create replacement protagonists.")
        part, part_warnings = _generate_plan_batch(
            llm, batch, fmt, fps, batch_hint, index == 0, max_tries, counter)
        scenes.extend(part)
        warnings.extend(part_warnings)
        cast = []
        for scene in part:
            for actor in scene.get("actors") or []:
                if isinstance(actor, dict) and actor.get("id") and actor.get("look"):
                    item = "%s=%s" % (actor["id"], actor["look"])
                    if item not in cast:
                        cast.append(item)
        if cast:
            previous_cast = ", ".join(cast[:6])
    combined, repair_warnings = repair_plan({"scenes": scenes}, segs, fmt, fps)
    warnings.extend(repair_warnings)
    _enforce_protagonist_identity(combined, segs)
    _enforce_story_actions(combined)
    # Preserve narration timing so deterministic scene staging can match the
    # actual words spoken in each scene, including across batch boundaries.
    combined["cues"] = segs
    _enforce_story_stickers(combined)
    for scene in combined.get("scenes") or []:
        _layout_scene_elements(scene, warnings)
    # This must run on the combined plan: the long-film path bypasses Brain.plan's
    # single-request repair pipeline.
    warnings.extend(_enforce_story_aware_blocking(combined))
    warnings.extend(_enforce_visual_diversity(combined))
    problems = check_plan(combined)
    if problems:
        raise ValueError("combined batched plan failed validation: " + "; ".join(problems))
    return combined, warnings, counter[0]


class Brain:
    """llm: callable(system:str, user:str)->str. Pass GeminiLLM() for Gemini; any callable works (tests use a fake)."""

    def __init__(self, llm=None, max_tries=3, fallback=True):
        self.llm, self.max_tries, self.fallback = llm, max_tries, fallback

    def plan(self, narration, fmt="16:9", fps=30, total=None, hint=None):
        segs = _segments(narration, total)
        report = {"source": None, "tries": 0, "warnings": [], "errors": []}
        # A single giant JSON response is prone to hitting provider completion caps.
        # Keep short scripts on the original one-request path; batch longer films.
        batched = bool(self.llm and len(segs) > 1 and float(segs[-1]["end"]) > 24.0)
        if batched:
            try:
                plan, warns, calls = _plan_long_narration(
                    self.llm, segs, fmt, fps, hint, self.max_tries)
                report.update(source="llm", tries=calls, warnings=warns)
                return plan, report
            except (LLMError, ValueError) as exc:
                report["errors"].append(str(exc))
                if not self.fallback:
                    raise RuntimeError("LLM batched plan failed: %s" % str(exc))
        errors = prev = None
        # If batching failed, go straight to the deterministic director. Do not
        # retry the same oversized whole-film request that caused the failure.
        for attempt in range(1, self.max_tries + 1 if self.llm and not batched else 1):
            report["tries"] = attempt
            try:
                if segs[-1]["end"] > 24.0 or len(segs) > 6:
                    batched = _generate_batched_plan(self.llm, segs, fmt, hint, errors, prev)
                    prev = json.dumps(batched, ensure_ascii=False)
                else:
                    prev = self.llm(SYSTEM, _user_prompt(segs, fmt, hint, errors, prev))
                plan, warns = repair_plan(extract_json(prev), segs, fmt, fps)
                _enforce_protagonist_identity(plan, segs)
                _enforce_story_actions(plan)
                warns.extend(_enforce_story_aware_blocking(plan))
                # Add restrained, narration-matched sticker illustrations after plan repair.
                _enforce_story_stickers(plan)
                for scene in plan.get("scenes") or []:
                    _layout_scene_elements(scene, warns)
                # Apply whole-film shot-direction checks to LLM plans as well as fallback plans.
                warns.extend(_enforce_visual_diversity(plan))
            except LLMError as e:
                report["errors"].append(str(e))
                break  # network/key problems will not fix themselves
            except ValueError as e:
                errors = str(e)
                report["errors"].append(errors)
                continue
            problems = check_plan(plan)
            if not problems:
                report.update(source="llm", warnings=warns)
                return plan, report
            errors = problems
            report["errors"].extend(problems)
        if not self.fallback:
            raise RuntimeError("LLM plan failed: %s" % "; ".join(map(str, report["errors"][-3:])))
        plan = plan_from_narration(segs, fmt=fmt, fps=fps)
        plan["cues"] = segs
        _enforce_protagonist_identity(plan, segs)
        _enforce_story_actions(plan)
        opening_warnings = _enforce_story_aware_blocking(plan)
        opening_warnings +=  _enforce_opening_hook(plan)
        _enforce_story_stickers(plan)
        for scene in plan.get("scenes") or []:
            _layout_scene_elements(scene, opening_warnings)
        diversity_warnings = _enforce_visual_diversity(plan)
        report.update(source="rules-fallback", warnings=opening_warnings + diversity_warnings)
        return plan, report
