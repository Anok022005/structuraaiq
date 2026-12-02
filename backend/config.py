import os
import sys
import logging
from pathlib import Path

IS_FROZEN = getattr(sys, "frozen", False)
BASE_DIR = Path(__file__).resolve().parent
ROOT_DIR = Path(sys._MEIPASS) if IS_FROZEN else BASE_DIR.parent
DATA_ROOT = (Path(os.getenv("LOCALAPPDATA", str(Path.home()))) / "Structuraa") if IS_FROZEN else ROOT_DIR
if IS_FROZEN:
    DATA_ROOT.mkdir(parents=True, exist_ok=True)


def _load_dotenv(env_path: Path) -> None:
    """Lightweight .env loader without requiring external dependencies."""
    if not env_path.exists():
        return
    try:
        with open(env_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, _, val = line.partition("=")
                key = key.strip()
                val = val.strip().strip('"').strip("'")
                if key and key not in os.environ:
                    os.environ[key] = val
    except Exception:
        pass


_load_dotenv(DATA_ROOT / ".env")
if IS_FROZEN:
    _load_dotenv(ROOT_DIR / ".env")

APP_NAME = os.getenv("APP_NAME", "Structuraa")
APP_ENV = os.getenv("APP_ENV", "development").lower()
HOST = os.getenv("HOST", "127.0.0.1")
PORT = int(os.getenv("PORT", "8000"))

DEFAULT_DB_PATH = (DATA_ROOT / "construction.db") if IS_FROZEN else (BASE_DIR / "construction.db")
DATABASE_PATH = Path(os.getenv("DATABASE_PATH", str(DEFAULT_DB_PATH)))
MODEL_DIR = Path(os.getenv("MODEL_DIR", str(ROOT_DIR / "backend" / "ml" / "models")))
MODEL_PATH = MODEL_DIR / os.getenv("MODEL_FILE", "delay_risk_rf_model.joblib")
METRICS_PATH = MODEL_DIR / "model_metrics.json"

STATIC_DIR = ROOT_DIR / "frontend"
UPLOADS_DIR = (DATA_ROOT / "uploads") if IS_FROZEN else (BASE_DIR / "uploads")
VISION_UPLOADS_DIR = UPLOADS_DIR / "vision"
DOWNLOADS_DIR = ROOT_DIR / "downloads"
LOGS_DIR = DATA_ROOT / "logs"

JWT_SECRET = os.getenv("JWT_SECRET_KEY", "structura-dev-secret-change-in-production")
ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "1440"))

# Allowed upload extensions and size limit (10 MB docs/images, 100 MB video)
ALLOWED_UPLOAD_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".dwg", ".dxf", ".xlsx", ".xls", ".csv", ".docx", ".txt"}
ALLOWED_VISION_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}
ALLOWED_VISION_VIDEO_EXTENSIONS = {".mp4", ".avi", ".mov", ".mkv", ".webm"}
MAX_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_VIDEO_UPLOAD_BYTES = 100 * 1024 * 1024

# AI Vision Model Settings
VISION_CUSTOM_MODEL_PATH = MODEL_DIR / os.getenv("VISION_CUSTOM_MODEL", "structura_construction_yolo.pt")
VISION_BASE_MODEL = os.getenv("VISION_BASE_MODEL", str(MODEL_DIR / "yolo11n.pt"))
VISION_CONFIDENCE_THRESHOLD = float(os.getenv("VISION_CONFIDENCE_THRESHOLD", "0.35"))

# SMTP & HTTPS Email OTP Settings
SMTP_HOST = os.getenv("SMTP_HOST", "")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
SMTP_FROM_EMAIL = os.getenv("SMTP_FROM_EMAIL", os.getenv("SMTP_USER", "noreply@structura.ai"))
SMTP_FROM_NAME = os.getenv("SMTP_FROM_NAME", "Structuraa Security")
BREVO_API_KEY = os.getenv("BREVO_API_KEY", "")
RESEND_API_KEY = os.getenv("RESEND_API_KEY", "")
EMAIL_WEBHOOK_URL = os.getenv("EMAIL_WEBHOOK_URL", "")
OTP_EXPIRE_MINUTES = int(os.getenv("OTP_EXPIRE_MINUTES", "5"))

# Ensure required directories exist
MODEL_DIR.mkdir(parents=True, exist_ok=True)
UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
VISION_UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
LOGS_DIR.mkdir(parents=True, exist_ok=True)

# Configure application logging
logging.basicConfig(
    level=logging.INFO if APP_ENV == "production" else logging.DEBUG,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(LOGS_DIR / "structura.log", encoding="utf-8")
    ]
)
logger = logging.getLogger("structura")

if APP_ENV == "production" and "change-in-production" in JWT_SECRET:
    logger.warning("SECURITY WARNING: Default JWT_SECRET_KEY is active in production mode. Set JWT_SECRET_KEY in .env!")
