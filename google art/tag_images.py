#!/usr/bin/env python3
"""
Auto-tag images in the art collection using OpenAI GPT-4o Vision.
Reads images from ~/art_collection, sends them to the API, and writes tags.json.
"""

import os
import sys
import json
import base64
import mimetypes
from pathlib import Path

try:
    from openai import OpenAI
except ImportError:
    sys.exit("Missing dependency: pip install openai")

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass  # dotenv is optional if OPENAI_API_KEY is set in the environment

_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ART_FOLDER = os.environ.get(
    "ART_FOLDER",
    os.path.join(_SCRIPT_DIR, "art_collection"),
)
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".tiff", ".tif", ".avif"}
TAGS_FILE = os.path.join(ART_FOLDER, "tags.json")

PROMPT = (
    "Look at this image and describe its vibe, mood, style, dominant colors, "
    "subject matter, and any notable artistic qualities. "
    "Return ONLY a JSON array of 5-10 short, lowercase tags. "
    'Example: ["warm", "golden hour", "landscape", "serene", "orange", "nature"]'
)


def load_tags() -> dict:
    if os.path.isfile(TAGS_FILE):
        with open(TAGS_FILE, "r") as f:
            return json.load(f)
    return {}


def save_tags(tags: dict):
    with open(TAGS_FILE, "w") as f:
        json.dump(tags, f, indent=2)


def encode_image(filepath: str) -> tuple[str, str]:
    mime = mimetypes.guess_type(filepath)[0] or "image/jpeg"
    with open(filepath, "rb") as f:
        data = base64.b64encode(f.read()).decode("utf-8")
    return data, mime


def tag_image(client: OpenAI, filepath: str) -> list[str]:
    b64, mime = encode_image(filepath)
    response = client.chat.completions.create(
        model="gpt-4o",
        messages=[
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": PROMPT},
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:{mime};base64,{b64}", "detail": "low"},
                    },
                ],
            }
        ],
        max_tokens=200,
    )
    raw = response.choices[0].message.content.strip()
    # Strip markdown fences if present
    if raw.startswith("```"):
        raw = raw.split("\n", 1)[1] if "\n" in raw else raw[3:]
        raw = raw.rsplit("```", 1)[0]
        raw = raw.strip()
    try:
        tags = json.loads(raw)
        if isinstance(tags, list):
            return [str(t).lower().strip() for t in tags]
    except json.JSONDecodeError:
        pass
    return [t.strip().lower().strip('"').strip("'") for t in raw.split(",") if t.strip()]


def main():
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        sys.exit(
            "OPENAI_API_KEY not set.\n"
            "Set it as an environment variable or add it to a .env file in this directory."
        )

    art_path = Path(ART_FOLDER)
    if not art_path.exists():
        art_path.mkdir(parents=True)
        print(f"Created {ART_FOLDER}")

    images = sorted(
        f for f in art_path.iterdir()
        if f.is_file() and f.suffix.lower() in IMAGE_EXTENSIONS
    )

    if not images:
        sys.exit(f"No images found in {ART_FOLDER}")

    existing_tags = load_tags()
    untagged = [img for img in images if img.name not in existing_tags]

    if not untagged:
        print(f"All {len(images)} images are already tagged. Nothing to do.")
        return

    print(f"Found {len(untagged)} untagged image(s) out of {len(images)} total.\n")

    client = OpenAI(api_key=api_key)

    for i, img in enumerate(untagged, 1):
        print(f"[{i}/{len(untagged)}] Tagging {img.name}...", end=" ", flush=True)
        try:
            tags = tag_image(client, str(img))
            existing_tags[img.name] = tags
            save_tags(existing_tags)
            print(f"-> {tags}")
        except Exception as e:
            print(f"ERROR: {e}")

    print(f"\nDone. Tags saved to {TAGS_FILE}")


if __name__ == "__main__":
    main()
