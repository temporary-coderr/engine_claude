#!/usr/bin/env python3
"""Generate narration and align captions against the finished audio.

Edge TTS WordBoundary events are used when available. If Edge omits them,
faster-whisper transcribes the MP3 and supplies audio-derived timestamps.
There is deliberately no script-length timing fallback.
"""
import argparse
import asyncio
import json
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


def audio_duration(path):
    value = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", path
    ], text=True).strip()
    return float(value)


def group_words(words, duration, max_words=7):
    groups, current = [], []
    for word in words:
        token = str(word.get("w", "")).strip()
        if not token:
            continue
        current.append({"w": token, "s": float(word["s"]), "e": float(word["e"])})
        terminal = token.rstrip('"”’)]}').endswith((".", "!", "?"))
        if terminal or len(current) >= max_words:
            groups.append(current)
            current = []
    if current:
        groups.append(current)

    cues = []
    for group in groups:
        start = max(0.0, group[0]["s"])
        end = min(duration, max(start + 0.08, group[-1]["e"]))
        if end > start:
            cues.append({
                "text": " ".join(x["w"] for x in group),
                "start": round(start, 3),
                "end": round(end, 3),
                "words": group,
            })
    return cues


def whisper_audio_cues(audio_path, duration, model_name="base.en"):
    """Return real audio-timestamped cues using faster-whisper."""
    from faster_whisper import WhisperModel

    print("Edge TTS supplied no word timings; aligning the actual MP3 with faster-whisper.")
    model = WhisperModel(model_name, device="cpu", compute_type="int8")
    segments, info = model.transcribe(
        audio_path,
        language="en",
        word_timestamps=True,
        vad_filter=True,
        beam_size=5,
    )
    words, segment_cues = [], []
    for segment in segments:
        segment_words = getattr(segment, "words", None) or []
        if segment_words:
            for item in segment_words:
                token = (item.word or "").strip()
                if token and item.start is not None and item.end is not None:
                    words.append({"w": token, "s": float(item.start), "e": float(item.end)})
        else:
            text = (segment.text or "").strip()
            if text and segment.end > segment.start:
                segment_cues.append({
                    "text": text,
                    "start": round(max(0.0, float(segment.start)), 3),
                    "end": round(min(duration, float(segment.end)), 3),
                })

    cues = group_words(words, duration)
    if not cues:
        cues = segment_cues
    if not cues:
        raise RuntimeError("Audio alignment produced no timestamped speech. Refusing to create unsynced captions.")
    return cues, getattr(info, "language", "en")


def srt_timestamp(seconds):
    milliseconds = max(0, round(float(seconds) * 1000))
    hours, remainder = divmod(milliseconds, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    secs, millis = divmod(remainder, 1000)
    return f"{hours:02}:{minutes:02}:{secs:02},{millis:03}"


def write_srt(cues, path):
    blocks = []
    for index, cue in enumerate(cues, 1):
        blocks.append(
            f"{index}\n{srt_timestamp(cue['start'])} --> {srt_timestamp(cue['end'])}\n{cue['text']}"
        )
    Path(path).write_text("\n\n".join(blocks) + "\n", encoding="utf-8")


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("script")
    parser.add_argument("--audio", default="wise-lab-narration.mp3")
    parser.add_argument("--out", default="aligned_narration.json")
    parser.add_argument("--srt", default="aligned_narration.srt")
    parser.add_argument("--voice", default="en-US-AndrewNeural")
    parser.add_argument("--rate", default="-10%")
    parser.add_argument("--whisper-model", default="base.en")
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
                start = float(item["offset"]) / 10_000_000
                end = (float(item["offset"]) + float(item["duration"])) / 10_000_000
                boundaries.append({
                    "w": str(item.get("text", "")).strip(),
                    "s": start,
                    "e": end,
                })

    duration = audio_duration(args.audio)
    cues = group_words(boundaries, duration)
    mode = "edge-word-boundary"
    language = "en"
    if not cues:
        cues, language = whisper_audio_cues(args.audio, duration, args.whisper_model)
        mode = "faster-whisper-audio-alignment"

    payload = {
        "duration": duration,
        "language": language,
        "timing_mode": mode,
        "segments": cues,
    }
    Path(args.out).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    write_srt(cues, args.srt)
    print(
        f"Audio duration: {duration:.3f}s; caption cues: {len(cues)}; "
        f"Edge word timings: {len(boundaries)}; timing mode: {mode}; SRT: {args.srt}"
    )


if __name__ == "__main__":
    asyncio.run(main())
