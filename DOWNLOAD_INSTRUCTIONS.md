# VibeForge AI Max — Smaller Download Version

This is the lightweight runnable package. It keeps the full backend, database, UI, analyzer, similarity search, trend graph, creator tools, resale radar, brand intelligence mode, persona cards, and report export.

The only thing removed from this core ZIP is the heavy high-resolution `assets/originals` source folder. The app still works using optimized images in `assets/library` and `assets/thumbs`.

## Run

```bash
cd VibeForge-AI-Max-Lite
python -m pip install -r requirements.txt
python backend/server.py --port 8000
```

Open: http://127.0.0.1:8000

## Optional high-res originals

Download the `VibeForge-Originals-Pack-XX.zip` files only if you want the large original image-generator assets too. Extract each pack into:

```text
VibeForge-AI-Max-Lite/assets/originals/
```

They are not required for the app to run.
