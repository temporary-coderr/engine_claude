"""Reusable, renderer-local WISE-LAB visual asset library (120 named assets)."""
import math
from .util import f, g, T, S

_GROUPS = {
 "home":"bed sofa armchair bedside_table wardrobe window curtain rug mirror wall_clock bookshelf houseplant floor_lamp ceiling_light picture_frame house".split(),
 "kitchen":"refrigerator oven microwave kettle toaster saucepan frying_pan plate sandwich salad fruit_bowl water_glass coffee_mug dining_table kitchen_sink cutting_board".split(),
 "technology":"smartphone tablet laptop desktop_monitor headphones earbuds smartwatch game_controller camera television wifi_router".split(),
 "study":"open_book notebook textbook pencil pen pencil_case backpack desk_calendar sticky_notes paper_stack calculator graduation_cap".split(),
 "health":"brain heart lungs medical_cross medicine_bottle thermometer stethoscope first_aid_kit sleep_mask water_bottle yoga_mat".split(),
 "finance":"cash_stack credit_card coin_purse bank_building receipt shopping_cart price_tag piggy_bank investment_chart wallet_coin".split(),
 "transport":"car_taxi city_bus bicycle scooter train airplane traffic_light road_sign suitcase".split(),
 "social":"chat_bubbles message_notification phone_call group_people handshake gift_party birthday_cake coffee_to_go".split(),
 "psychology":"dopamine_spark habit_loop stress_cloud anxiety_knot focus_target thought_cloud idea_bulb memory_folder brain_network sleep_cycle progress_badge".split(),
 "fitness":"running_shoe dumbbell kettlebell stopwatch bicycle_helmet jump_rope sports_ball medal protein_shaker".split(),
 "nature":"potted_plant leafy_tree flower_cloud sun moon_stars rain_cloud mountain_cloud ocean_wave butterfly".split(),
 "work":"office_chair conference_table presentation_screen briefcase desk_lamp filing_cabinet office_badge laptop_stand task_checklist".split(),
}
_COLORS = ["#2A9D8F","#E76F51","#E9C46A","#6C5CE7","#457B9D","#F4A261","#56A3A6","#D66BA0"]
ASSET_CATALOG = {}
for category, names in _GROUPS.items():
    for i, name in enumerate(names):
        ASSET_CATALOG[name] = {"category":category,"description":name.replace("_"," "),"color":_COLORS[(i+len(category))%len(_COLORS)]}
ASSET_DOCS = {n:"%s story object; use when narration mentions or strongly implies %s. Params: x,y,scale(0.65-1.5),show."%(v["category"],v["description"]) for n,v in ASSET_CATALOG.items()}
ASSET_EXAMPLES = {n:{"asset_id":n,"x":180,"y":690,"scale":1.0} for n in ASSET_CATALOG}

def render_asset(ctx,t,P,age,rem):
    """Draw a named detailed vector object; optional gentle float for conceptual graphics."""
    name=P.raw("asset_id","")
    meta=ASSET_CATALOG.get(name,ASSET_CATALOG["idea_bulb"])
    c=P.raw("color",meta["color"]); ink="#26364A"
    family=meta["category"]
    if name=="smartphone":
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
    art='<ellipse cx="0" cy="10" rx="112" ry="16" fill="#14213D" opacity=".13"/>'+art+'<path d="M-78 -150 Q-40 -172 0 -164" fill="none" stroke="#fff" stroke-width="5" opacity=".55"/>'
    bob=3*math.sin(t*2+(len(name)%7)) if P.raw("motion","float")=="float" else 0
    return g(art,T(P.get("x",t,0),P.get("y",t,720)+bob)+" "+S(P.get("scale",t,1.0)))
