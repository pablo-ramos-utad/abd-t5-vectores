"""Fase 2 · Guardar los fragmentos en Qdrant."""

import numpy as np
import pytest
from qdrant_client import models

import buscador
from conftest import COLECCION_PRUEBAS, pendiente

TAMANO, SOLAPE = 500, 100


@pytest.fixture(scope="module")
def indexados(cliente, modelo, apuntes):
    return pendiente(buscador.indexar, cliente, COLECCION_PRUEBAS, modelo, apuntes, TAMANO, SOLAPE)


def test_crear_coleccion_declara_tamano_y_metrica(cliente):
    pendiente(buscador.crear_coleccion, cliente, COLECCION_PRUEBAS, 384)
    vectores = cliente.get_collection(COLECCION_PRUEBAS).config.params.vectors
    assert vectores.size == 384
    assert vectores.distance == models.Distance.COSINE


def test_crear_coleccion_dos_veces_no_falla(cliente):
    pendiente(buscador.crear_coleccion, cliente, COLECCION_PRUEBAS, 384)
    pendiente(buscador.crear_coleccion, cliente, COLECCION_PRUEBAS, 384)
    assert cliente.count(COLECCION_PRUEBAS).count == 0, "la colección debe quedar vacía"


def test_indexar_guarda_un_punto_por_fragmento(cliente, apuntes, indexados):
    esperados = sum(len(buscador.trocear(t, TAMANO, SOLAPE)) for t in apuntes.values())
    assert indexados == esperados, "indexar() debe devolver cuántos fragmentos ha guardado"
    assert cliente.count(COLECCION_PRUEBAS, exact=True).count == esperados, (
        "Qdrant no tiene todos los puntos. ¿Falta wait=True en el upsert?"
    )


def test_el_payload_lleva_tema_posicion_y_texto(cliente, indexados):
    puntos, _ = cliente.scroll(COLECCION_PRUEBAS, limit=20, with_payload=True)
    for p in puntos:
        assert {"tema", "posicion", "texto"} <= set(p.payload), f"payload incompleto: {p.payload.keys()}"
        assert isinstance(p.payload["posicion"], int)


def test_el_vector_guardado_es_el_del_texto(cliente, modelo, indexados):
    puntos, _ = cliente.scroll(COLECCION_PRUEBAS, limit=3, with_payload=True, with_vectors=True)
    for p in puntos:
        esperado = np.array(buscador.vectorizar_fragmentos(modelo, [p.payload["texto"]])[0])
        assert np.array(p.vector) @ esperado > 0.999, (
            "el vector no corresponde al texto del payload. "
            "¿Usas vectorizar_fragmentos() y no modelo.encode()?"
        )


def test_el_tema_esta_indexado_para_filtrar(cliente, indexados):
    esquema = cliente.get_collection(COLECCION_PRUEBAS).payload_schema
    assert "tema" in esquema, "falta el índice de payload sobre 'tema'"


def test_indexar_dos_veces_no_duplica(cliente, modelo, apuntes, indexados):
    buscador.indexar(cliente, COLECCION_PRUEBAS, modelo, apuntes, TAMANO, SOLAPE)
    assert cliente.count(COLECCION_PRUEBAS, exact=True).count == indexados
