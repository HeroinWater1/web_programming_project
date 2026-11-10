"""Start almatyHelper (website + API):  python run.py   or double-click this file.

Then open http://127.0.0.1:8000 in the browser. Stop with Ctrl+C.
"""

from pathlib import Path

try:
    import uvicorn
except ImportError:
    print("Сначала установи зависимости:  pip install -r requirements.txt")
    input("Нажми Enter, чтобы закрыть...")  # so a double-clicked window doesn't close at once
    raise SystemExit(1)

if __name__ == "__main__":
    print("almatyHelper → http://127.0.0.1:8000   (Swagger: http://127.0.0.1:8000/docs, stop: Ctrl+C)")
    # app_dir: the app's code is in the backend folder; an absolute path works from any working directory
    uvicorn.run("app.main:app", app_dir=str(Path(__file__).parent / "backend"), host="127.0.0.1", port=8000, reload=True)
