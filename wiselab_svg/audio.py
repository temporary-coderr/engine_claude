"""Original, deterministic WISE-LAB music bed and story-triggered sound effects.

No downloaded/copyrighted samples are required. The generated ambience is deliberately
subtle; narration remains the foreground element.
"""
import math
import os
import re
import struct
import wave

RATE = 16000
CHORDS = (
    (110.00, 130.81, 164.81),   # A minor
    (87.31, 110.00, 130.81),    # F
    (130.81, 164.81, 196.00),   # C
    (98.00, 123.47, 146.83),    # G
)


def _sound_events(project):
    """Return sparse (time, kind) events from actual scene narration/action text."""
    events = []
    last = {}
    rules = (
        ("door", r"\\b(door|entered|entering|opened the door|closed the door)\\b"),
        ("steps", r"\\b(walked|walking|footsteps|ran|running|approached|left the room)\\b"),
        ("paper", r"\\b(paper|notebook|page|wrote|writing|handed him|handed her|document)\\b"),
        ("typing", r"\\b(typed|typing|keyboard|computer|laptop)\\b"),
        ("chair", r"\\b(sat down|stood up|chair|pulled out a seat)\\b"),
        ("phone", r"\\b(phone buzzed|notification|message arrived|text message)\\b"),
    )
    for scene in project.scenes:
        text = str(scene.d.get("text", ""))
        for kind, pattern in rules:
            if re.search(pattern, text, re.I):
                when = scene.start + min(0.55, scene.duration * 0.22)
                if when - last.get(kind, -99.0) >= 2.8:
                    events.append((when, kind))
                    last[kind] = when
                break
    return events


def _event_sample(kind, age, rng):
    """Small procedural Foley gestures, normalized to a restrained peak."""
    if kind == "steps":
        env = math.exp(-age * 13.0)
        return (rng() * 2 - 1) * env * 0.22
    if kind == "paper":
        env = max(0.0, 1.0 - age / 0.42)
        return (rng() * 2 - 1) * env * 0.12
    if kind == "typing":
        # short clusters of dry, quiet key taps
        pulse = max(0.0, math.sin(age * 2 * math.pi * 17)) ** 18
        return (rng() * 2 - 1) * pulse * math.exp(-age * 3) * 0.17
    if kind == "door":
        thud = math.sin(2 * math.pi * 72 * age) * math.exp(-age * 18)
        creak = math.sin(2 * math.pi * (240 - 110 * min(age / .55, 1)) * age) * math.exp(-age * 4)
        return 0.18 * thud + 0.055 * creak
    if kind == "chair":
        scrape = math.sin(2 * math.pi * (95 + 35 * math.sin(age * 9)) * age)
        return scrape * math.exp(-age * 8) * 0.12
    if kind == "phone":
        return (math.sin(2 * math.pi * 880 * age) + .5 * math.sin(2 * math.pi * 1320 * age)) * math.exp(-age * 8) * 0.09
    return 0.0


def build_audio_bed(project, path):
    """Write a mono 16 kHz original ambient score plus sparse scene-matched Foley."""
    duration = max(0.1, float(project.duration))
    total = int(math.ceil(duration * RATE))
    events = _sound_events(project)
    # Deterministic noise makes renders reproducible.
    seed = 918273
    def noise():
        nonlocal seed
        seed = (1664525 * seed + 1013904223) & 0xffffffff
        return seed / 4294967296.0

    event_frames = [(int(t * RATE), kind) for t, kind in events]
    active = []
    samples = bytearray()
    fade_in, fade_out = 2.5, 3.5
    for n in range(total):
        t = n / RATE
        chord = CHORDS[int(t // 12) % len(CHORDS)]
        chord_phase = (t % 12) / 12.0
        swell = 0.72 + 0.28 * math.sin(math.pi * chord_phase) ** 2
        edge = min(1.0, t / fade_in, max(0.0, (duration - t) / fade_out))
        pad = 0.0
        for i, hz in enumerate(chord):
            pad += math.sin(2 * math.pi * hz * t + i * .31) * (0.45 if i == 0 else 0.27)
        shimmer = math.sin(2 * math.pi * (chord[1] * 2) * t) * 0.07
        music = (pad / 3.0 + shimmer) * swell * max(0.0, edge) * 0.105

        while event_frames and event_frames[0][0] <= n:
            start, kind = event_frames.pop(0)
            active.append((start, kind))
        fx = 0.0
        keep = []
        for start, kind in active:
            age = (n - start) / RATE
            length = {"steps": .18, "paper": .42, "typing": .7,
                      "door": .65, "chair": .5, "phone": .35}[kind]
            if age < length:
                fx += _event_sample(kind, age, noise)
                keep.append((start, kind))
        active = keep
        value = max(-0.85, min(0.85, music + fx))
        samples.extend(struct.pack("<h", int(value * 32767)))

    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with wave.open(path, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(RATE)
        wav.writeframes(samples)
    return events
