## Índice

1. Por qué Cassandra
2. Arquitectura: el anillo
3. Replicación y consistencia ajustable
4. Ruta de escritura
5. Ruta de lectura
6. CQL
7. Modelado dirigido por consultas
8. Tombstones y compactación
9. Operación del clúster
10. Comparativa y cierre del curso
11. Ejercicios propuestos

Material escrito contra **Cassandra 5.0**.

# 1 · Por qué Cassandra

## Qué problema resuelve

- Grandes volúmenes de datos **distribuidos en cientos de servidores**
- **Alta disponibilidad**: el servicio sigue en pie aunque caigan nodos, racks o
  un centro de datos completo
- Escritura muy intensiva y sostenida

Características que lo hacen posible:

- **Descentralización**: no hay nodo maestro. Todos los nodos son iguales
- **Replicación** configurable por centro de datos
- **Consistencia ajustable**, por consulta

## Qué no es

Cassandra **no es un MongoDB con sintaxis parecida a SQL**. La diferencia no
está en el lenguaje, está en lo que se puede preguntar:

- No hay *joins*
- No hay agregaciones sobre toda la tabla
- **No se puede consultar por un campo que no forme parte de la clave**, salvo
  pagando un precio

El modelo de datos **se deriva de las consultas**, no de las entidades. Es el
cambio de mentalidad de este tema, y el que cuesta.

## Quién lo usa, y con qué alternativas

- **Discord** guarda los miles de millones de mensajes; **Apple**, **Netflix**,
  **Instagram** lo usan a gran escala
- **ScyllaDB** es una reimplementación en C++ compatible con CQL, con mejor
  rendimiento por nodo
- **Astra DB** es la versión gestionada, sin operar el clúster
- **DynamoDB** y **Bigtable** resuelven el mismo problema con el mismo modelo,
  como servicio propietario

# 2 · Arquitectura: el anillo

## Elementos

| Elemento | Qué es |
|---|---|
| **Nodo** | Una instancia de Cassandra. Una por servidor en producción |
| **Partición** | La unidad básica de almacenamiento, replicación y ordenación |
| **Rack** | Conjunto lógico de nodos |
| **Centro de datos** | Conjunto lógico de racks |
| **Clúster** | El conjunto completo de nodos: el anillo de tokens entero |

## Nodo semilla, coordinador y driver

- **Nodo semilla**: aquel al que un nodo nuevo pregunta al arrancar, para
  conocer la estructura del clúster y su papel en él
- **Coordinador**: el nodo que recibe la petición del cliente. Reparte la
  operación entre los nodos que tienen las réplicas y devuelve el resultado
  - **Cualquier nodo puede coordinar**: es la consecuencia de no tener maestro
  - Si un nodo cae, otro coordina
- **Driver**: la biblioteca cliente. Decide qué nodo coordina cada petición,
  por defecto en *round-robin*

## Particionado

- El **particionador** aplica una función *hash* a la clave de partición y obtiene un **token**
- El anillo de tokens se reparte en segmentos, y **cada nodo posee un rango**
- El token decide **en qué nodo vive** el dato. No hay índice global que consultar

## Nodos virtuales

- Cada nodo se subdivide en **nodos virtuales**, cada uno con su segmento del anillo, y esos segmentos son discontinuos
- Los segmentos se asignan **de forma automática**
  - **Bootstrap**: al añadir un nodo, se le reasigna parte del anillo
  - **Decommission**: al retirarlo, su parte se reparte entre los demás

El valor por defecto de `num_tokens` **es 16 desde Cassandra 4.0**; antes eran
256. Menos tokens por nodo reparten peor la carga pero hacen las reparaciones y
el arranque mucho más rápidos.

# 3 · Replicación y consistencia

## Factor y estrategia de replicación

- La unidad de replicación es la **partición**. **No hay original y copias**:
  todas las réplicas son iguales
- **Factor de replicación (RF)**: cuántas copias de cada partición existen

| Estrategia | Qué hace |
|---|---|
| `SimpleStrategy` | Reparte las réplicas de forma secuencial en el anillo |
| `NetworkTopologyStrategy` | Factor de replicación **por centro de datos**, repartiendo entre racks |

`SimpleStrategy` **está en desuso**: no conoce racks ni centros de datos, así
que puede poner todas las réplicas en el mismo rack. En cualquier despliegue
real se usa `NetworkTopologyStrategy`, incluso con un solo centro de datos.

Cassandra no lo rechaza ni avisa por consola —lo registra como `INFO` en el
log—, pero desde la 4.1 hay un *guardrail* en `cassandra.yaml`,
`simplestrategy_enabled`, que se puede poner a `false` para prohibirlo.

## Niveles de consistencia

El nivel decide **cuántas réplicas deben responder** antes de que el coordinador
conteste al cliente.

| Nivel | Cuántas réplicas |
|---|---|
| `ONE`, `TWO`, `THREE` | Una, dos o tres |
| `QUORUM` | **`floor(RF / 2) + 1`** |
| `ALL` | Todas |
| `LOCAL_ONE` | Una del centro de datos local |
| `LOCAL_QUORUM` | Quórum dentro del centro de datos local |
| `EACH_QUORUM` | Quórum en **cada** centro de datos |
| `ANY` | **Solo escrituras**: basta con que se registre un *hint* |
| `SERIAL`, `LOCAL_SERIAL` | Para transacciones ligeras |

`QUORUM` no es "el 51 %": es `floor(RF/2) + 1`. Con RF = 3 son 2 réplicas, con
RF = 5 son 3. Y `ANY` **no garantiza que ninguna réplica tenga el dato**: se
satisface con un *hint* en el coordinador.

## La regla que lo explica todo: R + W > N

- **N** = factor de replicación
- **W** = réplicas que confirman la escritura
- **R** = réplicas que responden a la lectura

Si **R + W > N**, la lectura y la escritura comparten al menos una réplica, así
que la lectura ve necesariamente la última escritura confirmada: **consistencia
fuerte**.

Si R + W ≤ N, se puede leer un dato obsoleto.

Con RF = 3:

| Escritura | Lectura | R + W | ¿Consistencia fuerte? |
|---|---|---|---|
| `ONE` (1) | `ONE` (1) | 2 | No |
| `ONE` (1) | `ALL` (3) | 4 | Sí |
| `QUORUM` (2) | `QUORUM` (2) | 4 | **Sí**, y tolera un nodo caído |
| `ALL` (3) | `ONE` (1) | 4 | Sí, pero no tolera ninguna caída |

- `QUORUM` / `QUORUM` es el punto habitual: consistencia fuerte **y** tolerancia a fallos

## Hinted handoff y read repair

- **Hinted handoff**: si una réplica está caída, el coordinador guarda un *hint*
  con la escritura pendiente y la reenvía cuando el nodo vuelve
  - Si el nodo lleva caído más de tres horas, se deja de guardar: se asume un
    problema mayor y se resolverá con una reparación
- **Read repair**: al leer, si el coordinador detecta que las réplicas discrepan,
  propaga el valor más reciente

El parámetro `read_repair_chance`, que fijaba una probabilidad de lanzar la
comprobación, **fue eliminado en Cassandra 4.0**. Hoy el read repair es
**bloqueante** cuando la consistencia lo exige, y se controla con la opción de
tabla `read_repair = 'BLOCKING' | 'NONE'`.

## Cassandra en PACELC

- **PA/EL**: ante partición sigue disponible, y en operación normal prioriza latencia
- Pero con `QUORUM` en lectura y escritura se comporta como **PC/EC**

Es el único sistema del curso donde **la decisión se toma por consulta**. La
misma tabla puede leerse con `ONE` para un contador y con `QUORUM` para un dato
que no admite estar desactualizado.

# 4 · Ruta de escritura

## Los tres pasos

1. **Commitlog**: se escribe en disco, en modo *append*. Es lo que garantiza la durabilidad
2. **Memtable**: se escribe en memoria, ordenado por clave
3. Cuando la memtable se llena, **flush** a una **SSTable** en disco

La escritura se confirma **en cuanto está en el commitlog y en la memtable**. No
espera al disco de datos: de ahí que Cassandra sea tan rápida escribiendo.

## SSTable

- **S**orted **S**tring **T**able: fichero **inmutable** y ordenado por clave
- No se modifica nunca. Una actualización es **una escritura nueva** en otra SSTable, con marca de tiempo posterior
- Un borrado es también una escritura: un **tombstone**

**Consecuencias:**

- Escribir es siempre secuencial, nunca hay que buscar y sobrescribir
- El mismo dato puede estar en varias SSTables, con versiones distintas
- Leer exige **fusionar** lo que digan todas ellas, y por eso hay compactación

## Flush y compactación

- **Flush**: la memtable se vuelca a una SSTable nueva y el segmento
  correspondiente del commitlog se puede descartar
- **Compactación**: varias SSTables se fusionan en una, conservando la versión
  más reciente de cada celda y descartando los tombstones vencidos

| Estrategia | Para qué |
|---|---|
| `UnifiedCompactionStrategy` (UCS) | La de Cassandra 5.0: sustituye y unifica las anteriores |
| `SizeTieredCompactionStrategy` | Escritura intensiva |
| `LeveledCompactionStrategy` | Lectura intensiva |
| `TimeWindowCompactionStrategy` | Series temporales con TTL |

- Sin compactación, cada lectura tendría que consultar cada vez más ficheros

# 5 · Ruta de lectura

## Fusionar lo que digan todas las fuentes

## Las piezas, y para qué está cada una

- **Bloom filter**: estructura probabilística que dice si una clave **puede
  estar** en una SSTable
  - Da falsos positivos, **nunca falsos negativos**. Un negativo permite
    descartar la SSTable **sin tocar el disco**
  - El porcentaje de falsos positivos es configurable: menos falsos positivos, más memoria
- **Key cache**: guarda la posición de las claves consultadas, para no volver a
  buscar en el índice de particiones
- **Row cache**: guarda el resultado completo de la consulta, y evita la fusión.
  **Está desactivado por defecto**
- **Partition summary** (en memoria) e **índice de particiones** (en disco):
  localizan la posición exacta dentro de la SSTable

Las dos cachés se persisten periódicamente, así que al reiniciar un nodo se
recuperan sin tener que calentarse de cero.

# 6 · CQL

## Keyspace

``` sql
CREATE KEYSPACE envivo
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'DC1': 3
};

USE envivo;
DESCRIBE KEYSPACES;
```

- El **keyspace** es el contenedor de tablas, y donde se declara la replicación
- Con `SimpleStrategy` se usaría `{'class': 'SimpleStrategy', 'replication_factor': 1}`, solo en desarrollo

## Tabla

``` sql
CREATE TABLE asistentes (
    id      uuid PRIMARY KEY,
    nombre  text,
    email   text,
    alta    timestamp
);

INSERT INTO asistentes (id, nombre, email, alta)
VALUES (uuid(), 'Ana Ruiz', 'ana@ejemplo.com', toTimestamp(now()));

SELECT * FROM asistentes;
```

| Tipo | |
|---|---|
`text`, `varchar` | Cadena (`varchar` es un alias heredado)
`int`, `bigint`, `float`, `double`, `decimal` | Numéricos
`boolean`, `blob` | Booleano, binario
`uuid`, `timeuuid` | Identificadores. `timeuuid` incluye el instante
`timestamp`, `date`, `time`, `duration` | Temporales
`inet` | Dirección IP
`vector<float, n>` | Vector de *embeddings* (Cassandra 5.0)

## La consulta que no funciona

``` sql
SELECT * FROM asistentes WHERE nombre = 'Ana Ruiz';
```

```
InvalidRequest: Cannot execute this query as it might involve data
filtering and thus may have unpredictable performance. If you want to
execute this query despite the performance unpredictability, use
ALLOW FILTERING
```

Cassandra **se niega**, y el mensaje explica por qué: no sabe en qué nodo está
"Ana Ruiz", porque el dato se localiza por el token de la clave de partición.
Responder exigiría preguntar a **todos** los nodos.

No es una limitación que haya que sortear: es el diseño avisando de que la tabla
no responde a esa pregunta.

## Tres formas de que funcione, de mejor a peor

**1. Otra tabla, con esa clave de partición** — lo correcto

``` sql
CREATE TABLE asistentes_por_email (
    email text PRIMARY KEY,
    id uuid, nombre text
);
```

**2. Índice adjunto al almacenamiento (SAI)** — aceptable con moderación

``` sql
CREATE INDEX ON asistentes(nombre) USING 'sai';
```

**3. `ALLOW FILTERING`** — nunca en producción

``` sql
SELECT * FROM asistentes WHERE nombre = 'Ana Ruiz' ALLOW FILTERING;
```

- Recorre todas las particiones de todos los nodos. Funciona con 100 filas y
  tumba el clúster con 100 millones

## Clave primaria: partición y agrupación

``` sql
CREATE TABLE mensajes_por_conversacion (
    conversacion uuid,
    fecha        timestamp,
    emisor       text,
    texto        text,
    PRIMARY KEY ((conversacion), fecha)
) WITH CLUSTERING ORDER BY (fecha DESC);
```

- **Clave de partición** `(conversacion)`: decide **en qué nodo** vive el dato
- **Columnas de agrupación** `fecha`: deciden **el orden dentro** de la partición
- `CLUSTERING ORDER BY (fecha DESC)` guarda ya ordenado de más reciente a más antiguo

``` sql
-- Los 20 últimos mensajes: sin ordenar nada, ya vienen así
SELECT * FROM mensajes_por_conversacion
WHERE conversacion = ? LIMIT 20;
```

## Qué se puede filtrar y qué no

Sobre la tabla anterior:

| Consulta | ¿Funciona? |
|---|---|
| `WHERE conversacion = ?` | Sí: la clave de partición completa |
| `WHERE conversacion = ? AND fecha > ?` | Sí: partición + rango en la agrupación |
| `WHERE fecha > ?` | **No**: falta la clave de partición |
| `ORDER BY fecha ASC` con partición fijada | Sí: invierte el orden guardado |
| `ORDER BY emisor` | **No**: no es columna de agrupación |

La regla: **hay que dar la clave de partición completa**, y sobre las columnas
de agrupación se puede filtrar por igualdad de izquierda a derecha, con un rango
solo en la última que se use.

## Colecciones y tipos propios

``` sql
ALTER TABLE asistentes ADD intereses set<text>;
ALTER TABLE asistentes ADD telefonos list<text>;
ALTER TABLE asistentes ADD preferencias map<text, int>;

-- Añadir un interés sin reescribir el conjunto
UPDATE asistentes SET intereses = intereses + {'rock'} WHERE id = ?;
```

``` sql
CREATE TYPE direccion (calle text, ciudad text, cp text);
ALTER TABLE asistentes ADD domicilio frozen<direccion>;
```

`set` es preferible a `list`: en una lista, insertar o borrar por posición
obliga a **leer antes de escribir**, lo que rompe el modelo de escritura de
Cassandra y crea tombstones. Y las colecciones no deben crecer sin límite:
tienen que caber en una celda.

## Insertar es actualizar

``` sql
INSERT INTO asistentes (id, nombre) VALUES (11111111-1111-1111-1111-111111111111, 'Ana');
INSERT INTO asistentes (id, nombre) VALUES (11111111-1111-1111-1111-111111111111, 'Ana2');
-- No hay error: la segunda sobrescribe. Es un upsert
```

Para que **no** sobrescriba, transacción ligera:

``` sql
INSERT INTO asistentes (id, nombre) VALUES (?, ?) IF NOT EXISTS;
UPDATE asistentes SET email = ? WHERE id = ? IF email = ?;
```

`IF NOT EXISTS` es una **transacción ligera**, y usa **Paxos**: cuatro viajes
entre nodos en lugar de uno. Es del orden de **20 veces más lenta**. Vale para
un registro de usuario; no para el camino crítico de escritura.

## Contadores

``` sql
CREATE TABLE visitas (
    perfil uuid PRIMARY KEY,
    total  counter
);

UPDATE visitas SET total = total + 1 WHERE perfil = ?;
```

Una tabla con una columna `counter` **no puede tener columnas normales**: el
mecanismo de actualización es distinto.

Y un incremento **no es idempotente**: si el cliente reintenta por un timeout
sin saber si llegó, puede contar dos veces. Los contadores de Cassandra son
aproximados por diseño.

## TTL

``` sql
INSERT INTO sesiones (token, usuario) VALUES (?, ?) USING TTL 2592000;
UPDATE sesiones USING TTL 60 SET usuario = ? WHERE token = ?;

SELECT token, TTL(usuario) FROM sesiones WHERE token = ?;
```

- El TTL se fija **por celda**, no por fila
- Al vencer, la celda no desaparece: se convierte en un **tombstone**

## `BATCH` no es una transacción

``` sql
BEGIN BATCH
    INSERT INTO eventos_por_recinto (...) VALUES (...);
    INSERT INTO eventos_por_fecha   (...) VALUES (...);
APPLY BATCH;
```

`BATCH` **no da aislamiento ni se puede deshacer**. Solo garantiza que todas las
operaciones se acaben aplicando, y solo es atómico dentro de **una misma
partición**.

Su uso correcto es exactamente este: escribir el mismo dato en las **varias
tablas** que el modelado por consultas obliga a mantener. Usarlo para agrupar
escrituras de particiones distintas **empeora** el rendimiento, porque obliga al
coordinador a esperar a todos los nodos implicados.

## Índices adjuntos y búsqueda vectorial

``` sql
-- SAI: índice secundario de Cassandra 5.0
CREATE INDEX ON eventos(genero) USING 'sai';
SELECT * FROM eventos WHERE genero = 'rock';
```

``` sql
-- Búsqueda por similitud, también en Cassandra 5.0
CREATE TABLE artistas (
    id uuid PRIMARY KEY,
    nombre text,
    embedding vector<float, 384>
);
CREATE INDEX ON artistas(embedding) USING 'sai'
  WITH OPTIONS = {'similarity_function': 'cosine'};

SELECT nombre FROM artistas
ORDER BY embedding ANN OF [0.1, 0.2, ...] LIMIT 5;
```

- **SAI** sustituye a los índices secundarios antiguos y a SASI, y es mucho más usable
- Sigue teniendo un límite: un índice sobre una columna de cardinalidad muy alta
  obliga a consultar todos los nodos

La búsqueda ANN funciona, pero Cassandra 5.0 devuelve un aviso al usarla:

```
SAI ANN indexes on vector columns are experimental and are not
recommended for production use.
```

Conviene contarlo: la funcionalidad existe y es reciente, pero para un caso real
hoy encaja mejor una base vectorial o un índice más maduro.

# 7 · Modelado dirigido por consultas

## El método

En el relacional se modelan las **entidades** y después se consultan como haga
falta. En Cassandra se enumeran las **consultas** y se crea **una tabla por
consulta**.

1. Enumerar las consultas de la aplicación
2. Por cada una, elegir la clave de partición que la responde
3. Elegir las columnas de agrupación que dan el orden
4. Aceptar que el mismo dato se escriba varias veces

## Un caso

Tres consultas de la plataforma:

1. Datos de un evento por su identificador
2. Eventos de un recinto, ordenados por fecha
3. Últimos 20 mensajes de una conversación

``` sql
CREATE TABLE eventos_por_id (
    id uuid PRIMARY KEY, titulo text, recinto text, fecha timestamp);

CREATE TABLE eventos_por_recinto (
    recinto text, fecha timestamp, id uuid, titulo text,
    PRIMARY KEY ((recinto), fecha)
) WITH CLUSTERING ORDER BY (fecha DESC);

CREATE TABLE mensajes_por_conversacion (
    conversacion uuid, fecha timestamp, emisor text, texto text,
    PRIMARY KEY ((conversacion), fecha)
) WITH CLUSTERING ORDER BY (fecha DESC);
```

- **Tres consultas, tres tablas.** El evento se guarda dos veces
- La coherencia entre las dos tablas es **responsabilidad de la aplicación**

## Particiones calientes

Si la clave de partición de los asistentes fuera `pais`:

- Todos los usuarios de España caerían en **una sola partición**, en un solo nodo
- Ese nodo recibiría toda la carga; los demás, nada
- Y la partición crecería sin límite

Una partición debe tener un tamaño **acotado y conocido**. La recomendación
práctica es no pasar de unos 100 MB ni de unos cientos de miles de filas.

**La solución: repartir la clave.**

``` sql
PRIMARY KEY ((pais, cubo), id)     -- cubo = hash(id) % 32
```

- Se cambia una partición gigante por 32 manejables
- El precio es que consultar "todos los de España" ahora exige 32 consultas

# 8 · Tombstones y compactación

## Borrar es escribir

``` sql
DELETE FROM asistentes WHERE id = ?;
```

- No se borra nada del disco: se escribe un **tombstone**, una marca de borrado
  con su instante
- Es obligado por la arquitectura: las SSTables son inmutables, y el borrado
  tiene que propagarse a réplicas que quizá estén caídas

## `gc_grace_seconds`

- El tombstone se conserva **10 días por defecto** (`gc_grace_seconds`), y solo
  entonces la compactación puede eliminarlo
- Ese plazo existe para que una réplica caída, al volver, **se entere del borrado**

Si un nodo lleva caído más de `gc_grace_seconds` y se reincorpora sin reparar,
puede **resucitar datos borrados**: su copia sigue teniendo el dato y ya no
queda tombstone que lo contradiga.

## Por qué los tombstones tumban clústeres

Una lectura de rango sobre una partición tiene que **leer y descartar todos los
tombstones** del rango antes de devolver las filas vivas.

- Una partición de la que se ha borrado mucho puede tener millones de tombstones
- La consulta lee millones de celdas para devolver diez
- Cassandra avisa a partir de 1.000 tombstones y **aborta** la consulta a partir de 100.000

**Patrones que los generan sin que se note:**

- Colas implementadas como tabla: insertar y borrar cada elemento
- Insertar `null` en una columna, que **escribe un tombstone**
- Colecciones actualizadas por completo en lugar de por elemento

# 9 · Operación del clúster

## `nodetool`

``` bash
nodetool status          # estado de cada nodo, con su porcentaje del anillo
nodetool info            # memoria, cachés, tamaño de datos
nodetool ring            # los rangos de token en detalle
nodetool flush            # fuerza el volcado de las memtables
nodetool compact          # fuerza una compactación
nodetool repair           # reparación anti-entropía
nodetool tpstats          # colas de trabajo, para detectar saturación
nodetool tablestats       # por tabla: tombstones, tamaño de partición, latencias
```

En `nodetool status`, la primera columna dice el estado: `UN` es *Up Normal*, y
es lo que se quiere ver en todas las filas.

## Reparación

- `nodetool repair` compara las réplicas usando **árboles de Merkle** y propaga
  las diferencias
- Es el mecanismo que garantiza que las réplicas converjan aunque haya habido
  caídas largas
- **Hay que ejecutarlo periódicamente**, con un intervalo menor que
  `gc_grace_seconds`, o los borrados pueden resucitar

Los tres mecanismos de convergencia, de más barato a más caro: **hinted
handoff** (durante la caída), **read repair** (al leer) y **repair** (periódico
y completo).

# 10 · Comparativa y cierre

## Los cuatro sistemas del curso

| | MongoDB | Redis | Neo4j | Cassandra |
|---|---|---|---|---|
| Modelo | Documentos | Clave-valor | Grafo | Columnas anchas |
| Consultas ad-hoc | Sí | No | Sí | **No** |
| Joins | `$lookup` | No | Nativo | No |
| Agregación | Pipeline | Limitada | Sí | Muy limitada |
| Transacciones | ACID multidocumento | Sin rollback | ACID | Ligeras (Paxos) |
| Consistencia | Configurable | Eventual | Fuerte | **Por consulta** |
| Escalado | Particiones | Clúster | Réplicas de lectura | **Lineal, sin maestro** |
| PACELC | PC/EC | PA/EL | PC/EC | PA/EL o PC/EC |
| Va bien para | Entidades con estructura variable | Caché, colas, contadores | Relaciones y caminos | Escritura masiva y alta disponibilidad |

## Cerrando el curso

En la primera sesión respondiste al ejercicio **T1-POLY-08**: qué base de datos
para cada parte de la plataforma.

Recupéralo y contrástalo. La pregunta no era cuál es mejor, sino **qué modelo de
datos se ajusta a cada problema, qué garantías hacen falta de verdad y qué
cuesta cada elección**.

Eso es lo que se llevaba de esta asignatura.

# 11 · Ejercicios propuestos

## Keyspace y CQL

**T6-KS-01.** Escriba el CQL que crea un keyspace con `SimpleStrategy` y
factor 1, y otro con `NetworkTopologyStrategy` y 3 réplicas en `DC1`, y el que
los lista. ¿Cuál usaría en producción y por qué? ¿Qué le dice Cassandra 5 sobre
`SimpleStrategy`?

**T6-CQL-03.** Considere `SELECT * FROM asistentes WHERE nombre = 'Ana'`.
Prediga el error que devuelve Cassandra y explique por qué falla. Proponga
**tres** formas distintas de hacer que funcione y ordénelas de mejor a peor para
producción, justificando el orden.

## Clave primaria

**T6-PK-04.** Diseñe la tabla que devuelva los mensajes de una conversación,
del más reciente al más antiguo, **sin ordenar en el cliente**. Escriba cinco
`INSERT` de ejemplo y la consulta que lo comprueba. Señale qué parte de la clave
es de partición y qué parte de agrupación, y qué hace cada una.

**T6-PK-05.** Sobre esa tabla, considere: (a) `WHERE conversacion = ? AND
fecha > ?`; (b) `WHERE fecha > ?`; (c) `ORDER BY emisor`. Diga cuáles funcionan
y cuáles no, y explique cada resultado.

## Modelado

**T6-MOD-06.** Dadas tres consultas de la plataforma —evento por identificador,
eventos de un recinto ordenados por fecha, y últimos 20 mensajes de una
conversación— diseñe las tablas necesarias. ¿Cuántas salen? ¿Qué datos se
repiten y qué problema trae esa repetición?

**T6-MOD-07.** Si la clave de partición de los asistentes fuera `pais`, estime
el tamaño de la partición de España con 20 millones de usuarios. Explique qué le
pasa a ese nodo y proponga una clave compuesta que reparta la carga.

## Tipos, contadores y TTL

**T6-TYP-08.** Escriba el CQL que añade `intereses set<text>`,
`telefonos list<text>` y un tipo propio `direccion`, y el que añade un interés
sin reescribir el conjunto completo. Explique por qué `list` es peor que `set`
en Cassandra.

**T6-LWT-09.** ¿Qué ocurre al insertar dos veces una fila con la misma clave
primaria? Escriba la variante con `IF NOT EXISTS` y explique qué es una
transacción ligera, qué protocolo usa y qué cuesta en latencia.

**T6-TOMB-12.** Explique por qué borrar una fila no libera espacio. Siga la
transcripción de `nodetool flush`, la inspección de las SSTables y
`nodetool compact`, y diga qué ocurre en cada paso. Explique qué es
`gc_grace_seconds` y por qué una lectura de rango sobre una partición con
muchos tombstones puede tumbar un nodo.

## Taller: romper el clúster

**T6-CONS-14.** Sobre un clúster de **tres nodos con factor de replicación 3**:

a) Se escribe con `CONSISTENCY ALL` y se detiene un nodo: falla
b) Se baja a `QUORUM`: funciona
c) Se baja a `ONE` y se escribe con el nodo aún caído. Vuelve, se **detienen los
   otros dos** y se lee con `CONSISTENCY ONE`: sale el dato antiguo
d) Con los tres vivos, se lee con `QUORUM`: sale el nuevo

**Rellene la tabla de niveles indicando en qué combinaciones se cumple
R + W > N**, y explique en cinco líneas por qué (c) devolvió un dato obsoleto.

## Taller: escritura y operación

**T6-WP-13.** Se insertan datos, **no** se ejecuta flush, y el nodo se detiene
por completo y se vuelve a arrancar: ¿se han perdido? Explique qué componente lo
ha evitado, y qué cambia en `data/` al ejecutar después `nodetool flush`.

**T6-OPS-15.** Lea la salida de `nodetool status` y los rangos de token. Diga
qué cambia en esa salida cuando cae un nodo, y explique qué compara
`nodetool repair`. ¿Qué era `read_repair_chance` y por qué ya no existe?

## Cierre

**T6-CAP-16.** Cassandra es AP y MongoDB es CP por defecto. Para dos
funcionalidades de la plataforma —el contador de asistentes interesados en un
evento, y el cobro de una entrada— elija base de datos y nivel de consistencia,
y justifíquelo. Máximo 10 líneas.

## El mapa del curso, catorce sesiones después

**T6-MAPA-17.** Recupere la respuesta que dio en la **sesión 1** al ejercicio
T1-POLY-08: qué base de datos elegía para la ficha de usuario, los informes de
dirección, la caché de disponibilidad, la reserva temporal, la cola de atención
y la recomendación de eventos.

Vuelva a responder ahora, sin mirarla, y después compare las dos.

- ¿En cuántas ha cambiado de opinión?
- De las que ha cambiado, ¿cuál cambió por una razón que **no conocía** en
  septiembre? Nómbrela.
- ¿Hay alguna funcionalidad para la que hoy elegiría **la misma** base de datos
  pero por un motivo distinto?

No hay respuesta correcta que corregir. Lo que se valora es la comparación: es
el único ejercicio del curso que mide lo que se ha aprendido en lugar de lo que
se sabe.

## Cómo trabajar los ejercicios

**Este tema es teórico: no hay nada que levantar.** Ni Docker, ni clúster, ni
comandos que ejecutar.

Lo que hay son **transcripciones reales**: las salidas de `cqlsh` y `nodetool`
de las soluciones se obtuvieron sobre un clúster de Cassandra 5.0 de tres nodos
en `DC1`, con 16 *tokens* cada uno y factor de replicación 3. Los mensajes de
error son literales.

El ejercicio es **predecir** qué sale y por qué, y contrastar después con la
transcripción. Leerla primero lo convierte en un texto de lectura.

- Enunciados completos, con solución y rúbrica, en `ejercicios.qmd`
