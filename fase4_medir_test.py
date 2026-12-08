"""Fase 4 · Medir el recall@3 y elegir cómo trocear."""

import pytest

import buscador
from conftest import COLECCION_PRUEBAS, pendiente

RECALL_MINIMO = 0.80
TAMANO_MAXIMO = 600


def test_acierta_mira_si_alguna_evidencia_esta_en_algun_fragmento():
    r = [{"texto": "uno dos"}, {"texto": "tres cuatro"}]
    assert pendiente(buscador.acierta, r, ["cuatro"]) is True
    assert buscador.acierta(r, ["cinco", "dos"]) is True
    assert buscador.acierta(r, ["cinco"]) is False
    assert buscador.acierta([], ["uno"]) is False


def test_recall_at_k_esta_entre_0_y_1(cliente, modelo, apuntes, preguntas):
    pendiente(buscador.indexar, cliente, COLECCION_PRUEBAS, modelo, apuntes, 500, 100)
    r = pendiente(buscador.recall_at_k, cliente, COLECCION_PRUEBAS, modelo, preguntas[:4], k=3)
    assert 0.0 <= r <= 1.0
    assert r * 4 == round(r * 4), "es aciertos / número de preguntas"


def test_con_k_mayor_el_recall_no_baja(cliente, modelo, apuntes, preguntas):
    pendiente(buscador.indexar, cliente, COLECCION_PRUEBAS, modelo, apuntes, 500, 100)
    r1 = pendiente(buscador.recall_at_k, cliente, COLECCION_PRUEBAS, modelo, preguntas, k=1)
    r5 = buscador.recall_at_k(cliente, COLECCION_PRUEBAS, modelo, preguntas, k=5)
    assert r5 >= r1


def test_has_elegido_una_configuracion():
    if buscador.TAMANO is None or buscador.SOLAPE is None:
        pytest.skip("TAMANO y SOLAPE sin elegir (TODO fase 4)")
    assert buscador.TAMANO <= TAMANO_MAXIMO, (
        f"fragmentos de más de {TAMANO_MAXIMO} caracteres aciertan más, pero cada "
        "uno trae más texto que no responde a la pregunta"
    )


def test_tu_configuracion_llega_al_recall_minimo(cliente, modelo, apuntes, preguntas):
    if buscador.TAMANO is None or buscador.SOLAPE is None:
        pytest.skip("TAMANO y SOLAPE sin elegir")
    pendiente(buscador.indexar, cliente, COLECCION_PRUEBAS, modelo, apuntes, buscador.TAMANO, buscador.SOLAPE)
    r = pendiente(buscador.recall_at_k, cliente, COLECCION_PRUEBAS, modelo, preguntas, k=3)
    assert r >= RECALL_MINIMO, (
        f"recall@3 = {r:.2f} con TAMANO={buscador.TAMANO}, SOLAPE={buscador.SOLAPE}. "
        f"Hace falta {RECALL_MINIMO:.2f}: mide otras combinaciones"
    )
