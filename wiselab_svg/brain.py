"""LLM 'intelligence head'. Gemini (or any callable) reads the narration and writes the scene plan;
the deterministic engine renders it. The brain can never break the video: its output is repaired,
checked by really rendering sample frames, retried with the error text, and finally replaced by the
rule-based director if it still fails. Narration timing is authoritative and never modified."""
import copy
import hashlib
import json
import os
import re
import time
import urllib.error
import urllib.request

from .backgrounds import BACKGROUNDS
from .catalog import CAMERAS, TRANSITIONS, prompt_catalog
from .character import HOLD, pose_dict
from .director import _segments, plan_from_narration
from .palette import LOOKS, MOODS
from .props import PROPS
from .scene import Project, ANIMATION_STYLES
from .validate import validate_svg

SYSTEM = """You are the creative director and motion-design brain of WISE-LAB, an English psychology and
human-behaviour education channel for US viewers. You turn narration into a SCENE PLAN (JSON) that a
deterministic SVG engine renders. Prefer the reusable catalog, but when a story-critical visual is genuinely
missing, create one compact custom SVG illustration with the custom_svg prop. The renderer sanitizes it.

CREATIVE RULES
STORY WORLD + ORIGINAL ENVIRONMENT DESIGN
Every script is its own short film, not another generic character-animation template. Read the full narration,
identify its dominant subject and real-world world, and make the visual language serve that subject. Do not
default to a boy/man/woman walking through bedroom → office → cafe → abstract. Some scenes should have no
human character at all: use a striking location, a designed hero object, a close-up, a visual experiment,
an infographic with real objects, or a symbolic environment when that communicates better.
The scene schema supports an optional scene-level "custom_background" field: a complete SVG fragment in
world coordinates, with a full-bleed rect at x=-2400,y=-900,width=4800,height=2600. Put the SVG directly
inside the exact scene object's "custom_background" field. Keep that scene's "background" set to a valid
catalog name. Do NOT return a separate top-level "custom_backgrounds" dictionary or use a custom key as
the scene's background; the renderer binds full environments to scenes, not to an unreferenced asset list.
Use it to create a new environment when no catalog background genuinely fits (for example, a financial
archive, psychology laboratory, crowded school corridor, courtroom, train station, sports arena, or
distinctive US street).
Use the same safe SVG primitives/attributes as custom_svg; no outer <svg>, scripts, styles, images, links,
filters, gradients, or URLs. For rectangles, always spell attributes as width and height (not w or h). Aim for
30-55 meaningful vector elements and roughly 2,800-5,500 characters, within the output budget. Design a
complete, recognizable place with foreground, middle distance and background depth: full-bleed ground/sky,
a clear horizon or floor, complete architecture, windows/doors, foreground framing, practical lights,
believable shadows and at least four small setting-specific details. Avoid giant blank walls, floating roofs,
unconnected blocks, repeated circles, random dots or decorative clutter.
For a residential exterior, show one primary complete home with a roofline, walls, front door, multiple windows,
porch or steps, driveway and sidewalk, lawn, a mailbox, fence, one mature tree and shrubs/flowerbeds. Make
the home recognizable at a glance; do not draw two detached blank rectangles with triangular roofs.
Use at most THREE custom backgrounds in a video, and only when the existing catalog cannot tell the story;
two strong original worlds are better than three rushed ones. Choose the most visually important locations.
Reuse a custom world only when the story really returns to that place.
For story-critical objects absent from the library, create a detailed custom_svg foreground illustration.
Use custom_background for the world and custom_svg for objects; do not fake a new environment with piles
of tiny stickers. Keep the WISE-LAB premium flat-vector/cinematic-comic look consistent while changing
the actual world, objects, palette and composition for each story.
1. For each phrase: name the psychological idea, the feeling to convey, then pick the visual that explains it.
   Visuals must explain the narration, not decorate it. Use a metaphor only if it makes the concept clearer
   (spotlight=attention/self-consciousness, mirror=self-perception, door/corridor=memory, thought_bubble=inner
   thinking, split screen=imagined vs real, chain=cause and effect, compare_orbs=perceived vs actual size).
2. CAST AND CHARACTER CONTINUITY: Identify the actual protagonist(s) and supporting cast from this script.
   Leo is the WISE-LAB host mascot, NOT the default protagonist. Use look "leo" ONLY when the story character
   is actually named Leo or the user explicitly asks for the host. Never represent David, Jack, Anna, Alex or
   another named story character with Leo's mascot look. Use the actual character name as actor.id (lowercase),
   and choose a suitable non-host look from ava, sam, mia, ben or kai based on the character described. Keep that
   same look, clothing, age impression and scale consistent for that person across the entire story. Do not reuse
   one protagonist look for unrelated characters. Use distinct secondary people when family, friends, coworkers,
   teachers, students, doctors or strangers are present. A scene may contain 0, 1, 2 or several characters.
   Prefer object-led/environment-led shots when people are not needed. Never mismatch gender or age. For an
   elderly man use look "elder_man"; for a doctor use look "doctor".
3. Vary environments, camera and mood. Never use the same background in three consecutive scenes; avoid
   repeating the same prop layout. Match mood to emotion. Do NOT use walking as a default idle animation:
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

4. Show emotion with poses (worry, think, surprised, smile, confident, embarrassed, sad) and change pose when
   the narration's feeling changes. Never use 'talk' (narration is voice-over).
5. CINEMATIC SHOT DESIGN: use about 7-10 scenes for a 40-second story, grouping narration by visual beat,
   not mechanically by sentence. Alternate environmental wides, medium character action, close-up object inserts,
   over-the-shoulder views, overhead/tabletop compositions, silhouettes and graphic metaphor shots. Do not keep
   the protagonist centered at the same scale. Use 0-4 actors and 2-5 meaningful visual elements per scene
   when the story supports them; these can include environment props, foreground objects, background details,
   diagrams and one restrained banner. Build foreground/midground/background depth and use parallax/camera
   presets intentionally. Every scene must have a distinct composition, not merely a different caption.
   Choose from the full environment catalog: living_room, library, store, hospital, gym and bus_interior are
   available in addition to bedroom, office, kitchen, classroom, cafe, park, street, social, abstract and corridor.
   Do not default to office/cafe/bedroom/abstract. Abstract is for genuinely conceptual beats, not filler.
   For a real event, choose the actual place described or strongly implied. Within any five-scene span, vary at
   least three visual compositions; do not repeat one background more than twice unless the story stays in that
   same physical location, and when it does, change framing, character blocking and action. Every video needs
   its own story-specific opening and dominant visual motif.
   Omit default values and unnecessary keyframes. Use only catalog prop/background names.
6. TEXT AND STORY BANNERS: key terms are limited to 2 per scene, 1-4 words each. A banner is an optional
   designed editorial ribbon for a meaningful chapter beat, named object, location or short factual reveal.
   Use at most one banner in a scene, keep it short (1-5 words), visually integrated and outside faces/action.
   Do not use banners as subtitles, do not repeat narration, and do not turn every scene into a text card.
   Captions are handled elsewhere.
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

8. OBJECT-RICH STORYTELLING: treat the environment as a designed set, not an empty backdrop. Populate scenes
   with story-specific objects in believable positions: furniture, personal belongings, signage, school/work
   materials, transport, household details, weather and environmental motion. Select objects that the narration
   names or strongly implies; never add random decoration. Use close-up inserts for important objects and keep
   them large enough to read. Use the ASSET LIBRARY for richer, specific objects. Select exact asset_id values such as smartphone,
   alarm_clock, open_book, coffee_mug, refrigerator, laptop, brain_network, habit_loop, credit_card,
   running_shoe, dog, cat, bird, horse or rabbit. Butterfly is also available. Add 1-3 relevant assets
   when narration names concrete objects or a location needs detail. Animal vectors are optional story
   props: use one only when an animal is explicitly present or a clear animal metaphor materially helps.
   Never add animals as decoration, and do not literalize idioms such as "bird's-eye view" or "top dog".
   Place a physical animal on the floor or a believable perch, use motion="still" unless the narration
   describes movement, and keep it clear of the character's silhouette.
   Place physical objects at believable table/floor height. Use motion="float" only for conceptual graphics;
   use motion="still" for physical objects. Never add random assets just to fill space. Example:
   {"type":"asset","asset_id":"smartphone","x":180,"y":690,"scale":1.0}.
   Every asset ID in the catalog is renderer-registered; never invent asset IDs. A scene may use 1-3 distinct
   asset objects when relevant, but vary object choice and placement across scenes. Avoid repeating the same
   phone, coffee mug, plant, clock or generic icon unless the story specifically returns to it.
9. CUSTOM SVG FALLBACK: If the exact story object is absent from the library, create a custom vector illustration
   with prop type "custom_svg" and fields svg,x,y,scale. The svg field is a compact SVG fragment (no outer <svg>
   root), using only g, rect, circle, ellipse, line, path, polygon, polyline, text or tspan. Use simple geometry
   and hex colors; no CSS, style, script, image, href, filters, gradients, URLs or animation. Coordinate space is
   viewBox="-200 -260 400 260", with the object resting at y=0. Keep it under 6000 chars and 80 elements.
   Use at most one custom_svg object per scene. Choose library assets first; custom SVG is only for specific
   story-critical visuals the library cannot represent, not ordinary decoration.

CINEMATIC VISUAL DESIGN — PREMIUM WISE-LAB LOOK
9. HYBRID ANIMATION STYLE SELECTION (REQUIRED ON EVERY SCENE): set the scene field
   "animation_style" to exactly one of:
   - "vector_cinematic": the existing premium 2D rig, animated props, layered vector environments and restrained camera.
   - "parallax_2_5d": reserve for shots with clearly separable distant background, midground action and foreground framing/hero objects.
     Give the three planes real spatial separation and overlap. The raster compositor moves the planes at different rates,
     so do not draw one giant foreground object that hides the entire frame.
   - "comic_panels": use for contrast, memory fragments, before/after, competing interpretations or simultaneous viewpoints.
     Prefer a purposeful split scene with two distinct compositions; keep each panel's visual information different.
   - "motion_graphics": use when the narration explains a mechanism, sequence, comparison, feedback loop, data relationship
     or psychological model. Build a topic-specific diagram from real labelled objects, not decorative circles.
   - "object_macro": use when a physical object carries the story beat. Make it the hero of the shot; use camera preset
     "focus" or "rack_focus" with a target at the object's world position and a zoom strong enough for the object to read.
   - "atmospheric_cinema": reserve for emotional or environmental beats where light, rain, room tone, haze or negative space
     strengthen the feeling. Use a real environment and a restrained visual cue; never add random particles as filler.
   Use at least three different styles in a story with 8 or more scenes when the narration supports them. Do not rotate
   styles mechanically: the visual mode must explain why this beat should look different from the previous beat.
   A story should feel like an intentionally edited short film, not one template with different props.
10. DEPTH AND 2.5D ART DIRECTION: compose each shot in three readable planes: foreground framing elements, a detailed midground action/set, and a quieter background with atmospheric separation. Use the renderer's depth layers and z values deliberately so foreground objects pass in front of the action and distant scenery stays behind it. Use scale, overlap, perspective lines, lighting contrast and contact shadows to create a dimensional 2.5D look while preserving the clean 2D comic/vector identity. Do not request photorealistic 3D.
11. OBJECT DESIGN: major story objects must feel like designed hero props, not tiny generic icons. Prefer the exact detailed asset-library object when available; stage it at believable scale and height, with a clear silhouette and breathing room. For a story-critical object missing from the library, use one carefully composed custom_svg illustration with multiple vector shapes, highlights, shadow shapes and restrained details. Use consistent perspective, coherent light direction, material cues (wood, glass, metal, fabric, paper) and a limited palette. Never add detail that obscures the object's meaning. Do not invent asset IDs or unsupported renderer features.
FINANCIAL OBJECTS MUST BE LITERAL AND STORY-SPECIFIC
When narration mentions money, cash, dollars, a paycheck, salary, wages or income, show recognizable physical
money—not a payment terminal, blank card, generic coin badge or abstract rectangle. Prefer cash_stack or
cash_bill at hero-object scale (about 1.2-1.6), with visible banknote edges and a dollar emblem. When it says
coins or change, show coin_stack. For saving/depositing, show cash moving toward a piggy_bank, wallet or bank;
for spending/purchasing, show cash leaving a wallet or a credit_card being used with a receipt/checkout; for
payday/income, show a paycheck or banknotes being received/counting; for investing, show money alongside a
clear rising investment_chart. Match the physical action to the actual verb in the narration. Use actor.actions
and prop attachment when a person is handling, counting, receiving, handing over or putting away money.
A named dollar amount should appear as a meaningful amount label only when supplied by the script; never
invent numeric balances or text. Keep the money artwork large, isolated from faces, grounded on a counter or
table, or use an intentional close-up. Do not repeat one static cash icon in every finance scene: change the
object/action according to income → spending → saving → investment beats.

12. CINEMATOGRAPHY: treat each scene as a shot in a short film. Use environmental wides to establish place, medium shots for human action, close-up inserts for important objects, over-the-shoulder and profile views for perspective, overhead compositions for plans/decisions, and graphic-metaphor shots for abstract psychology. Use camera movement only when it supports the beat: slow push-in for realization/intimacy, pull-out for consequence/reveal, lateral pan for discovery or movement across a space, focus for a character or object reveal, and hold for a deliberate emotional pause. Avoid repeating the same camera move in adjacent scenes. Do not use constant camera shake. Make the opening shot visually distinctive and legible before adding movement.
13. CAMERA AND DEPTH SAFETY: use only camera presets listed in the capability catalog. Keep important faces and hero objects inside the safe frame throughout camera movement. Camera motion should be smooth and restrained; no fast random zooms, jitter or excessive movement. Build parallax through layered scene depth rather than pretending every object is at the same distance. A wide shot must actually show the environment; a close-up must make its subject large enough to read.
14. MOTION DIRECTION: every scene should have one primary action and, where useful, one secondary environmental motion (rain, clock hands, chart drawing, moving vehicle, drifting conceptual graphic). Use pose keyframes and actor.actions to show a clear before → action → after progression. For a physical interaction, choreograph the actor's hand to the prop: reach → grasp → lift/carry/use → place/release. Make the prop follow the hand only while held by using attach_to/attach_window; then settle it at release_to. For a door, the actor should reach toward the handle while the door's open track changes. Keep physical objects grounded and contact points believable. Do not animate every object simultaneously; intentional stillness is cinematic too.
15. LIGHTING AND COMPOSITION: use mood, time of day and palette as a coherent lighting plan. Contrast warm/cool zones to guide attention, add foreground silhouettes or practical light sources when they support the story, and reserve clean negative space around faces and text. Prefer a few large, well-designed elements over many small stickers. Every scene should have a clear focal point and visual hierarchy.

TECHNICAL RULES
- Output ONE JSON object, no markdown, no commentary.
- Scenes must follow the SEGMENT TIMINGS exactly: start/end are absolute seconds and must sit on segment
  boundaries. Scenes are contiguous from 0 to TOTAL. Group short segments, never split mid-segment.
- Every time inside a scene (poses, show, keyframes, terms, camera keys) is scene-local seconds (0 = scene start).
- World coordinates: x centred on 0 (keep people within -380..380 so 9:16 also works), y: floor=720, top=0.
  A standing person is ~390 tall (head near y=330). Bubbles/terms go above heads (y 120-300).
- Any numeric prop param may be constant or keyframes [[t,value],[t,value]].
- Actors: {"id","look","x","y":720,"flip":1|-1,"view":"front|three_quarter|side|back","poses":[[t,"pose",blend_seconds?],...],"actions":[{"type","start","duration","hand":"right|left","target":[x,y]}],"hold"?}. Use view="side" for walking profiles, sitting/reading in profile, looking at a phone from the side, and entering/leaving; use "three_quarter" for angled conversation/reaction and "back" for looking away. Do not reuse front view for every scene. Keep the same look and view consistent within a continuous action. x may be keyframes (e.g. walking in: [[0,-500],[3,-100]] with pose 'walk' until arrival then 'stand'). flip=-1 faces left.
- CHARACTER ACTION RIG: use actor.actions for deliberate body actions instead of relying on a static pose label. Supported action types are listed in CHARACTER ACTIONS in the catalog. Action times are scene-local. Use world-space target coordinates [x,y] for reach/point/push/pull/open/turn_handle and choose hand="right" or "left". Reach uses two-joint IK; grasp closes fingers; pick_up reaches, grips and lifts; carry keeps the grip; put_down lowers then releases; handoff opens the hand at the end. Multiple actions on one actor form a chronological action sequence. Use short overlapping pose keys only when an emotional pose also needs to change.
- OBJECT CONTACT: a physical prop can follow a character hand with "attach_to":"actor_id", "attach_hand":"right|left", "attach_window":[grasp_time,release_time], optional "attach_offset":[dx,dy], and optional "release_to":[x,y]. Give the prop's x/y as its resting/start position. Keep actor action timing, grasp/release times and prop attachment times aligned. A held object must move with the hand, not float beside the character. Use attach_offset to place its grip point in the palm.
- Scene: {"id","animation_style","start","end","text","background","mood","actors":[],"props":[{"type",...params,"attach_to"?,"attach_hand"?,"attach_window"?,"attach_offset"?,"release_to"?,"show"?,"z"?}],
  "terms":[{"text","at","until","pos":"top|upper|mid","color"?,"sub"?}],"camera":{"preset"},"transition":{"type","duration"}}
- Split screen: omit actors/props at top level and give "split":{"a":{...child scene...,"label"},"b":{...}}.
- A "portrait":{...} object inside an actor/prop overrides fields in 9:16.

CATALOG
%s

EXAMPLE (abridged)
{"scenes":[{"id":"s1","start":0,"end":4.2,"text":"...","background":"social","mood":"dusk",
 "actors":[],
 "props":[{"type":"spotlight","target":[0,720],"radius":170,"intensity":[[0,0],[1,1]]},
          {"type":"spotlight_dim","target":[0,720],"radius":170,"dim":[[0,0],[1.5,0.55]],"hole":[210,330]},
          {"type":"eyes_watching","target":[0,520],"area":[-780,90,780,400],"count":14,"show":[0.9,null]}],
 "terms":[{"text":"Spotlight Effect","at":1.5,"until":4,"pos":"top"}],
 "camera":{"preset":"push_in"},"transition":{"type":"iris","duration":0.5}}]}
""" % prompt_catalog()


class LLMError(RuntimeError):
    pass


class OpenRouterLLM:
    """OpenRouter chat-completions client with a current free-model default and automatic fallback."""

    def __init__(self, api_key=None, model=None, temperature=0.82, timeout=180):
        self.key = api_key or os.environ.get("OPENROUTER_API_KEY")
        self.model = model or os.environ.get(
            "OPENROUTER_MODEL", "google/gemma-4-26b-a4b-it:free"
        )
        fallback = os.environ.get("OPENROUTER_FALLBACK_MODEL", "nvidia/nemotron-3.5-super-vl:free").strip()
        self.fallback_model = fallback if fallback and fallback.lower() not in ("none", "off") and fallback != self.model else None
        self.temperature, self.timeout = temperature, timeout
        if not self.key:
            raise LLMError("set OPENROUTER_API_KEY to use the OpenRouter brain")

    def _request(self, body, url):
        headers = {
            "Content-Type": "application/json",
            "Authorization": "Bearer " + self.key,
            "HTTP-Referer": "https://github.com/temporary-coderr/engine_claude",
            "X-Title": "WISE-LAB Video Engine",
        }
        for attempt in range(3):
            req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"), headers=headers)
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as response:
                    return json.load(response)
            except urllib.error.HTTPError as e:
                detail = e.read().decode("utf-8", "replace")[:3000]
                if e.code in (408, 409, 425, 429, 500, 502, 503, 504) and attempt < 2:
                    retry_after = e.headers.get("Retry-After") if e.headers else None
                    try:
                        delay = min(12.0, max(1.0, float(retry_after))) if retry_after else (2.0, 6.0)[attempt]
                    except (TypeError, ValueError):
                        delay = (2.0, 6.0)[attempt]
                    time.sleep(delay)
                    continue
                raise LLMError("OpenRouter HTTP %s: %s" % (e.code, detail))
            except Exception as e:
                raise LLMError("OpenRouter request failed: %s" % type(e).__name__)
        raise LLMError("OpenRouter request exhausted retries")

    def __call__(self, system, user):
        url = os.environ.get("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1/chat/completions")
        try:
            max_tokens = int(os.environ.get("OPENROUTER_MAX_TOKENS", "32768"))
        except (TypeError, ValueError):
            max_tokens = 32768
        # Keep enough room for the scene plan while preventing open-ended reasoning.
        max_tokens = min(32768, max(4096, max_tokens))
        try:
            reasoning_tokens = int(os.environ.get("OPENROUTER_REASONING_MAX_TOKENS", "512"))
        except (TypeError, ValueError):
            reasoning_tokens = 512
        reasoning_tokens = min(2048, max(128, reasoning_tokens))

        models = [self.model]
        if self.fallback_model:
            models.append(self.fallback_model)
        errors = []
        for model in models:
            body = {
                "model": model,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                "temperature": self.temperature,
                "top_p": 0.95,
                "max_tokens": max_tokens,
                # Structured JSON mode reduces malformed scene plans before engine repair.
                "response_format": {"type": "json_object"},
                # Give the director some planning capacity without returning hidden reasoning.
                "reasoning": {"max_tokens": reasoning_tokens, "exclude": True},
            }
            try:
                data = self._request(body, url)
                choice = data["choices"][0]
                message = choice.get("message") or {}
                content = message.get("content")
                if isinstance(content, list):
                    content = "".join(
                        part.get("text", "") for part in content
                        if isinstance(part, dict) and part.get("type") in ("text", "output_text")
                    )
                finish_reason = choice.get("finish_reason")
                if finish_reason == "length":
                    usage = data.get("usage") or {}
                    raise LLMError(
                        "OpenRouter model %s truncated its scene plan at max_tokens=%s (usage=%s)"
                        % (model, max_tokens, usage)
                    )
                if isinstance(content, str) and content.strip():
                    return content
                raise LLMError(
                    "OpenRouter model %s returned no usable text (finish_reason=%r)"
                    % (model, finish_reason)
                )
            except (LLMError, KeyError, IndexError, TypeError) as e:
                errors.append("%s: %s" % (model, e))
        raise LLMError("all OpenRouter model routes failed: %s" % " | ".join(errors))

class GeminiLLM:
    """Minimal Gemini REST client (stdlib only). Needs GEMINI_API_KEY; model via GEMINI_MODEL."""

    def __init__(self, api_key=None, model=None, temperature=0.72, timeout=180):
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
    def __init__(self, api_key=None, model=None, temperature=0.72, timeout=180):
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
        raise ValueError("invalid JSON: %s" % e)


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
    style = sc.get("animation_style", "vector_cinematic")
    if style not in ANIMATION_STYLES:
        warns.append("%s: unsupported animation_style %r -> vector_cinematic" % (sid, style))
        style = "vector_cinematic"
    sc["animation_style"] = style
    bg_aliases = {"apartment": "bedroom", "home": "bedroom", "bus_stop": "street", "bus stop": "street"}
    if sc.get("background") in bg_aliases:
        sc["background"] = bg_aliases[sc["background"]]
    if sc.get("background") not in BACKGROUNDS and not sc.get("split"):
        warns.append("%s: unknown background %r -> abstract" % (sid, sc.get("background")))
        sc["background"] = "abstract"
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
        a.setdefault("id", "leo")
        if a["id"] == "leo":
            a["look"] = "leo"  # the host never changes appearance
        elif a.get("look") not in LOOKS:
            a["look"] = "ava"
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
    if sc.get("custom_background"):
        from .asset_library import sanitize_custom_background
        try:
            sc["custom_background"] = sanitize_custom_background(sc["custom_background"])
        except ValueError as exc:
            sc.pop("custom_background", None)
            warns.append("%s: dropped invalid custom background (%s)" % (sid, exc))
    props = []
    for p in sc.get("props") or []:
        if not isinstance(p, dict):
            continue
        if isinstance(p.get("params"), dict):
            p.update(p.pop("params"))
        if p.get("type") not in PROPS:
            warns.append("%s: dropped unknown prop %r" % (sid, p.get("type")))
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


def _bind_custom_backgrounds(plan, scenes, segs, warns):
    """Bind legacy top-level AI background assets to the scene they depict.

    The renderer consumes scene.custom_background, not an unattached asset
    registry. Prefer an explicit scene reference; otherwise use a unique
    story-text match so generated environments are not silently discarded.
    """
    registry = plan.pop("custom_backgrounds", None)
    if registry is None:
        return
    if not isinstance(registry, dict):
        warns.append("dropped malformed top-level custom_backgrounds registry")
        return
    from .asset_library import sanitize_custom_background

    clean = {}
    for name, source in registry.items():
        if not isinstance(name, str) or not name.strip():
            warns.append("dropped custom background with an invalid name")
            continue
        try:
            clean[name] = sanitize_custom_background(source)
        except ValueError as exc:
            warns.append("dropped custom background %s (%s)" % (name, exc))

    # Resolve explicit references first. A catalog background remains as a
    # fallback only when the scene did not name the custom asset as its bg.
    for scene in scenes:
        ref = scene.pop("custom_background_id", None)
        if not isinstance(ref, str) and isinstance(scene.get("background"), str):
            if scene.get("background") in clean:
                ref = scene["background"]
        if isinstance(ref, str) and ref in clean:
            scene.setdefault("custom_background", clean.pop(ref))
            if scene.get("background") == ref:
                scene["background"] = "abstract"
            warns.append("%s: bound custom environment '%s' to scene" %
                         (scene.get("id", "scene"), ref))

    stop = {"custom", "bg", "background", "environment", "world", "scene", "svg", "vector", "asset"}
    for name, art in list(clean.items()):
        tokens = [word for word in re.findall(r"[a-z0-9]+", name.lower()) if word not in stop]
        if not tokens:
            warns.append("unused custom background %s has no descriptive key" % name)
            continue
        ranked = []
        for scene_index, scene in enumerate(scenes):
            if scene.get("custom_background"):
                continue
            start = _num(scene.get("start"), 0.0)
            fallback_end = _num(segs[-1].get("end"), start)
            if scene_index + 1 < len(scenes):
                fallback_end = _num(scenes[scene_index + 1].get("start"), fallback_end)
            end = _num(scene.get("end"), fallback_end)
            text_parts = [str(scene.get("text", ""))]
            for cue in segs:
                if _num(cue.get("start"), 0.0) < end and _num(cue.get("end"), 0.0) > start:
                    text_parts.append(str(cue.get("text", "")))
            scene_text = " ".join(text_parts).lower()
            score = sum(1 for token in tokens if re.search(r"\b" + re.escape(token) + r"\b", scene_text))
            if score:
                ranked.append((score, scene))
        if ranked:
            best_score = max(score for score, _ in ranked)
            best = [scene for score, scene in ranked if score == best_score]
            if len(best) == 1:
                target = best[0]
                target["custom_background"] = art
                warns.append("%s: matched custom environment '%s' to story beat" %
                             (target.get("id", "scene"), name))
                continue
        warns.append("unused custom background %s could not be matched to one unique story beat" % name)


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
    _bind_custom_backgrounds(plan, scenes, segs, warns)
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
    # Custom environments are expensive plan tokens; spend them on only the most distinctive
    # locations rather than flooding every shot with near-duplicate generated scenery.
    custom_count = 0
    for scene in out:
        if scene.get("custom_background"):
            custom_count += 1
            if custom_count > 3:
                scene.pop("custom_background", None)
                warns.append("%s: removed custom background beyond the three-environment video budget" %
                             scene.get("id", "scene"))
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
            sara = next((a for a in actors if a.get("id") == "sara" or a.get("look") == "ava"), None)
            doctor = next((a for a in actors if a.get("id") == "doctor" or a.get("look") == "doctor"), None)
            if sara is None:
                sara = {"id": "sara", "look": "ava"}
            if doctor is None:
                doctor = {"id": "doctor", "look": "doctor"}
            sara.update({"id": "sara", "look": "ava", "x": -235, "y": 720, "scale": 0.88,
                         "poses": [[0, "sit+think"], [0.8, "worry", 0.4]]})
            doctor.update({"id": "doctor", "look": "doctor", "x": 235, "y": 720, "scale": 0.88,
                           "poses": [[0, "sit+think"], [0.8, "think", 0.4]]})
            actors[:] = [sara, doctor]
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


def _enforce_money_visuals(plan):
    """Guarantee a readable money object when the narration explicitly discusses finances."""
    finance_re = re.compile(
        r"\b(money|cash|dollars?|banknotes?|paycheck|salary|salaries|wages?|income|earnings?|"
        r"savings?|saving|saved|deposit|bank account|invest(?:ment|ing)?|spent|spend|spending|"
        r"purchase|purchased|bought|buy|cost|price|credit card|debit card|payment|loan|"
        r"retirement fund|piggy bank)\b|\$\s?\d+", re.I)
    save_re = re.compile(r"\b(save|saving|saved|savings|deposit|bank account|piggy bank)\b", re.I)
    invest_re = re.compile(r"\b(invest(?:ment|ing)?|retirement fund|portfolio|compound(?:ing)?)\b", re.I)
    spend_re = re.compile(r"\b(spent|spend|spending|purchase|purchased|bought|buy|checkout|credit card|debit card|payment|cost|price|loan)\b", re.I)
    card_re = re.compile(r"\b(credit card|debit card|swipe|tap(?:ped)? (?:his|her|the )?card|card payment)\b", re.I)
    income_re = re.compile(r"\b(paycheck|salary|salaries|wages?|income|earn(?:ed|ings?)?|payday|paid)\b", re.I)

    for sc in plan.get("scenes") or []:
        start, end = float(sc.get("start", 0)), float(sc.get("end", 0))
        cue_text = " ".join(str(c.get("text", "")) for c in (plan.get("cues") or [])
                            if float(c.get("start", 0)) < end and float(c.get("end", 0)) > start)
        story = (str(sc.get("text", "")) + " " + cue_text).strip()
        if not finance_re.search(story):
            continue

        if invest_re.search(story):
            wanted = ["cash_stack", "investment_chart"]
        elif save_re.search(story):
            wanted = ["cash_stack", "piggy_bank"]
        elif spend_re.search(story):
            wanted = ["cash_stack", "credit_card" if card_re.search(story) else "receipt"]
        elif income_re.search(story):
            wanted = ["cash_stack", "cash_bill"]
        else:
            wanted = ["cash_stack"]

        actors = sc.setdefault("actors", [])
        props = sc.setdefault("props", [])
        actor_x = []
        for actor in actors:
            x = actor.get("x", 0)
            if isinstance(x, (list, tuple)) and x and isinstance(x[0], (list, tuple)):
                x = x[0][1]
            try:
                actor_x.append(float(x))
            except (TypeError, ValueError):
                pass
        center = sum(actor_x) / len(actor_x) if actor_x else 0.0

        if len(wanted) == 1 and not actors:
            positions = [0]
        elif len(wanted) > 1 and not actors:
            positions = [-260, 260]
        elif len(wanted) > 1 and center > 120:
            positions = [-620, -340]
        elif len(wanted) > 1 and center < -120:
            positions = [340, 620]
        elif len(wanted) > 1:
            positions = [-360, 360]
        elif center > 120:
            positions = [-380]
        elif center < -120:
            positions = [380]
        else:
            positions = [340]

        existing = {
            p.get("asset_id") for p in props
            if p.get("type") == "asset" and p.get("asset_id")
        }
        for i, name in enumerate(wanted):
            if name in existing:
                continue
            scale = 1.35 if not actors and len(wanted) == 1 else (1.18 if len(wanted) > 1 else 1.35)
            props.append({
                "type": "asset", "asset_id": name, "x": positions[i], "y": 820,
                "scale": scale, "motion": "still", "show": [0, None], "z": 66
            })
    return plan


def _enforce_animation_style_mix(plan):
    """Keep the planner visually hybrid even when a model omits the optional style field."""
    scenes = plan.get("scenes") or []
    if len(scenes) < 4:
        return plan
    styles = {sc.get("animation_style", "vector_cinematic") for sc in scenes}
    if len(styles - {"vector_cinematic"}) >= 2:
        return plan

    def scene_text(sc):
        cue_text = " ".join(str(c.get("text", "")) for c in (plan.get("cues") or [])
                            if float(c.get("start", 0)) < float(sc.get("end", 0))
                            and float(c.get("end", 0)) > float(sc.get("start", 0)))
        return (str(sc.get("text", "")) + " " + cue_text).lower()

    candidates = [(i, sc, scene_text(sc)) for i, sc in enumerate(scenes)
                  if sc.get("animation_style", "vector_cinematic") == "vector_cinematic"
                  and not sc.get("split")]
    if not candidates:
        return plan

    def choose(pattern, fallback):
        rx = re.compile(pattern, re.I)
        return next((sc for _, sc, text in candidates if rx.search(text)), fallback)

    # A physical setting/action becomes a layered 2.5D shot.
    parallax = choose(r"\b(open|opened|close|closed|pick|picked|hold|held|reach|walk|enter|leave|place|put|take|turn|touch|hand|pill|bottle|door|desk|table)\b",
                      candidates[0][1])
    parallax["animation_style"] = "parallax_2_5d"

    # Comparisons and explanations get a deliberately different visual grammar.
    comic = choose(r"\b(before|after|instead|while|whereas|versus|\bvs\b|compare|compared|different)\b",
                   next((sc for _, sc, _ in candidates if sc is not parallax), None))
    if comic and comic is not parallax:
        comic["animation_style"] = "comic_panels"

    graphics = choose(r"\b(because|therefore|mechanism|process|expectation|brain|effect|cycle|signal|response|pattern)\b",
                      next((sc for _, sc, _ in candidates if sc not in (parallax, comic)), None))
    if graphics and graphics not in (parallax, comic):
        graphics["animation_style"] = "motion_graphics"

    return plan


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

    # Creator openings are deliberately not rewritten to a fixed bedroom/phone/host setup.
    # The model's story-specific opening is preserved.
    return warns



_FEMALE_NAME_HINTS = {
    "ava", "mia", "anna", "sara", "sarah", "samantha", "emma", "olivia", "sophia",
    "maya", "lily", "ella", "grace", "jane", "elizabeth", "rachel", "laura",
    "jessica", "megan", "nicole", "emily", "kate", "katie", "lucy", "nora", "alice",
}
_MALE_NAME_HINTS = {
    "leo", "david", "jack", "john", "michael", "mark", "daniel", "robert", "james",
    "william", "richard", "thomas", "george", "alex", "sam", "ben", "kai", "jason",
    "ryan", "chris", "matt", "matthew", "andrew", "joseph", "peter", "paul", "henry",
}
_GENERIC_ACTOR_IDS = {"lead", "main", "main_character", "protagonist", "hero", "host", "narrator", "character"}


def _story_text(plan):
    return " ".join(str(cue.get("text", "")) for cue in (plan.get("cues") or [])).strip()


def _infer_story_lead_name(plan):
    """Recover a clearly introduced first name for the rule director's generic host actor."""
    cues = plan.get("cues") or []
    opening = " ".join(str(cue.get("text", "")) for cue in cues[:6])
    patterns = (
        r"\blet['’]s call (?:him|her|them) ([A-Z][a-z]{1,19})\b",
        r"\b(?:his|her|their) name (?:was|is) ([A-Z][a-z]{1,19})\b",
        r"\b(?:a|the) (?:man|woman|boy|girl|person) named ([A-Z][a-z]{1,19})\b",
        r"\b(?:a|the) (?:man|woman|boy|girl|person) called ([A-Z][a-z]{1,19})\b",
    )
    for pattern in patterns:
        match = re.search(pattern, opening, re.I)
        if match:
            return match.group(1).lower()
    return None


def _walk_scene_actors(scene):
    for actor in scene.get("actors") or []:
        if isinstance(actor, dict):
            yield actor
    for child in (scene.get("split") or {}).values():
        if isinstance(child, dict):
            yield from _walk_scene_actors(child)


def _demote_default_host(plan):
    """Do not let rule/LLM plans silently turn every unnamed lead into the channel mascot."""
    story = _story_text(plan)
    if re.search(r"\bleo\b", story, re.I):
        return []
    lead_name = _infer_story_lead_name(plan)
    new_id = lead_name or "protagonist"
    warnings = []
    for scene in plan.get("scenes") or []:
        for actor in _walk_scene_actors(scene):
            if str(actor.get("id", "")).lower() != "leo":
                continue
            actor["id"] = new_id
            warnings.append("%s: replaced default Leo host identity with story lead '%s'" %
                            (scene.get("id", "scene"), new_id))
            for prop in scene.get("props") or []:
                if prop.get("attach_to") == "leo":
                    prop["attach_to"] = new_id
            camera = scene.get("camera") or {}
            if camera.get("actor") == "leo":
                camera["actor"] = new_id
    return sorted(set(warnings))


def _diversify_named_cast(plan):
    """Give each named lead a stable, story-seeded look; never reuse the host as a default."""
    story = _story_text(plan).lower()
    fingerprint = hashlib.sha256(story.encode("utf-8")).hexdigest()
    lead_name = _infer_story_lead_name(plan)
    female_looks = ("ava", "mia")
    male_looks = ("sam", "ben", "kai")
    chosen = {}
    warnings = []
    for scene in plan.get("scenes") or []:
        for actor in _walk_scene_actors(scene):
            actor_id = re.sub(r"[^a-z0-9_]+", "_", str(actor.get("id", "")).lower()).strip("_")
            if not actor_id or actor_id == "leo":
                continue
            current_look = actor.get("look")
            # Keep age/medical specialist rigs intact. A named lead using one of the
            # general cast silhouettes gets a per-story assignment, even if the
            # model repeatedly chooses the same look across different videos.
            if current_look in ("elder_man", "doctor"):
                continue
            is_named_lead = bool(lead_name and actor_id == lead_name)
            is_mascot_assignment = current_look == "leo"
            if not is_named_lead and not is_mascot_assignment:
                continue
            if actor_id in _FEMALE_NAME_HINTS:
                pool = female_looks
            elif actor_id in _MALE_NAME_HINTS or actor_id in _GENERIC_ACTOR_IDS:
                pool = male_looks
            elif current_look == "leo":
                # If the planner chose Leo's masculine silhouette for an unnamed
                # role, replace it with a non-host masculine silhouette.
                pool = male_looks
            else:
                continue
            if actor_id not in chosen:
                digest = hashlib.sha256((fingerprint + ":" + actor_id).encode("utf-8")).digest()
                chosen[actor_id] = pool[int.from_bytes(digest[:4], "big") % len(pool)]
            previous_look = current_look
            actor["look"] = chosen[actor_id]
            if previous_look != actor["look"]:
                warnings.append("%s: assigned story-specific cast look '%s'" %
                                (actor.get("id", "actor"), actor["look"]))
    return sorted(set(warnings))



def _story_world(segs):
    """Classify the story's dominant subject and return a concrete visual-world brief."""
    story = " ".join(str(segment.get("text", "")) for segment in segs).lower()
    worlds = (
        ("money_status", "Money, Status & Financial Freedom",
         ("money", "rich", "broke", "saving", "savings", "spend", "spending", "invest", "investment",
          "dollar", "payday", "salary", "rent", "loan", "budget", "cash", "bank", "credit", "debt", "purchase"),
         "Build a material world: US homes, supermarket aisles, checkout lanes, bank interiors, "
         "kitchen meal prep, receipts, price tags, wallets, cash and clear financial comparisons. Stage "
         "payday and savings as a visible paycheck-to-savings transfer; stage lunch spending at a diner or "
         "checkout and home cooking in a real kitchen; stage car loans at a dealership or parking lot; stage "
         "promotion in a meeting room; stage buying or paying off a house with a complete residential exterior; "
         "stage retirement in a lived-in home, porch or garden. Use named objects and physical interactions, "
         "not floating circles alone. Use no more than TWO abstract-background scenes in the whole video, "
         "reserved for a clear visual comparison such as public appearance versus private financial security. "
         "Never use abstract for a real action such as moving money or buying a home."),
        ("social_pressure", "Social Pressure & Group Behaviour",
         ("party", "friends", "friend", "crowd", "group", "peer", "popular", "lonely", "rejection",
          "judged", "staring", "embarrass", "belong", "social", "classmates", "strangers", "audience"),
         "Build social spaces with groups that have different body language: school cafeteria, party, queue, "
         "public transit, sports stands or a crowded street. Use crowd scale, distance, eye-lines and empty "
         "space to show belonging, exclusion and perceived attention. Do not solve every beat with one isolated "
         "person standing in a room."),
        ("learning_growth", "Learning, School & Personal Growth",
         ("school", "student", "teacher", "classroom", "exam", "grade", "homework", "college", "lesson",
          "learning", "learned", "study", "studied", "test paper", "graduation", "principal", "campus"),
         "Build an educational world: classroom rows, school corridors, library stacks, lockers, playgrounds, "
         "exam desks, notebooks, graded papers and real teacher/student interactions. Show time passing and "
         "growth through changing work, environments and meaningful objects, not repetitive walking shots."),
        ("health_habits", "Health, Habits & the Body",
         ("doctor", "hospital", "patient", "health", "sugar", "sleep", "exercise", "workout", "food", "diet",
          "pain", "heart", "medicine", "clinic", "gym", "habit", "tired", "recovery", "breathing"),
         "Build grounded health environments: examination rooms, kitchens, bedrooms, gyms, parks and recovery "
         "spaces. Use anatomically simple body diagrams, food packaging, medical equipment and habit objects "
         "only when relevant. Balance people-led scenes with close-ups of the body or the specific object."),
        ("memory_attention", "Memory, Attention & Perception",
         ("memory", "remember", "forgot", "forget", "attention", "focus", "recall", "distraction", "notice",
          "perception", "blind", "concentration", "recognition", "illusion", "awareness"),
         "Use a distinctive visual grammar for the mind: archive shelves, layered corridors, fragmented rooms, "
         "magnified details, occlusion, split viewpoints, visual search fields and physical memory objects. "
         "Alternate real locations with carefully designed mental-space environments; avoid generic floating "
         "orbs unless they clarify the mechanism."),
        ("science_experiment", "Psychology Experiments & Evidence",
         ("experiment", "participant", "participants", "placebo", "research", "laboratory", "lab", "scientist",
          "study group", "control group", "trial", "hypothesis", "evidence", "researcher", "university study"),
         "Stage research as a real experiment: laboratory benches, observation rooms, participant groups, "
         "test materials, clipboards, measurement instruments and clear data visualizations. Show the setup, "
         "what participants experience, the comparison/control and the result as distinct visual beats. Do not "
         "invent scientific equipment or data not supported by the script."),
        ("workplace_power", "Work, Career & Power Dynamics",
         ("boss", "coworker", "coworkers", "manager", "promotion", "meeting", "office", "job", "career",
          "employee", "company", "layoff", "workplace", "colleague", "interview", "pay raise"),
         "Build varied work worlds: a real meeting room, warehouse, workshop, reception, elevator lobby, "
         "commute or office kitchen as the narration requires. Include several coworkers when the story is "
         "about status or power; use table geography, seating hierarchy and who controls the space."),
        ("relationships", "Relationships, Family & Trust",
         ("relationship", "partner", "marriage", "dating", "couple", "argument", "trust", "love", "mother",
          "father", "parent", "child", "family", "sibling", "husband", "wife", "breakup"),
         "Build intimate shared spaces: kitchen tables, family living rooms, doorways, restaurants, cars or "
         "shared public places. The visual story is in two-person blocking, posture, distance, shared objects "
         "and who turns away or reaches out. Use a real supporting cast, not one person representing everyone."),
        ("emotion_identity", "Emotion, Identity & Inner Conflict",
         ("anxiety", "fear", "shame", "confidence", "identity", "self-esteem", "stress", "jealousy", "anger",
          "grief", "insecure", "insecurity", "guilt", "emotion", "overthink", "worry"),
         "Create an expressive psychological world: mirrors, thresholds, shadows, crowded spaces, weather, "
         "silhouettes and carefully controlled color contrasts. Keep real-world situations visible; use a "
         "symbolic environment only for the internal mechanism or turning point."),
    )
    scored = []
    for key, label, tokens, guidance in worlds:
        score = sum(len(re.findall(r"(?<![a-z0-9_])" + re.escape(token) + r"(?![a-z0-9_])", story))
                    for token in tokens)
        scored.append((score, key, label, guidance))
    score, key, label, guidance = max(scored, key=lambda item: item[0])
    if score < 2:
        return ("human_story", "Human Behaviour Story",
                "Treat the script as a specific short film. Derive its locations, cast, objects, visual motif "
                "and scene changes from the actual events; do not force it into a stock office, bedroom or cafe.")
    return key, label, guidance


def _story_visual_profile(segs):
    """Give each script a stable, different composition bias without changing WISE-LAB's art style."""
    story = " ".join(str(segment.get("text", "")) for segment in segs).lower()
    digest = hashlib.sha256(story.encode("utf-8")).digest()
    profiles = (
        ("environment-led cinema",
         "Favor distinctive real locations, layered wide establishing shots, foreground framing and profile/silhouette action."),
        ("character-blocking drama",
         "Favor human relationships, two-shots, over-the-shoulder views, meaningful spacing and visible hand gestures."),
        ("hero-object storytelling",
         "Choose one concrete story object as a visual motif; use object inserts, close-ups and believable hand interaction."),
        ("psychology-metaphor editorial",
         "Pair grounded real-world scenes with a few story-specific visual metaphors, split comparisons and clean diagrams."),
    )
    return profiles[digest[0] % len(profiles)]

def _visual_signature(scene):
    """Compact signature for detecting repeated shot designs, not merely repeated locations."""
    actors = scene.get("actors") or []
    actor_sig = []
    for actor in actors:
        poses = actor.get("poses") or []
        first_pose = poses[0][1] if poses and isinstance(poses[0], (list, tuple)) and len(poses[0]) > 1 else ""
        actor_sig.append((actor.get("look", actor.get("id", "")), actor.get("view", "front"),
                          str(first_pose).split(":")[0]))
    props = tuple(sorted((p.get("type", ""), p.get("asset_id", "")) for p in (scene.get("props") or [])))
    camera = (scene.get("camera") or {}).get("preset", "hold")
    return (scene.get("background", ""), camera, tuple(actor_sig), props)


def _enforce_visual_diversity(plan):
    """Break genuinely repeated shot designs while preserving story-required locations."""
    warns, seen = [], set()
    views = ("front", "three_quarter", "side", "back")
    previous = None
    for index, scene in enumerate(plan.get("scenes") or []):
        if scene.get("split"):
            previous = None
            continue
        sig = _visual_signature(scene)
        repeated = sig in seen
        # Even when props differ, consecutive scenes in the same place should not
        # remain locked to the same framing and camera move.
        same_setup = False
        if previous is not None:
            same_setup = (
                scene.get("background") == previous.get("background")
                and (scene.get("camera") or {}).get("preset", "hold") ==
                    (previous.get("camera") or {}).get("preset", "hold")
                and tuple((a.get("look", a.get("id", "")), a.get("view", "front"))
                          for a in (scene.get("actors") or [])) ==
                    tuple((a.get("look", a.get("id", "")), a.get("view", "front"))
                          for a in (previous.get("actors") or []))
            )
        if repeated or same_setup:
            camera = scene.setdefault("camera", {})
            current = camera.get("preset", "hold")
            previous_preset = (previous.get("camera") or {}).get("preset", "hold") if previous else None
            preferred = ["wide_hold", "push_in", "pull_out", "truck_left", "truck_right",
                         "crane_up", "crane_down", "rack_focus", "hold"]
            candidate = next((c for c in preferred if c != current and c != previous_preset),
                             next((c for c in CAMERAS if c != current and c != previous_preset), current))
            camera_changed = "keys" not in camera and candidate != current
            if camera_changed:
                camera["preset"] = candidate
            # A keyframed move is intentional; vary actor view instead of silently
            # shadowing the authored camera track with an unused preset.
            if repeated or (same_setup and not camera_changed):
                for actor in scene.get("actors") or []:
                    old_view = actor.get("view", "front")
                    actor["view"] = views[(views.index(old_view) + 1) % len(views)] if old_view in views else "three_quarter"
            sig = _visual_signature(scene)
            warns.append("%s: changed shot grammar to prevent repeated visual composition" % scene.get("id", "scene"))
        seen.add(sig)
        previous = scene
    return warns


def _user_prompt(segs, fmt, hint, errors, prev):
    lines = ["FORMAT: %s" % fmt, "TOTAL: %.2f seconds" % segs[-1]["end"], "SEGMENT TIMINGS (immutable):"]
    lines += ["[%d] %.2f-%.2f | %s" % (i, s["start"], s["end"], s["text"]) for i, s in enumerate(segs)]
    opening = " ".join(s["text"].strip() for s in segs[:3])
    profile_name, profile_guidance = _story_visual_profile(segs)
    world_key, world_label, world_guidance = _story_world(segs)
    target_scenes = max(8, min(30, int(round(segs[-1]["end"] / 14.0))))
    pacing_guidance = (
        "SCENE COUNT AND PACING: Aim for about %d distinct visual scenes across this %.1f-second film. "
        "For long stories over one minute, never return fewer than %d scenes. Most scenes should cover one or "
        "two adjacent narration beats, usually 10-18 seconds. Never let one scene cover the rest of the script. "
        "Each separate action, decision, purchase, location change or time jump needs its own visual beat. "
        "When a location returns, change shot scale, camera angle, character blocking and story object."
        % (target_scenes, segs[-1]["end"], _minimum_scene_count(segs[-1]["end"]))
    )
    world_guardrail = ""
    if world_key == "money_status":
        world_guardrail = (
            "MONEY STORY GUARDRAIL: No more than TWO abstract backgrounds in the entire plan. "
            "Payday transfers, purchases, car decisions, promotions, house buying and retirement are "
            "physical story events and must be shown in a believable real setting with relevant objects."
        )
    lines += ["", "THIS STORY'S VISUAL WORLD: " + world_label + " [" + world_key + "]",
              world_guidance, pacing_guidance, world_guardrail,
              "Do not make this look like another video with a different protagonist. Change the actual settings, "
              "visual objects, scene architecture, supporting cast and dominant composition to match this script. "
              "Use custom_background for up to three locations that are not represented by a suitable catalog backdrop.",
              "THIS STORY'S COMPOSITION PROFILE: " + profile_name,
              profile_guidance,
              "This is a story-specific composition bias, not a new art style. Keep WISE-LAB's premium flat-vector/cinematic-comic identity, but let this profile change the dominant shot grammar.",
              "CAST RULE: Leo is only a named story character when the script itself says Leo. Do not use the host mascot for a protagonist named David, Jack, Anna, Alex or anyone else. Give named characters their own suitable non-host look.",
              "ENVIRONMENT RULE: the expanded catalog includes living_room, library, store, hospital, gym and bus_interior. Use the place actually described; do not cycle the same office/cafe/abstract templates.",
              "", "OPENING SHOT — STORY-SPECIFIC, NOT A TEMPLATE:",
              "Build the 0-second scene from this opening context: " + opening,
              "Choose a distinct setting, camera framing, angle and action that fit these exact words. " 
              "Do not begin with a generic centered standing host, generic room, or default phone-holding pose. " 
              "If this is only a character introduction, use the next sentence to find the real visual hook.",
              "A city/state name alone does NOT justify a road, taxi, bus or car. Add vehicles only when the narration names a vehicle or a driving/traffic event.",
              "Before finalizing, compare every scene with the whole video: do not reuse the same background + camera + actor pose/view + prop layout. Reuse a location only when the story stays there, and then change the action or shot composition."]
    if hint:
        lines += ["", "SCENE PLAN HINT FROM THE WRITER (follow where sensible):", hint]
    if errors:
        lines += ["", "YOUR PREVIOUS PLAN FAILED. Fix these problems and return the full corrected JSON:", errors if isinstance(errors, str) else "\n".join(errors)]
        if prev:
            lines += ["PREVIOUS OUTPUT (truncated):", prev[:3000]]
    lines += ["", "Return the scene plan JSON now."]
    return "\n".join(lines)


class HuggingFaceLoRALLM:
    """Optional local Hugging Face base model + PEFT LoRA adapter. Requires torch, transformers and peft."""
    def __init__(self, adapter=None, model=None, max_new_tokens=None):
        self.adapter = adapter or os.environ.get("WISELAB_LORA_ADAPTER")
        self.model_id = model or os.environ.get("WISELAB_LORA_BASE_MODEL", "Qwen/Qwen2.5-3B-Instruct")
        if not self.adapter:
            raise LLMError("set WISELAB_LORA_ADAPTER to a trained PEFT adapter directory or Hub repo")
        try:
            import torch
            from transformers import AutoModelForCausalLM, AutoTokenizer
            from peft import PeftModel
        except ImportError as e:
            raise LLMError("local LoRA backend dependencies missing; install training/requirements.txt") from e
        self.torch = torch
        dtype = torch.float16 if torch.cuda.is_available() else torch.float32
        kwargs = {"torch_dtype": dtype, "low_cpu_mem_usage": True}
        if torch.cuda.is_available():
            kwargs["device_map"] = "auto"
        try:
            self.tokenizer = AutoTokenizer.from_pretrained(self.model_id, trust_remote_code=False)
            base = AutoModelForCausalLM.from_pretrained(self.model_id, trust_remote_code=False, **kwargs)
            self.model = PeftModel.from_pretrained(base, self.adapter)
            if not torch.cuda.is_available():
                self.model.to("cpu")
            self.model.eval()
        except Exception as e:
            raise LLMError("could not load local LoRA adapter: %s" % e) from e
        self.max_new_tokens = int(max_new_tokens or os.environ.get("WISELAB_LORA_MAX_NEW_TOKENS", "8192"))

    def __call__(self, system, user):
        try:
            messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
            if getattr(self.tokenizer, "chat_template", None):
                prompt = self.tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
            else:
                prompt = "SYSTEM:\\n%s\\n\\nUSER:\\n%s\\n\\nASSISTANT:\\n" % (system, user)
            inputs = self.tokenizer(prompt, return_tensors="pt")
            device = next(self.model.parameters()).device
            inputs = {k: v.to(device) for k, v in inputs.items()}
            with self.torch.inference_mode():
                output = self.model.generate(**inputs, max_new_tokens=self.max_new_tokens,
                    do_sample=False, use_cache=True, pad_token_id=self.tokenizer.eos_token_id)
            generated = output[0, inputs["input_ids"].shape[1]:]
            return self.tokenizer.decode(generated, skip_special_tokens=True)
        except Exception as e:
            raise LLMError("local LoRA generation failed: %s" % e) from e


def _minimum_scene_count(total):
    """Long-form stories must be broken into real visual beats, not one held shot."""
    if total <= 60:
        return 1
    return max(6, min(36, int((total + 19.999) // 20)))


def _scene_plan_quality_problems(plan, segs):
    """Reject technically valid plans that visually abandon most of a long story."""
    total = float(segs[-1]["end"])
    required = _minimum_scene_count(total)
    scenes = sorted((scene for scene in plan.get("scenes", []) if isinstance(scene, dict)),
                    key=lambda scene: _num(scene.get("start"), 0.0))
    problems = []
    if len(scenes) < required:
        problems.append(
            "visual quality: only %d scenes for a %.1f-second story; at least %d distinct scenes are required. "
            "Create story-specific scenes throughout the narration; do not let the final scene absorb the remaining "
            "timeline." % (len(scenes), total, required)
        )
    spans = []
    for index, scene in enumerate(scenes):
        start = _num(scene.get("start"), 0.0)
        end = _num(scene.get("end"), _num(scenes[index + 1].get("start"), total)
                   if index + 1 < len(scenes) else total)
        spans.append((end - start, scene.get("id", "scene")))
    max_span = max(32.0, total * 0.12)
    too_long = [(duration, sid) for duration, sid in spans if duration > max_span]
    if too_long:
        duration, sid = max(too_long)
        problems.append(
            "visual quality: scene %s lasts %.1f seconds (maximum %.1f). Split it into separate narrated events "
            "with different settings, actions, object shots or character blocking." % (sid, duration, max_span)
        )
    return problems



class Brain:
    """llm: callable(system:str, user:str)->str. Pass GeminiLLM() for Gemini; any callable works (tests use a fake)."""

    def __init__(self, llm=None, max_tries=3, fallback=True):
        self.llm, self.max_tries, self.fallback = llm, max_tries, fallback

    def plan(self, narration, fmt="16:9", fps=30, total=None, hint=None):
        segs = _segments(narration, total)
        report = {"source": None, "tries": 0, "warnings": [], "errors": []}
        errors = prev = None
        for attempt in range(1, self.max_tries + 1 if self.llm else 1):
            report["tries"] = attempt
            try:
                prev = self.llm(SYSTEM, _user_prompt(segs, fmt, hint, errors, prev))
                plan, warns = repair_plan(extract_json(prev), segs, fmt, fps)
                plan = _enforce_story_actions(plan)
                plan = _enforce_money_visuals(plan)
                plan = _enforce_animation_style_mix(plan)
                warns.extend(_enforce_opening_hook(plan))
                warns.extend(_demote_default_host(plan))
                warns.extend(_diversify_named_cast(plan))
                warns.extend(_enforce_visual_diversity(plan))
            except LLMError as e:
                report["errors"].append(str(e))
                break  # network/key problems will not fix themselves
            except ValueError as e:
                errors = str(e)
                report["errors"].append(errors)
                continue
            quality_problems = _scene_plan_quality_problems(plan, segs)
            if quality_problems:
                errors = quality_problems
                report["errors"].extend(quality_problems)
                continue
            problems = check_plan(plan)
            if not problems:
                world_key, world_label, _ = _story_world(segs)
                plan["visual_world"] = {"key": world_key, "label": world_label}
                report.update(source="llm", warnings=warns, visual_world=world_key)
                return plan, report
            errors = problems
            report["errors"].extend(problems)
        if not self.fallback:
            raise RuntimeError("LLM plan failed: %s" % "; ".join(map(str, report["errors"][-3:])))
        plan = plan_from_narration(segs, fmt=fmt, fps=fps)
        plan["cues"] = segs
        plan = _enforce_money_visuals(plan)
        plan = _enforce_animation_style_mix(plan)
        opening_warnings = _enforce_opening_hook(plan)
        cast_warnings = _demote_default_host(plan)
        cast_warnings.extend(_diversify_named_cast(plan))
        diversity_warnings = _enforce_visual_diversity(plan)
        world_key, world_label, _ = _story_world(segs)
        plan["visual_world"] = {"key": world_key, "label": world_label}
        report.update(source="rules-fallback", warnings=opening_warnings + cast_warnings + diversity_warnings,
                      visual_world=world_key)
        return plan, report
