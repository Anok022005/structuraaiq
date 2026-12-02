import sys
import webbrowser
import uvicorn
from pathlib import Path

# Ensure project root is in python path
ROOT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT_DIR))

from backend.config import DATABASE_PATH, MODEL_PATH, HOST, PORT, logger
from backend.database import init_db
from backend.ml.model_trainer import train_and_evaluate_models


def main():
    print("=" * 70)
    print("  STRUCTURA — Construction Management & Progress Tracking Platform")
    print("  Production-Ready Workspace (Zero Demo Data)")
    print("=" * 70)

    # 1. Initialize clean database schema if needed (never auto-seeds demo data)
    init_db()
    logger.info(f"Database ready at {DATABASE_PATH}")

    # 2. Check & Train ML Model if needed (trained on synthetic engineering benchmark data, not user workspace data)
    if not MODEL_PATH.exists():
        logger.info("Training Random Forest Delay Risk Model...")
        train_and_evaluate_models()
    else:
        logger.info(f"Trained ML model verified at {MODEL_PATH}")

    url = f"http://{HOST}:{PORT}"
    print(f"\n[+] Structura Web Application: {url}")
    print(f"[+] Interactive Swagger API Docs: {url}/docs")
    print(f"[+] Press CTRL+C to stop the server\n")

    try:
        webbrowser.open(url)
    except Exception:
        pass

    uvicorn.run("backend.main:app", host=HOST, port=PORT, reload=False)


if __name__ == "__main__":
    main()
