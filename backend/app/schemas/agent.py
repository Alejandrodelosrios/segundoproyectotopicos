from typing import Literal

from pydantic import BaseModel


class ArchivoInfo(BaseModel):
    archivo_id: str
    nombre_original: str
    filas_totales: int
    filas_validas: int
    filas_descartadas: int
    duplicados: int


class CifrasAuditoria(BaseModel):
    filas_totales: int
    filas_validas: int
    filas_descartadas: int
    duplicados: int
    mae: float
    exactas: int
    exactas_pct: float
    dentro_de_1: int
    dentro_de_1_pct: float
    discrepancias: int
    discrepancias_pct: float
    umbral: int
    distribucion_real: dict[str, int]
    distribucion_predicha: dict[str, int]
    causas: dict[str, int]
    sin_explicar: int


class DiscrepanciaOut(BaseModel):
    fila: int
    texto: str
    puntaje_real: int
    puntaje_predicho: int
    confianza: float
    diferencia: int
    causa: str | None = None
    explicacion: str | None = None
    cita: str | None = None


class ReporteAuditoria(BaseModel):
    """Reporte verificado: las cifras las calcula el codigo, no el modelo de lenguaje."""
    estado: Literal["completo", "sin_discrepancias"]
    resumen: str
    cifras: CifrasAuditoria
    discrepancias: list[DiscrepanciaOut]
    advertencias: list[str]
    archivo: ArchivoInfo


class AuditResponse(BaseModel):
    mensaje: str
    estado: Literal["respondido", "auditado", "auditoria_fallida"]
    reporte: ReporteAuditoria | None = None
    archivo: ArchivoInfo | None = None
    herramientas_usadas: list[str]
    run_id: str


class RunEventsResponse(BaseModel):
    run_id: str
    eventos: list[dict]
