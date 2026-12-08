"""
PATRON TOOL USE: catalogo de herramientas que el LLM puede pedir.

El modelo de lenguaje NO ejecuta nada: lee estas descripciones, decide cual pedir
y nuestro codigo la ejecuta. Por eso la descripcion es parte del codigo: es lo unico
que el modelo ve para decidir.

Catalogo (lista permitida):
  * predecir_resena  -> el servicio original de prediccion, para UNA reseña.
  * auditar_archivo  -> ejecutara la cadena de auditoria (Prompt chaining).
                        Por ahora es un marcador: devuelve ok=False hasta que exista la cadena.
"""
import logging
from dataclasses import dataclass
from typing import Annotated, Callable

from pydantic import BaseModel, Field, StringConstraints, ValidationError
from google.genai import types

from app.schemas.review import ReviewText
from app.services import model_service

logger = logging.getLogger(__name__)


# ----------------------------- Argumentos (validados) -----------------------------
class PredecirResenaArgs(BaseModel):
    text: ReviewText = Field(description="Texto completo de la reseña, tal como lo escribió el cliente.")


class AuditarArchivoArgs(BaseModel):
    # Patron estricto: el id lo genera la aplicacion; asi no puede colarse una ruta.
    archivo_id: Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_-]{1,64}$")] = Field(
        description="Identificador del archivo adjunto que la aplicación ya validó.")


# ----------------------------- Herramientas -----------------------------
def _predecir_resena(args: PredecirResenaArgs) -> dict:
    result = model_service.predict(args.text)
    return {
        "estrellas": result["stars"],
        "confianza": result["confidence"],
        "probabilidades": result["probabilities"],
    }


def _auditar_archivo_pendiente(args: AuditarArchivoArgs) -> dict:
    return {"ok": False, "archivo_id": args.archivo_id,
            "error": "La auditoría de archivos todavía no está implementada."}


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    args_model: type[BaseModel]
    handler: Callable[[BaseModel], dict]

    def api_schema(self) -> types.FunctionDeclaration:
        """Declaración de función que acepta la API de Gemini."""
        schema = self.args_model.model_json_schema()
        schema.pop("title", None)
        for prop in schema.get("properties", {}).values():
            prop.pop("title", None)
        return types.FunctionDeclaration(
            name=self.name, description=self.description, parameters_json_schema=schema)


DESCRIPCION_PREDECIR = (
    "Estima cuántas estrellas (1 a 5) daría el autor de UNA reseña, usando el modelo de "
    "Machine Learning del proyecto. Úsala cuando el usuario escriba el texto de una reseña y "
    "quiera saber su puntuación. Devuelve estrellas, confianza (0 a 1) y la probabilidad de cada "
    "puntuación. No sirve para archivos."
)
DESCRIPCION_AUDITAR = (
    "Audita el archivo CSV de reseñas que el usuario adjuntó (la aplicación ya lo validó y te "
    "indica su archivo_id). Compara el puntaje real de cada reseña con la predicción del modelo y "
    "devuelve un resumen con las cifras principales y el conteo de causas de las reseñas cuyo "
    "puntaje parece incoherente (el reporte detallado lo muestra la aplicación). Úsala solo "
    "si hay un archivo adjunto; nunca la uses con texto de reseñas sueltas."
)


class ToolRegistry:
    """Lista permitida de herramientas + ejecucion segura (nunca lanza excepciones)."""

    def __init__(self, tools: list[ToolSpec]):
        self._tools = {tool.name: tool for tool in tools}

    @property
    def names(self) -> list[str]:
        return list(self._tools)

    def schemas(self) -> list[types.Tool]:
        declarations = [tool.api_schema() for tool in self._tools.values()]
        return [types.Tool(function_declarations=declarations)] if declarations else []

    def execute(self, name: str, arguments: dict | None) -> dict:
        spec = self._tools.get(name)
        if spec is None:
            return {"ok": False, "error": f"Herramienta no permitida: {name}"}
        try:
            args = spec.args_model.model_validate(arguments or {})
        except ValidationError as error:
            detail = "; ".join(f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in error.errors())
            return {"ok": False, "error": f"Argumentos inválidos: {detail}"}
        try:
            result = spec.handler(args)
        except Exception as error:  # el agente debe sobrevivir a una herramienta rota
            logger.exception("Falló la herramienta %s", name)
            return {"ok": False, "error": f"La herramienta falló ({type(error).__name__})."}
        return result if "ok" in result else {"ok": True, **result}


def build_registry(auditar_handler: Callable[[AuditarArchivoArgs], dict] | None = None) -> ToolRegistry:
    return ToolRegistry([
        ToolSpec("predecir_resena", DESCRIPCION_PREDECIR, PredecirResenaArgs, _predecir_resena),
        ToolSpec("auditar_archivo", DESCRIPCION_AUDITAR, AuditarArchivoArgs,
                 auditar_handler or _auditar_archivo_pendiente),
    ])
