"""Reusable, renderer-local WISE-LAB visual asset library (120 named assets)."""
import math
import re
import xml.etree.ElementTree as ET
from .util import f, g, T, S, R

_GROUPS = {
 "home":"bed sofa armchair bedside_table wardrobe window curtain rug mirror wall_clock bookshelf houseplant floor_lamp ceiling_light picture_frame house mailbox house_keys family_photo".split(),
 "kitchen":"refrigerator oven microwave kettle toaster saucepan frying_pan plate sandwich salad fruit_bowl water_glass coffee_mug dining_table kitchen_sink cutting_board".split(),
 "technology":"smartphone tablet laptop desktop_monitor headphones earbuds smartwatch game_controller camera television wifi_router".split(),
 "study":"open_book notebook textbook pencil pen pencil_case backpack desk_calendar sticky_notes paper_stack calculator graduation_cap lunchbox report_card envelope".split(),
 "health":"brain heart lungs medical_cross medicine_bottle thermometer stethoscope first_aid_kit sleep_mask water_bottle yoga_mat".split(),
 "finance":"cash_stack cash_bill coin_stack credit_card coin_purse bank_building receipt shopping_cart price_tag piggy_bank investment_chart wallet_coin".split(),
 "transport":"car_taxi city_bus bicycle scooter train airplane traffic_light road_sign suitcase".split(),
 "social":"chat_bubbles message_notification phone_call group_people handshake gift_party birthday_cake coffee_to_go".split(),
 "psychology":"dopamine_spark habit_loop stress_cloud anxiety_knot focus_target thought_cloud idea_bulb memory_folder brain_network sleep_cycle progress_badge".split(),
 "fitness":"running_shoe dumbbell kettlebell stopwatch bicycle_helmet jump_rope sports_ball medal protein_shaker baseball_glove skateboard trophy".split(),
 "nature":"potted_plant leafy_tree flower_cloud sun moon_stars rain_cloud mountain_cloud ocean_wave butterfly".split(),
 "animals":"dog cat bird horse rabbit".split(),
 "work":"office_chair conference_table presentation_screen briefcase desk_lamp filing_cabinet office_badge laptop_stand task_checklist".split(),
}
_COLORS = ["#2A9D8F","#E76F51","#E9C46A","#6C5CE7","#457B9D","#F4A261","#56A3A6","#D66BA0"]
ASSET_CATALOG = {}
for category, names in _GROUPS.items():
    for i, name in enumerate(names):
        ASSET_CATALOG[name] = {"category":category,"description":name.replace("_"," "),"color":_COLORS[(i+len(category))%len(_COLORS)]}
_ASSET_VISUAL_GUIDES = {
    "cash_stack": "recognizable layered stack of green US-style banknotes with a visible dollar emblem",
    "cash_bill": "single large US-style banknote with border engraving and a clear dollar emblem",
    "coin_stack": "several thick gold coins stacked in a readable pile",
    "credit_card": "recognizable bank card with chip and stripe; use only for card payments",
    "coin_purse": "open coin purse with visible coins",
    "wallet_coin": "leather wallet with a prominent dollar coin",
    "piggy_bank": "pink piggy bank with coin slot and a coin being saved",
    "bank_building": "recognizable bank building with columns and dollar emblem",
    "receipt": "long paper checkout receipt with item lines and a total",
    "investment_chart": "rising investment bars and an upward trend line",
    "price_tag": "hanging price tag with a clear dollar symbol",
}
ASSET_DOCS = {n:"%s story object; use when narration mentions or strongly implies %s. Visual: %s. Params: x,y,scale(0.65-1.5),show."%(v["category"],v["description"],_ASSET_VISUAL_GUIDES.get(n,v["description"])) for n,v in ASSET_CATALOG.items()}
ASSET_EXAMPLES = {n:{"asset_id":n,"x":180,"y":690,"scale":1.0} for n in ASSET_CATALOG}


# Safe model-generated SVG fallback for story-critical objects missing from the library.
_SVG_TAGS = {"g", "rect", "circle", "ellipse", "line", "path", "polygon", "polyline", "text", "tspan"}
_SVG_ATTRS = {"x","y","x1","y1","x2","y2","cx","cy","r","rx","ry","width","height","d","points",
              "fill","fill-opacity","stroke","stroke-width","stroke-linecap","stroke-linejoin",
              "stroke-dasharray","opacity","transform","font-size","font-weight","text-anchor","dominant-baseline"}
_SVG_COLOR = re.compile(r"^(?:#[0-9a-fA-F]{3,8}|none|white|black|red|green|blue|orange|purple|pink|gray|grey|gold|transparent)$")
_SVG_PATH = re.compile(r"^[MmLlHhVvCcSsQqTtAaZz0-9eE.,+\- ]+$")
_SVG_TRANSFORM = re.compile(r"^(?:(?:translate|scale|rotate)\([-+0-9.eE, ]+\)\s*)+$")

def sanitize_custom_svg(source, max_chars=6000, max_elements=80, min_elements=2):
    """Validate a compact SVG fragment and return sanitized vector markup.

    Limits are configurable for full-frame environments, while the stricter
    defaults remain in place for ordinary foreground props.
    """
    if not isinstance(source, str) or not source.strip() or len(source) > max_chars:
        raise ValueError("custom SVG must be a non-empty fragment under %d characters" % max_chars)
    try:
        root = ET.fromstring('<svg xmlns="http://www.w3.org/2000/svg" viewBox="-200 -260 400 260">' + source + '</svg>')
    except ET.ParseError as exc:
        raise ValueError("custom SVG is not well-formed XML: %s" % exc)
    count = 0
    for el in root.iter():
        if el is root:
            continue
        count += 1
        tag = el.tag.split("}")[-1] if isinstance(el.tag, str) else ""
        if tag not in _SVG_TAGS:
            raise ValueError("custom SVG element <%s> is not allowed" % tag)
        if count > max_elements:
            raise ValueError("custom SVG exceeds %d elements" % max_elements)
        if el.text and len(el.text) > 120:
            raise ValueError("custom SVG text is too long")
        for raw_key, value in list(el.attrib.items()):
            key = raw_key.split("}")[-1]
            if tag == "rect" and key in ("w", "h"):
                canonical = "width" if key == "w" else "height"
                if canonical in el.attrib:
                    raise ValueError("custom SVG rectangle has conflicting %s and %s attributes" %
                                     (key, canonical))
                el.set(canonical, value)
                del el.attrib[raw_key]
                key = canonical
            if key not in _SVG_ATTRS:
                raise ValueError("custom SVG attribute %s is not allowed" % key)
            if len(value) > 220 or "url(" in value.lower() or "http" in value.lower() or "javascript" in value.lower():
                raise ValueError("custom SVG contains an unsafe attribute value")
            if key in ("fill", "stroke") and not _SVG_COLOR.fullmatch(value.strip()):
                raise ValueError("custom SVG uses an unsupported color")
            if key == "d" and not _SVG_PATH.fullmatch(value.strip()):
                raise ValueError("custom SVG path contains unsupported syntax")
            if key == "transform" and not _SVG_TRANSFORM.fullmatch(value.strip()):
                raise ValueError("custom SVG transform is not allowed")
    if count < min_elements:
        raise ValueError("custom SVG needs at least %d vector elements" % min_elements)
    ET.register_namespace("", "http://www.w3.org/2000/svg")
    return "".join(ET.tostring(child, encoding="unicode") for child in list(root))

def sanitize_custom_background(source):
    """Validate a complete, full-bleed world-space background generated for one scene."""
    art = sanitize_custom_svg(source, max_chars=12000, max_elements=180, min_elements=8)
    root = ET.fromstring('<svg xmlns="http://www.w3.org/2000/svg" viewBox="-2400 -900 4800 2600">' + art + '</svg>')
    full_bleed = False
    for el in root.iter():
        if el.tag.split("}")[-1] != "rect":
            continue
        try:
            x, y = float(el.get("x", "0")), float(el.get("y", "0"))
            width, height = float(el.get("width", "0")), float(el.get("height", "0"))
        except ValueError:
            continue
        if x <= -1800 and y <= -600 and width >= 4000 and height >= 2000:
            full_bleed = True
            break
    if not full_bleed:
        raise ValueError("custom background needs a full-bleed world-space rectangle")
    return art


def render_custom_svg(ctx, t, P, age, rem):
    try:
        art = sanitize_custom_svg(P.raw("svg", ""))
    except ValueError:
        return ""
    return g(art, T(P.get("x", t, 0), P.get("y", t, 720)) + " " + S(P.get("scale", t, 1.0)))

def render_asset(ctx,t,P,age,rem):
    """Draw a named detailed vector object; optional gentle float for conceptual graphics."""
    name=P.raw("asset_id","")
    meta=ASSET_CATALOG.get(name,ASSET_CATALOG["idea_bulb"])
    c=P.raw("color",meta["color"]); ink="#26364A"
    family=meta["category"]
    if name=="coffee_mug":
        art='<path d="M-70 -142 H55 V-34 Q55 0 -8 0 H-28 Q-70 0 -70 -34 Z" fill="%s" stroke="%s" stroke-width="8"/><path d="M55 -116 H80 Q116 -116 116 -78 Q116 -40 55 -40" fill="none" stroke="%s" stroke-width="11"/><path d="M-40 -170 Q-58 -192 -38 -214 M0 -170 Q-18 -192 2 -214" fill="none" stroke="%s" stroke-width="6" stroke-linecap="round"/><path d="M-56 -116 H40" stroke="#fff" stroke-width="7" opacity=".7"/>'%(c,ink,ink,ink)
    elif name=="butterfly":
        art='<ellipse cx="-48" cy="-96" rx="52" ry="70" transform="rotate(-28 -48 -96)" fill="%s" stroke="%s" stroke-width="7"/><ellipse cx="48" cy="-96" rx="52" ry="70" transform="rotate(28 48 -96)" fill="%s" stroke="%s" stroke-width="7"/><ellipse cx="-42" cy="-18" rx="34" ry="46" transform="rotate(-32 -42 -18)" fill="#F4A261" stroke="%s" stroke-width="6"/><ellipse cx="42" cy="-18" rx="34" ry="46" transform="rotate(32 42 -18)" fill="#F4A261" stroke="%s" stroke-width="6"/><path d="M0 -150 V12 M0 -138 Q-34 -184 -50 -168 M0 -138 Q34 -184 50 -168" stroke="%s" stroke-width="9" stroke-linecap="round"/><circle cx="-48" cy="-96" r="10" fill="#fff"/><circle cx="48" cy="-96" r="10" fill="#fff"/>'%(c,ink,c,ink,ink,ink,ink)
    elif name=="dog":
        art='<ellipse cx="-8" cy="-54" rx="76" ry="48" fill="%s" stroke="%s" stroke-width="8"/><circle cx="62" cy="-112" r="42" fill="%s" stroke="%s" stroke-width="8"/><path d="M35 -140 Q-2 -192 4 -116 Q16 -92 42 -111 Z M83 -140 Q120 -188 112 -110 Q102 -91 84 -108 Z" fill="#8B5E4A" stroke="%s" stroke-width="7"/><ellipse cx="78" cy="-92" rx="19" ry="13" fill="#F7D7C4"/><circle cx="73" cy="-119" r="5" fill="%s"/><circle cx="96" cy="-119" r="5" fill="%s"/><path d="M-56 -20 V0 M-12 -16 V0 M38 -20 V0 M-80 -68 Q-124 -102 -112 -138" fill="none" stroke="%s" stroke-width="12" stroke-linecap="round"/>'%(c,ink,c,ink,ink,ink,ink,ink)
    elif name=="cat":
        art='<ellipse cx="-12" cy="-54" rx="70" ry="46" fill="%s" stroke="%s" stroke-width="8"/><circle cx="52" cy="-112" r="40" fill="%s" stroke="%s" stroke-width="8"/><path d="M22 -140 L18 -194 L58 -158 Z M58 -158 L92 -194 L86 -137 Z" fill="%s" stroke="%s" stroke-width="7"/><path d="M-64 -64 Q-130 -88 -116 -148 Q-104 -180 -84 -150" fill="none" stroke="%s" stroke-width="12" stroke-linecap="round"/><circle cx="40" cy="-120" r="5" fill="%s"/><circle cx="66" cy="-120" r="5" fill="%s"/><path d="M52 -100 l-7 7 h14 Z M22 -98 H-2 M22 -88 H-4 M82 -98 H106 M82 -88 H108" fill="none" stroke="%s" stroke-width="4"/><path d="M-56 -18 V0 M-8 -14 V0 M44 -18 V0" stroke="%s" stroke-width="11" stroke-linecap="round"/>'%(c,ink,c,ink,c,ink,ink,ink,ink,ink,ink)
    elif name=="bird":
        art='<ellipse cx="0" cy="-76" rx="74" ry="54" fill="%s" stroke="%s" stroke-width="8"/><circle cx="52" cy="-132" r="38" fill="%s" stroke="%s" stroke-width="8"/><path d="M86 -132 L132 -112 L86 -102 Z" fill="#F4A261" stroke="%s" stroke-width="6"/><path d="M-12 -90 Q-76 -164 -90 -94 Q-70 -48 -10 -54 Z" fill="#F7F1E3" stroke="%s" stroke-width="6"/><circle cx="64" cy="-142" r="5" fill="%s"/><path d="M-10 -26 L-18 0 M24 -26 L30 0 M-28 0 H-4 M20 0 H42" stroke="%s" stroke-width="6" stroke-linecap="round"/>'%(c,ink,c,ink,ink,ink,ink,ink)
    elif name=="horse":
        art='<ellipse cx="-8" cy="-54" rx="92" ry="48" fill="%s" stroke="%s" stroke-width="8"/><path d="M38 -82 Q58 -140 74 -176 L118 -168 Q116 -126 90 -94 L64 -54 Z" fill="%s" stroke="%s" stroke-width="8"/><ellipse cx="112" cy="-178" rx="42" ry="32" fill="%s" stroke="%s" stroke-width="8"/><path d="M86 -202 L78 -232 L104 -211 M128 -204 L148 -226 L144 -192" fill="%s" stroke="%s" stroke-width="6"/><path d="M-74 -72 Q-126 -102 -124 -160 Q-96 -140 -82 -110 M-64 -12 L-72 0 M-18 -10 L-22 0 M34 -10 L42 0 M70 -16 L82 0" fill="none" stroke="%s" stroke-width="12" stroke-linecap="round"/><path d="M52 -202 Q78 -232 112 -210" fill="none" stroke="#26364A" stroke-width="12"/><circle cx="126" cy="-184" r="5" fill="%s"/>'%(c,ink,c,ink,c,ink,c,ink,ink,ink)
    elif name=="rabbit":
        art='<ellipse cx="-12" cy="-48" rx="72" ry="48" fill="%s" stroke="%s" stroke-width="8"/><circle cx="54" cy="-108" r="39" fill="%s" stroke="%s" stroke-width="8"/><ellipse cx="34" cy="-182" rx="16" ry="54" transform="rotate(-12 34 -182)" fill="%s" stroke="%s" stroke-width="7"/><ellipse cx="78" cy="-184" rx="16" ry="54" transform="rotate(12 78 -184)" fill="%s" stroke="%s" stroke-width="7"/><circle cx="42" cy="-116" r="5" fill="%s"/><circle cx="66" cy="-116" r="5" fill="%s"/><ellipse cx="82" cy="-92" rx="16" ry="11" fill="#F7D7C4"/><circle cx="-84" cy="-54" r="18" fill="#F7F1E3" stroke="%s" stroke-width="6"/><path d="M-48 -10 Q-70 0 -90 0 M-2 -10 L-10 0 M42 -12 L50 0" stroke="%s" stroke-width="11" stroke-linecap="round"/>'%(c,ink,c,ink,c,ink,c,ink,ink,ink,ink,ink)
    elif name=="smartphone":
        # Purpose-built handset: recognizable bezel, speaker, camera, screen UI and side buttons.
        art=('<rect x="-73" y="-174" width="146" height="174" rx="24" fill="#17202D" stroke="#0B1018" stroke-width="8"/>'
             '<rect x="-61" y="-151" width="122" height="126" rx="12" fill="#F4F8FC"/>'
             '<rect x="-61" y="-151" width="122" height="25" rx="10" fill="%s"/>'
             '<rect x="-18" y="-164" width="36" height="4" rx="2" fill="#8995A5"/>'
             '<circle cx="27" cy="-162" r="3" fill="#6F8197"/>'
             '<circle cx="-48" cy="-138" r="5" fill="#fff"/>'
             '<rect x="-38" y="-143" width="70" height="5" rx="2" fill="#334155"/>'
             '<rect x="-48" y="-119" width="96" height="30" rx="7" fill="#D9EAF7"/>'
             '<circle cx="-35" cy="-104" r="7" fill="%s"/>'
             '<rect x="-22" y="-111" width="62" height="5" rx="2" fill="#64748B"/>'
             '<rect x="-22" y="-101" width="46" height="4" rx="2" fill="#A0AEC0"/>'
             '<rect x="-48" y="-80" width="96" height="30" rx="7" fill="#FCE7EF"/>'
             '<circle cx="-35" cy="-65" r="7" fill="#E76F51"/>'
             '<rect x="-22" y="-72" width="62" height="5" rx="2" fill="#64748B"/>'
             '<rect x="-22" y="-62" width="46" height="4" rx="2" fill="#A0AEC0"/>'
             '<circle cy="-12" r="5" fill="#718096"/>'
             '<rect x="72" y="-124" width="5" height="28" rx="2" fill="#64748B"/>'
             '<rect x="72" y="-86" width="5" height="18" rx="2" fill="#64748B"/>'
             '<path d="M-62 -10 L-50 0 H50 L62 -10" fill="none" stroke="#475569" stroke-width="3"/>')%(c,c)
    elif name=="mailbox":
        art = ('<path d="M0 0 V-118" stroke="#6B4A3A" stroke-width="18"/>'
               '<rect x="-92" y="-190" width="184" height="92" rx="42" fill="#2F6FAD" stroke="%s" stroke-width="8"/>'
               '<path d="M-82 -144 H82" stroke="#DCEAF7" stroke-width="6"/>'
               '<path d="M62 -182 V-232" stroke="#E76F51" stroke-width="9"/>'
               '<path d="M62 -232 H118 L102 -208 H62 Z" fill="#E76F51" stroke="%s" stroke-width="5"/>')%(ink,ink)
    elif name=="envelope":
        art = ('<rect x="-112" y="-150" width="224" height="150" rx="12" fill="#F7F1E3" stroke="%s" stroke-width="8"/>'
               '<path d="M-108 -140 L0 -58 L108 -140 M-108 -8 L-28 -78 M108 -8 L28 -78" fill="none" stroke="#D69B75" stroke-width="7"/>'
               '<rect x="-32" y="-124" width="64" height="12" rx="5" fill="#D9A47E"/>')%ink
    elif name=="lunchbox":
        art = ('<rect x="-112" y="-132" width="224" height="128" rx="22" fill="%s" stroke="%s" stroke-width="9"/>'
               '<path d="M-48 -132 V-164 Q-48 -190 -20 -190 H20 Q48 -190 48 -164 V-132" fill="none" stroke="%s" stroke-width="12"/>'
               '<path d="M-108 -76 H108" stroke="#F7F1E3" stroke-width="8"/>'
               '<rect x="-20" y="-62" width="40" height="26" rx="8" fill="#E9C46A" stroke="%s" stroke-width="4"/>')%(c,ink,ink,ink)
    elif name=="report_card":
        art = ('<path d="M-100 -194 H66 L104 -156 V0 H-100 Z" fill="#F7F1E3" stroke="%s" stroke-width="8"/>'
               '<path d="M66 -194 V-156 H104" fill="#E4D7C5" stroke="%s" stroke-width="6"/>'
               '<text x="-58" y="-144" font-size="30" font-weight="800" fill="#26364A">REPORT</text>'
               '<text x="-8" y="-64" font-size="68" font-weight="900" text-anchor="middle" fill="%s">A+</text>'
               '<path d="M-64 -112 H60 M-64 -22 H60" stroke="#8A9AAE" stroke-width="6"/>')%(ink,ink,c)
    elif name=="trophy":
        art = ('<path d="M-64 -194 H64 V-124 Q64 -58 0 -42 Q-64 -58 -64 -124 Z" fill="%s" stroke="%s" stroke-width="9"/>'
               '<path d="M-64 -172 H-108 V-132 Q-108 -82 -54 -82 M64 -172 H108 V-132 Q108 -82 54 -82" fill="none" stroke="%s" stroke-width="13"/>'
               '<path d="M-12 -42 V-10 H12 V-42 M-52 -10 H52 V0 H-52 Z" fill="#E9C46A" stroke="%s" stroke-width="6"/>'
               '<path d="M0 -160 L12 -132 L42 -130 L18 -110 L26 -82 L0 -98 L-26 -82 L-18 -110 L-42 -130 L-12 -132 Z" fill="#FFF3C4"/>')%(c,ink,ink,ink)
    elif name=="baseball_glove":
        art = ('<path d="M-104 -28 Q-126 -88 -94 -150 Q-78 -178 -58 -146 L-44 -208 Q-30 -232 -12 -204 L-4 -152 L8 -218 Q28 -238 40 -210 L44 -142 L64 -184 Q88 -198 96 -166 L80 -78 Q58 -10 0 0 Z" fill="#B97845" stroke="%s" stroke-width="9"/>'
               '<path d="M-76 -92 Q0 -38 68 -104 M-44 -142 L-16 -92 M8 -146 L18 -92 M54 -132 L46 -92" fill="none" stroke="#F2D0A8" stroke-width="7"/>')%ink
    elif name=="skateboard":
        art = ('<path d="M-138 -52 Q-154 -52 -154 -70 Q-154 -88 -132 -88 H132 Q154 -88 154 -70 Q154 -52 138 -52 Z" fill="%s" stroke="%s" stroke-width="8"/>'
               '<path d="M-84 -48 V-22 M84 -48 V-22" stroke="%s" stroke-width="9"/>'
               '<circle cx="-84" cy="-12" r="18" fill="#26364A"/><circle cx="84" cy="-12" r="18" fill="#26364A"/>'
               '<path d="M-64 -72 H64" stroke="#F7F1E3" stroke-width="5" stroke-dasharray="8 9"/>')%(c,ink,ink)
    elif name=="house_keys":
        art = ('<circle cx="-42" cy="-118" r="48" fill="none" stroke="#E9C46A" stroke-width="18"/>'
               '<path d="M0 -82 L112 -10 M74 -34 L98 -58 M96 -20 L118 -42" stroke="#E9C46A" stroke-width="18" stroke-linecap="round"/>'
               '<circle cx="44" cy="-170" r="28" fill="none" stroke="#C7D1DC" stroke-width="12"/>'
               '<path d="M64 -148 L126 -92 L108 -74" fill="none" stroke="#C7D1DC" stroke-width="12" stroke-linecap="round"/>')
    elif name=="family_photo":
        art = ('<rect x="-132" y="-212" width="264" height="212" rx="12" fill="#8A6A52" stroke="%s" stroke-width="9"/>'
               '<rect x="-112" y="-192" width="224" height="172" rx="5" fill="#B9D7E8"/>'
               '<path d="M-112 -52 Q0 -124 112 -52 V-20 H-112 Z" fill="#6FAF78"/>'
               '<circle cx="-56" cy="-126" r="30" fill="#E8B28C"/><circle cy="-140" r="34" fill="#D89A76"/><circle cx="58" cy="-126" r="30" fill="#E8B28C"/>'
               '<path d="M-96 -56 Q-56 -112 -16 -56 M-48 -52 Q0 -132 48 -52 M18 -56 Q58 -112 98 -56" fill="%s"/>')%(ink,c)
    if name=="cash_stack":
        art = (
            '<rect x="-132" y="-112" width="236" height="112" rx="9" fill="#8BC69A" stroke="#214E3B" stroke-width="8"/>'
            '<rect x="-120" y="-126" width="236" height="112" rx="9" fill="#B6DDB7" stroke="#214E3B" stroke-width="8"/>'
            '<rect x="-106" y="-164" width="236" height="112" rx="9" fill="#D5E8B5" stroke="#214E3B" stroke-width="8"/>'
            '<rect x="-88" y="-148" width="200" height="80" rx="5" fill="none" stroke="#4E956B" stroke-width="4"/>'
            '<circle cx="12" cy="-108" r="31" fill="#E9C46A" stroke="#4E956B" stroke-width="5"/>'
            '<text x="12" y="-96" font-size="43" font-weight="900" text-anchor="middle" fill="#214E3B">$</text>'
            '<path d="M-74 -130 H-48 M70 -130 H94 M-74 -84 H-48 M70 -84 H94" stroke="#4E956B" stroke-width="5"/>'
            '<path d="M-116 -174 L-82 -188 H112" fill="none" stroke="#FFFFFF" stroke-width="6" opacity=".7"/>'
        )
    elif name=="cash_bill":
        art = (
            '<rect x="-148" y="-102" width="296" height="102" rx="10" fill="#B5D9A7" stroke="#214E3B" stroke-width="9"/>'
            '<rect x="-132" y="-88" width="264" height="74" rx="6" fill="none" stroke="#4D936A" stroke-width="4"/>'
            '<circle cx="0" cy="-51" r="34" fill="#E9C46A" stroke="#4D936A" stroke-width="5"/>'
            '<text x="0" y="-36" font-size="48" font-weight="900" text-anchor="middle" fill="#214E3B">$</text>'
            '<circle cx="-104" cy="-51" r="17" fill="#DDEBCB" stroke="#4D936A" stroke-width="4"/>'
            '<circle cx="104" cy="-51" r="17" fill="#DDEBCB" stroke="#4D936A" stroke-width="4"/>'
            '<path d="M-78 -82 H-40 M40 -20 H78" stroke="#4D936A" stroke-width="5"/>'
        )
    elif name=="coin_stack":
        art = (
            '<path d="M-116 -18 H116 V0 H-116 Z" fill="#C58B2A" stroke="#6D4A16" stroke-width="7"/>'
            '<ellipse cx="0" cy="-18" rx="116" ry="24" fill="#F2C45D" stroke="#8E641D" stroke-width="8"/>'
            '<path d="M-96 -56 H96 V-38 H-96 Z" fill="#D99F36" stroke="#8E641D" stroke-width="6"/>'
            '<ellipse cx="0" cy="-56" rx="96" ry="22" fill="#F7D779" stroke="#8E641D" stroke-width="7"/>'
            '<path d="M-72 -92 H72 V-76 H-72 Z" fill="#D99F36" stroke="#8E641D" stroke-width="6"/>'
            '<ellipse cx="0" cy="-92" rx="72" ry="19" fill="#FFE39A" stroke="#8E641D" stroke-width="7"/>'
            '<text x="0" y="-80" font-size="31" font-weight="900" text-anchor="middle" fill="#8E641D">$</text>'
            '<path d="M-90 -18 V-4 M90 -18 V-4 M-70 -56 V-42 M70 -56 V-42" stroke="#FFF0B8" stroke-width="5"/>'
        )
    elif name=="credit_card":
        art = (
            '<rect x="-150" y="-102" width="300" height="102" rx="14" fill="#243B59" stroke="#14243A" stroke-width="9"/>'
            '<rect x="-138" y="-88" width="276" height="24" rx="6" fill="#E76F51"/>'
            '<rect x="-112" y="-48" width="52" height="34" rx="7" fill="#E9C46A" stroke="#A7792E" stroke-width="4"/>'
            '<path d="M-86 -47 V-14 M-111 -31 H-61" stroke="#A7792E" stroke-width="3"/>'
            '<path d="M22 -36 H116 M22 -18 H88" stroke="#D8E2ED" stroke-width="7" stroke-linecap="round"/>'
            '<circle cx="105" cy="-76" r="8" fill="#FFFFFF" opacity=".85"/>'
        )
    elif name=="coin_purse":
        art = (
            '<path d="M-104 -108 Q-120 -160 -64 -174 Q0 -194 64 -174 Q120 -160 104 -108 L126 -18 Q0 28 -126 -18 Z" fill="#B86C55" stroke="#603D3B" stroke-width="9"/>'
            '<path d="M-90 -112 Q0 -78 90 -112" fill="none" stroke="#E9C46A" stroke-width="13"/>'
            '<path d="M-58 -174 Q-50 -214 0 -210 Q50 -214 58 -174" fill="none" stroke="#603D3B" stroke-width="12"/>'
            '<ellipse cx="-38" cy="-121" rx="23" ry="13" fill="#F6D77C" stroke="#8E641D" stroke-width="5"/>'
            '<ellipse cx="28" cy="-132" rx="23" ry="13" fill="#F6D77C" stroke="#8E641D" stroke-width="5"/>'
            '<path d="M-70 -38 Q0 -8 70 -38" fill="none" stroke="#E7A18B" stroke-width="7"/>'
        )
    elif name=="wallet_coin":
        art = (
            '<path d="M-142 -128 Q-142 -148 -118 -148 H112 Q140 -148 140 -120 V-18 Q140 0 118 0 H-116 Q-142 0 -142 -24 Z" fill="#7B4B39" stroke="#432D2A" stroke-width="9"/>'
            '<path d="M-130 -94 H112 Q140 -94 140 -64 V-28 H-130 Z" fill="#A66B4D" stroke="#432D2A" stroke-width="6"/>'
            '<rect x="28" y="-94" width="112" height="58" rx="14" fill="#C58A5B" stroke="#432D2A" stroke-width="6"/>'
            '<circle cx="82" cy="-65" r="9" fill="#F5D37E" stroke="#8E641D" stroke-width="4"/>'
            '<circle cx="-42" cy="-154" r="49" fill="#F2C45D" stroke="#8E641D" stroke-width="8"/>'
            '<text x="-42" y="-137" font-size="59" font-weight="900" text-anchor="middle" fill="#8E641D">$</text>'
        )
    elif name=="piggy_bank":
        art = (
            '<ellipse cx="-4" cy="-82" rx="112" ry="76" fill="#E88D91" stroke="#7B4353" stroke-width="9"/>'
            '<path d="M-68 -134 L-92 -204 L-24 -164 Z M18 -154 L62 -208 L70 -128 Z" fill="#E88D91" stroke="#7B4353" stroke-width="8" stroke-linejoin="round"/>'
            '<ellipse cx="104" cy="-76" rx="41" ry="31" fill="#F4B4A8" stroke="#7B4353" stroke-width="7"/>'
            '<circle cx="112" cy="-82" r="5" fill="#7B4353"/><circle cx="132" cy="-82" r="5" fill="#7B4353"/>'
            '<circle cx="48" cy="-112" r="7" fill="#26364A"/>'
            '<path d="M-74 -12 V0 M-18 -8 V0 M56 -10 V0" stroke="#7B4353" stroke-width="15" stroke-linecap="round"/>'
            '<path d="M-30 -154 H34" stroke="#7B4353" stroke-width="10" stroke-linecap="round"/>'
            '<circle cx="2" cy="-190" r="28" fill="#F2C45D" stroke="#8E641D" stroke-width="6"/>'
            '<text x="2" y="-180" font-size="32" font-weight="900" text-anchor="middle" fill="#8E641D">$</text>'
        )
    elif name=="bank_building":
        art = (
            '<path d="M-150 -118 L0 -220 L150 -118 Z" fill="#D9E4EF" stroke="#26364A" stroke-width="9" stroke-linejoin="round"/>'
            '<rect x="-140" y="-116" width="280" height="18" fill="#E9C46A" stroke="#26364A" stroke-width="7"/>'
            '<rect x="-132" y="-98" width="264" height="82" fill="#F7F1E3" stroke="#26364A" stroke-width="8"/>'
            '<path d="M-96 -94 V-20 M-32 -94 V-20 M32 -94 V-20 M96 -94 V-20" stroke="#6B8798" stroke-width="17"/>'
            '<rect x="-150" y="-18" width="300" height="18" fill="#C7D1DC" stroke="#26364A" stroke-width="7"/>'
            '<path d="M-120 -1 H120 M-100 -24 H100" stroke="#26364A" stroke-width="7"/>'
            '<circle cx="0" cy="-160" r="28" fill="#E9C46A" stroke="#8E641D" stroke-width="5"/>'
            '<text x="0" y="-149" font-size="32" font-weight="900" text-anchor="middle" fill="#8E641D">$</text>'
        )
    elif name=="receipt":
        art = (
            '<path d="M-88 -218 H88 V-16 L68 -4 L48 -16 L28 -4 L8 -16 L-12 -4 L-32 -16 L-52 -4 L-72 -16 L-88 -4 Z" fill="#FFFDF5" stroke="#657487" stroke-width="7"/>'
            '<text x="0" y="-180" font-size="25" font-weight="900" text-anchor="middle" fill="#26364A">RECEIPT</text>'
            '<path d="M-62 -150 H62 M-62 -124 H38 M-62 -98 H52 M-62 -72 H24" stroke="#8795A5" stroke-width="7" stroke-linecap="round"/>'
            '<path d="M-62 -42 H62" stroke="#26364A" stroke-width="5"/>'
            '<text x="0" y="-19" font-size="32" font-weight="900" text-anchor="middle" fill="#2A9D8F">$</text>'
        )
    elif name=="investment_chart":
        art = (
            '<path d="M-142 -24 V-196 M-142 -24 H148" stroke="#26364A" stroke-width="10" stroke-linecap="round"/>'
            '<rect x="-112" y="-104" width="38" height="80" rx="5" fill="#6CB6A0"/>'
            '<rect x="-52" y="-132" width="38" height="108" rx="5" fill="#4A9C82"/>'
            '<rect x="8" y="-158" width="38" height="134" rx="5" fill="#2A9D8F"/>'
            '<rect x="68" y="-188" width="38" height="164" rx="5" fill="#E9C46A"/>'
            '<path d="M-118 -126 L-52 -154 L8 -180 L92 -218" fill="none" stroke="#E76F51" stroke-width="9" stroke-linecap="round" stroke-linejoin="round"/>'
            '<path d="M72 -218 H92 V-198" fill="none" stroke="#E76F51" stroke-width="9" stroke-linecap="round"/>'
        )
    elif name=="price_tag":
        art = (
            '<path d="M-132 -162 H24 L132 -54 L24 0 H-132 Z" fill="#F3C66B" stroke="#805D28" stroke-width="9" stroke-linejoin="round"/>'
            '<circle cx="-86" cy="-82" r="13" fill="#FFF1C6" stroke="#805D28" stroke-width="6"/>'
            '<text x="24" y="-64" font-size="47" font-weight="900" text-anchor="middle" fill="#805D28">$</text>'
        )
    elif family=="technology":
        art='<rect x="-76" y="-166" width="152" height="166" rx="22" fill="%s" stroke="%s" stroke-width="9"/><rect x="-62" y="-148" width="124" height="122" rx="12" fill="#BFE6FF"/><path d="M-50 -112 Q-8 -145 42 -108 T52 -56" fill="none" stroke="%s" stroke-width="9"/><circle cy="-12" r="6" fill="#fff"/>'%(c,ink,c)
    elif family=="kitchen":
        art='<path d="M-94 -150 H94 V0 H-94 Z" fill="%s" stroke="%s" stroke-width="8"/><rect x="-72" y="-132" width="144" height="70" rx="10" fill="#D9EEFA" stroke="%s" stroke-width="5"/><path d="M-70 -42 H70" stroke="#fff" stroke-width="7"/><circle cx="-44" cy="-18" r="9" fill="%s"/><circle cy="-18" r="9" fill="%s"/><circle cx="44" cy="-18" r="9" fill="%s"/>'%(c,ink,ink,c,c,c)
    elif family=="study":
        art='<path d="M-98 -146 Q-48 -166 0 -140 Q48 -166 98 -146 V0 Q48 -22 0 0 Q-48 -22 -98 0 Z" fill="%s" stroke="%s" stroke-width="8"/><path d="M0 -138 V-8 M-76 -108 Q-40 -120 -18 -104 M20 -104 Q50 -120 76 -108 M-76 -70 H-18 M20 -70 H76" fill="none" stroke="#fff" stroke-width="6"/>'%(c,ink)
    elif family=="health":
        art='<rect x="-82" y="-158" width="164" height="158" rx="22" fill="#F7FBFF" stroke="%s" stroke-width="8"/><path d="M-14 -126 H14 V-94 H46 V-66 H14 V-34 H-14 V-66 H-46 V-94 H-14 Z" fill="%s"/>'%(ink,c)
    elif family=="finance":
        art='<rect x="-102" y="-126" width="204" height="126" rx="16" fill="%s" stroke="%s" stroke-width="8"/><rect x="-82" y="-102" width="164" height="34" rx="7" fill="#F6E7B5"/><circle cy="-34" r="23" fill="#E9C46A" stroke="%s" stroke-width="5"/><path d="M-58 -14 H58" stroke="#fff" stroke-width="7"/>'%(c,ink,ink)
    elif family=="transport":
        art='<path d="M-118 -42 L-94 -112 Q-88 -132 -62 -132 H54 Q78 -132 92 -108 L116 -48 V0 H-116 Z" fill="%s" stroke="%s" stroke-width="8"/><path d="M-74 -112 H48 Q66 -112 78 -60 H-88 Z" fill="#BFE6FF" stroke="%s" stroke-width="5"/><circle cx="-72" cy="-6" r="24" fill="#26364A"/><circle cx="72" cy="-6" r="24" fill="#26364A"/>'%(c,ink,ink)
    elif family=="social":
        art='<path d="M-104 -144 Q-104 -164 -84 -164 H84 Q104 -164 104 -144 V-54 Q104 -34 84 -34 H24 L-12 0 V-34 H-84 Q-104 -34 -104 -54 Z" fill="%s" stroke="%s" stroke-width="8"/><circle cx="-52" cy="-98" r="10" fill="#fff"/><circle cy="-98" r="10" fill="#fff"/><circle cx="52" cy="-98" r="10" fill="#fff"/>'%(c,ink)
    elif family=="psychology":
        art='<circle cy="-88" r="86" fill="%s" stroke="%s" stroke-width="8"/><path d="M-48 -100 Q-65 -134 -28 -148 Q0 -160 14 -128 Q54 -144 62 -104 Q90 -78 58 -48 Q64 -12 24 -16 Q0 4 -24 -20 Q-68 -12 -64 -58 Q-92 -78 -48 -100 Z" fill="#F8D6C8" stroke="%s" stroke-width="5"/><path d="M-38 -88 Q-10 -112 12 -84 T48 -84 M-42 -48 Q-6 -68 26 -42" fill="none" stroke="%s" stroke-width="6"/>'%(c,ink,ink,c)
    elif family=="fitness":
        art='<path d="M-84 -148 H-42 L-18 -36 H18 L42 -148 H84 L54 -4 H-54 Z" fill="%s" stroke="%s" stroke-width="8"/><rect x="-108" y="-30" width="216" height="28" rx="10" fill="%s" stroke="%s" stroke-width="6"/>'%(c,ink,c,ink)
    elif family=="nature":
        art='<path d="M0 0 Q-8 -72 -8 -150 M-8 -96 Q-88 -164 -92 -94 Q-64 -44 -8 -72 M-8 -122 Q62 -194 94 -128 Q76 -72 -8 -96" fill="%s" stroke="%s" stroke-width="8"/><path d="M-8 -18 Q-60 -50 -82 -12 H82 Q60 -50 -8 -18 Z" fill="#A66B45" stroke="%s" stroke-width="6"/>'%(c,ink,ink)
    elif family=="work":
        art='<rect x="-108" y="-124" width="216" height="22" rx="8" fill="%s" stroke="%s" stroke-width="7"/><path d="M-88 -100 V0 M88 -100 V0" stroke="%s" stroke-width="12"/><rect x="-58" y="-178" width="116" height="74" rx="9" fill="#26364A" stroke="%s" stroke-width="7"/><rect x="-48" y="-168" width="96" height="54" rx="4" fill="#BFE6FF"/>'%(c,ink,ink,ink)
    else:
        art='<ellipse cx="0" cy="-56" rx="102" ry="82" fill="%s" stroke="%s" stroke-width="8"/><path d="M-70 -92 Q0 -142 70 -92 M-70 -28 Q0 18 70 -28" fill="none" stroke="#fff" stroke-width="7" opacity=".65"/><rect x="-72" y="-8" width="144" height="18" rx="8" fill="%s"/>'%(c,ink,c)
    # A restrained offset silhouette creates a dimensional edge; the top highlight keeps
    # the object readable as premium 2.5D vector art rather than a flat sticker.
    art='<ellipse cx="0" cy="10" rx="112" ry="16" fill="#14213D" opacity=".18"/>' + g(art, T(9, 11), opacity=".22") + art
    art += '<path d="M-78 -150 Q-40 -172 0 -164" fill="none" stroke="#fff" stroke-width="5" opacity=".55"/>'
    bob=3*math.sin(t*2+(len(name)%7)) if P.raw("motion","float")=="float" else 0
    tilt=P.get("tilt",t,0)
    return g(art,T(P.get("x",t,0),P.get("y",t,720)+bob)+" "+R(tilt)+" "+S(P.get("scale",t,1.0)))
