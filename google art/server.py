#!/usr/bin/env python3
"""
Art Collection Gallery Server
A simple server that serves a Google-style landing page for browsing art images.
"""

import os
import sys
import json
import mimetypes
import urllib.parse
from http.server import HTTPServer, SimpleHTTPRequestHandler
from pathlib import Path

_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ART_FOLDER = os.environ.get(
    "ART_FOLDER",
    os.path.join(_SCRIPT_DIR, "art_collection"),
)

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".svg", ".tiff", ".tif", ".avif"}
PORT = int(os.environ.get("PORT", 8080))
TAGS_FILE = os.path.join(ART_FOLDER, "tags.json")


def load_tags():
    if os.path.isfile(TAGS_FILE):
        try:
            with open(TAGS_FILE, "r") as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            return {}
    return {}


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

    def log_message(self, format, *args):
        sys.stderr.write(f"[Gallery] {args[0]}\n")


def main():
    os.makedirs(ART_FOLDER, exist_ok=True)
    print(f"  Art Collection Gallery")
    print(f"  ──────────────────────────────")
    print(f"  Serving from : {ART_FOLDER}")
    print(f"  Open in browser: http://localhost:{PORT}")
    print(f"  ──────────────────────────────")
    print(f"  Tip: Set ART_FOLDER env var to change the image directory")
    print(f"  Press Ctrl+C to stop\n")

    server = HTTPServer(("", PORT), GalleryHandler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down...")
        server.shutdown()


if __name__ == "__main__":
    main()
