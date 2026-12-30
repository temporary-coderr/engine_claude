"""Original WISE-LAB sound bed: gentle instrumental ambience and cue-timed synthesized effects.

No stock loops or third-party audio files are used. All samples are generated locally with
the Python standard library so the workflow remains reproducible and serverless.
"""
import math
import random
import re
import wave
from array import array

SAMPLE_RATE = 22050

_PATTERNS = (
    (r"\b(train|subway|railcar|platform|station platform)\b", "train"),
    (r"\b(coin|coins|change|penny|pennies|quarter|quarters)\b", "coin"),
    (r"\b(credit card|debit card|swipe|checkout|tap(?:ped)? (?:his|her|the )?card|card payment)\b", "card"),
    (r"\b(save|saving|saved|savings|deposit|piggy bank|bank account)\b", "deposit"),
    (r"\b(cash|money|dollars?|banknotes?|paycheck|salary|wages?|income|earn(?:ed|ings?)?|payday|paid)\b|\$\s?\d+", "cash"),
    (r"\b(car|vehicle|driving|drove|highway|traffic|taxi|cab)\b", "car"),
    (r"\b(phone|smartphone|text message|notification|called|calling)\b", "phone"),
    (r"\b(door|entered|entering|opened the door|closing the door)\b", "door"),
    (r"\b(walked|walking|footsteps|ran|running)\b", "steps"),
    (r"\b(receipt|paper|document|signed|signing|page|letter)\b", "paper"),
    (r"\b(realized|realised|understood|discovered|the truth|turning point)\b", "chime"),
)


def _event_for_text(text):
    low = str(text or "").lower()
    for pattern, kind in _PATTERNS:
        if re.search(pattern, low, re.I):
            return kind
    return None


def build_sound_events(project):
    """Return deterministic, cue-aligned sound effect events for the narrated story."""
    events = []
    cues = list(getattr(project, "cues", []) or [])
    if cues:
        source = [(float(c.get("start", 0)), float(c.get("end", c.get("start", 0))),
                   str(c.get("text", ""))) for c in cues]
    else:
        source = [(sc.start, sc.end, str(sc.d.get("text", "")))
                  for sc in getattr(project, "scenes", [])]
    last_kind_time = {}
    last_event_time = -10.0
    for start, end, text in source:
        kind = _event_for_text(text)
        if not kind:
            continue
        at = max(0.0, start + min(0.22, max(0.04, (end - start) * 0.08)))
        if at - last_kind_time.get(kind, -10.0) < 1.8 or at - last_event_time < 0.75:
            continue
        events.append({"time": at, "kind": kind})
        last_kind_time[kind] = at
        last_event_time = at
        if len(events) >= 48:
            break
    return events


def _music_phrase(sr):
    """A calm, original four-chord ambient phrase with no recognizable borrowed melody."""
    seconds = 16.0
    n = int(seconds * sr)
    out = array("f")
    chords = (
        (130.81, 164.81, 196.00),  # C
        (110.00, 130.81, 164.81),  # Am
        (87.31, 130.81, 174.61),   # F
        (98.00, 146.83, 196.00),   # G
    )
    for i in range(n):
        t = i / float(sr)
        idx = min(3, int(t // 4.0))
        a, b, c = chords[idx]
        swell = 0.72 + 0.28 * math.sin(math.pi * (t % 4.0) / 4.0)
        pad = (0.42 * math.sin(2 * math.pi * a * t) +
               0.28 * math.sin(2 * math.pi * b * t + 0.17) +
               0.22 * math.sin(2 * math.pi * c * t + 0.31) +
               0.08 * math.sin(2 * math.pi * (a / 2.0) * t))
        soft_pulse = 0.06 * math.sin(2 * math.pi * (a * 2.0) * t) * (0.5 + 0.5 * math.sin(2 * math.pi * t / 2.0))
        out.append(0.095 * swell * (pad + soft_pulse))
    return out


def _sfx_samples(kind, sr, seed):
    specs = {
        "coin": 0.72, "card": 0.38, "deposit": 0.66, "cash": 0.58,
        "car": 1.35, "train": 1.25, "phone": 0.46, "door": 0.72, "steps": 0.52,
        "paper": 0.54, "chime": 0.86,
    }
    duration = specs.get(kind, 0.5)
    n = int(duration * sr)
    out = array("f", [0.0]) * n
    rng = random.Random(seed)
    low_noise = 0.0
    for i in range(n):
        t = i / float(sr)
        u = i / max(1.0, n - 1.0)
        noise = rng.uniform(-1.0, 1.0)
        low_noise = 0.86 * low_noise + 0.14 * noise
        if kind == "coin":
            env = math.exp(-5.2 * u)
            val = env * (0.58 * math.sin(2 * math.pi * 1180 * t) +
                         0.25 * math.sin(2 * math.pi * 1760 * t) +
                         0.12 * math.sin(2 * math.pi * 2380 * t))
        elif kind == "cash":
            env = max(0.0, math.sin(math.pi * u)) ** 0.8
            val = env * (0.66 * low_noise + 0.12 * math.sin(2 * math.pi * 540 * t))
        elif kind == "card":
            beep = math.sin(2 * math.pi * (1050 if u < 0.56 else 1420) * t)
            click = (0.50 * math.exp(-90 * t) + 0.28 * math.exp(-100 * abs(t - 0.12)))
            val = 0.20 * click * noise + 0.22 * beep * (math.sin(math.pi * u) ** 2)
        elif kind == "deposit":
            env = math.exp(-5.0 * u)
            val = env * (0.48 * math.sin(2 * math.pi * 660 * t) +
                         0.28 * math.sin(2 * math.pi * 990 * t) +
                         0.10 * math.sin(2 * math.pi * 1320 * t))
        elif kind == "car":
            env = max(0.0, math.sin(math.pi * u)) ** 1.5
            val = env * (0.52 * low_noise + 0.18 * math.sin(2 * math.pi * (72 + 32 * u) * t))
        elif kind == "train":
            env = max(0.0, math.sin(math.pi * u)) ** 1.15
            rumble = 0.42 * low_noise + 0.16 * math.sin(2 * math.pi * (42 + 24 * u) * t)
            rail = 0.10 * math.sin(2 * math.pi * (180 + 90 * u) * t)
            val = env * (rumble + rail)
        elif kind == "phone":
            env = math.exp(-4.0 * u)
            freq = 880 if u < 0.52 else 1320
            val = env * 0.42 * math.sin(2 * math.pi * freq * t)
        elif kind == "door":
            thud = 0.42 * math.exp(-34 * t) * math.sin(2 * math.pi * 88 * t)
            creak_env = max(0.0, (u - 0.12) / 0.88) * (1.0 - u)
            val = thud + 0.22 * creak_env * math.sin(2 * math.pi * (260 + 180 * u) * t)
        elif kind == "steps":
            p1 = math.exp(-110 * t)
            p2 = math.exp(-110 * abs(t - 0.22))
            val = (0.38 * p1 + 0.36 * p2) * (0.55 * math.sin(2 * math.pi * 95 * t) + 0.25 * noise)
        elif kind == "paper":
            env = max(0.0, math.sin(math.pi * u)) ** 1.1
            val = env * (0.72 * low_noise + 0.08 * math.sin(2 * math.pi * 300 * t))
        else:  # soft cinematic realization chime
            env = math.exp(-3.2 * u)
            val = env * (0.42 * math.sin(2 * math.pi * 523.25 * t) +
                         0.25 * math.sin(2 * math.pi * 659.25 * t) +
                         0.12 * math.sin(2 * math.pi * 1046.5 * t))
        out[i] = 0.24 * val
    return out


def write_soundscape(project, path, music=True, sound_effects=True, sample_rate=SAMPLE_RATE):
    """Write a mono PCM WAV spanning the visual plan, with quiet original music and timed SFX."""
    duration = max(0.1, float(project.duration))
    total = int(math.ceil(duration * sample_rate))
    if music:
        phrase = _music_phrase(sample_rate)
        repeats = (total + len(phrase) - 1) // len(phrase)
        mix = phrase * repeats
        del mix[total:]
    else:
        mix = array("f", [0.0]) * total

    if sound_effects:
        for index, event in enumerate(build_sound_events(project)):
            samples = _sfx_samples(event["kind"], sample_rate, index * 7919 + int(event["time"] * 1000))
            offset = int(event["time"] * sample_rate)
            stop = min(total, offset + len(samples))
            for j in range(offset, stop):
                mix[j] += samples[j - offset]

    fade_len = min(total, int(1.2 * sample_rate))
    for i in range(total - fade_len, total):
        factor = (total - i) / max(1, fade_len)
        mix[i] *= factor

    pcm = array("h")
    for value in mix:
        pcm.append(int(max(-0.72, min(0.72, value)) * 32767))
    with wave.open(path, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)
        wav.writeframes(pcm.tobytes())
    return path
