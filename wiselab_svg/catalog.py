""""Machine-readable capability catalog. The LLM prompt is generated from this, so the brain can only
ask for things the renderer really has (a unit test fails if a prop lacks docs or an example)."""
from .backgrounds import BACKGROUNDS
from .character import POSES, HOLD, ACTION_TYPES
from .palette import MOODS, LOOKS
from .props import PROPS
from .asset_library import ASSET_CATALOG, ASSET_DOCS, ASSET_EXAMPLES

CAMERAS = ["push_in", "pull_out", "dolly_in", "dolly_out", "pan_left", "pan_right", "truck_left", "truck_right", "crane_up", "crane_down", "hold", "wide_hold", "focus", "rack_focus"]
TRANSITIONS = ["fade", "slide", "iris", "wipe", "zoom"]
DYNAMIC_POSES = ["walk", "wave", "talk", "gesture", "explain", "shrug", "nod", "fidget", "write", "point_left"]
ICONS = ["question", "exclaim", "heart", "warning", "clock", "bulb", "eye", "x", "check", "people", "brain",
         "magnifier", "star", "phone", "tshirt", "spark"]

ANIMATION_STYLE_DOCS = {
    "vector_cinematic": "premium 2D vector character rig, detailed props and cinematic camera language",
    "parallax_2_5d": "separate back/mid/front transparent planes; FFmpeg raster compositor adds depth parallax and subtle atmospheric separation",
    "comic_panels": "split compositions for before/after, memory, contrast or simultaneous viewpoints; raster finishing adds ink frame and panel gutters",
    "motion_graphics": "editorial diagrams, timelines, comparison charts and causal models with purposeful animated reveals",
    "object_macro": "hero-object insert with a close focus camera and readable scale; the object must carry the narrated beat",
    "atmospheric_cinema": "environment-led emotional shots with restrained light, weather, grain and negative space",
}

BACKGROUND_DOCS = {
    "bedroom": "private bedroom, night, sleep, solitude and self-reflection (bed, lamp, window)",
    "living_room": "shared home life, family conversations, waiting or quiet domestic moments (sofa, gallery wall, coffee table)",
    "office": "work, meetings, productivity, pressure (desks, skyline window, whiteboard)",
    "classroom": "learning, school, being judged (chalkboard, desks)",
    "library": "research, reading, studying and quiet public spaces (tall book stacks, reading tables)",
    "cafe": "small coffee shop, social talk and relaxed conversation (brick wall, counter)",
    "store": "shopping, buying decisions, retail aisles and consumer behaviour (stocked shelves, checkout)",
    "hospital": "medical visits, care, diagnosis or recovery (clinical bed, monitor, privacy curtain)",
    "gym": "exercise, training, discipline and physical effort (mirrors, weights, treadmill)",
    "bus_interior": "public transport, commuting and conversations while travelling (bus windows, paired seats, grab rails)",
    "park": "calm, walking, outdoors, change of pace (trees, path, sky)",
    "street": "commute, city, strangers, public transport (skyline, road, cars)",
    "social": "party, crowd, audience, being watched (string lights, silhouettes)",
    "abstract": "pure concepts, diagrams, cause and effect (grid, orbs) - no real place",
    "corridor": "memory, past, transition, doors (one-point perspective hallway)",
}

PROP_DOCS = {
    "chair": "x,y,dir(1|-1). Seat top is 80 above y; seat an actor with x equal to chair x and pose 'sit...'.",
    "workstation": "x,y,w,glow. Desk + laptop + mug. Pair with a chair ~300 left of x; actor pose 'sit+type'.",
    "cafe_table": "x,y. Round table with two steaming cups. Use z=55 to put it in front of legs.",
    "plant": "x,y,scale.", "lamp": "x,y,on(0-1).", "tree": "x,y,scale,leaf,leaf2.", "bench": "x,y.",
    "bookshelf": "x,y.", "clock": "x,y,r,speed. speed>1 = time passing quickly.",
    "board": "x,y,w,h,title,pts[[0-1,0-1]...],progress(0-1, keyframes) - whiteboard chart that draws itself.",
    "bus": "x(keyframes to drive past),y(~900),color.", "car": "x,y,color,scale (default 1.8; use 1.8-2.2 for a prominent story vehicle).",
    "wallet": "Story prop: wallet close-up. x,y,w,h,color,opened(0-1),cash(bool),scale.",
    "photo": "Story prop: framed photograph of people. x,y,w,h,color,people(1-3),scale.",
    "phone_charger": "Phone connected by a visible cable to a wall plug, resting on a counter. x,y.",
    "rain": "Animated weather overlay. x,y,w,h,count,color,speed,seed. Use count 40-120 for visible rain.",
    "bus_stop": "Roadside bus-stop sign and shelter. x,y,w,h,color.",
    "spotlight": "Attention/self-consciousness beam drawn UNDER actors. target[x,y],source[x,y],radius,intensity(0-1 keyframes),sway.",
    "spotlight_dim": "Darkens everything except an oval hole. target,radius,dim(0-0.7 keyframes),hole[rx,ry]. Always pair with spotlight.",
    "eyes_watching": "Many eyes turned to target = perceived scrutiny. target[x,y],area[x0,y0,x1,y1],count,size,stagger.",
    "watchers": "Bystanders (secondary characters). xs[x...],looks['ava','sam','mia','ben','kai'],phone(true=busy with phone),toward,focus,scale.",
    "mirror": "Self-perception. x,y,w,h,look,pose_a,pose_b,morph(0-1 keyframes),distort[sx,sy keyframes],tint(css colour). Reflection morphs pose_a->pose_b.",
    "door": "Memory/transition. x,y,w,h,open(0-1 keyframes),glow(css colour).",
    "thought_bubble": "Internal thought. x,y,w,h,icon(see icons),text,from[dx,dy] tail towards the head. Auto pops in.",
    "speech_bubble": "Dialogue. x,y,text,tail[dx,dy],wrap(chars/line). Auto pops in.",
    "icon_badge": "Floating icon. x,y,size,icon,color. Auto pops in.",
    "ripple": "Expanding rings (attention/impact). x,y,count,color,radius.",
    "arrow": "Animated pointer. from[x,y],to[x,y],color,t0,dur,curve.",
    "chain": "Cause->effect sequence. x,y,nodes[{label(<=3 words),icon,color}],t0,step,gap. Vertical on 9:16.",
    "compare_orbs": "Scale change: how big it feels vs is. x,y,a{label,color},b{label,color},a_r(keyframes),b_r. Auto pops in.",
    "particles": "Ambient floating dots. x,y,count,color,w,h,seed.",
    "asset": "Curated detailed library object. Required asset_id from ASSET LIBRARY; x,y,scale(0.65-1.5),tilt(-18..18 degrees),motion(float|still). Hero assets receive a contact shadow, subtle extrusion and highlight for dimensional 2.5D vector design. Use story-specific assets.",
    "custom_svg": "One safe model-generated SVG fragment for a story-critical object missing from the library; svg,x,y,scale.",
    "banner": "Optional editorial ribbon for a short chapter beat, named object or factual reveal; title (1-5 words), optional subtitle, x,y,w,h,color,accent. Use at most one per scene; never as subtitles or repeated filler.",
}

# Minimal valid configuration for each prop (used by tests and as prompt examples).
PROP_EXAMPLES = {
    "chair": {"x": 0, "y": 720}, "workstation": {"x": 200, "y": 720}, "cafe_table": {"x": 200, "y": 740},
    "plant": {"x": 100, "y": 720}, "lamp": {"x": 100, "y": 720}, "tree": {"x": 100, "y": 730}, "bench": {"x": 100, "y": 740},
    "bookshelf": {"x": 100, "y": 720}, "clock": {"x": 100, "y": 200}, "board": {"x": 100, "y": 450, "progress": [[0, 0], [2, 1]]},
    "bus": {"x": [[0, 600], [4, -600]], "y": 900}, "car": {"x": 100, "y": 850, "scale": 1.8},
    "wallet": {"x": 120, "y": 650, "opened": 0.5, "cash": True},
    "phone_charger": {"x": 0, "y": 720},
    "photo": {"x": 220, "y": 340, "people": 2},
    "rain": {"x": 0, "y": 420, "count": 70, "speed": 520},
    "bus_stop": {"x": 350, "y": 740},
    "spotlight": {"target": [0, 720], "radius": 160, "intensity": [[0, 0], [1, 1]]},
    "spotlight_dim": {"target": [0, 720], "radius": 160, "dim": [[0, 0], [1, 0.5]], "hole": [200, 320]},
    "eyes_watching": {"target": [0, 500], "area": [-400, 100, 400, 400], "count": 8},
    "watchers": {"xs": [-300, 300], "phone": True},
    "mirror": {"x": 250, "y": 720, "pose_a": "stand", "pose_b": "worry", "morph": [[0, 0], [2, 1]], "distort": [[0, [1, 1]], [2, [1.1, 1.05]]]},
    "door": {"x": 100, "y": 720, "open": [[0, 0], [2, 1]]},
    "thought_bubble": {"x": 150, "y": 270, "icon": "question", "from": [-100, 110]},
    "speech_bubble": {"x": 150, "y": 250, "text": "Hello there"},
    "icon_badge": {"x": 100, "y": 250, "icon": "heart"}, "ripple": {"x": 0, "y": 500},
    "arrow": {"from": [-200, 300], "to": [100, 450]},
    "chain": {"x": 0, "y": 480, "nodes": [{"label": "Trigger", "icon": "bulb"}, {"label": "Worry", "icon": "warning"}, {"label": "Avoid", "icon": "x"}]},
    "compare_orbs": {"x": 0, "y": 470, "a": {"label": "Feels"}, "b": {"label": "Is"}, "a_r": 120, "b_r": 50},
    "particles": {"x": 0, "y": 400, "count": 12},
    "asset": {"asset_id": "smartphone", "x": 180, "y": 690, "scale": 1.0, "tilt": -6},
    "custom_svg": {"svg": "<g><rect x='-30' y='-50' width='60' height='50' fill='#D9EAF7'/><circle cx='0' cy='-25' r='8' fill='#2A9D8F'/></g>", "x": 180, "y": 690},
    "banner": {"title": "THE TURNING POINT", "subtitle": "A small decision changes everything", "x": 0, "y": 150, "w": 560, "h": 100},
}


def capabilities():
    return {
        "backgrounds": {k: BACKGROUND_DOCS.get(k, "") for k in BACKGROUNDS},
        "moods": list(MOODS),
        "looks": list(LOOKS),
        "poses_static": sorted(POSES),
        "poses_dynamic": DYNAMIC_POSES,
        "character_views": ["front", "three_quarter", "side", "back"],
        "pose_syntax": "Combine with '+', e.g. 'sit+type', 'sit+worry', 'stand+think'. Walk speed: 'walk:0.8'.",
        "hold_items": sorted(HOLD),
        "character_actions": sorted(ACTION_TYPES),
        "action_syntax": "Actor actions are scene-local timed objects: {type,start,duration,hand,target}. target=[world_x,world_y]. Sequence reach/grasp/pick_up/carry/put_down/release; attach props with attach_to, attach_hand, attach_window and optional release_to.",
        "cameras": CAMERAS,
        "transitions": TRANSITIONS,
        "animation_styles": ANIMATION_STYLE_DOCS,
        "icons": ICONS,
        "props": {k: PROP_DOCS.get(k, "") for k in PROPS},
        "assets": ASSET_CATALOG,
    }


def prompt_catalog():
    c = capabilities()
    lines = ["ANIMATION STYLES:"] + ["  %s: %s" % kv for kv in c["animation_styles"].items()]
    lines += ["BACKGROUNDS:"] + ["  %s: %s" % kv for kv in c["backgrounds"].items()]
    lines += ["MOODS: " + ", ".join(c["moods"]) + "  (anxious = tense/uneasy, dusk/night = introspective, warm = comfort, cool = clinical/analytic)",
              "LOOKS (characters): choose the look that fits each story role; ava, sam, mia, ben, kai, leo, elder_man (silver hair, moustache, age lines), doctor (white-coat medical professional). The Leo look is the WISE-LAB host mascot: use it ONLY when the scripted character is actually named Leo or the user explicitly requests the host. Never assign Leo to David, Jack, Anna, Alex or another named protagonist. Use distinct non-host looks for story cast and keep each person consistent across all scenes. Use look='elder_man' for every elderly man and look='doctor' for doctors.",
              "POSES: " + ", ".join(c["poses_static"]) + " | dynamic: " + ", ".join(c["poses_dynamic"]),
              "POSE SYNTAX: " + c["pose_syntax"],
              "CHARACTER VIEWS: actor.view = front | three_quarter | side | back. Use side for profile scenes and back when facing away; vary views across scenes.",
              "HOLD ITEMS (actor.hold): " + ", ".join(c["hold_items"]),
              "CHARACTER ACTIONS (actor.actions): " + ", ".join(c["character_actions"]),
              "ACTION TIMELINE: " + c["action_syntax"],
              "For physical interactions, author a timeline: reach toward the object's actual world position, grasp/pick_up, carry or push/pull, then put_down/release. Example actor actions: [{\"type\":\"reach\",\"start\":0.2,\"duration\":0.55,\"target\":[180,590]},{\"type\":\"grasp\",\"start\":0.8,\"duration\":0.2}]. Attach the matching prop using {attach_to:actor_id,attach_hand:right,attach_window:[0.8,2.6],release_to:[180,690]}. Keep action timing and object timing coordinated; do not leave props floating independently.",
              "CUSTOM SVG: use custom_svg only when a story-critical object is missing from the asset library; svg is a safe primitive-shape fragment, positioned with x/y/scale.",
              "CAMERAS: " + ", ".join(c["cameras"]) + "  (focus/rack_focus use camera.actor or target:[x,y] and optional zoom; pan/truck/crane accept travel; push_in/dolly_in, hold and wide_hold accept zoom; wide_hold defaults to 0.92; shake is optional 0..1 and defaults off)",
              "TRANSITIONS: " + ", ".join(c["transitions"]),
              "ICONS: " + ", ".join(c["icons"]), "PROPS:"]
    lines += ["  %s: %s" % kv for kv in c["props"].items()]
    lines += ["ASSET LIBRARY (exact asset_id values):"]
    lines += ["  %s [%s]: %s" % (n, m["category"], m["description"]) for n, m in ASSET_CATALOG.items()]
    return "\n".join(lines)
