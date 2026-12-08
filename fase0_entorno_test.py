"""Fase 0 · El entorno funciona. Si esto no sale en verde, no sigas."""

import buscador


def test_qdrant_responde(cliente):
    assert cliente.get_collections() is not None


def test_el_modelo_carga_y_da_vectores_de_384(modelo):
    v = buscador.vectorizar_pregunta(modelo, "¿Qué es Redis?")
    assert len(v) == 384, "multilingual-e5-small da vectores de 384 números"


def test_frases_parecidas_dan_vectores_parecidos(modelo):
    import numpy as np

    a, b, c = (
        np.array(buscador.vectorizar_pregunta(modelo, t))
        for t in ("El perro juega en el parque", "Un can corre por el jardín", "La factura del gas")
    )
    assert a @ b > a @ c, "dos frases que dicen lo mismo deberían estar más cerca"
