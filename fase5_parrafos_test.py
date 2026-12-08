"""Fase 5 (opcional) · Trocear sin partir los párrafos."""

import pytest

import buscador
from conftest import COLECCION_PRUEBAS, pendiente

TEXTO = "\n\n".join(
    [
        "Primer párrafo, corto.",
        "Segundo párrafo, " + "bastante más largo " * 8,
        "Tercero.",
        "Un párrafo enorme que no cabe en ningún fragmento " * 10,
        "Último párrafo.",
    ]
)


def test_ningun_fragmento_supera_el_tamano():
    fragmentos = pendiente(buscador.trocear_por_parrafos, TEXTO, 200, 40)
    assert max(len(f) for f in fragmentos) <= 200


def test_los_parrafos_que_caben_no_se_parten():
    fragmentos = pendiente(buscador.trocear_por_parrafos, TEXTO, 200, 40)
    for parrafo in TEXTO.split("\n\n"):
        if len(parrafo.strip()) <= 200:
            assert any(parrafo.strip() in f for f in fragmentos), f"se ha partido: {parrafo[:30]}…"


def test_junta_parrafos_cortos(cliente):
    fragmentos = pendiente(buscador.trocear_por_parrafos, "uno\n\ndos\n\ntres", 200, 40)
    assert len(fragmentos) == 1, "tres párrafos cortos caben en un único fragmento"


def test_mejora_el_recall(cliente, modelo, apuntes, preguntas):
    tamano = buscador.TAMANO or 500
    pendiente(buscador.trocear_por_parrafos, "a", 10, 0)
    buscador.indexar(cliente, COLECCION_PRUEBAS, modelo, apuntes, tamano, tamano // 5,
                     trocea=buscador.trocear_por_parrafos)
    r = buscador.recall_at_k(cliente, COLECCION_PRUEBAS, modelo, preguntas, k=3)
    assert r >= 0.90, f"recall@3 = {r:.2f} troceando por párrafos con TAMANO={tamano}"
