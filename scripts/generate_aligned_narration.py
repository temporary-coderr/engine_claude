#!/usr/bin/env python3
"""Generate Edge TTS audio and word-boundary-aligned caption cues."""
import argparse
import asyncio
import json
import re
import subprocess
from pathlib import Path

import edge_tts


def load_text(path):
    raw = Path(path).read_text(encoding="utf-8")
    if path.lower().endswith(".json"):
        data = json.loads(raw)
        segments = data.get("segments", []) if isinstance(data, dict) else data
        return " ".join(str(s.get("text", "")).strip() for s in segments if s.get("text"))
    return raw.strip()


async def generate(text, audio_path, voice, rate):
    communicate = edge_tts.Communicate(text, voice, rate=rate)
    boundaries = []
    with open(audio_path, "wb") as audio:
        async for item in communicate.stream():
            if item["type"] == "audio":
                audio.write(item["data"])
            elif item["type"] == "WordBoundary":
                data = item[" عند"] if " عند" in item else item
                boundaries.append({
                    "w": str(data.get("text", "")).strip(),
                    "s": float(data["offset"]) / 10_000_000,
                    "e": (float(data["offset"]) + float(data["duration"])) / 10_000_000,
                })


def audio_duration(path):
    value = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", path
    ], text=True).strip()
    return float(value)


def make_cues(words, duration, max_words=7):
    if not words:
        raise RuntimeError("Edge TTS returned no word-boundary events; refusing to create unsynchronised captions.")
    cues, current = [], []
    for word in words:
        if not word["w"]:
            continue
        current.append(word)
        terminal = bool(re.search(r"[.!?][\\"'’)]*$", word["w"]))
        if terminal or len(current) >= max_words:
            cues.append(current)
            current = []
    if current:
        cues.append(current)

    result = []
    for group in cues:
        start = max(0.0, group[0]["s"])
        end = min(duration, max(start + 0.08, group[-1]["e"]))
        if end <= start:
            continue
        result.append({
            "text": " ".join(x["w"] for x in group),
            "start": round(start, 4),
            "end": round(end, 4),
            "words": [{"w": x["w"], "s": round(x["s"], 4), "e": round(x["e"], 4)} for x in group],
        })
    if not result:
        raise RuntimeError("No usable caption cues were created.")
    return result


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("script")
    parser.add_argument("--audio", default="wise-lab-narration.mp3")
    parser.add_argument("--out", default="aligned_narration.json")
    parser.add_argument("--voice", default="en-US-AndrewNeural")
    parser.add_argument("--rate", default="-10%")
    args = parser.parse_args()

    text = load_text(args.script)
    if not text:
        raise SystemExit("Narration script is empty.")
    communicate = edge_tts.Communicate(text, args.voice, rate=args.rate)
    boundaries = []
    with open(args.audio, "wb") as audio:
        async for item in communicate.stream():
            if item["type"] == "audio":
                audio.write(item["data"])
            elif item["type"] == "WordBoundary":
                boundaries.append({
                    "w": str(item.get("text", "")).strip(),
                    "s": float(item["offset"]) / 10_000_000,
                    "e": (float(item["offset"]) + float(item["duration"])) / 10_000_000,
                })

    duration = audio_duration(args.audio)
    cues = make_cues(boundaries, duration)
    Path(args.out).write_text(
        json.dumps({"duration": duration, "segments": cues}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print("Audio duration: %.3fs; aligned caption cues: %d; word timings: %d" %
          (duration, len(cues), len(boundaries)))


if __name__ == "__main__":
    asyncio.run(main())
