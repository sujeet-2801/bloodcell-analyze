# Blood Cell Analyzer

## Features
- Drag & drop multi-image upload
- Server-side analysis with OpenCV
- Overlay visualization (RBC/red and WBC/purple regions)
- JSON results rendered to cards

## Quickstart
```bash
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app.py
```
Open http://localhost:5000 and upload images.

## Replace with your ML model
- Swap out `analyze_image()` in `model.py` to load your trained CNN and run inference.
- Keep the return payload shape the same so the UI continues to work.

