import json
from pathlib import Path
from typing import Annotated, Callable

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi import Path as PathParam

from app.agents import rules, settings
from app.agents.audit_tool import AuditOutcome, make_audit_handler
from app.agents.csv_validator import validate_csv
from app.agents.file_store import FileStore
from app.agents.llm import LLMClient, MissingAPIKeyError, get_llm_client
from app.agents.run_log import RunLog
from app.agents.tool_use import run_tool_use
from app.agents.tools import build_registry
from app.schemas.agent import (ArchivoInfo, AuditResponse, ReporteAuditoria,
                               RunEventsResponse)

router = APIRouter(prefix="/agent", tags=["Agent"])


# Dependencias (los tests las reemplazan por versiones falsas / carpetas temporales)
def get_file_store() -> FileStore:
    return FileStore(settings.get_storage_dir())


def get_log_directory() -> Path:
    return settings.get_log_dir()


def get_llm_factory() -> Callable[[], LLMClient]:
    return get_llm_client


@router.post("/audit", response_model=AuditResponse,
             summary="Agente auditor de reseñas (Tool use + Prompt chaining)",
             responses={413: {"description": "Archivo demasiado grande"},
                        422: {"description": "Mensaje o archivo invalido"},
                        502: {"description": "El modelo de lenguaje no respondio"},
                        503: {"description": "Falta GEMINI_API_KEY"}})
def audit(mensaje: Annotated[str, Form(max_length=1000)],
          archivo: Annotated[UploadFile | None, File()] = None,
          store: FileStore = Depends(get_file_store),
          log_dir: Path = Depends(get_log_directory),
          llm_factory: Callable[[], LLMClient] = Depends(get_llm_factory)):
    """
    Recibe una solicitud en texto y, opcionalmente, un CSV con `review_text` y `rating`.
    Gemini decide que hacer: pedir informacion, predecir una reseña o auditar el archivo
    (la auditoria ejecuta una cadena con compuertas de verificacion).
    """
    request_text = mensaje.strip()
    if not request_text:
        raise HTTPException(status_code=422, detail="El mensaje no puede estar vacío.")

    data = validation = None
    if archivo is not None and archivo.filename:
        data = archivo.file.read(rules.MAX_FILE_BYTES + 1)
        validation = validate_csv(data, archivo.filename)
        if not validation.ok:
            problem = validation.problems[0]
            status = 413 if problem.codigo == "archivo_demasiado_grande" else 422
            raise HTTPException(status_code=status, detail={
                "codigo": problem.codigo, "mensaje": problem.mensaje,
                "problemas": [p.mensaje for p in validation.problems]})

    try:
        llm = llm_factory()
    except MissingAPIKeyError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error

    stored = attachment = None
    if validation is not None:
        store.cleanup()
        stored = store.save(data, archivo.filename, validation)
        attachment = {"archivo_id": stored.archivo_id, "filas_validas": stored.filas_validas}

    log = RunLog(directory=log_dir)
    log.add("run_start", modelo=getattr(llm, "model_name", None),
            archivo=(None if stored is None else {"archivo_id": stored.archivo_id, "sha256": stored.sha256,
                                                   "filas_validas": stored.filas_validas}))
    outcome = AuditOutcome()
    registry = build_registry(auditar_handler=make_audit_handler(
        store, llm, log, attachment["archivo_id"] if attachment else None, outcome))
    result = run_tool_use(request_text, llm, registry, log, attachment)

    state = "auditado" if outcome.reporte else "auditoria_fallida" if outcome.error else "respondido"
    log.add("run_end", estado=state, detenida_por=outcome.error and outcome.error["codigo"],
            herramientas=[c.name for c in result.tool_calls])
    if result.stop_reason == "llm_error":
        raise HTTPException(status_code=502, detail={"mensaje": result.message, "run_id": log.run_id})

    return AuditResponse(
        mensaje=result.message, estado=state, run_id=log.run_id,
        reporte=ReporteAuditoria.model_validate(outcome.reporte) if outcome.reporte else None,
        archivo=ArchivoInfo.model_validate(outcome.reporte["archivo"]) if outcome.reporte else
        (ArchivoInfo(archivo_id=stored.archivo_id, nombre_original=stored.nombre_original,
                     filas_totales=stored.filas_totales, filas_validas=stored.filas_validas,
                     filas_descartadas=stored.filas_descartadas, duplicados=stored.duplicados)
         if stored else None),
        herramientas_usadas=[c.name for c in result.tool_calls])


@router.get("/runs/{run_id}", response_model=RunEventsResponse,
            summary="Recorrido registrado de una ejecucion",
            responses={404: {"description": "No existe esa ejecucion"}})
def get_run(run_id: Annotated[str, PathParam(pattern=r"^[0-9a-f]{12}$")],
            log_dir: Path = Depends(get_log_directory)):
    path = log_dir / f"{run_id}.jsonl"
    if not path.is_file():
        raise HTTPException(status_code=404, detail="No existe esa ejecución.")
    events = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    return RunEventsResponse(run_id=run_id, eventos=events)
