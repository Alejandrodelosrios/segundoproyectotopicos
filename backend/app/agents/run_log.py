"""
Registro de cada ejecucion en formato JSON Lines (un evento por linea).

Guarda la ruta seguida, las herramientas ejecutadas, sus resultados y los errores,
para poder reproducir la demostracion.
"""
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path


class RunLog:
    def __init__(self, run_id: str | None = None, directory: Path | None = None):
        self.run_id = run_id or uuid.uuid4().hex[:12]
        self.events: list[dict] = []
        self._path: Path | None = None
        if directory is not None:
            directory.mkdir(parents=True, exist_ok=True)
            self._path = directory / f"{self.run_id}.jsonl"

    def add(self, evento: str, **datos) -> dict:
        event = {"ts": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
                 "run_id": self.run_id, "evento": evento, **datos}
        self.events.append(event)
        if self._path is not None:
            with self._path.open("a", encoding="utf-8") as file:
                file.write(json.dumps(event, ensure_ascii=False, default=str) + "\n")
        return event
