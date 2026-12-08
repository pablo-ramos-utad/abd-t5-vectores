## Índice

1. Tipos de datos
2. Por qué se impuso el modelo relacional
3. El desajuste con la orientación a objetos
4. **El origen del NoSQL: el problema de los clústeres**
5. **Dónde estamos en 2026**
6. **Distribución y consistencia: CAP, BASE y PACELC**
7. Qué es NoSQL: el modelo agregado
8. Persistencia políglota
9. Clasificación
10. Ejercicios propuestos

# 1 · Tipos de datos

## Tipos de datos

- **No estructurados**
  - Documentos de lenguaje natural, audio, vídeo
  - Hacen falta procesos de extracción para acceder a la información: minería de datos, aprendizaje automático
- **Semi-estructurados**
  - Páginas web, XML, JSON
  - Traen su propia estructura, pero no un esquema impuesto desde fuera
- **Estructurados**
  - La información es accesible de forma directa mediante un lenguaje de consulta

Conviene fijar aquí que "estructurado" no significa "relacional". Un documento
JSON está estructurado; lo que no tiene es un esquema declarado de antemano y
verificado por el gestor. La distinción esquema-al-escribir frente a
esquema-al-leer aparecerá en el tema 2.

# 2 · Por qué se impuso el modelo relacional

## Persistencia y concurrencia

- **Persistencia**
  - El almacenamiento en disco es lento y el acceso por bloques no encaja con la estructura de los datos de una aplicación
  - El gestor se encarga de la representación en disco, los índices y la caché
- **Concurrencia**
  - Muchos clientes leyendo y escribiendo a la vez sobre los mismos datos
  - El gestor coordina el acceso: bloqueos, control de versiones, aislamiento

## Transacciones: ACID

| Propiedad | Qué garantiza |
|---|---|
| **A**tomicidad | La transacción se aplica entera o no se aplica |
| **C**onsistencia | Se respetan las restricciones de integridad declaradas |
| **A**islamiento | Una transacción no ve los estados intermedios de otra |
| **D**urabilidad | Lo confirmado sobrevive a una caída |

- Es la aportación que más trabajo ahorra al programador: sin ella, cada aplicación tendría que reimplementar el control de concurrencia

## Integración de aplicaciones

- Durante décadas, la base de datos fue **el punto de integración** entre aplicaciones
  - Varias aplicaciones distintas contra el mismo esquema
  - El esquema como contrato compartido y el SQL como lenguaje común
- Esto explica buena parte de la rigidez: el esquema no es de una aplicación, es de todas

Este punto es el que suele faltar en los relatos sobre NoSQL. El esquema
rígido no era un defecto de diseño: era el mecanismo de integración. Cuando la
integración se desplaza a las API (servicios web), la base de datos deja de
ser un contrato compartido y cada servicio puede tener la suya. Es el
prerrequisito conceptual de la persistencia políglota.

# 3 · El desajuste con la orientación a objetos

## Impedance mismatch

- El modelo de objetos y el modelo relacional no encajan
  - Un objeto agrega otros objetos, listas y mapas; una tabla es plana
  - Encapsulación frente a columnas públicas
  - Herencia y polimorfismo no existen en el modelo relacional
- Un objeto de dominio se reparte en varias tablas y hay que recomponerlo en cada lectura

## La capa intermedia: el ORM

- **Solución:** una capa que traduce entre objetos y tablas
- **Consecuencia:** se sigue pagando el desajuste, solo que ahora lo paga el ORM
  - Consultas generadas difíciles de optimizar
  - El problema de las N+1 consultas
  - El esquema de la base de datos acaba dictado por el mapeo

Fue un parche eficaz, no una solución: el desajuste no desaparece, se traslada.

# 4 · El origen del NoSQL: el problema de los clústeres

## Lo que cambió a finales de los 2000

- Internet convierte en valiosa toda la información recopilable
- El volumen de datos crece más deprisa que la capacidad de una máquina
- Dos formas de crecer:

| | Escalado **vertical** | Escalado **horizontal** |
|---|---|---|
| Cómo | Una máquina mayor | Muchas máquinas estándar |
| Coste | Crece más que linealmente | Crece linealmente |
| Tolerancia a fallos | La máquina es un punto único | Redundancia natural |
| Techo | El del mayor servidor disponible | Se añaden nodos |

## El problema de entonces

- Los gestores relacionales de la época **estaban diseñados para una sola máquina**
- Las opciones disponibles eran caras o incompletas:
  - **Escalado vertical**: funciona, pero el coste crece muy por encima de la capacidad
  - **Oracle RAC, SQL Server en clúster**: virtualizan un clúster como una máquina, con licencias caras y almacenamiento compartido
  - **Sharding manual**: reparte los datos entre bases de datos independientes, y con ello se pierden las transacciones y las consultas entre particiones

## Y de ahí salió el NoSQL

- Las empresas que primero tuvieron el problema (Google, Amazon, Facebook) construyeron sus propios sistemas
- **Renunciaron a parte del modelo relacional** para poder distribuir:
  - sin esquema rígido
  - sin *joins*
  - sin transacciones entre nodos
- Bigtable (2006) y Dynamo (2007) son los dos artículos que abren la puerta

## La idea que hay que retener
El NoSQL no nace de que el modelo relacional fuese malo, sino de que **los
gestores relacionales de entonces no sabían repartirse entre máquinas**, y
alguien necesitaba hacerlo a una escala que no tenía precedentes.

# 5 · Dónde estamos en 2026

## El argumento anterior ya no se sostiene igual

- Hoy **sí** existen sistemas relacionales que escalan horizontalmente:

| Sistema | Cómo reparte |
|---|---|
| Amazon Aurora | Almacenamiento distribuido, cómputo separado |
| Vitess (MySQL) | Sharding transparente, el que usa YouTube |
| Citus (PostgreSQL) | Tablas distribuidas por clave |
| CockroachDB, TiDB, YugabyteDB | SQL distribuido con transacciones serializables |
| Google Spanner | Transacciones globales con reloj sincronizado |

- Se les llama **NewSQL** o *distributed SQL*: SQL y transacciones, sobre un clúster

## Y la frontera se ha movido en las dos direcciones

- Los sistemas NoSQL han recuperado garantías que habían cedido:
  - **MongoDB**: transacciones ACID multidocumento desde la 4.0, y en colecciones distribuidas desde la 4.2
  - **Neo4j**: ACID desde siempre
  - **Cassandra**: la 5.0 añade índices adjuntos al almacenamiento y búsqueda vectorial; hay trabajo en curso para transacciones generales
- Los sistemas relacionales han absorbido lo que hacía falta:
  - Tipos `JSON`/`JSONB` con índices, en PostgreSQL y MySQL

## Entonces, ¿por qué estudiar NoSQL?

Porque la pregunta ya no es *"¿relacional o no relacional?"* sino:

1. **Qué modelo de datos** se ajusta al problema: documento, clave-valor, grafo, columnas, vectores
2. **Qué garantías** se necesitan de verdad, y cuáles se pueden ceder
3. **Qué coste** tiene cada elección en latencia, operación y complejidad

Una afirmación que conviene desterrar: *"las bases de datos relacionales no
escalan"*. Fue cierta para los gestores de 2008 y es falsa en 2026. Lo que
sigue siendo cierto es que **escalar SQL en clúster tiene un coste concreto**
en complejidad y latencia, y que a veces otro modelo de datos encaja mejor.

# 6 · Distribución y consistencia

## El problema: la red falla

En un sistema de una sola máquina, esto no existe. En cuanto hay dos nodos:

- Los mensajes se pierden, se retrasan o llegan desordenados
- Un nodo no puede distinguir *"el otro se ha caído"* de *"no me llega su respuesta"*
- Mientras no se sabe, hay que decidir qué hacer con las peticiones que llegan

## El teorema CAP

Formulado por Eric Brewer (2000) y demostrado por Gilbert y Lynch (2002).

| | |
|---|---|
| **C**onsistencia | Toda lectura devuelve la última escritura confirmada |
| **A**vailability (disponibilidad) | Toda petición recibe respuesta |
| **P**artition tolerance | El sistema sigue funcionando aunque la red se parta |

## No es "elige dos de tres"
En un sistema distribuido **la partición no es opcional**: la red se va a
partir. Lo que el teorema dice es que **cuando ocurre una partición**, hay que
elegir entre responder con datos posiblemente desactualizados (**AP**) o
negarse a responder (**CP**).

## Las dos respuestas posibles ante una partición

### CP — prioriza consistencia

El nodo que no está seguro de tener el dato actual **rechaza la petición**.

- Nunca se lee un dato obsoleto
- Hay indisponibilidad durante la partición
- *Cuando el dato incorrecto es inaceptable*: saldos, inventario, reservas
### AP — prioriza disponibilidad

El nodo **responde con lo que tiene**, aunque pueda estar desactualizado.

- Siempre hay respuesta
- Se puede leer un dato viejo
- *Cuando el servicio caído es inaceptable*: catálogos, contadores, timelines

## ACID frente a BASE

### ACID

- Atomicidad, Consistencia, Aislamiento, Durabilidad
- El sistema no se deja ver en un estado intermedio
- Coordinación entre nodos en cada escritura
### BASE

- **B**asically **A**vailable: responde siempre
- **S**oft state: el estado puede cambiar sin escrituras nuevas, al propagarse
- **E**ventually consistent: si dejan de llegar escrituras, todas las réplicas convergen

- "Eventualmente" no dice **cuándo**. Es la pregunta que hay que hacerle a cada sistema

## Consistencia eventual: qué puede verse

- **Lecturas obsoletas**: se lee un valor anterior al que ya se confirmó
- **Lecturas no monótonas**: se lee un valor nuevo y después uno viejo
- **Escrituras concurrentes en conflicto**: dos réplicas reciben valores distintos para la misma clave

Cómo se resuelve el conflicto:

- **El último gana** (*last-write-wins*): sencillo y **depende del reloj**, así que un reloj mal sincronizado descarta la escritura correcta
- **Vectores de versión**: se detecta el conflicto y se delega en la aplicación
- **Tipos convergentes** (CRDT): se diseña el dato para que la fusión no tenga ambigüedad

## PACELC: lo que CAP se deja fuera

CAP solo dice qué pasa **durante una partición**, que es lo raro.
Daniel Abadi (2012) añade la pregunta que importa el resto del tiempo:

> Si hay **P**artición, elige entre **A** y **C**.
> **E**n caso contrario (*else*), elige entre **L**atencia y **C**onsistencia.

- Esperar la confirmación de más réplicas da más consistencia y **más latencia**
- Responder desde una sola réplica es rápido y puede devolver un dato viejo

## Clasificación de los sistemas del curso

| Sistema | PACELC | Comentario |
|---|---|---|
| MongoDB (conjunto de réplicas) | **PC/EC** | Con `majority` espera al primario y a la mayoría |
| Cassandra | **PA/EL** | Consistencia ajustable por consulta |
| Redis (replicación asíncrona) | **PA/EL** | Rápido; una caída del primario puede perder escrituras |
| Neo4j | **PC/EC** | ACID |
| DynamoDB | **PA/EL** | Con lectura fuertemente consistente pasa a PC/EC |
| PostgreSQL con réplica síncrona | **PC/EC** | La consistencia se paga en latencia |

La misma base de datos puede estar en dos casillas según cómo se configure. En
Cassandra la decisión de consistencia se toma **por consulta**, no por
producto: es lo que se ve en el tema 6, con la matriz R + W > N.

# 7 · Qué es NoSQL

## NoSQL, *Not only SQL*, NoREL

- Familia de gestores que **renuncian a parte del modelo relacional** para ganar otra cosa
- Lo que se deja atrás, según el sistema:
  - El modelado en tablas de anchura fija
  - El mismo esquema para todos los elementos de una entidad
  - Las relaciones gestionadas por el gestor y los *joins*
  - Las transacciones que abarcan varios nodos

No es una categoría homogénea. Una base de datos de grafos y una clave-valor
tienen menos en común entre sí que cualquiera de las dos con PostgreSQL.
El nombre solo dice lo que **no** son.

## El modelo agregado

- Un **agregado** es un conjunto de datos que se trata como una unidad
  - Se lee, se escribe y se replica junto
  - Es la unidad de atomicidad en la mayoría de sistemas NoSQL

``` js
{
  _id: "u-1042",
  nombre: "Ana Ruiz",
  direcciones: [
    { tipo: "envío",       calle: "Gran Vía 3",  ciudad: "Madrid" },
    { tipo: "facturación", calle: "Serrano 21",  ciudad: "Madrid" }
  ],
  pedidos: [ { ref: "P-88", total: 42.50 } ]
}
```

- Una lectura devuelve el objeto completo: no hay que recomponerlo

## El precio del agregado

- Es una decisión de diseño **a favor de unas consultas y en contra de otras**
- Va bien cuando se accede a los datos por la misma unidad con la que se agrupan
- Va mal en cuanto hace falta atravesar el agregado

Con los pedidos embebidos dentro del cliente, *"¿cuántas unidades del producto
X se han vendido este mes?"* obliga a recorrer todos los clientes. La
alternativa relacional lo resuelve con un índice.

- Este es exactamente el tipo de decisión que hay que justificar en el proyecto

# 8 · Persistencia políglota

## Cada problema con su base de datos

En lugar de una base de datos para toda la aplicación, **una por necesidad**:

| Necesidad | Modelo adecuado |
|---|---|
| Ficha de usuario con estructura variable | Documentos |
| Sesiones, caché, contadores, colas | Clave-valor |
| Recomendaciones, caminos, grados de separación | Grafos |
| Series temporales y escrituras masivas | Columnas |
| Búsqueda por significado | Vectorial |
| Cuadros de mando y agregaciones analíticas | Columnar analítico |

- El coste es real: más sistemas que operar, y **la coherencia entre ellos pasa a ser tu problema**

# 9 · Clasificación

## Familias: las cuatro del curso

| Familia | Unidad de datos | Ejemplos vigentes |
|---|---|---|
| Documentos | Documento JSON/BSON | MongoDB, CouchDB, Firestore |
| Clave-valor | Par clave-valor | Redis, Valkey, Memcached, DynamoDB |
| Columnas anchas | Fila con columnas dinámicas | Cassandra, ScyllaDB, HBase, Bigtable |
| Grafos | Nodos y relaciones | Neo4j, Memgraph, Neptune |
| **Vectoriales** | Vector de embeddings | Chroma, Qdrant, Milvus, pgvector |

## Familias: las que no da el curso

| Familia | Unidad de datos | Ejemplos vigentes |
|---|---|---|
| **Columnar analítico** | Columna comprimida | ClickHouse, DuckDB, BigQuery |
| Búsqueda | Documento indexado | Elasticsearch, OpenSearch |
| Series temporales | Punto con marca de tiempo | InfluxDB, TimescaleDB |
| **SQL distribuido** | Tabla distribuida | CockroachDB, TiDB, Spanner |
| Multimodelo | Varias de las anteriores | ArangoDB, Couchbase, Azure Cosmos DB |

- Conviene saber que existen: aparecen en cuanto se sale del temario

## Documentos

- Cada documento lleva su propia estructura; no hay esquema fijo impuesto
- La unidad de atomicidad es el documento
- Se consulta por contenido, incluidos los campos anidados
- Encaja cuando la entidad se lee y se escribe completa

``` js
db.usuarios.find({ "direcciones.ciudad": "Madrid" })
```

- **En este curso**: tema 2 y prácticas 1 y 2

## Clave-valor

- El gestor no interpreta el valor: la clave es el único camino de acceso
- Es el modelo más simple y el más rápido
- El esquema de nombres de las claves **es** el modelo de datos

| Clave | Valor |
|---|---|
| `sesion:9f3a` | `{usuario: "ana", privilegios: 2}` |
| `entrada:E-88:asiento:F12` | `reservado` (con caducidad) |
| `ranking:ventas` | conjunto ordenado por puntuación |

- **En este curso**: tema 3 y práctica 3

## Columnas anchas

- Filas identificadas por una clave de partición, con columnas que pueden variar entre filas
- Diseñado para escribir mucho y repartirse entre muchos nodos
- El modelo de datos se deriva **de las consultas**, no de las entidades
- No conviene confundirlo con el *columnar analítico*: aquí las columnas agrupan por fila; allí se comprime cada columna para agregar sobre millones de valores

- **En este curso**: tema 6

## Grafos

- Los nodos y las **relaciones** son ciudadanos de primera clase, ambos con propiedades
- Recorrer una relación es una operación local: no depende del tamaño total del grafo
- Es la única familia donde *"conexiones a tres saltos"* no crece en coste con cada salto de forma prohibitiva

``` cypher
MATCH (a:Persona {nombre: "Ana"})-[:AMIGO*2..3]-(sugerencia)
WHERE NOT (a)-[:AMIGO]-(sugerencia) AND a <> sugerencia
RETURN DISTINCT sugerencia.nombre
```

- **En este curso**: tema 4 y práctica 4

## Vectoriales

- El dato es un **vector** que representa el significado de un texto, una imagen o un audio
- La consulta no es igualdad ni rango, sino **proximidad**: los *k* más parecidos
- Aparecen porque la búsqueda por palabras no encuentra lo que se dice con otras palabras

- **En este curso**: tema 5

## Multimodelo, y las que ya no están

- **Multimodelo**: un gestor que ofrece varios modelos a la vez
  - Couchbase (documentos y clave-valor), ArangoDB (documentos y grafos), Azure Cosmos DB

## Sobre las listas de productos
Este campo se mueve rápido y muchos nombres de los primeros años ya no existen:
RethinkDB cerró en 2016, Riak en 2017, Titan fue sustituido por JanusGraph,
db4o se descontinuó. Conviene comprobar la fecha de cualquier comparativa —
incluida esta.

# 10 · Ejercicios propuestos

## Consistencia y CAP

**T1-CAP-01.** Un clúster de tres nodos se parte en dos grupos, de dos nodos y
de uno. Un cliente escribe contra el grupo de un solo nodo. Describa qué hace
un sistema CP y qué hace un sistema AP, y qué ve el cliente en cada caso.

**T1-CAP-02.** El material antiguo de esta asignatura afirmaba que *"las bases
de datos relacionales no están diseñadas para trabajar en clústeres"*.
Documéntese sobre CockroachDB, Aurora, Vitess y Citus, e indique qué parte de
la afirmación era cierta en 2008 y qué parte ya no lo es.

## Consistencia y CAP

**T1-CAP-03.** MongoDB soporta transacciones ACID multidocumento desde la
versión 4.0. ¿Sigue siendo una base de datos BASE? Justifíquelo distinguiendo
entre *garantía disponible* y *garantía por defecto*.

**T1-CAP-04.** Clasifique MongoDB, Cassandra, Redis y DynamoDB según PACELC y
justifique cada casilla en una línea.

## Consistencia y CAP

**T1-CAP-05.** Dos réplicas reciben estas operaciones sobre la misma clave:

| Réplica | Operación | Marca de tiempo |
|---|---|---|
| R1 | `x = 5` | 10:00:02 |
| R2 | `x = 7` | 10:00:01 |
| R2 | `x = 9` | 10:00:03, con el reloj adelantado 5 s |

¿Qué valor gana con *el último gana*? ¿Es el correcto? ¿Qué mecanismo lo
resolvería mejor?

## Modelo de datos

**T1-TAX-06.** Clasifique en las familias vistas: MongoDB, Valkey, Cassandra,
Neo4j, Qdrant, ClickHouse, DuckDB, DynamoDB, Elasticsearch, CockroachDB, Kafka
y S3 con Iceberg. Justifique los tres casos que le parezcan más discutibles.

**T1-AGG-07.** El modelo agregado permite leer una entidad completa en una
sola consulta. Proponga un caso concreto del proyecto del curso en el que
embeber sea la peor decisión posible, y explique por qué.

## El mapa del curso

**T1-POLY-08.** Para cada funcionalidad de la plataforma del proyecto —ficha
de usuario, informes de dirección, caché de disponibilidad, reserva temporal,
cola de atención y recomendación de eventos— elija una base de datos y
justifíquelo en una línea.

Guarde su respuesta. La revisaremos en la última sesión del curso para
comparar lo que responde hoy con lo que respondería entonces.

## Bibliografía: libros

- Kleppmann, M. (2017). *Designing Data-Intensive Applications*. O'Reilly. — la referencia actual sobre distribución y consistencia
- Petrov, A. (2019). *Database Internals*. O'Reilly.
- Sadalage, P. J. y Fowler, M. (2013). *NoSQL Distilled*. Pearson.
- Date, C. J. (2004). *An Introduction to Database Systems*. Pearson.

## Bibliografía: artículos

- Gilbert, S. y Lynch, N. (2002). Brewer's conjecture and the feasibility of consistent, available, partition-tolerant web services. *ACM SIGACT News*, 33(2).
- Abadi, D. (2012). Consistency tradeoffs in modern distributed database system design: CAP is only part of the story. *Computer*, 45(2).
- Chang, F. et al. (2006). Bigtable: a distributed storage system for structured data. *OSDI*.
- DeCandia, G. et al. (2007). Dynamo: Amazon's highly available key-value store. *SOSP*.
- Codd, E. F. (1970). A relational model of data for large shared data banks. *CACM*, 13(6).
