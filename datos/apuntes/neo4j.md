## Índice

1. Elementos del grafo
2. Recorrido y caminos
3. Cypher: patrones
4. Leer
5. Escribir
6. Agregación
7. Funciones
8. Actualizar y eliminar
9. Esquema: índices y restricciones
10. Rendimiento
11. Cargar datos
12. Algoritmos de grafos
13. Ejercicios propuestos

Material escrito contra **Neo4j 5**. Neo4j pasó a versionado por año (2025.x) y
publicó **Cypher 25**; la sintaxis de estas diapositivas sigue siendo válida.

# 1 · Elementos del grafo

## Nodos y propiedades

- Un **nodo** representa una entidad
- Las **propiedades** son pares clave-valor dentro del nodo

``` cypher
(abd:Asignatura {nombre: "Ampliación de Bases de Datos", creditos: 6})
```

- Los tipos admitidos son número, cadena, booleano, temporales, puntos y listas
  de esos tipos
- **No hay documentos anidados**: si un valor tiene estructura propia, en un
  grafo se modela como otro nodo

## Etiquetas

- Una **etiqueta** clasifica el nodo. Un nodo puede tener varias, o ninguna

``` cypher
()                                   // sin etiqueta
(:Asignatura)                        // una
(:Asignatura:Optativa)               // varias
(a:Asignatura)                       // con identificador, para referenciarlo
(a:Asignatura {nombre: "Bases de Datos"})
```

- Las etiquetas son el equivalente aproximado de la tabla en el modelo relacional,
  pero **no imponen esquema**: dos nodos `:Asignatura` pueden tener propiedades distintas

## Relaciones

- Una **relación** conecta dos nodos. Tiene **tipo**, **dirección** y puede tener propiedades

``` cypher
(a)-[:IMPARTE]->(b)                        // dirigida
(a)-[:IMPARTE {horas: 60}]->(b)            // con propiedades
(a)-[r:IMPARTE]->(b)                       // con identificador
(a)-[:IMPARTE|COORDINA]->(b)               // uno de varios tipos
(a)-[]->(b)   (a)-->(b)                    // cualquier tipo
(a)-[:AMIGO]-(b)                           // sin dirección: en cualquier sentido
```

La dirección **existe siempre** en el almacenamiento: toda relación tiene nodo
de origen y de destino. Lo que se elige en la consulta es si importa o no.

## La diferencia con el modelo relacional

- En el relacional, una relación entre dos filas es un **valor** en una columna,
  y recorrerla exige buscar en un índice
- En un grafo, la relación es un **puntero**: recorrerla es una operación local

De ahí la propiedad que define a este modelo: el coste de recorrer una relación
**no depende del tamaño total del grafo**. Es lo que hace viable preguntar por
conexiones a tres o cuatro saltos, que en el relacional exige un `JOIN` por
salto sobre tablas que crecen.

# 2 · Recorrido y caminos

## Traversal

- Un **recorrido** parte de uno o varios nodos y sigue relaciones según un patrón
- Es la operación fundamental: Cypher describe **qué forma** tiene lo que se busca,
  y el motor decide cómo recorrerlo

## Camino

- Un **camino** es una secuencia alterna de nodos y relaciones

``` cypher
MATCH camino = (a:Persona {nombre: "Ana"})-[:AMIGO*1..3]-(b:Persona)
RETURN nodes(camino), relationships(camino), length(camino)
```

- `nodes()` devuelve los nodos, `relationships()` las relaciones y `length()`
  el número de **relaciones** del camino, no de nodos
- Se puede asignar a una variable, y entonces el camino entero es un valor

Referencia de patrones, para consultar en clase:
<https://neo4j.com/docs/cypher-manual/current/patterns/reference/>

La hoja de referencia de Cypher está en
<https://neo4j.com/docs/cypher-cheat-sheet/> — sin fijar la versión en la URL,
que es lo que dejaba anclado el material antiguo.

# 3 · Cypher: patrones

## Longitud variable

``` cypher
(a)-[:AMIGO]->(b)          // exactamente un salto
(a)-[:AMIGO*2]->(b)        // exactamente dos
(a)-[:AMIGO*1..3]->(b)     // entre uno y tres
(a)-[:AMIGO*..3]->(b)      // entre uno y tres: sin mínimo, es 1
(a)-[:AMIGO*0..3]->(b)     // entre cero y tres
(a)-[:AMIGO*]->(b)         // uno o más
```

- Los números cuentan **relaciones** (saltos), no nodos
- Con **0 saltos** no se recorre nada: `b` es el propio `a`. `*0..1` devuelve
  a Ana y a sus amigos

`[:AMIGO*]` sin cota superior recorre el grafo entero desde cada punto de
partida. En un grafo real, sin `LIMIT` y sin ancla, es la forma más rápida de
colgar una consulta. **Poner siempre cota.**

## Patrones cuantificados

Forma moderna, más expresiva que la longitud variable:

| Variante | Forma canónica | Descripción |
|---|---|---|
| `{m,n}` | `{m,n}` | Entre m y n iteraciones |
| `+` | `{1,}` | Una o más |
| `*` | `{0,}` | Cero o más |
| `{n}` | `{n,n}` | Exactamente n |
| `{m,}` | `{m,}` | m o más |
| `{,n}` | `{0,n}` | Entre 0 y n |

**`*` no significa lo mismo en las dos sintaxis.** En longitud variable,
`[:AMIGO*]` empieza en un salto; en un patrón cuantificado, `-[:AMIGO]-*`
empieza en **cero**, y devuelve también el nodo de partida. Igual con `*..3`
(desde 1) frente a `{,3}` (desde 0).

## Cuantificar la relación o el patrón

``` cypher
(a)-[r]->{2}(b)      // dos veces la relación
((a)-[r]->(b)){2}    // dos veces el patrón entero: van entre paréntesis
```

- Encuentran los mismos caminos, pero las variables cambian: en el primero `a`
  y `b` son los extremos y `r` una lista; en el segundo **todas son listas**,
  con un elemento por vuelta
- Cuantificar el patrón entero permite **filtrar los nodos intermedios**, que
  con longitud variable no se puede:

``` cypher
// Hasta tres saltos de amistad, pasando solo por gente de Madrid
MATCH (a:Persona {nombre: "Ana"})
      ((x)-[:AMIGO]-(y:Persona WHERE y.ciudad = "Madrid")){1,3}
      (b)
RETURN DISTINCT b.nombre
```

## Filtrar dentro del patrón

``` cypher
MATCH (p:Persona WHERE p.edad > 20)-[:CURSA]->(a:Asignatura)
RETURN p.nombre, a.nombre
```

- Desde Neo4j 5 se puede poner `WHERE` **dentro** del patrón
- Filtra antes de expandir, así que suele ser más eficiente que un `WHERE` al final

# 4 · Leer

## `MATCH` y `RETURN`

``` cypher
MATCH (p:Persona)
RETURN p                             // el nodo entero
RETURN p.nombre, p.edad              // propiedades
RETURN DISTINCT p.ciudad             // sin repetidos
RETURN p.nombre AS nombre            // con alias
```

``` cypher
MATCH (p:Persona)
RETURN p.nombre
ORDER BY p.nombre DESC
SKIP 10 LIMIT 5
```

## `WHERE`

``` cypher
MATCH (p:Persona)
WHERE p.edad IS NOT NULL               // la propiedad existe
  AND p.edad > 20 AND p.edad < 30
  AND p.nombre =~ "An.*"               // expresión regular
  AND p.ciudad IN ["Madrid", "Bilbao"]
RETURN p
```

Para comprobar que una propiedad existe, la forma correcta es
**`p.edad IS NOT NULL`**. La función `exists(p.edad)`, que aparece en toda la
documentación de Neo4j 4, está retirada. Neo4j 5 responde:

```
The property existence syntax `... exists(variable.property)` is no
longer supported. Please use `variable.property IS NOT NULL` instead.
```

`EXISTS` sigue existiendo, pero como **subconsulta**:
`WHERE EXISTS { MATCH (p)-[:CURSA]->(:Asignatura) }`.

## `OPTIONAL MATCH`

- Como `MATCH`, pero si el patrón no se cumple devuelve `null` en lugar de descartar la fila

``` cypher
MATCH (p:Persona)
OPTIONAL MATCH (p)-[:CURSA]->(a:Asignatura)
RETURN p.nombre, a.nombre
```

- Sin `OPTIONAL`, una persona que no cursa ninguna asignatura **desaparecería** del resultado
- Es el equivalente del `LEFT JOIN`

## Negar un patrón

``` cypher
// Amigos de amigos de Ana que no son ya amigos suyos
MATCH (a:Persona {nombre: "Ana"})-[:AMIGO]-(:Persona)-[:AMIGO]-(sugerencia)
WHERE NOT (a)-[:AMIGO]-(sugerencia)
  AND a <> sugerencia
RETURN DISTINCT sugerencia.nombre
```

- `NOT (patrón)` en el `WHERE` es la forma de excluir
- `a <> sugerencia` evita que Ana se sugiera a sí misma: sin esa condición, el
  camino de ida y vuelta la devuelve

## Subconsultas: `CALL { }`

``` cypher
MATCH (a:Asignatura)
CALL (a) {
    MATCH (a)<-[c:CURSA]-(p:Persona)
    RETURN p ORDER BY c.nota DESC LIMIT 3
}
RETURN a.nombre, collect(p.nombre) AS mejores_tres
```

- Ejecuta una consulta **por cada fila** de entrada
- Resuelve el *top N por grupo*: el `LIMIT` se aplica a cada asignatura, no al
  total (sin subconsulta habría que recoger todo con `collect` y cortar la
  lista)
- `COUNT { }` y `EXISTS { }` son las formas abreviadas para contar y comprobar
- La forma anterior, `CALL { WITH a ... }`, sigue siendo válida: las dos
  funcionan en Neo4j 5

# 5 · Escribir

## `CREATE`

``` cypher
CREATE (p:Persona {nombre: "Ana", edad: 21})

CREATE (a:Persona {nombre: "Alicia", edad: 19}),
       (b:Persona {nombre: "Pedro",  edad: 16})

MATCH (a:Persona {nombre: "Ana"}), (b:Persona {nombre: "Pedro"})
CREATE (a)-[:AMIGO {desde: date("2024-03-01")}]->(b)
```

`CREATE` **crea siempre**. Ejecutarlo dos veces produce dos nodos duplicados,
porque en un grafo nada impide dos nodos con las mismas propiedades.

## `MERGE`

- Busca el patrón y, **si no existe, lo crea**

``` cypher
MERGE (p:Persona {nombre: "Ana"})

MERGE (p:Persona {nombre: "Ana"})
ON CREATE SET p.creado = datetime()
ON MATCH  SET p.visto  = datetime()
```

- `ON CREATE` y `ON MATCH` permiten distinguir los dos casos
- **`MERGE` considera el patrón completo**: si se incluyen propiedades que no
  coinciden, no encuentra y crea otro nodo

## `MERGE` sobre relaciones

``` cypher
// MAL: crea una segunda persona si el nombre ya existía con otra edad
MERGE (p:Persona {nombre: "Ana", edad: 21})

// BIEN: identifica por la clave, y asigna el resto aparte
MERGE (p:Persona {nombre: "Ana"})
SET p.edad = 21
```

``` cypher
// Relación sin duplicar, en cualquiera de los dos sentidos
MATCH (a:Persona {nombre: "Ana"}), (b:Persona {nombre: "Pedro"})
MERGE (a)-[:AMIGO]-(b)
```

- Con `MERGE` sobre una relación **sin dirección**, si ya existe en cualquier
  sentido no crea otra. Con dirección, crearía la inversa

# 6 · Agregación

## Contar y acumular

``` cypher
MATCH (p:Persona)-[:CURSA]->(a:Asignatura)
RETURN p.nombre, count(a) AS asignaturas
ORDER BY asignaturas DESC
```

| Función | Qué devuelve |
|---|---|
| `count()` | Número de filas. `count(*)` cuenta filas; `count(x)` ignora los `null` |
| `sum()`, `avg()`, `min()`, `max()` | Sobre valores numéricos |
| `collect()` | Lista con los valores de todas las filas del grupo |
| `stDev()`, `percentileCont()` | Estadísticas |

## Claves de agrupación

``` cypher
MATCH (p:Persona)-[:CURSA]->(a:Asignatura)
RETURN p.ciudad, a.area, count(*) AS n
```

En Cypher **no se declara el grupo**. Todo lo que aparece en el `RETURN` y no es
una función de agregación **es automáticamente clave de agrupación**. Aquí se
agrupa por `(ciudad, area)`.

Es la fuente de confusión más común al venir de SQL: no hay `GROUP BY`, y
añadir una propiedad al `RETURN` cambia el resultado sin avisar.

## `WITH`

- Encadena partes de la consulta, y es lo que permite **filtrar por un valor agregado**

``` cypher
MATCH (p:Persona)-[:AMIGO]-(amigo)
WITH p, count(amigo) AS amigos
WHERE amigos > 2
RETURN p.nombre, amigos
ORDER BY amigos DESC
```

- `WHERE` después de `WITH` es el equivalente de `HAVING`
- `WITH` también sirve para limitar resultados intermedios, o para renombrar

## `UNWIND` y `UNION`

``` cypher
// UNWIND: una lista se convierte en filas
UNWIND ["datos", "programación", "matemáticas"] AS area
MATCH (a:Asignatura {area: area})
RETURN area, count(a)
```

``` cypher
// UNION: concatena resultados con las mismas columnas
MATCH (p:Persona) RETURN p.nombre AS nombre
UNION
MATCH (pr:Profesor) RETURN pr.nombre AS nombre
```

- `UNION` elimina duplicados; `UNION ALL` los conserva

# 7 · Funciones

## Escalares

| Función | Qué devuelve |
|---|---|
| `length(camino)` | Número de relaciones del camino |
| `size(lista)` | Número de elementos de una lista |
| `type(r)` | Tipo de una relación |
| `head()`, `last()` | Primer y último elemento de una lista |
| `startNode(r)`, `endNode(r)` | Nodos origen y destino de **una relación** |
| `coalesce()` | Primer valor no nulo |
| `elementId(n)` | Identificador interno del nodo o relación |
| `properties(n)` | Mapa con las propiedades |
| `toInteger()`, `toFloat()`, `toString()`, `toBoolean()` | Conversión de tipos |

La función se llama **`toInteger`**. `toInt` fue el nombre en Neo4j 3 y **ya no
existe**: aparece todavía en scripts de carga antiguos y produce error.

Y `size()` sobre una cadena está retirado: para la longitud de un texto,
`size()` solo aplica a listas.

## Sobre listas y caminos

| Función | Qué devuelve |
|---|---|
| `nodes(camino)` | Lista de nodos |
| `relationships(camino)` | Lista de relaciones |
| `labels(n)` | Etiquetas de un nodo |
| `keys(n)` | Nombres de las propiedades |
| `range(a, b, paso)` | Lista de enteros |
| `tail(lista)` | Todos los elementos menos el primero |
| `reduce()` | Acumula sobre una lista |

``` cypher
// Coste total de un camino, sumando la propiedad de cada relación
MATCH camino = (a:Ciudad {nombre: "Bilbao"})-[:VIA*..5]->(b:Ciudad {nombre: "Madrid"})
RETURN reduce(total = 0, r IN relationships(camino) | total + r.coste) AS coste
ORDER BY coste LIMIT 1
```

## Predicados sobre listas

``` cypher
// Todas las relaciones del camino tienen más de 5 mensajes
MATCH camino = (a:Persona)-[:AMIGO*1..3]-(b:Persona)
WHERE all(r IN relationships(camino) WHERE r.mensajes > 5)
RETURN camino
```

| Predicado | Cierto si |
|---|---|
| `all(x IN lista WHERE ...)` | Todos cumplen |
| `any(...)` | Al menos uno cumple |
| `none(...)` | Ninguno cumple |
| `single(...)` | Exactamente uno cumple |

- `all(n IN nodes(camino) WHERE ...)` es también la forma de exigir que un
  camino **no repita nodos**

# 8 · Actualizar y eliminar

## `SET`

``` cypher
MATCH (p:Persona {nombre: "Ana"})
SET p.edad = 22                        // una propiedad
SET p.edad = 22, p.ciudad = "Madrid"   // varias
SET p:Adulto                           // añadir una etiqueta
SET p += {altura: 1.80, peso: 75}      // combinar un mapa
SET p = {nombre: "Ana", edad: 22}      // SUSTITUIR todas las propiedades
```

Ojo a la diferencia: **`+=` combina** y **`=` reemplaza**, borrando cualquier
propiedad que no aparezca en el mapa.

Y el separador decimal en Cypher es el **punto**: `1,80` se interpreta como dos
elementos y da error.

## `REMOVE` y `FOREACH`

``` cypher
MATCH (p:Persona {nombre: "Ana"})
REMOVE p:Adulto, p.edad          // quita una etiqueta y una propiedad
```

``` cypher
MATCH camino = (a)-[:AMIGO*1..3]-(b)
FOREACH (n IN nodes(camino) | SET n.visitado = true)
```

- `REMOVE` quita etiquetas y propiedades; `DELETE` borra nodos y relaciones
- `FOREACH` aplica una operación de escritura a cada elemento de una lista

## `DELETE`: el error número uno

``` cypher
MATCH (p:Persona {nombre: "Pepe"})
DELETE p
```

Si Pepe tiene alguna relación, esto **falla**:

```
Cannot delete node<42>, because it still has relationships.
```

Neo4j no permite dejar relaciones huérfanas: una relación necesita sus dos
nodos. Hay que borrar primero las relaciones, o usar **`DETACH DELETE`**, que
borra el nodo y sus relaciones en una sola operación:

``` cypher
MATCH (p:Persona {nombre: "Pepe"})
DETACH DELETE p
```

``` cypher
MATCH (n) DETACH DELETE n        // vaciar el grafo entero
```

# 9 · Esquema

## Índices

``` cypher
CREATE [TIPO] INDEX nombre [IF NOT EXISTS]
FOR (n:Etiqueta) ON (n.propiedad)
```

``` cypher
CREATE INDEX persona_nombre IF NOT EXISTS
FOR (p:Persona) ON (p.nombre)

SHOW INDEXES
DROP INDEX persona_nombre
```

| Tipo | Para qué |
|---|---|
| `RANGE` (por defecto) | Igualdad, rangos y ordenación |
| `TEXT` | Operaciones sobre cadenas: `CONTAINS`, `STARTS WITH` |
| `POINT` | Consultas de proximidad geográfica |
| `FULLTEXT` | Búsqueda de palabras, con analizador de idioma |
| `VECTOR` | Búsqueda por similitud de *embeddings* |

- También se indexan propiedades de **relaciones**: `FOR ()-[r:TIPO]-() ON (r.prop)`

## Índices de texto completo y vectoriales

``` cypher
CREATE FULLTEXT INDEX descripciones IF NOT EXISTS
FOR (a:Asignatura) ON EACH [a.descripcion]

CALL db.index.fulltext.queryNodes("descripciones", "grafos")
YIELD node, score
RETURN node.nombre, score
```

``` cypher
CREATE VECTOR INDEX asignatura_embedding IF NOT EXISTS
FOR (a:Asignatura) ON (a.embedding)
OPTIONS { indexConfig: {
    `vector.dimensions`: 384,
    `vector.similarity_function`: 'cosine'
}}

CALL db.index.vector.queryNodes("asignatura_embedding", 5, $vector)
YIELD node, score
RETURN node.nombre, score
```

- La dimensión y la métrica se declaran al crear el índice y **no se pueden cambiar después**
- Es el puente con el tema 5: el mismo problema, resuelto dentro de la base de datos que ya se tiene

## Restricciones

``` cypher
CREATE CONSTRAINT nombre [IF NOT EXISTS]
FOR (n:Etiqueta) REQUIRE <restricción>
```

``` cypher
CREATE CONSTRAINT dni_unico IF NOT EXISTS
FOR (p:Persona) REQUIRE p.dni IS UNIQUE

CREATE CONSTRAINT nombre_obligatorio IF NOT EXISTS
FOR (p:Persona) REQUIRE p.nombre IS NOT NULL

SHOW CONSTRAINTS
DROP CONSTRAINT dni_unico
```

- Una restricción de unicidad **crea su propio índice**, y al eliminarla se elimina también
- Es la forma correcta de garantizar que `MERGE` no duplique
- `IS NOT NULL` es solo de **Neo4j Enterprise**: con la imagen del
  `compose.yaml`, que es Community, da error. `IS UNIQUE` funciona en las dos

# 10 · Rendimiento

## `EXPLAIN` y `PROFILE`

``` cypher
EXPLAIN MATCH (p:Persona {nombre: "Ana"}) RETURN p    // solo el plan
PROFILE MATCH (p:Persona {nombre: "Ana"}) RETURN p    // plan + ejecución real
```

- **`EXPLAIN`** planifica sin ejecutar: sirve para validar la sintaxis y ver el plan
- **`PROFILE`** ejecuta y muestra los *db hits* de cada operador

Lo que hay que buscar en el plan:

| Operador | Qué significa |
|---|---|
| `NodeByLabelScan` | Recorre todos los nodos de la etiqueta |
| `AllNodesScan` | Recorre **el grafo entero**: casi siempre un error |
| `NodeIndexSeek` | Usa un índice |
| `Expand(All)` | Recorre relaciones |
| `Filter` | Descarta después de haber traído los datos |

## Parámetros

``` cypher
// MAL: el texto de la consulta cambia con cada valor
MATCH (p:Persona {nombre: "Ana"}) RETURN p

// BIEN
MATCH (p:Persona {nombre: $nombre}) RETURN p
```

- Con parámetros, Neo4j **reutiliza el plan de ejecución** en lugar de volver a planificar
- Y elimina la posibilidad de inyección al construir consultas por concatenación
- Es obligatorio en el código de la práctica 4

# 11 · Cargar datos

## `LOAD CSV`

``` cypher
LOAD CSV WITH HEADERS FROM 'file:///conexiones.csv' AS fila
MERGE (a:Persona {id: toInteger(fila.id1)})
  ON CREATE SET a.nombre = fila.n1
MERGE (b:Persona {id: toInteger(fila.id2)})
  ON CREATE SET b.nombre = fila.n2
MERGE (a)-[r:AMIGO]-(b)
  SET r.familia  = toBoolean(fila.fam),
      r.mensajes = toInteger(fila.msg)
```

**Todo lo que viene de un CSV es texto.** Sin `toInteger` y `toBoolean`, el
identificador se guarda como cadena y las comparaciones numéricas dejan de
funcionar. Y con `MERGE` sobre un campo de tipo distinto se crean nodos
duplicados que no se detectan a simple vista.

- Para ficheros grandes, `CALL { ... } IN TRANSACTIONS OF 1000 ROWS` evita
  cargar todo en una sola transacción

# 12 · Algoritmos de grafos

## Caminos mínimos

``` cypher
MATCH (a:Persona {nombre: "Ana"}), (b:Persona {nombre: "Luis"})
MATCH camino = shortestPath((a)-[:AMIGO|FAMILIA*..6]-(b))
RETURN [n IN nodes(camino) | n.nombre] AS cadena, length(camino) AS saltos
```

- `shortestPath` devuelve **un** camino mínimo; `allShortestPaths`, todos los de longitud mínima
- Minimizan el **número de saltos**, no el coste

Si las relaciones tienen un coste (distancia, precio, tiempo), `shortestPath`
**no da la respuesta correcta**: el camino con menos saltos puede ser el más
caro. Para eso hace falta Dijkstra.

## Graph Data Science

``` cypher
CALL gds.graph.project('rutas', 'Ciudad', 'VIA', {
    relationshipProperties: 'coste'
})

MATCH (origen:Ciudad {nombre: "Bilbao"}), (destino:Ciudad {nombre: "Madrid"})
CALL gds.shortestPath.dijkstra.stream('rutas', {
    sourceNode: origen, targetNode: destino, relationshipWeightProperty: 'coste'
})
YIELD totalCost, nodeIds
RETURN totalCost, [id IN nodeIds | gds.util.asNode(id).nombre] AS ruta
```

- La biblioteca **GDS** aporta los algoritmos clásicos: Dijkstra, PageRank,
  detección de comunidades (Louvain), similitud y *embeddings* de grafo
- Trabaja sobre una **proyección en memoria**, no sobre el grafo almacenado
- El `compose.yaml` de la asignatura ya carga el plugin

# 13 · Ejercicios propuestos

## Modelado y creación

**T4-LOAD-01.** Cargue `neo4j.csv` con `LOAD CSV WITH HEADERS`, creando nodos
`:Persona` sin duplicados y relaciones `:AMIGO` con las propiedades `familia`
(booleano) y `mensajes` (entero). **El script de carga que se entrega no
funciona**: identifique los dos errores de conversión de tipos y corríjalos.

**T4-BAS-05.** Cree una relación `:AMIGO` entre cada par de personas distintas,
sin duplicados y sin bucles sobre sí mismas. Explique qué garantiza `MERGE` que
no garantiza `CREATE`, y cómo evita la relación duplicada en los dos sentidos.

## Consultas

**T4-BAS-06.** Personas que sean amigos de los amigos de Adrián pero no amigos
suyos, y sin incluir a Adrián.

**T4-BAS-08.** Borre el nodo de Adrián con `DELETE`. Reproduzca el error que
devuelve Neo4j, léalo y corrija la consulta.

**T4-BAS-09.** Devuelva las personas que tienen la propiedad `edad`. Escríbalo
de las dos formas que aparecen en la documentación de Neo4j 4 y de Neo4j 5,
indique cuál falla hoy y desde qué versión.

## Caminos

**T4-PATH-12.** Camino más corto entre dos personas siguiendo relaciones
`:AMIGO` o `:FAMILIA`. Devuelva la longitud y la lista de nombres intermedios.

**T4-PATH-17.** Personas que no tienen relación con A pero son alcanzables en 1
a N saltos desde algún contacto de A. Devuelva el contacto intermedio y el
número de saltos, ordenado por saltos. N debe ser un **parámetro**.

**T4-PATH-18.** La misma consulta, recorriendo solo relaciones con más de K
mensajes. Ordene primero por mensajes entre A y el intermedio, y después por
mensajes entre el intermedio y el tercero.

## Rendimiento y modelado

**T4-OPT-19.** Sobre un grafo de ciudades con `[:VIA {coste, tiempo}]`, obtenga
la ruta más barata entre dos ciudades. Hágalo con `allShortestPaths` y
`reduce()`, y con `gds.shortestPath.dijkstra`. Indique cuál da la respuesta
correcta y por qué la otra puede fallar.

**T4-OPT-20.** Cree el índice adecuado para `MATCH (p:Persona {nombre: $n})`.
Mida con `PROFILE` los *db hits* antes y después. Cree la restricción de
unicidad y compruebe con `SHOW INDEXES` qué índice apareció solo.

**T4-MOD-21.** Una persona trabaja en una empresa de 2019 a 2023. Modélelo con
propiedades en la relación y con un nodo intermedio `:Empleo`. Escriba en cada
modelo la consulta *"empresas en las que dos personas coincidieron al mismo
tiempo"*. ¿Cuándo es imprescindible el nodo intermedio?

## Cómo trabajar los ejercicios

``` bash
docker compose up -d neo4j
```

- Interfaz web en <http://localhost:7474>, usuario `neo4j`, contraseña `abd-local-2026`
- El contenedor ya trae los plugins APOC y GDS cargados
- `datasets/universidad.cypher` carga el grafo de las diapositivas: se pega en
  la interfaz web y todas las consultas del tema devuelven resultados
- Enunciados completos, con solución y rúbrica, en `ejercicios.qmd`
