#!/usr/bin/env python3
"""
Art Collection Gallery Server
A simple server that serves a Google-style landing page for browsing art images.
Auto-tags new images in the background using OpenAI Vision.
"""

import os
import sys
import json
import mimetypes
import urllib.parse
import threading
from http.server import HTTPServer, SimpleHTTPRequestHandler
from pathlib import Path

_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(_SCRIPT_DIR, ".env"))
except ImportError:
    pass

ART_FOLDER = os.environ.get(
    "ART_FOLDER",
    os.path.join(_SCRIPT_DIR, "art_collection"),
)

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".svg", ".tiff", ".tif", ".avif"}
PORT = int(os.environ.get("PORT", 8080))
TAGS_FILE = os.path.join(ART_FOLDER, "tags.json")

_tagging_lock = threading.Lock()
_tagging_in_progress = False


def load_tags():
    if os.path.isfile(TAGS_FILE):
        try:
            with open(TAGS_FILE, "r") as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            return {}
    return {}


def _find_untagged():
    folder_path = Path(ART_FOLDER)
    if not folder_path.exists():
        return []
    tags = load_tags()
    return [
        f for f in sorted(folder_path.iterdir())
        if f.is_file() and f.suffix.lower() in IMAGE_EXTENSIONS and f.name not in tags
    ]


def _auto_tag_background():
    global _tagging_in_progress
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        print("  [Auto-tag] No OPENAI_API_KEY found, skipping auto-tag")
        return

    untagged = _find_untagged()
    if not untagged:
        return

    print(f"  [Auto-tag] Tagging {len(untagged)} new image(s) in background...")

    try:
        from tag_images import tag_image
        from openai import OpenAI
        client = OpenAI(api_key=api_key)
        existing_tags = load_tags()

        for i, img in enumerate(untagged, 1):
            print(f"  [Auto-tag] [{i}/{len(untagged)}] {img.name}...", end=" ", flush=True)
            try:
                tags = tag_image(client, str(img))
                existing_tags[img.name] = tags
                with open(TAGS_FILE, "w") as f:
                    json.dump(existing_tags, f, indent=2)
                print(f"-> {tags}")
            except Exception as e:
                print(f"ERROR: {e}")

        print(f"  [Auto-tag] Done. All images tagged.")
    except ImportError as e:
        print(f"  [Auto-tag] Missing dependency: {e}. Run: pip install openai")
    finally:
        with _tagging_lock:
            _tagging_in_progress = False


def trigger_auto_tag():
    global _tagging_in_progress
    with _tagging_lock:
        if _tagging_in_progress:
            return
        if not _find_untagged():
            return
        _tagging_in_progress = True
    thread = threading.Thread(target=_auto_tag_background, daemon=True)
    thread.start()


def get_images(folder):
    images = []
    folder_path = Path(folder)
    if not folder_path.exists():
        return images
    tags = load_tags()
    for f in sorted(folder_path.iterdir()):
        if f.is_file() and f.suffix.lower() in IMAGE_EXTENSIONS:
            images.append({
                "name": f.stem,
                "filename": f.name,
                "extension": f.suffix.lower(),
                "size": f.stat().st_size,
                "tags": tags.get(f.name, []),
            })
    return images


class GalleryHandler(SimpleHTTPRequestHandler):
    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path == "/" or path == "/index.html":
            self.serve_file("index.html", "text/html")
        elif path == "/api/images":
            self.serve_image_list(parsed.query)
        elif path.startswith("/images/"):
            self.serve_art_image(path[8:])
        elif path.startswith("/assets/"):
            self.serve_asset(path[8:])
        else:
            self.send_error(404)

    def serve_file(self, filename, content_type):
        filepath = os.path.join(os.path.dirname(os.path.abspath(__file__)), filename)
        try:
            with open(filepath, "rb") as f:
                content = f.read()
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(content)))
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            self.wfile.write(content)
        except FileNotFoundError:
            self.send_error(404)

    def serve_image_list(self, query_string):
        trigger_auto_tag()
        params = urllib.parse.parse_qs(query_string)
        search = params.get("q", [""])[0].lower()
        images = get_images(ART_FOLDER)
        if search:
            images = [
                img for img in images
                if search in img["name"].lower()
                or search in img["filename"].lower()
                or any(search in tag for tag in img.get("tags", []))
            ]
        response = json.dumps({"images": images, "total": len(images), "folder": ART_FOLDER})
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(response)))
        self.end_headers()
        self.wfile.write(response.encode())

    def serve_art_image(self, filename):
        filename = urllib.parse.unquote(filename)
        filepath = os.path.join(ART_FOLDER, filename)
        if not os.path.isfile(filepath):
            self.send_error(404)
            return
        real_art = os.path.realpath(ART_FOLDER)
        real_file = os.path.realpath(filepath)
        if not real_file.startswith(real_art):
            self.send_error(403)
            return
        content_type = mimetypes.guess_type(filepath)[0] or "application/octet-stream"
        try:
            with open(filepath, "rb") as f:
                content = f.read()
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(content)))
            self.send_header("Cache-Control", "public, max-age=3600")
            self.end_headers()
            self.wfile.write(content)
        except FileNotFoundError:
            self.send_error(404)

    def serve_asset(self, filename):
        filename = urllib.parse.unquote(filename)
        assets_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
        filepath = os.path.join(assets_dir, filename)
        if not os.path.isfile(filepath):
            self.send_error(404)
            return
        real_assets = os.path.realpath(assets_dir)
        real_file = os.path.realpath(filepath)
        if not real_file.startswith(real_assets):
            self.send_error(403)
            return
        content_type = mimetypes.guess_type(filepath)[0] or "application/octet-stream"
        try:
            with open(filepath, "rb") as f:
                content = f.read()
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(content)))
            self.send_header("Cache-Control", "public, max-age=3600")
            self.end_headers()
            self.wfile.write(content)
        except FileNotFoundError:
            self.send_error(404)

    def log_message(self, format, *args):
        sys.stderr.write(f"[Gallery] {args[0]}\n")


def main():
    os.makedirs(ART_FOLDER, exist_ok=True)
    print(f"  Art Collection Gallery")
    print(f"  ──────────────────────────────")
    print(f"  Serving from : {ART_FOLDER}")
    print(f"  Open in browser: http://localhost:{PORT}")
    print(f"  ──────────────────────────────")
    print(f"  Auto-tagging enabled (new images tagged automatically)")
    print(f"  Press Ctrl+C to stop\n")
    trigger_auto_tag()

    server = HTTPServer(("", PORT), GalleryHandler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down...")
        server.shutdown()


if __name__ == "__main__":
    main()
