"""Pregúntale a los apuntes.

Un buscador semántico sobre las diapositivas de la asignatura, guardado en
Qdrant. No redacta respuestas: devuelve los fragmentos de los apuntes donde
está la respuesta, que es la parte que resuelve una base de datos vectorial.
"""

import json
from pathlib import Path

from qdrant_client import QdrantClient, models

URL_QDRANT = "http://localhost:6333"
COLECCION = "apuntes"

# Fase 4: la configuración de troceado que elijas después de medir.
TAMANO = None  # TODO fase 4
SOLAPE = None  # TODO fase 4


# ─── Dado: el modelo de embeddings ──────────────────────────────────────────
#
# multilingual-e5-small entiende castellano y lee fragmentos de hasta 512
# tokens. Se entrenó con un prefijo que dice qué es cada texto: "passage: "
# para lo que se guarda y "query: " para lo que se pregunta. Sin el prefijo
# funciona, pero peor. Por eso nadie llama a modelo.encode() directamente:
# todo pasa por estas dos funciones.

MODELO = "intfloat/multilingual-e5-small"


def cargar_modelo():
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(MODELO)


def vectorizar_fragmentos(modelo, textos):
    """Una lista de vectores (listas de float), uno por texto."""
    vectores = modelo.encode(
        ["passage: " + t for t in textos], normalize_embeddings=True
    )
    return [v.tolist() for v in vectores]


def vectorizar_pregunta(modelo, pregunta):
    """Un vector (lista de float)."""
    return modelo.encode("query: " + pregunta, normalize_embeddings=True).tolist()


def dimension(modelo):
    """Cuántos números tiene cada vector de este modelo."""
    return len(vectorizar_pregunta(modelo, "dimensión"))


# ─── Fase 1 · Leer y trocear ────────────────────────────────────────────────


def leer_apuntes(carpeta):
    """Lee todos los .md de `carpeta`.

    Devuelve un diccionario {tema: texto}, donde el tema es el nombre del
    fichero sin la extensión: {"redis": "## Índice ...", ...}.
    """
    raise NotImplementedError("TODO fase 1")


def trocear(texto, tamano, solape):
    """Parte `texto` en fragmentos de como mucho `tamano` caracteres.

    Los últimos `solape` caracteres de cada fragmento se repiten al principio
    del siguiente. No se pierde ni un carácter del texto, y no sobra ningún
    fragmento al final. Si no se cumple 0 <= solape < tamano, ValueError.
    """
    raise NotImplementedError("TODO fase 1")


# ─── Fase 2 · Guardar en Qdrant ─────────────────────────────────────────────


def crear_coleccion(cliente, nombre, dim):
    """Crea la colección `nombre`, vacía, para vectores de `dim` números
    comparados por coseno, con un índice de payload sobre el campo "tema".
    Si ya existía, la borra antes.
    """
    raise NotImplementedError("TODO fase 2")


def indexar(cliente, nombre, modelo, apuntes, tamano, solape, trocea=trocear):
    """Guarda los apuntes en una colección nueva y devuelve cuántos puntos.

    Cada tema se trocea con `trocea(texto, tamano, solape)`, y cada fragmento
    es un punto con su vector (calculado con vectorizar_fragmentos) y un
    payload con tres campos: "tema", "posicion" (el número de fragmento dentro
    de su tema, desde 0) y "texto". Indexar dos veces no duplica puntos.
    """
    raise NotImplementedError("TODO fase 2")


# ─── Fase 3 · Buscar ────────────────────────────────────────────────────────


def buscar(cliente, nombre, modelo, pregunta, k=3, tema=None):
    """Los `k` fragmentos más parecidos a `pregunta`, del más al menos parecido.

    Si se da `tema`, solo de ese tema. Cada resultado es un diccionario con
    "tema", "posicion", "texto" y "puntuacion" (la similitud que da Qdrant).
    """
    raise NotImplementedError("TODO fase 3")


# ─── Fase 4 · Medir ─────────────────────────────────────────────────────────


def leer_preguntas(ruta):
    return json.loads(Path(ruta).read_text(encoding="utf-8"))


def acierta(resultados, evidencia):
    """True si el texto de algún resultado contiene alguna de las cadenas de
    `evidencia`."""
    raise NotImplementedError("TODO fase 4")


def recall_at_k(cliente, nombre, modelo, preguntas, k=3):
    """Fracción de `preguntas` en las que buscar() acierta con `k` resultados.

    Cada pregunta es un diccionario con "pregunta" y "evidencia", como los de
    datos/preguntas.json.
    """
    raise NotImplementedError("TODO fase 4")


# ─── Fase 5 (opcional) · Trocear respetando los párrafos ────────────────────


def trocear_por_parrafos(texto, tamano, solape):
    """Como trocear(), pero sin partir párrafos (separados por una línea en
    blanco): se juntan párrafos enteros mientras quepan en `tamano`. Solo un
    párrafo que por sí solo no cabe se trocea, y con `solape`.
    """
    raise NotImplementedError("TODO fase 5")


# ─── Para probarlo a mano ───────────────────────────────────────────────────

if __name__ == "__main__":
    import sys

    aqui = Path(__file__).resolve().parent
    cliente = QdrantClient(url=URL_QDRANT)
    modelo = cargar_modelo()
    n = indexar(cliente, COLECCION, modelo, leer_apuntes(aqui / "datos" / "apuntes"), TAMANO, SOLAPE)
    print(f"{n} fragmentos indexados")
    pregunta = " ".join(sys.argv[1:]) or "¿Qué es el teorema CAP?"
    for r in buscar(cliente, COLECCION, modelo, pregunta):
        print(f"\n[{r['tema']} · {r['puntuacion']:.3f}]\n{r['texto']}")
