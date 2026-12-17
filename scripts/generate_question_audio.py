#!/usr/bin/env python3
"""Generate immutable, cached German question audio. No third-party Python packages."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
CONTENT = ROOT / "LanguageRoulette/Resources/content/content.json"
OUTPUT = ROOT / "LanguageRoulette/Resources/Audio/de"
MODEL = "eleven_multilingual_v2"
FORMAT = "mp3_44100_128"
SETTINGS = {"stability": 0.5, "similarity_boost": 0.75, "style": 0.0,
            "use_speaker_boost": True}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def identity(text, voice):
    return {"text": text, "voice_id": voice, "model_id": MODEL,
            "output_format": FORMAT, "voice_settings": SETTINGS}


def filename(text, voice):
    data = json.dumps(identity(text, voice), sort_keys=True, ensure_ascii=False).encode()
    return digest(data) + ".mp3"


def prompts(content):
    return list(dict.fromkeys(q["prompt"] for c in content["categories"]
                             for q in c["questions"] if q["prompt"].strip()))


def valid_audio(path):
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        capture_output=True, text=True)
    try:
        return result.returncode == 0 and float(result.stdout.strip()) > 0
    except ValueError:
        return False


def save_manifest(path, manifest):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
    temp.replace(path)


def cached(entry, text, voice, output):
    name = filename(text, voice)
    path = output / name
    return (entry is not None and entry.get("file") == name and path.is_file()
            and entry.get("sha256") == digest(path.read_bytes()))


def generate(text, voice, api_key, destination):
    body = {"text": text, "model_id": MODEL, "voice_settings": SETTINGS}
    request = urllib.request.Request(
        f"https://api.elevenlabs.io/v1/text-to-speech/{voice}?output_format={FORMAT}",
        data=json.dumps(body).encode(), method="POST",
        headers={"xi-api-key": api_key, "Content-Type": "application/json",
                 "Accept": "audio/mpeg"})
    # Do not retry POST automatically: a timeout can follow a billable generation.
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            audio = response.read()
    except urllib.error.HTTPError as error:
        # Return only the provider's error description, never request headers/key.
        detail = "Check key permissions, voice access and quota."
        try:
            payload = json.loads(error.read()).get("detail", {})
            if isinstance(payload, dict):
                detail = f"{payload.get('status', '')}: {payload.get('message', '')}"
            detail = detail.replace(api_key, "[redacted]").replace("\n", " ")[:800]
        except (ValueError, AttributeError):
            pass
        raise RuntimeError(f"ElevenLabs returned HTTP {error.code}: {detail}") from None
    except (urllib.error.URLError, TimeoutError):
        raise RuntimeError("Network failure. Check ElevenLabs generation history before retrying to avoid duplicate charges.") from None
    temp = destination.with_suffix(".mp3.part")
    temp.write_bytes(audio)
    if not valid_audio(temp):
        temp.unlink(missing_ok=True)
        raise RuntimeError("ElevenLabs response was not a playable audio file.")
    temp.replace(destination)


def run(args):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", args.voice_id):
        raise ValueError("A valid ElevenLabs voice ID is required.")
    if args.limit < 0 or args.max_characters < 1:
        raise ValueError("Limit must be nonnegative and max-characters must be positive.")
    output = args.output
    manifest_path = output / "manifest.json"
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {
        "version": 1, "recordings": {}}
    recordings = manifest["recordings"]
    texts = prompts(json.loads(args.content.read_text()))
    pending = [text for text in texts if not cached(recordings.get(text), text, args.voice_id, output)]
    selected = pending[:args.limit] if args.limit else pending
    characters = sum(map(len, selected))
    print(f"{len(texts)} unique prompts; {len(texts)-len(pending)} cached; "
          f"{len(selected)} to generate; {characters} characters.")
    if characters > args.max_characters:
        raise ValueError("Character budget exceeded. Increase the explicit budget or reduce --limit.")
    if args.dry_run:
        return
    if not selected:
        print("All requested recordings are already cached. No credits spent.")
        return
    key = os.environ.get("ELEVENLABS_API_KEY", "")
    if not key:
        raise ValueError("Set the ELEVENLABS_API_KEY repository secret before generating audio.")
    if not shutil.which("ffprobe"):
        raise ValueError("Install ffmpeg (ffprobe is required to validate each recording).")
    output.mkdir(parents=True, exist_ok=True)
    for index, text in enumerate(selected, 1):
        name = filename(text, args.voice_id)
        path = output / name
        # Recover an audio file saved just before an interrupted manifest write.
        if not path.exists() or not valid_audio(path):
            generate(text, args.voice_id, key, path)
        recordings[text] = {"file": name, "sha256": digest(path.read_bytes()),
                            "generation": identity(text, args.voice_id)}
        save_manifest(manifest_path, manifest)
        print(f"Saved {index}/{len(selected)}: {name}", flush=True)
    print("Audio and manifest saved. Playback uses no ElevenLabs API calls.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--voice-id", required=True)
    parser.add_argument("--limit", type=int, default=3, help="New clips to generate; 0 means all missing clips")
    parser.add_argument("--max-characters", type=int, default=15000)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--content", type=Path, default=CONTENT)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    try:
        run(args)
    except (ValueError, RuntimeError, OSError, KeyError) as error:
        print(f"Generation stopped: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
