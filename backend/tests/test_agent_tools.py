"""Catalogo de herramientas del agente (Tool use)."""
import pytest

from app.agents.tools import (AuditarArchivoArgs, ToolRegistry, ToolSpec, build_registry)
from app.schemas.review import ReviewRequest
from app.services.model_service import load_model


@pytest.fixture(scope="module", autouse=True)
def modelo_cargado():
    load_model()


@pytest.fixture
def registry():
    return build_registry()


def test_el_catalogo_tiene_las_dos_herramientas_descritas(registry):
    declarations = registry.schemas()[0].function_declarations
    schemas = {schema.name: schema for schema in declarations}
    assert set(schemas) == {"predecir_resena", "auditar_archivo"}
    assert all(schema.description for schema in schemas.values())
    assert schemas["predecir_resena"].parameters_json_schema["required"] == ["text"]
    assert schemas["auditar_archivo"].parameters_json_schema["required"] == ["archivo_id"]


def test_los_esquemas_no_traen_titulos_innecesarios(registry):
    for schema in registry.schemas()[0].function_declarations:
        params = schema.parameters_json_schema
        assert "title" not in params
        assert all("title" not in prop for prop in params["properties"].values())


def test_predecir_resena_usa_el_modelo_real(registry):
    result = registry.execute("predecir_resena", {"text": "Excelente producto, muy recomendable"})
    assert result["ok"] is True
    assert 1 <= result["estrellas"] <= 5
    assert 0 <= result["confianza"] <= 1
    assert set(result["probabilidades"])


def test_predecir_resena_coincide_con_el_servicio_original(registry):
    from app.services.model_service import predict
    texto = "No me gustó la batería"
    assert registry.execute("predecir_resena", {"text": texto})["estrellas"] == predict(texto)["stars"]


@pytest.mark.parametrize("args", [{}, {"text": "ab"}, {"text": "x" * 5001}, {"text": 123}, None])
def test_argumentos_invalidos_se_rechazan_sin_excepcion(registry, args):
    result = registry.execute("predecir_resena", args)
    assert result["ok"] is False and "Argumentos inválidos" in result["error"]


@pytest.mark.parametrize("archivo_id", ["../etc/passwd", "a/b", "id con espacios", "", "x" * 65, "a;rm -rf"])
def test_archivo_id_no_permite_rutas_ni_caracteres_raros(registry, archivo_id):
    assert registry.execute("auditar_archivo", {"archivo_id": archivo_id})["ok"] is False


def test_herramienta_fuera_de_la_lista_permitida(registry):
    result = registry.execute("borrar_dataset", {"x": 1})
    assert result["ok"] is False and "no permitida" in result["error"]


def test_auditar_archivo_es_un_marcador_hasta_tener_la_cadena(registry):
    result = registry.execute("auditar_archivo", {"archivo_id": "abc123"})
    assert result["ok"] is False and "no está implementada" in result["error"]


def test_auditar_archivo_acepta_el_handler_de_la_cadena():
    registry = build_registry(auditar_handler=lambda args: {"resumen": f"auditado {args.archivo_id}"})
    assert registry.execute("auditar_archivo", {"archivo_id": "abc123"}) == {
        "ok": True, "resumen": "auditado abc123"}


def test_una_herramienta_rota_no_tumba_al_agente():
    def boom(_):
        raise ValueError("detalle interno secreto")
    registry = ToolRegistry([ToolSpec("rota", "x", AuditarArchivoArgs, boom)])
    result = registry.execute("rota", {"archivo_id": "a"})
    assert result["ok"] is False and "secreto" not in result["error"]


def test_si_el_modelo_no_esta_disponible_devuelve_error(registry, monkeypatch):
    import app.services.model_service as ms

    def sin_modelo(text):
        raise RuntimeError("sin modelo")
    monkeypatch.setattr(ms, "predict", sin_modelo)
    result = registry.execute("predecir_resena", {"text": "hola mundo"})
    assert result["ok"] is False


def test_el_limite_de_texto_coincide_con_el_de_la_api():
    from pydantic import ValidationError
    with pytest.raises(ValidationError):
        ReviewRequest(text="ab")
