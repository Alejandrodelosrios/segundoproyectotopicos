"""LLM falso con respuestas guionadas: sirve para probar sin gastar la API."""
import copy
from itertools import count

from google.genai import types

from app.agents.llm import LLMResponse

_ids = count(1)


def text_response(text: str) -> LLMResponse:
    parts = [types.Part(text=text)] if text else []
    return LLMResponse(text=text, function_calls=[], parts=parts, stop_reason="STOP")


def tool_response(*calls: tuple[str, dict], text: str = "") -> LLMResponse:
    """Respuesta en la que el modelo pide una o varias herramientas."""
    function_calls = [{"name": name, "args": args, "id": f"function_{next(_ids)}"}
                      for name, args in calls]
    parts = [types.Part(text=text)] if text else []
    parts.extend(types.Part.from_function_call(name=call["name"], args=call["args"])
                 for call in function_calls)
    return LLMResponse(text=text, function_calls=function_calls, parts=parts,
                       stop_reason="FUNCTION_CALL")


class FakeLLM:
    """
    Devuelve, en orden, las respuestas del guion. Un item puede ser:
      * una LLMResponse,
      * una excepcion (se lanza),
      * una funcion (system, messages, tools) -> LLMResponse, para respuestas que
        dependen del mensaje recibido (por ejemplo, leer el archivo_id).
    """

    model_name = "fake"

    def __init__(self, script: list[LLMResponse | Exception]):
        self._script = list(script)
        self.calls: list[dict] = []

    def create_message(self, system, messages, tools):
        self.calls.append({"system": system, "messages": copy.deepcopy(messages), "tools": tools})
        if not self._script:
            raise AssertionError("FakeLLM: se pidieron mas respuestas de las guionadas")
        item = self._script.pop(0)
        if isinstance(item, Exception):
            raise item
        if callable(item):
            item = item(system, messages, tools)
        return item
