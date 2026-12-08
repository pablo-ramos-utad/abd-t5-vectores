"""Fase 1 · Leer los apuntes y trocearlos."""

import pytest

import buscador
from conftest import pendiente

TEXTO = "".join(f"Frase número {i} de un texto largo. " for i in range(60))


def test_leer_apuntes_devuelve_los_cinco_temas(apuntes):
    assert set(apuntes) == {"nosql", "mongodb", "redis", "neo4j", "cassandra"}, (
        "la clave es el nombre del fichero sin .md"
    )
    assert all(len(t) > 10_000 for t in apuntes.values()), "¿estás leyendo el contenido?"


def test_ningun_fragmento_supera_el_tamano():
    fragmentos = pendiente(buscador.trocear, TEXTO, 200, 50)
    assert fragmentos, "no ha salido ningún fragmento"
    assert max(len(f) for f in fragmentos) <= 200


def test_sin_solape_juntar_los_fragmentos_da_el_texto():
    fragmentos = pendiente(buscador.trocear, TEXTO, 200, 0)
    assert "".join(fragmentos) == TEXTO, "se ha perdido o duplicado texto"


def test_el_final_de_cada_fragmento_es_el_principio_del_siguiente():
    fragmentos = pendiente(buscador.trocear, TEXTO, 200, 50)
    for a, b in zip(fragmentos, fragmentos[1:]):
        assert a[-50:] == b[:50], "los últimos 50 caracteres deben repetirse al principio del siguiente"


def test_con_solape_no_se_pierde_texto():
    fragmentos = pendiente(buscador.trocear, TEXTO, 200, 50)
    reconstruido = fragmentos[0] + "".join(f[50:] for f in fragmentos[1:])
    assert reconstruido == TEXTO


def test_no_sobra_un_ultimo_fragmento_repetido():
    # 1000 caracteres, fragmentos de 100 que avanzan de 80 en 80: el que
    # empieza en 960 ya llega al final, así que son 13 y no 14
    assert len(pendiente(buscador.trocear, "x" * 1000, 100, 20)) == 13
    assert len(pendiente(buscador.trocear, "x" * 1000, 100, 0)) == 10


def test_casos_limite():
    assert pendiente(buscador.trocear, "", 100, 10) == []
    assert pendiente(buscador.trocear, "corto", 100, 10) == ["corto"]


def test_un_solape_imposible_es_un_error():
    with pytest.raises(ValueError):
        pendiente(buscador.trocear, TEXTO, 100, 100)
