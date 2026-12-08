"""
Validacion del CSV subido. Corre ANTES de llamar al LLM y de guardar el archivo.

Reglas (ver rules.py): UTF-8 (con o sin BOM), separador coma o punto y coma, columnas
`review_text` y `rating`, maximo 500 filas, texto de 3 a 5000 caracteres, rating entero de 1 a 5.
Las filas invalidas se descartan y se cuentan; el archivo se rechaza solo si falla algo grave.
"""
import csv
import io
from collections import Counter
from dataclasses import dataclass, field

from app.agents import rules


@dataclass(frozen=True)
class ValidRow:
    fila: int
    texto: str
    rating: int


@dataclass(frozen=True)
class Problem:
    codigo: str
    mensaje: str


@dataclass
class ValidationResult:
    problems: list[Problem] = field(default_factory=list)
    rows: list[ValidRow] = field(default_factory=list)
    descartadas: list[dict] = field(default_factory=list)   # [{"fila": n, "motivo": "..."}]
    filas_totales: int = 0
    duplicados: int = 0
    delimitador: str = ","

    @property
    def ok(self) -> bool:
        return not self.problems


def _fail(codigo: str, mensaje: str) -> ValidationResult:
    return ValidationResult(problems=[Problem(codigo, mensaje)])


def _parse_rating(raw: str) -> int | None:
    try:
        value = float(raw.strip().replace(",", "."))
        number = int(value)
    except (ValueError, OverflowError):
        return None
    return number if value == number and 1 <= number <= 5 else None


def validate_csv(data: bytes, filename: str | None = None) -> ValidationResult:
    if not data:
        return _fail("archivo_vacio", "El archivo está vacío.")
    if len(data) > rules.MAX_FILE_BYTES:
        return _fail("archivo_demasiado_grande",
                     f"El archivo supera el máximo de {rules.MAX_FILE_BYTES // 1000} KB.")
    if filename is not None and not filename.lower().endswith(".csv"):
        return _fail("extension_invalida", "Solo se aceptan archivos con extensión .csv.")

    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return _fail("codificacion_invalida",
                     "El archivo no está en UTF-8. Guárdalo como «CSV UTF-8» e inténtalo de nuevo.")

    first_line = next((line for line in text.splitlines() if line.strip()), "")
    delimiter = ";" if first_line.count(";") > first_line.count(",") else ","

    try:
        records = [r for r in csv.reader(io.StringIO(text), delimiter=delimiter) if any(c.strip() for c in r)]
    except csv.Error as error:
        return _fail("csv_ilegible", f"No se pudo leer el CSV: {error}")
    if not records:
        return _fail("archivo_vacio", "El archivo no tiene contenido.")

    header = [h.strip().lower() for h in records[0]]
    missing = [c for c in rules.REQUIRED_COLUMNS if c not in header]
    if missing:
        return _fail("faltan_columnas",
                     f"Faltan las columnas obligatorias: {', '.join(missing)}. "
                     f"Columnas encontradas: {', '.join(header) or 'ninguna'}.")
    text_idx, rating_idx = header.index("review_text"), header.index("rating")

    body = records[1:]
    if len(body) > rules.MAX_ROWS:
        return _fail("demasiadas_filas",
                     f"El archivo tiene {len(body)} filas y el máximo es {rules.MAX_ROWS}.")

    result = ValidationResult(filas_totales=len(body), delimitador=delimiter)
    for number, record in enumerate(body, start=1):
        if len(record) <= max(text_idx, rating_idx):
            result.descartadas.append({"fila": number, "motivo": "fila_incompleta"})
            continue
        texto = record[text_idx].strip()
        if len(texto) < rules.MIN_TEXT_CHARS:
            result.descartadas.append({"fila": number, "motivo": "texto_vacio_o_corto"})
        elif len(texto) > rules.MAX_TEXT_CHARS:
            result.descartadas.append({"fila": number, "motivo": "texto_muy_largo"})
        elif (rating := _parse_rating(record[rating_idx])) is None:
            result.descartadas.append({"fila": number, "motivo": "rating_invalido"})
        else:
            result.rows.append(ValidRow(number, texto, rating))

    if not result.rows:
        result.problems.append(Problem("sin_filas_validas", "Ninguna fila del archivo es válida."))
        return result

    counts = Counter((r.texto, r.rating) for r in result.rows)
    result.duplicados = sum(c - 1 for c in counts.values() if c > 1)
    return result
