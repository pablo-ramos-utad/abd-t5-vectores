"""Fixtures comunes de las pruebas del proyecto del tema 5.

Las pruebas usan su propia colección, `apuntes_pruebas`, así que no tocan la
colección `apuntes` con la que trabajas a mano.
"""

import os
from pathlib import Path

import pytest
from qdrant_client import QdrantClient

import buscador

URL = os.environ.get("QDRANT_URL", "http://localhost:6333")
COLECCION_PRUEBAS = "apuntes_pruebas"


def _localiza_datos():
    """Busca datos/ junto a las pruebas o más arriba."""
    aqui = Path(__file__).resolve().parent
    for base in (aqui, *aqui.parents[:3]):
        if (base / "datos" / "preguntas.json").exists():
            return base / "datos"
    return aqui / "datos"


DATOS = _localiza_datos()


def pendiente(funcion, *args, **kwargs):
    """Llama a una función del alumno; si aún es un TODO, salta la prueba."""
    try:
        return funcion(*args, **kwargs)
    except NotImplementedError as e:
        pytest.skip(f"{funcion.__name__} sin hacer todavía ({e})")


@pytest.fixture(scope="session")
def cliente():
    c = QdrantClient(url=URL, timeout=10)
    try:
        c.get_collections()
    except Exception as e:
        pytest.fail(
            f"No hay Qdrant en {URL}. Levántalo con `docker compose up -d qdrant` "
            f"desde el repositorio de la asignatura.\n{e}"
        )
    yield c
    if c.collection_exists(COLECCION_PRUEBAS):
        c.delete_collection(COLECCION_PRUEBAS)


@pytest.fixture(scope="session")
def modelo():
    return buscador.cargar_modelo()


@pytest.fixture(scope="session")
def apuntes():
    return pendiente(buscador.leer_apuntes, DATOS / "apuntes")


@pytest.fixture(scope="session")
def preguntas():
    return buscador.leer_preguntas(DATOS / "preguntas.json")
