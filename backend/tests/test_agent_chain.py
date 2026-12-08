from app.agents import chain
from app.agents.fake_llm import FakeLLM, text_response
from app.agents.run_log import RunLog


def test_reintento_del_encadenamiento_espera_y_envia_el_rol_model(monkeypatch):
    waits = []
    monkeypatch.setattr(chain.time, "sleep", waits.append)
    llm = FakeLLM([text_response("incorrecto"), text_response("correcto")])

    result = chain._ask(
        llm, RunLog(), eslabon="explicar", gate_number=3, gate_name="explicaciones_validas",
        system="sistema", messages=[{"role": "user", "content": "solicitud"}],
        verify=lambda text: (text, ["error"] if text == "incorrecto" else []),
        stop_code="fallo", stop_message="No se pudo validar.")

    assert result == "correcto"
    assert waits == [2]
    assert llm.calls[1]["messages"][1]["role"] == "model"
