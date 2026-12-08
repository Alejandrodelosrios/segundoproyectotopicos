"""
PATRON PROMPT CHAINING: la cadena de auditoria (el cuerpo de la herramienta `auditar_archivo`).

  Eslabon 1  Predecir   (codigo)  -> servicio original de prediccion, fila por fila
    Compuerta 1: una prediccion valida por fila
  Eslabon 2  Comparar   (codigo)  -> reglas de negocio: diferencias, cifras, discrepancias
    Compuerta 2: sin discrepancias -> reporte corto, SIN gastar LLM
  Eslabon 3  Explicar   (LLM)     -> causa probable de cada discrepancia (JSON)
    Compuerta 3: filas reales y completas, causa de la lista cerrada, cita real
  Eslabon 4  Redactar   (LLM)     -> resumen del informe
    Compuerta 4: el resumen solo menciona cifras calculadas por el codigo

Cada compuerta con LLM permite UN reintento (se le devuelven los errores al modelo);
si vuelve a fallar, la cadena se detiene con ChainStop.
"""
from collections import Counter
import time
from typing import Callable

from app.agents import gates, prompts, rules
from app.agents.csv_validator import validate_csv
from app.agents.file_store import FileNotFoundInStore, FileStore, InvalidFileId
from app.agents.llm import LLMClient
from app.agents.rules import AuditRow
from app.agents.run_log import RunLog
from app.services import model_service

DISPLAY_TEXT_CHARS = 300


class ChainStop(Exception):
    """La cadena se detuvo: `codigo` es estable (tests), `mensaje` es para el usuario."""

    def __init__(self, codigo: str, mensaje: str):
        super().__init__(mensaje)
        self.codigo = codigo
        self.mensaje = mensaje


def _gate(log: RunLog, numero: int, nombre: str, errors: list[str], **extra) -> None:
    log.add("gate", compuerta=numero, nombre=nombre, paso=not errors, detalle=errors, **extra)


def _ask(llm: LLMClient, log: RunLog, *, eslabon: str, gate_number: int, gate_name: str,
         system: str, messages: list[dict], verify: Callable[[str], tuple], stop_code: str,
         stop_message: str):
    """Llama al LLM, verifica con la compuerta y reintenta una vez devolviendole los errores."""
    for attempt in (1, 2):
        try:
            response = llm.create_message(system, messages, [])
        except Exception as error:
            log.add("error", paso=eslabon, intento=attempt, tipo=type(error).__name__, mensaje=str(error))
            raise ChainStop("llm_error", "El modelo de lenguaje no respondió durante la auditoría.") from error
        log.add("llm_call", eslabon=eslabon, intento=attempt, texto=response.text,
                tokens_entrada=response.input_tokens, tokens_salida=response.output_tokens)
        result, errors = verify(response.text)
        _gate(log, gate_number, gate_name, errors, intento=attempt)
        if not errors:
            return result
        if attempt == 1:
            time.sleep(2)
        messages = messages + [{"role": "model", "content": response.text or "(sin respuesta)"},
                               {"role": "user", "content": prompts.retry_message(errors)}]
    raise ChainStop(stop_code, stop_message)


# ----------------------------- eslabones -----------------------------
def _predict(validation, log: RunLog) -> list[AuditRow]:
    rows = []
    for valid in validation.rows:
        try:
            result = model_service.predict(valid.texto)
        except Exception as error:
            log.add("error", paso="predecir", fila=valid.fila, tipo=type(error).__name__, mensaje=str(error))
            raise ChainStop("modelo_no_disponible", "El modelo de predicción no está disponible.") from error
        rows.append(AuditRow(valid.fila, valid.texto, valid.rating,
                             int(result["stars"]), float(result["confidence"])))
    errors = gates.verify_predictions(rows, expected=len(validation.rows))
    _gate(log, 1, "predicciones_validas", errors)
    if errors:
        raise ChainStop("predicciones_invalidas", "El modelo devolvió predicciones inválidas.")
    return rows


def _explain(selected: list[AuditRow], llm: LLMClient, log: RunLog) -> dict[int, dict]:
    sent = {r.fila: r.texto[:rules.MAX_TEXT_CHARS_TO_LLM] for r in selected}
    payload = {"umbral": rules.DISCREPANCY_THRESHOLD, "discrepancias": [
        {"fila": r.fila, "texto": sent[r.fila], "puntaje_real": r.real,
         "puntaje_predicho": r.predicho, "confianza": round(r.confianza, 2)} for r in selected]}

    def verify(text: str):
        return gates.verify_explanations(gates.parse_json(text), selected, sent)

    explanations = _ask(
        llm, log, eslabon="explicar", gate_number=3, gate_name="explicaciones_validas",
        system=prompts.EXPLAIN_SYSTEM, messages=[{"role": "user", "content": prompts.explain_user(payload)}],
        verify=verify, stop_code="explicaciones_invalidas",
        stop_message="No se pudieron verificar las explicaciones del modelo de lenguaje.")
    return {e["fila"]: e for e in explanations}


def _write(cifras: dict, explained: list[dict], llm: LLMClient, log: RunLog) -> str:
    # Solo datos estructurados: ningun texto libre de reseñas llega a este eslabon.
    payload = {"cifras": cifras, "discrepancias_explicadas": [
        {"fila": e["fila"], "puntaje_real": e["real"], "puntaje_predicho": e["predicho"], "causa": e["causa"]}
        for e in explained]}
    allowed = gates.allowed_numbers(cifras, [e["fila"] for e in explained])

    def verify(text: str):
        errors = gates.verify_narrative(text, allowed)
        return text.strip(), errors

    return _ask(
        llm, log, eslabon="redactar", gate_number=4, gate_name="resumen_con_cifras_calculadas",
        system=prompts.WRITE_SYSTEM, messages=[{"role": "user", "content": prompts.write_user(payload)}],
        verify=verify, stop_code="resumen_invalido",
        stop_message="No se pudo verificar el resumen redactado por el modelo de lenguaje.")


# ----------------------------- cadena completa -----------------------------
def run_audit_chain(archivo_id: str, store: FileStore, llm: LLMClient, log: RunLog) -> dict:
    """Devuelve el reporte (dict). Lanza ChainStop si la cadena debe detenerse."""
    log.add("chain_start", archivo_id=archivo_id)
    try:
        data, meta = store.read(archivo_id)
    except (FileNotFoundInStore, InvalidFileId) as error:
        raise ChainStop("archivo_no_encontrado", "No se encontró el archivo adjunto.") from error
    validation = validate_csv(data)  # se vuelve a validar: la cadena no confia en lo guardado
    if not validation.ok:
        raise ChainStop("archivo_invalido", validation.problems[0].mensaje)

    # Eslabon 1
    log.add("eslabon", numero=1, nombre="predecir", filas=len(validation.rows))
    rows = _predict(validation, log)

    # Eslabon 2
    discrepancies = rules.find_discrepancies(rows)
    cifras = {**rules.compute_stats(rows), "filas_totales": validation.filas_totales,
              "filas_descartadas": len(validation.descartadas), "duplicados": validation.duplicados}
    log.add("eslabon", numero=2, nombre="comparar", cifras=cifras)

    warnings = []
    if cifras["filas_descartadas"]:
        warnings.append(f"Se descartaron {cifras['filas_descartadas']} filas inválidas del archivo.")
    if cifras["duplicados"]:
        warnings.append(f"El archivo tiene {cifras['duplicados']} reseñas duplicadas (se conservaron).")

    # Compuerta 2
    if not discrepancies:
        _gate(log, 2, "hay_discrepancias", [], resultado="sin_discrepancias")
        cifras.update(causas={}, sin_explicar=0)
        report = _assemble("sin_discrepancias", prompts.summary_without_discrepancies(cifras),
                           cifras, [], {}, warnings, meta)
        log.add("chain_end", estado="sin_discrepancias")
        return report
    _gate(log, 2, "hay_discrepancias", [], resultado=f"{len(discrepancies)} discrepancias")

    # Eslabon 3
    selected = rules.select_for_explanation(discrepancies)
    log.add("eslabon", numero=3, nombre="explicar", filas=[r.fila for r in selected])
    explanations = _explain(selected, llm, log)

    causes = dict(Counter(e["causa"] for e in explanations.values()))
    cifras.update(causas=causes, sin_explicar=len(discrepancies) - len(selected))
    if cifras["sin_explicar"]:
        warnings.append(f"Solo se explicaron las {len(selected)} discrepancias de mayor diferencia; "
                        f"{cifras['sin_explicar']} quedaron sin explicar.")

    # Eslabon 4
    time.sleep(2)
    log.add("eslabon", numero=4, nombre="redactar")
    by_fila = {r.fila: r for r in selected}
    explained = [{**e, "real": by_fila[e["fila"]].real, "predicho": by_fila[e["fila"]].predicho}
                 for e in explanations.values()]
    summary = _write(cifras, explained, llm, log)

    report = _assemble("completo", summary, cifras, discrepancies, explanations, warnings, meta)
    log.add("chain_end", estado="completo")
    return report


def _assemble(estado: str, resumen: str, cifras: dict, discrepancies: list[AuditRow],
              explanations: dict[int, dict], warnings: list[str], meta) -> dict:
    table = []
    for row in discrepancies:  # ya vienen priorizadas
        e = explanations.get(row.fila, {})
        table.append({
            "fila": row.fila,
            "texto": row.texto if len(row.texto) <= DISPLAY_TEXT_CHARS else row.texto[:DISPLAY_TEXT_CHARS] + "…",
            "puntaje_real": row.real, "puntaje_predicho": row.predicho,
            "confianza": round(row.confianza, 3), "diferencia": row.diferencia,
            "causa": e.get("causa"), "explicacion": e.get("explicacion"), "cita": e.get("cita"),
        })
    return {
        "estado": estado, "resumen": resumen, "cifras": cifras, "discrepancias": table,
        "advertencias": warnings,
        "archivo": {"archivo_id": meta.archivo_id, "nombre_original": meta.nombre_original,
                    "filas_totales": meta.filas_totales, "filas_validas": meta.filas_validas,
                    "filas_descartadas": meta.filas_descartadas, "duplicados": meta.duplicados},
    }
