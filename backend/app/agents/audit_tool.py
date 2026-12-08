"""
Conecta la herramienta `auditar_archivo` (Tool use) con la cadena (Prompt chaining).

El LLM de afuera solo recibe un RESUMEN de cifras (sin textos de reseñas). El reporte
completo y verificado se guarda en `AuditOutcome` y la aplicacion lo entrega aparte.
"""
from dataclasses import dataclass
from typing import Callable

from app.agents.chain import ChainStop, run_audit_chain
from app.agents.file_store import FileStore
from app.agents.llm import LLMClient
from app.agents.run_log import RunLog
from app.agents.tools import AuditarArchivoArgs

SUMMARY_KEYS = ("filas_validas", "mae", "exactas_pct", "dentro_de_1_pct", "discrepancias",
                "discrepancias_pct", "umbral", "causas", "sin_explicar")


@dataclass
class AuditOutcome:
    reporte: dict | None = None
    error: dict | None = None


def make_audit_handler(store: FileStore, llm: LLMClient, log: RunLog,
                       allowed_archivo_id: str | None, outcome: AuditOutcome
                       ) -> Callable[[AuditarArchivoArgs], dict]:
    def handler(args: AuditarArchivoArgs) -> dict:
        if allowed_archivo_id is None:
            return {"ok": False, "error": "No hay ningún archivo adjunto en esta solicitud."}
        if args.archivo_id != allowed_archivo_id:  # el LLM no puede auditar otro archivo
            return {"ok": False, "error": "El archivo pedido no corresponde al adjunto de esta solicitud."}
        try:
            report = run_audit_chain(args.archivo_id, store, llm, log)
        except ChainStop as stop:
            log.add("chain_end", estado="detenida", codigo=stop.codigo, mensaje=stop.mensaje)
            outcome.error = {"codigo": stop.codigo, "mensaje": stop.mensaje}
            return {"ok": False, "codigo": stop.codigo, "error": stop.mensaje}
        outcome.reporte = report
        cifras = report["cifras"]
        return {"ok": True, "estado": report["estado"],
                "cifras": {k: cifras[k] for k in SUMMARY_KEYS if k in cifras},
                "advertencias": len(report["advertencias"])}
    return handler
