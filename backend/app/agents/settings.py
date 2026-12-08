"""Limites y configuracion del agente. Las claves se leen del entorno o de .env."""
import os
from pathlib import Path

from app.core.config import PROJECT_ROOT

try:
    from dotenv import load_dotenv
    load_dotenv(PROJECT_ROOT / ".env")
except ImportError:  # python-dotenv es opcional
    pass

# --- Limites del tool use ---
MAX_TOOL_CALLS = 4          # llamadas a herramientas por solicitud
MAX_LLM_TURNS = 6           # vueltas al modelo de lenguaje por solicitud

# --- Modelo de lenguaje ---
LLM_TIMEOUT_SECONDS = 30.0
# Incluye los tokens de razonamiento del modelo, por eso es holgado.
LLM_MAX_TOKENS = 4000
DEFAULT_MODEL = "gemini-3.5-flash-lite"

# --- Storage de archivos subidos ---
STORAGE_MAX_AGE_HOURS = 24


def get_api_key() -> str | None:
    return os.getenv("GEMINI_API_KEY") or None


def get_model() -> str:
    return os.getenv("GEMINI_MODEL", DEFAULT_MODEL)


def get_log_dir() -> Path:
    return Path(os.getenv("AGENT_LOG_DIR", PROJECT_ROOT / "logs" / "auditor"))


def get_temperature() -> float | None:
    """
    Por defecto no se envia `temperature`; solo se envia si se define AGENT_TEMPERATURE.
    """
    raw = os.getenv("AGENT_TEMPERATURE")
    if not raw:
        return None
    try:
        return float(raw)
    except ValueError:
        return None


def get_storage_dir() -> Path:
    return Path(os.getenv("AGENT_STORAGE_DIR", PROJECT_ROOT / "storage" / "uploads"))
