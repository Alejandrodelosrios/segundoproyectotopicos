"""
REGLAS DE NEGOCIO de la auditoria. Todo lo que decide "que cuenta como que" vive aqui,
como constantes y funciones puras (sin LLM, sin archivos), para poder probarlas facilmente.

Auditar = comparar el puntaje REAL de cada reseña con el puntaje PREDICHO por el modelo.
"""
from dataclasses import dataclass

from app.schemas.review import MAX_TEXT_LENGTH, MIN_TEXT_LENGTH  # mismo limite que la API

# --- Archivo ---
MAX_FILE_BYTES = 1_000_000
MAX_ROWS = 500
MIN_TEXT_CHARS = MIN_TEXT_LENGTH
MAX_TEXT_CHARS = MAX_TEXT_LENGTH
REQUIRED_COLUMNS = ("review_text", "rating")

# --- Comparacion ---
DISCREPANCY_THRESHOLD = 2       # diferencia (en estrellas) a partir de la cual hay discrepancia
MAX_EXPLAINED = 20              # discrepancias que se envian al LLM para explicarlas
MAX_TEXT_CHARS_TO_LLM = 1000    # el LLM recibe como maximo este largo por reseña

# --- Causas probables (lista cerrada) ---
CAUSES = ("etiqueta_dudosa", "error_del_modelo", "indeterminado")


@dataclass(frozen=True)
class AuditRow:
    fila: int          # numero de fila de datos (1 = primera reseña, sin contar el encabezado)
    texto: str
    real: int
    predicho: int
    confianza: float

    @property
    def diferencia(self) -> int:
        return abs(self.real - self.predicho)

    @property
    def es_discrepancia(self) -> bool:
        return self.diferencia >= DISCREPANCY_THRESHOLD


def prioritize(rows: list[AuditRow]) -> list[AuditRow]:
    """
    Orden de importancia: mayor diferencia primero; en empate, mayor confianza del modelo
    (un modelo "seguro" que discrepa es lo mas interesante); y por ultimo la fila.
    """
    return sorted(rows, key=lambda r: (-r.diferencia, -r.confianza, r.fila))


def find_discrepancies(rows: list[AuditRow]) -> list[AuditRow]:
    return prioritize([r for r in rows if r.es_discrepancia])


def select_for_explanation(discrepancies: list[AuditRow], limit: int = MAX_EXPLAINED) -> list[AuditRow]:
    return prioritize(discrepancies)[:limit]


def _percent(part: int, total: int) -> float:
    return round(100 * part / total, 1)


def compute_stats(rows: list[AuditRow]) -> dict:
    """Cifras del reporte. Las calcula el codigo; el LLM nunca las inventa."""
    n = len(rows)
    if n == 0:
        raise ValueError("No hay filas para auditar.")
    exact = sum(1 for r in rows if r.diferencia == 0)
    within_one = sum(1 for r in rows if r.diferencia <= 1)
    discrepancies = sum(1 for r in rows if r.es_discrepancia)
    return {
        "filas_validas": n,
        "mae": round(sum(r.diferencia for r in rows) / n, 2),
        "exactas": exact,
        "exactas_pct": _percent(exact, n),
        "dentro_de_1": within_one,
        "dentro_de_1_pct": _percent(within_one, n),
        "discrepancias": discrepancies,
        "discrepancias_pct": _percent(discrepancies, n),
        "umbral": DISCREPANCY_THRESHOLD,
        "distribucion_real": {str(s): sum(1 for r in rows if r.real == s) for s in range(1, 6)},
        "distribucion_predicha": {str(s): sum(1 for r in rows if r.predicho == s) for s in range(1, 6)},
    }
