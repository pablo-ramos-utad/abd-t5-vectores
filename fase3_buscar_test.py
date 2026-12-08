"""Fase 3 · Buscar por similitud, con y sin filtro."""

import pytest

import buscador
from conftest import COLECCION_PRUEBAS, pendiente

TAMANO, SOLAPE = 500, 100


@pytest.fixture(scope="module")
def coleccion(cliente, modelo, apuntes):
    pendiente(buscador.indexar, cliente, COLECCION_PRUEBAS, modelo, apuntes, TAMANO, SOLAPE)
    return COLECCION_PRUEBAS


def busca(cliente, coleccion, modelo, pregunta, **kw):
    return pendiente(buscador.buscar, cliente, coleccion, modelo, pregunta, **kw)


def test_devuelve_k_resultados_con_sus_campos(cliente, coleccion, modelo):
    for k in (1, 3, 7):
        r = busca(cliente, coleccion, modelo, "¿Qué es una clave de partición?", k=k)
        assert len(r) == k
    assert {"tema", "posicion", "texto", "puntuacion"} <= set(r[0])


def test_por_omision_devuelve_tres(cliente, coleccion, modelo):
    assert len(busca(cliente, coleccion, modelo, "replicación")) == 3


def test_vienen_ordenados_de_mas_a_menos_parecido(cliente, coleccion, modelo):
    r = busca(cliente, coleccion, modelo, "¿Qué es el teorema CAP?", k=5)
    puntos = [x["puntuacion"] for x in r]
    assert puntos == sorted(puntos, reverse=True)


def test_encuentra_el_tema_correcto(cliente, coleccion, modelo):
    r = busca(cliente, coleccion, modelo, "¿Qué es el teorema CAP?", k=1)
    assert r[0]["tema"] == "nosql"


def test_el_filtro_por_tema_solo_devuelve_ese_tema(cliente, coleccion, modelo):
    r = busca(cliente, coleccion, modelo, "índices", k=10, tema="redis")
    assert len(r) == 10
    assert {x["tema"] for x in r} == {"redis"}


def test_el_filtro_decide_de_que_tema_es_la_respuesta(cliente, coleccion, modelo):
    # La pregunta vale para varios temas: sin filtro salen mezclados, y con
    # filtro sale la forma de verlo en la base de datos que se pide
    pregunta = "¿Cómo se ve el plan de ejecución de una consulta?"
    assert len({x["tema"] for x in busca(cliente, coleccion, modelo, pregunta)}) > 1
    for tema in ("mongodb", "neo4j"):
        r = busca(cliente, coleccion, modelo, pregunta, tema=tema)
        assert any("explain" in x["texto"].lower() for x in r), f"no sale explain en {tema}"
