# Dennis — Art Collection Gallery

A Google-style landing page for browsing your local art collection.

## Quick Start

```bash
# Point it at your art folder and run
ART_FOLDER=/path/to/your/art/folder python3 server.py
```

Then open **http://localhost:8080** in your browser.

## Usage

- **Search** — type a keyword and press Enter (or click "Search Collection") to filter images by filename
- **I'm Feeling Lucky** — opens a random image from your collection in the lightbox
- **Lightbox** — click any image to view it full-size; use arrow keys or nav buttons to browse
- **Click the logo** to return to the home screen

## Configuration

| Environment Variable | Default | Description |
|---|---|---|
| `ART_FOLDER` | `~/art_collection` | Path to the folder containing your images |
| `PORT` | `8080` | Server port |

Supported image formats: `.jpg`, `.jpeg`, `.png`, `.gif`, `.webp`, `.bmp`, `.svg`, `.tiff`, `.avif`
