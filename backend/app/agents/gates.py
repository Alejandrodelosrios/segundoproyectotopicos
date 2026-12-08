"""
COMPUERTAS del Prompt chaining: funciones puras que verifican la salida de cada eslabon.
Devuelven una lista de errores en español; lista vacia = la compuerta pasa.
Los errores tambien se le devuelven al LLM cuando se le pide corregir su respuesta.
"""
import json
import re
from typing import Any

from app.agents import rules
from app.agents.rules import AuditRow

_NUMBER = re.compile(r"\d+(?:[.,]\d+)?")
_QUOTES = "\"'“”«»‘’"


# ----------------------------- utilidades -----------------------------
def parse_json(text: str) -> Any | None:
    """Interpreta JSON aunque venga dentro de ```json ... ``` o con texto alrededor."""
    cleaned = re.sub(r"^```(?:json)?|```$", "", (text or "").strip(), flags=re.MULTILINE).strip()
    for candidate in (cleaned, cleaned[cleaned.find("{"): cleaned.rfind("}") + 1]):
        try:
            return json.loads(candidate)
        except ValueError:
            continue
    return None


def normalize(text: str) -> str:
    return " ".join(text.casefold().split())


def _strip_citation(cita: str) -> str:
    return cita.strip().strip(_QUOTES).strip().strip("…").removeprefix("...").removesuffix("...").strip()


def number_key(token: str) -> str:
    return f"{float(token.replace(',', '.')):g}"


# ----------------------------- compuerta 1: predicciones -----------------------------
def verify_predictions(rows: list[AuditRow], expected: int) -> list[str]:
    errors = []
    if len(rows) != expected:
        errors.append(f"Se esperaban {expected} predicciones y hay {len(rows)}.")
    bad_stars = [r.fila for r in rows if not 1 <= r.predicho <= 5]
    bad_conf = [r.fila for r in rows if not 0 <= r.confianza <= 1]
    if bad_stars:
        errors.append(f"Estrellas fuera de 1 a 5 en las filas: {bad_stars}.")
    if bad_conf:
        errors.append(f"Confianza fuera de 0 a 1 en las filas: {bad_conf}.")
    return errors


# ----------------------------- compuerta 3: explicaciones -----------------------------
def verify_explanations(parsed: Any, selected: list[AuditRow],
                        sent_texts: dict[int, str]) -> tuple[list[dict], list[str]]:
    """
    Verifica el JSON del eslabon "Explicar": estructura, filas reales y completas,
    causa de la lista cerrada y cita que sea un fragmento REAL de la reseña enviada.
    """
    if not isinstance(parsed, dict) or not isinstance(parsed.get("explicaciones"), list):
        return [], ['La respuesta debe ser un objeto JSON con la clave "explicaciones" (una lista).']

    expected = {r.fila for r in selected}
    seen: set[int] = set()
    clean: list[dict] = []
    errors: list[str] = []

    for position, item in enumerate(parsed["explicaciones"], start=1):
        if not isinstance(item, dict):
            errors.append(f"El elemento {position} no es un objeto.")
            continue
        fila = item.get("fila")
        if isinstance(fila, bool) or not isinstance(fila, int):
            errors.append(f"El elemento {position} no tiene una 'fila' numérica.")
            continue
        if fila not in expected:
            errors.append(f"La fila {fila} no está entre las enviadas.")
            continue
        if fila in seen:
            errors.append(f"La fila {fila} aparece repetida.")
            continue
        seen.add(fila)

        causa = item.get("causa")
        if causa not in rules.CAUSES:
            errors.append(f"Fila {fila}: la causa debe ser una de {list(rules.CAUSES)}.")
            continue
        explicacion = item.get("explicacion")
        if not isinstance(explicacion, str) or not explicacion.strip() or len(explicacion.strip()) > 300:
            errors.append(f"Fila {fila}: la explicación debe ser un texto de hasta 300 caracteres.")
            continue
        cita_raw = item.get("cita", "")
        cita = _strip_citation(cita_raw) if isinstance(cita_raw, str) else None
        if cita is None:
            errors.append(f"Fila {fila}: la cita debe ser texto.")
            continue
        if cita or causa != "indeterminado":
            if not 3 <= len(cita) <= 200:
                errors.append(f"Fila {fila}: la cita debe tener entre 3 y 200 caracteres.")
                continue
            if normalize(cita) not in normalize(sent_texts[fila]):
                errors.append(f"Fila {fila}: la cita no es un fragmento exacto de la reseña.")
                continue
        clean.append({"fila": fila, "causa": causa, "explicacion": explicacion.strip(), "cita": cita})

    missing = sorted(expected - seen)
    if missing:
        errors.append(f"Faltan explicaciones para las filas: {missing}.")
    return clean, errors


# ----------------------------- compuerta 4: resumen redactado -----------------------------
def allowed_numbers(cifras: dict, filas: list[int]) -> set[str]:
    """Todo numero que el resumen puede mencionar: las cifras calculadas, estrellas 1 a 5 y filas."""
    allowed = {number_key(str(n)) for n in range(1, 6)} | {number_key(str(f)) for f in filas}

    def walk(value: Any) -> None:
        if isinstance(value, bool):
            return
        if isinstance(value, (int, float)):
            allowed.add(number_key(str(value)))
        elif isinstance(value, dict):
            for key, inner in value.items():
                if str(key).isdigit():
                    allowed.add(number_key(str(key)))
                walk(inner)
    walk(cifras)
    return allowed


def verify_narrative(text: str, allowed: set[str]) -> list[str]:
    text = (text or "").strip()
    if not text:
        return ["El resumen está vacío."]
    errors = []
    if len(text) > 1200:
        errors.append("El resumen supera los 1200 caracteres.")
    invented = sorted({t for t in _NUMBER.findall(text) if number_key(t) not in allowed})
    if invented:
        errors.append("El resumen menciona cifras que no provienen del cálculo: "
                      f"{', '.join(invented)}. Usa solo las cifras recibidas.")
    return errors
