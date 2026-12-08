# Tema 5 · Pregúntale a los apuntes

Proyecto de clase del tema 5 de **Ampliación de Bases de Datos** (u-tad).

Vas a construir un **buscador semántico sobre las diapositivas de la
asignatura**: le preguntas *«¿por qué no se debe usar KEYS en producción?»* y te
devuelve los tres trozos de los apuntes donde está la respuesta, aunque la
pregunta no use las mismas palabras que el texto. Los trozos se guardan en
**Qdrant** como vectores y la búsqueda es por similitud.

Es la mitad de un sistema RAG (*Retrieval-Augmented Generation*): la que
recupera el contexto. La otra mitad, la que redacta una respuesta a partir de
ese contexto, no es cosa de la base de datos y aquí no se hace.

**No se entrega ni se califica.** Cuenta como trabajo en clase. Está pensado
para hacerse en **cuatro horas de clase, en dos días**, sin trabajo en casa
salvo preparar el entorno, y cada fase tiene sus pruebas para que sepas por ti
mismo si está bien:

| Cuándo | Qué |
|---|---|
| **Antes de la primera clase** | Fase 0: instalar y descargar el modelo (con buena conexión) |
| Día 1 (2 h) | Fases 1 y 2 |
| Día 2 (2 h) | Fases 3 y 4, y la 5 si te sobra tiempo |

## Cómo empezar

1. Descarga este repositorio (*Code → Download ZIP*) o clónalo. No hace falta
   que crees un repositorio propio: no se entrega.
2. Levanta Qdrant, desde la carpeta donde tengas el `compose.yaml` de la
   asignatura:

   ```bash
   docker compose up -d qdrant
   ```

   Queda en <http://localhost:6333>, sin usuario ni contraseña. El panel web,
   en <http://localhost:6333/dashboard>, te deja ver las colecciones y sus
   puntos sin escribir código.

3. Instala las dependencias y pasa las pruebas de la **fase 0** (**antes de clase**):

   ```bash
   uv sync
   uv run python -m pytest fase0_entorno_test.py -v
   ```

   La primera vez descarga el modelo de *embeddings* (unos 490 MB) y tarda. Si
   puedes, **hazlo antes de clase y con buena conexión**: después queda en la
   caché de tu máquina y todo funciona sin red.

Si la fase 0 no sale en verde, no sigas: pide ayuda o mira la tabla de errores
del final.

## Qué hay aquí

| Fichero | Qué es |
|---|---|
| `buscador.py` | **Lo único que escribes.** Las funciones de cada fase, con los `TODO` |
| `datos/apuntes/` | El corpus: las diapositivas de los temas 1, 2, 3, 4 y 6, en texto |
| `datos/preguntas.json` | 15 preguntas con la frase de los apuntes que contiene su respuesta |
| `RESULTADOS.md` | La tabla de medidas de la fase 4, para rellenar |
| `fase0_entorno_test.py` … `fase5_parrafos_test.py` | Las pruebas de cada fase |
| `conftest.py` | La conexión a Qdrant y el modelo que usan las pruebas. **No lo edites** |
| `pyproject.toml` | Las dependencias. No hace falta tocarlo |

## Lo que ya viene hecho: el modelo

Quien convierte un texto en vector es el **modelo de *embeddings***, no Qdrant:
Qdrant solo recibe listas de números. El modelo es `multilingual-e5-small`, que
entiende castellano y da vectores de **384** números.

Este modelo se entrenó con un **prefijo** que dice qué es cada texto:
`"passage: "` para lo que se guarda y `"query: "` para lo que se pregunta. Por
eso no llames nunca a `modelo.encode()` directamente; usa las funciones que ya
están en `buscador.py`:

```python
modelo = cargar_modelo()
vectorizar_fragmentos(modelo, ["texto 1", "texto 2"])   # → [[0.01, ...], [...]]
vectorizar_pregunta(modelo, "¿qué es CAP?")            # → [0.03, ...]
dimension(modelo)                                       # → 384
```

## Las fases

Cada fase se comprueba con su fichero de pruebas. Haz las fases en orden: cada
una usa lo de la anterior. Los tiempos son orientativos.

### Fase 1 · Leer y trocear (35 min)

`leer_apuntes(carpeta)` y `trocear(texto, tamano, solape)`.

Un tema entero es demasiado texto para un solo vector: el vector de 25.000
caracteres sería un promedio de todo y no se parecería a ninguna pregunta
concreta. Por eso se parte en **fragmentos**, y cada fragmento es un punto en
Qdrant.

El **solape** repite el final de un fragmento al principio del siguiente. Sirve
para que una frase que cae justo en el corte quede entera en alguno de los dos.

```
texto:      AAAAAAAAAABBBBBBBBBBCCCCC          tamano=10, solape=0
fragmentos: AAAAAAAAAA BBBBBBBBBB CCCCC

texto:      AAAAAAAAAABBBBBBBBBBCCCCC          tamano=10, solape=3
fragmentos: AAAAAAAAAA AAABBBBBBB BBBBBBBCCC CCCCC  …
```

```bash
uv run python -m pytest fase1_trocear_test.py -v
```

### Fase 2 · Guardar en Qdrant (60 min)

`crear_coleccion(cliente, nombre, dim)` e `indexar(...)`.

Una colección de Qdrant declara **al crearla** el tamaño de los vectores y la
métrica con que se comparan. Aquí, 384 y coseno. Cada **punto** tiene tres
cosas: un **id**, el **vector** y un ***payload*** con los datos que quieras
guardar junto al vector (el texto del fragmento, el tema…).

Lo que tienes que saber de Qdrant para esta fase:

| Para | Se usa |
|---|---|
| Saber si existe / borrar | `cliente.collection_exists(nombre)`, `cliente.delete_collection(nombre)` |
| Crear la colección | `cliente.create_collection(collection_name=..., vectors_config=models.VectorParams(size=..., distance=models.Distance.COSINE))` |
| Indexar un campo del payload | `cliente.create_payload_index(collection_name=..., field_name=..., field_schema=models.PayloadSchemaType.KEYWORD)` |
| Un punto | `models.PointStruct(id=..., vector=..., payload={...})` |
| Guardar puntos | `cliente.upsert(collection_name=..., points=[...], wait=True)` |
| Contar | `cliente.count(nombre).count` |

Tres cosas que dan error o resultados raros la primera vez:

- El **id** de un punto tiene que ser un **entero** o un **UUID**. Una cadena
  como `"redis-3"` da error. Piensa además qué id le das a cada fragmento para
  que **indexar dos veces no duplique** los puntos.
- Sin **`wait=True`** la escritura es asíncrona: la llamada vuelve antes de que
  los puntos estén guardados, y si cuentas justo después puede faltar alguno.
- Vectoriza todos los fragmentos de un tema **de una vez**, no de uno en uno:
  el modelo es mucho más rápido por lotes.

```bash
uv run python -m pytest fase2_indexar_test.py -v
```

Cuando pase, indexa de verdad y mira el resultado en el panel web:

```bash
uv run python -c "
import buscador as b
from qdrant_client import QdrantClient
print(b.indexar(QdrantClient(url=b.URL_QDRANT), b.COLECCION, b.cargar_modelo(),
                b.leer_apuntes('datos/apuntes'), 500, 100))"
```

### Fase 3 · Buscar (45 min)

`buscar(cliente, nombre, modelo, pregunta, k=3, tema=None)`.

La búsqueda es siempre igual: **pregunta → vector → los *k* vecinos más
próximos**. El filtro por tema no se aplica después de buscar, sino **dentro**
de la búsqueda: Qdrant solo considera los puntos que lo cumplen.

| Para | Se usa |
|---|---|
| Buscar | `cliente.query_points(collection_name=..., query=<vector>, limit=k, query_filter=..., with_payload=True)` |
| Los resultados | `.points`, cada uno con `.score` y `.payload` |
| Un filtro de igualdad | `models.Filter(must=[models.FieldCondition(key="tema", match=models.MatchValue(value="redis"))])` |

```bash
uv run python -m pytest fase3_buscar_test.py -v
```

Y pruébalo con tus propias preguntas. `buscador.py` se puede ejecutar: indexa
con `TAMANO` y `SOLAPE` (pon unos provisionales, por ejemplo 500 y 100) y
busca lo que le pases:

```bash
uv run python buscador.py "¿qué diferencia hay entre una lista y un conjunto en Redis?"
```

### Fase 4 · Medir y elegir (60 min)

`acierta(resultados, evidencia)`, `recall_at_k(...)`, y las constantes
`TAMANO` y `SOLAPE`.

Que el buscador «parezca que funciona» con tres preguntas no dice nada. Para
saber si una configuración es mejor que otra hay que **medirla**. En
`datos/preguntas.json` hay 15 preguntas, cada una con la frase de los apuntes
que contiene su respuesta (`evidencia`). Una pregunta **acierta** si esa frase
está en alguno de los *k* fragmentos recuperados, y el ***recall@k*** es la
fracción de preguntas que aciertan.

1. Implementa `acierta` y `recall_at_k`, y pasa sus pruebas.
2. Mide el recall@3 para **al menos cuatro configuraciones** de troceado, con
   fragmentos de 600 caracteres como mucho, y apúntalas en `RESULTADOS.md`.
   Mide al menos una **sin solape** y la misma **con solape**.
3. Elige una, ponla en `TAMANO` y `SOLAPE`, y escribe en `RESULTADOS.md` por qué.

La prueba final exige un **recall@3 de al menos 0,80** con tu configuración.

```bash
uv run python -m pytest fase4_medir_test.py -v
```

Para medir sin escribir un script cada vez:

```bash
uv run python -c "
import buscador as b
from qdrant_client import QdrantClient
c, m = QdrantClient(url=b.URL_QDRANT), b.cargar_modelo()
a, p = b.leer_apuntes('datos/apuntes'), b.leer_preguntas('datos/preguntas.json')
for t, s in [(300, 0), (300, 60), (500, 0), (500, 100)]:
    n = b.indexar(c, 'medidas', m, a, t, s)
    print(t, s, n, round(b.recall_at_k(c, 'medidas', m, p, 3), 2))"
```

### Fase 5 · Si te sobra tiempo: trocear por párrafos (opcional)

`trocear_por_parrafos(texto, tamano, solape)`.

Cortar cada *N* caracteres parte frases y párrafos por la mitad. Prueba a
juntar **párrafos enteros** (separados por una línea en blanco) mientras quepan
en el tamaño, y mide si mejora el recall. `indexar` admite el troceador como
parámetro: `indexar(..., trocea=trocear_por_parrafos)`.

```bash
uv run python -m pytest fase5_parrafos_test.py -v
```

## Qué se ve al ejecutar las pruebas

```bash
uv run python -m pytest -v          # todas
uv run python -m pytest -x          # para en el primer fallo
```

Cada prueba sale con una de tres marcas:

| Marca | Qué significa |
|---|---|
| `PASSED` (o `.`) | Bien |
| `FAILED` (o `F`) | Está hecha, pero no cumple. Debajo sale qué esperaba y qué ha recibido |
| `SKIPPED` (o `s`) | **Todavía no la has hecho**: la función sigue con su `TODO` |

Al empezar, la fase 0 sale en verde y todo lo demás `SKIPPED`. **Has terminado
cuando las fases 0 a 4 salen todas en verde, sin ninguna saltada**:

```
fase0_entorno_test.py ...                                     [  9%]
fase1_trocear_test.py ........                                [ 33%]
fase2_indexar_test.py .......                                 [ 54%]
fase3_buscar_test.py ......                                   [ 72%]
fase4_medir_test.py .....                                     [ 87%]
fase5_parrafos_test.py ssss                                   [100%]
29 passed, 4 skipped in 45.0s
```

Las pruebas usan su propia colección, `apuntes_pruebas`, y la borran al
terminar: no tocan la colección `apuntes` con la que trabajas a mano.

## Lo que estas pruebas no dicen

- Que el recall sea 0,80 con **estas** 15 preguntas no significa que el
  buscador acierte el 80 % de lo que le pregunte cualquiera. Quince preguntas
  son pocas: una más o una menos mueve el resultado casi siete puntos. Con un
  conjunto tan pequeño se comparan configuraciones entre sí, pero no se puede
  prometer una cifra.
- La métrica es generosa: da por buena la pregunta si la frase aparece en
  **alguno** de los tres fragmentos, aunque sea el tercero.

## Tres cosas que no hay que cambiar

- El nombre `buscador.py` y las firmas de sus funciones: las pruebas las usan.
- `cargar_modelo`, `vectorizar_fragmentos` y `vectorizar_pregunta`: si cambias
  el modelo, cambian todas las medidas.
- `datos/`: las preguntas dependen de que el corpus sea exactamente este.

## Si algo no arranca

El manual **Entorno de trabajo** de la asignatura tiene la tabla de errores
frecuentes. Los más habituales aquí:

| Síntoma | Causa | Arreglo |
|---|---|---|
| `No hay Qdrant en http://localhost:6333` | El contenedor no está levantado | `docker compose up -d qdrant` |
| La fase 0 se queda parada mucho rato | Está descargando el modelo | Esperar; solo pasa la primera vez |
| `Wrong input: Vector dimension error` | La colección se creó con otro tamaño | El tamaño es `dimension(modelo)`, 384 |
| `value redis-3 is not a valid point ID` | El id es una cadena libre | Entero o UUID |
| `ModuleNotFoundError: No module named 'buscador'` | Has ejecutado `pytest` a secas | `uv run python -m pytest`, desde esta carpeta |
| Todo sale `SKIPPED` | Es lo normal al empezar | Empieza por la fase 1 |
