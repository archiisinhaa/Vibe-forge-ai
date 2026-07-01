# VibeForge AI Max — Culture Intelligence OS

A fully local, API-free Gen Z fashion/culture intelligence SaaS prototype.

## Includes

- Professional Gen Z SaaS-style UI, not a generic template
- SQLite database seeded with trend data, personas, research notes and visual assets
- 90 actual image-generator fashion originals in `assets/originals`
- 201 local indexed visual assets with thumbnails, palettes and embedding-style features in `assets/library`
- Real image upload analyzer
- Local visual embedding-style similarity search
- Trend lifecycle simulator
- Creator post generator
- Cringe Detector 2.0
- Resale profit radar
- Brand intelligence mode
- Gen Z audience persona cards
- Interactive SVG trend graph
- Exportable PDF-style report using browser Print / Save as PDF
- Realtime dashboard syncing through local Server-Sent Events

## Run locally

```bash
cd VibeForge-AI-Max
python -m pip install -r requirements.txt
python backend/server.py --port 8000
```

Open:

```text
http://127.0.0.1:8000
```

## Accuracy / offline AI note

This version is intentionally offline and does not download CLIP or call APIs. The visual search is a local embedding-style system using color histograms, perceptual hashes, compact HSV features and trend metadata. It is fast, reliable for a local demo, and can be upgraded later to CLIP or FashionCLIP if model downloads are allowed.
