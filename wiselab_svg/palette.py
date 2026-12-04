"""WISE-LAB visual identity: brand colours, moods (scene grading) and character looks."""

BRAND = dict(ink="#14213D", teal="#16A3A0", teal_d="#0E7C7B", amber="#FFB703", coral="#FF6B6B",
             violet="#6C5CE7", sky="#8ECAE6", cream="#FFF6E5", slate="#2B3A55", white="#FFFFFF",
             mint="#7BDFB5")

EMOTION = dict(anxiety="#FF6B6B", calm="#16A3A0", focus="#FFB703", insight="#6C5CE7", neutral="#8D99AE")

# Mood = scene grade. Backgrounds read these keys, so one background yields many looks.
MOODS = {
    "day":     dict(sky_top="#8FD3FF", sky_bot="#E8F6FF", wall="#F4E9D8", wall2="#E3D1B6", floor="#C9A27A",
                    floor2="#B58C63", accent="#FFB703", dark="#2B3A55", tint="#FFFFFF", tint_op=0.0, lamp=0.0),
    "warm":    dict(sky_top="#FFD7A8", sky_bot="#FFF1DC", wall="#F2D2A9", wall2="#E0B987", floor="#B9835A",
                    floor2="#9F6C46", accent="#FF9F1C", dark="#3B2A2A", tint="#FF9F1C", tint_op=0.06, lamp=0.3),
    "cool":    dict(sky_top="#A8D8F0", sky_bot="#EAF5FB", wall="#E3ECF5", wall2="#C9D8E8", floor="#8FA3B8",
                    floor2="#7B8FA6", accent="#16A3A0", dark="#1F2D44", tint="#16A3A0", tint_op=0.04, lamp=0.0),
    "dusk":    dict(sky_top="#4B4E9E", sky_bot="#F7A072", wall="#D9B8A8", wall2="#B98F86", floor="#7B5E57",
                    floor2="#5F463F", accent="#FF9F1C", dark="#2A2036", tint="#FF8A5B", tint_op=0.10, lamp=0.6),
    "night":   dict(sky_top="#0B1230", sky_bot="#2A3470", wall="#3A4468", wall2="#2E3656", floor="#2B2A3F",
                    floor2="#222133", accent="#FFD166", dark="#0B1020", tint="#101A4D", tint_op=0.22, lamp=1.0),
    "anxious": dict(sky_top="#5B5F97", sky_bot="#A9A8D6", wall="#9A97C1", wall2="#837FAE", floor="#5C5A82",
                    floor2="#4B496C", accent="#FF6B6B", dark="#25233D", tint="#6C5CE7", tint_op=0.12, lamp=0.3),
}


def mood(name):
    return MOODS.get(name, MOODS["day"])


# Character looks. "leo" is the WISE-LAB host and must not change between scenes.
LOOKS = {
    "leo": dict(skin="#D9A27A", hair="#1F1B24", hair_style="short", shirt="#16A3A0", pants="#2B3A55",
                shoe="#F4F1EA", glasses=True, scale=1.0),
    "ava": dict(skin="#F1C7A5", hair="#6B3E26", hair_style="long", shirt="#FFB703", pants="#3D405B",
                shoe="#FFFFFF", glasses=False, scale=0.96),
    "sam": dict(skin="#8D5A3C", hair="#15100E", hair_style="curly", shirt="#6C5CE7", pants="#22223B",
                shoe="#E9ECEF", glasses=False, scale=1.02),
    "mia": dict(skin="#E8B995", hair="#2B2D42", hair_style="bun", shirt="#FF6B6B", pants="#4A4E69",
                shoe="#F8F9FA", glasses=True, scale=0.94),
    "ben": dict(skin="#C68B64", hair="#4A3B32", hair_style="bald", shirt="#457B9D", pants="#1D3557",
                shoe="#DAD7CD", glasses=False, scale=1.05),
    "kai": dict(skin="#F6D3B3", hair="#3A3A3A", hair_style="short", shirt="#2A9D8F", pants="#264653",
                shoe="#EDEDED", glasses=False, scale=1.0),
    # Dedicated elderly male rig: silver hair, age lines and moustache are drawn by character.py.
    "elder_man": dict(skin="#D6A77F", hair="#C7C9CC", hair_style="short", shirt="#64748B", pants="#334155",
                      shoe="#3B3B42", glasses=False, scale=1.0, age="elderly", facial_hair="moustache"),
    "doctor": dict(skin="#D6A77F", hair="#4A3B32", hair_style="short", shirt="#F7F9FC", pants="#334155",
                   shoe="#3B3B42", glasses=True, scale=0.98),
    # Story-specific reusable identities. IDs remain stable across every scene.
    "ryan": dict(skin="#D6A27F", hair="#5A3828", hair_style="short", shirt="#737B86", pants="#263445",
                 shoe="#F4F1EA", glasses=True, scale=1.0),
    "coworker": dict(skin="#B87956", hair="#211B19", hair_style="short", shirt="#252B35", pants="#303744",
                     shoe="#F4F1EA", glasses=False, scale=1.0),
    "friend": dict(skin="#E0B18B", hair="#49352B", hair_style="short", shirt="#32658A", pants="#303744",
                   shoe="#F4F1EA", glasses=False, scale=1.0),
    "brother": dict(skin="#C88D69", hair="#342820", hair_style="short", shirt="#39704C", pants="#303744",
                    shoe="#F4F1EA", glasses=False, scale=1.0),
}
CROWD = ["ava", "sam", "mia", "ben", "kai"]
