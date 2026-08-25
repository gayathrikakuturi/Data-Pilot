"""
DataPilot configuration — loaded from .env file.
All sensitive values (API keys, DB URL) must live in .env only.
"""
import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    # Flask
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-change-me")
    FLASK_ENV = os.environ.get("FLASK_ENV", "development")
    DEBUG = os.environ.get("FLASK_DEBUG", "1") == "1"

    # Database
    DATABASE_URL = os.environ.get(
        "DATABASE_URL",
        "postgresql://postgres:password@localhost:5432/datapilot"
    )

    # Groq LLM — groq/compound is the current recommended model
    # Fallback order: compound → gpt-oss-120b → qwen3.6-27b → gpt-oss-20b
    GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "")
    GROQ_MODEL = os.environ.get("GROQ_MODEL", "groq/compound")
    GROQ_FALLBACK_MODELS = [
        "groq/compound",
        "openai/gpt-oss-120b",
        "qwen/qwen3.6-27b",
        "openai/gpt-oss-20b",
    ]

    # Upload limits
    MAX_UPLOAD_SIZE_MB = int(os.environ.get("MAX_UPLOAD_SIZE_MB", "50"))
    MAX_CONTENT_LENGTH = MAX_UPLOAD_SIZE_MB * 1024 * 1024
    ALLOWED_EXTENSIONS = {"csv", "xlsx", "xls"}

    # Paths
    BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    UPLOAD_FOLDER = os.path.join(BASE_DIR, "data", "uploads")
    PROCESSED_FOLDER = os.path.join(BASE_DIR, "data", "processed")

    # Agent settings
    MAX_CRITIC_RETRIES = 2
    LLM_TEMPERATURE = 0.1


class DevelopmentConfig(Config):
    DEBUG = True


class ProductionConfig(Config):
    DEBUG = False


config = {
    "development": DevelopmentConfig,
    "production": ProductionConfig,
    "default": DevelopmentConfig,
}
