"""
Storage local de los archivos subidos (para la demo en localhost).

* El archivo se guarda como <id>.csv; el id lo genera el servidor (uuid).
* El nombre original va SOLO en los metadatos (<id>.json): nunca se usa como ruta
  ni se envia al LLM.
* Solo se guardan archivos que ya pasaron la validacion.
"""
import hashlib
import json
import os
import re
import uuid
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.agents import settings
from app.agents.csv_validator import ValidationResult

ID_PATTERN = re.compile(r"^[0-9a-f]{32}$")


class InvalidFileId(ValueError):
    """El identificador no tiene el formato que genera la aplicacion."""


class FileNotFoundInStore(FileNotFoundError):
    """No existe un archivo con ese identificador."""


@dataclass(frozen=True)
class StoredFile:
    archivo_id: str
    nombre_original: str
    bytes: int
    sha256: str
    filas_totales: int
    filas_validas: int
    filas_descartadas: int
    duplicados: int
    creado: str


def _clean_name(name: str | None) -> str:
    base = os.path.basename((name or "").replace("\\", "/"))
    base = "".join(ch for ch in base if ch.isprintable())[:100].strip()
    return base or "archivo.csv"


class FileStore:
    def __init__(self, directory: Path):
        self._dir = Path(directory)
        self._dir.mkdir(parents=True, exist_ok=True)

    def _path(self, archivo_id: str, suffix: str) -> Path:
        if not isinstance(archivo_id, str) or not ID_PATTERN.fullmatch(archivo_id):
            raise InvalidFileId("Identificador de archivo inválido.")
        return self._dir / f"{archivo_id}{suffix}"

    def save(self, data: bytes, original_name: str | None, validation: ValidationResult,
             now: datetime | None = None) -> StoredFile:
        archivo_id = uuid.uuid4().hex
        stored = StoredFile(
            archivo_id=archivo_id,
            nombre_original=_clean_name(original_name),
            bytes=len(data),
            sha256=hashlib.sha256(data).hexdigest(),
            filas_totales=validation.filas_totales,
            filas_validas=len(validation.rows),
            filas_descartadas=len(validation.descartadas),
            duplicados=validation.duplicados,
            creado=(now or datetime.now(timezone.utc)).isoformat(timespec="seconds"),
        )
        self._path(archivo_id, ".csv").write_bytes(data)
        self._path(archivo_id, ".json").write_text(
            json.dumps(asdict(stored), ensure_ascii=False, indent=2), encoding="utf-8")
        return stored

    def read(self, archivo_id: str) -> tuple[bytes, StoredFile]:
        csv_path, meta_path = self._path(archivo_id, ".csv"), self._path(archivo_id, ".json")
        if not csv_path.is_file() or not meta_path.is_file():
            raise FileNotFoundInStore(archivo_id)
        meta = StoredFile(**json.loads(meta_path.read_text(encoding="utf-8")))
        return csv_path.read_bytes(), meta

    def cleanup(self, max_age_hours: float = settings.STORAGE_MAX_AGE_HOURS,
                now: datetime | None = None) -> int:
        """Borra los archivos mas viejos que `max_age_hours`. Devuelve cuantos borro."""
        limit = (now or datetime.now(timezone.utc)) - timedelta(hours=max_age_hours)
        removed = 0
        for meta_path in self._dir.glob("*.json"):
            try:
                created = datetime.fromisoformat(json.loads(meta_path.read_text(encoding="utf-8"))["creado"])
            except (OSError, ValueError, KeyError):
                continue
            if created < limit:
                meta_path.with_suffix(".csv").unlink(missing_ok=True)
                meta_path.unlink(missing_ok=True)
                removed += 1
        return removed
