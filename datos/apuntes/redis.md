## Índice

1. Qué es Redis
2. Claves
3. Cadenas y contadores
4. Listas y colas
5. Tablas hash
6. Conjuntos
7. Conjuntos ordenados
8. Bits, HyperLogLog y coordenadas
9. Recorrer el espacio de claves
10. Transacciones y *pipelining*
11. Mensajería: Pub/Sub y Streams
12. Caché y desalojo
13. Persistencia
14. Ejercicios propuestos

Material escrito contra **Redis 7.4**. Los comandos marcados como retirados
siguen funcionando, pero no se usan en código nuevo.

# 1 · Qué es Redis

## Un almacén de estructuras de datos en memoria

- **En memoria**: optimizado para memoria principal, no para disco
  - De ahí la latencia de microsegundos, y de ahí también su límite: los datos tienen que caber
- **Caché**: capa intermedia para sistemas de alta demanda
- **Sistema de comunicación**: publicación y suscripción de mensajes, y colas

Redis **no interpreta el valor**: la clave es el único camino de acceso. No hay
consultas por contenido, ni índices secundarios, ni lenguaje de consulta. El
**esquema de nombres de las claves es el modelo de datos**.

## Tipos de valor

| Tipo | Para qué |
|---|---|
| Cadenas y números | Caché, contadores, banderas |
| Listas | Colas y pilas, historiales acotados |
| Conjuntos | Pertenencia, intersecciones |
| Conjuntos ordenados | Rankings, colas de prioridad |
| Tablas hash | Objetos con campos |
| Bits y HyperLogLog | Presencia y cardinalidad aproximada |
| Coordenadas | Proximidad geográfica |
| Streams | Registro de eventos con grupos de consumidores |

## Replicación y clúster

- **Replicación**: un nodo primario y una o varias réplicas
  - La replicación es **asíncrona**: el primario confirma al cliente antes de que la réplica lo reciba
  - Consecuencia: una caída del primario **puede perder escrituras ya confirmadas**
  - Se configura con `REPLICAOF`
- **Clúster**: los datos se reparten entre nodos en 16.384 *hash slots*
  - Permite bases de datos mayores que la memoria de una máquina
  - Cada partición tiene sus propias réplicas

La documentación antigua habla de *master* y *slave*. Redis retiró esa
terminología: hoy son **primario y réplica**, y `SLAVEOF` está retirado en favor
de `REPLICAOF`.

## Dónde encaja Redis: PACELC

- Con replicación asíncrona, Redis es **PA/EL**: ante partición sigue
  respondiendo, y en operación normal prioriza latencia sobre consistencia
- Es una elección deliberada, no un defecto: para una caché, responder rápido con
  un dato de hace un segundo es exactamente lo que se quiere

De ahí la regla: **lo que no se puede perder no vive solo en Redis.** La caché
se reconstruye desde la base de datos de origen; la sesión se puede rehacer
pidiendo que el usuario entre otra vez. Un saldo, no.

# 2 · Claves

## Las claves son cadenas binarias

- Cualquier secuencia de bytes vale como clave: texto, una imagen, la cadena vacía
- El límite de tamaño es de **512 MB**, tanto para la clave como para el valor de tipo cadena
- Claves muy largas son ineficientes: ocupan memoria y se comparan byte a byte.
  Pero acortarlas hasta hacerlas ilegibles no mejora nada apreciable

## El esquema de nombres es el modelo de datos

Conviene mantener un esquema uniforme, del tipo `entidad:identificador:campo`:

``` bash
envivo:recinto:42                 # caché del documento del recinto 42
envivo:sesion:9f3a1c              # sesión, por token
envivo:evento:88:asiento:F12      # reserva temporal de un asiento
envivo:helpdesk:pendientes        # cola de atención
envivo:ranking:ventas             # conjunto ordenado
```

- Es lo que permite razonar sobre el contenido sin poder consultarlo
- Y es lo que hace posible localizar todas las claves de una entidad, cuando hace falta

# 3 · Cadenas y contadores

## `SET` y `GET`

``` bash
> SET mykey "somevalue"
OK
> GET mykey
"somevalue"
```

Opciones de `SET`:

| Opción | Efecto |
|---|---|
| `EX <s>` / `PX <ms>` | Caduca en ese tiempo |
| `EXAT` / `PXAT` | Caduca en un instante concreto |
| `NX` | Asigna **solo si la clave no existe** |
| `XX` | Asigna **solo si la clave existe** |
| `KEEPTTL` | Conserva la caducidad que ya tenía |
| `GET` | Devuelve el valor anterior |

``` bash
> SET mykey "otro" XX
(nil)
> SET mykey "otro" NX PX 1
OK
```

## Caducidad

| Comando | Qué hace |
|---|---|
| `EXPIRE` / `PEXPIRE` | Fija la caducidad en segundos / milisegundos |
| `EXPIREAT` / `PEXPIREAT` | Fija el instante exacto (*unix timestamp*) |
| `PERSIST` | Quita la caducidad |
| `TTL` / `PTTL` | Tiempo restante |

``` bash
> SET mykey "somevalue"
OK
> EXPIRE mykey 10
(integer) 1
> TTL mykey
(integer) 9
> PERSIST mykey
(integer) 1
```

- `TTL` devuelve **-1** si la clave no caduca y **-2** si no existe. Distinguir
  los dos casos es lo que permite saber si una caché ha expirado o nunca se escribió

## Incrementos atómicos

| Comando | Efecto |
|---|---|
| `INCR` / `DECR` | Suma o resta 1 |
| `INCRBY` / `DECRBY` | Suma o resta n |
| `INCRBYFLOAT` | Suma un decimal |

``` bash
> SET mykey "10"
OK
> INCR mykey
(integer) 11
> DECRBY mykey 3
(integer) 8
```

`INCR` es **atómico**, y eso es todo el punto. Leer con `GET`, sumar uno en la
aplicación y escribir con `SET` son dos viajes al servidor: entre ambos, otro
cliente puede incrementar y su escritura se pierde. `INCR` se resuelve dentro
del bucle de comandos de Redis, que es de un solo hilo.

## Leer y escribir en una sola operación

``` bash
> SET micontador "0"
OK
> INCR micontador
(integer) 1
> SET micontador "0" GET      # asigna y devuelve el valor anterior
"1"
> GET micontador
"0"
```

| Comando | Qué hace |
|---|---|
| `SET ... GET` | Asigna y devuelve el valor anterior |
| `GETDEL` | Devuelve el valor y borra la clave |
| `GETEX` | Devuelve el valor y ajusta la caducidad |

El comando `GETSET` hacía lo mismo que `SET ... GET` y está retirado desde
Redis 6.2. Aparece en mucha documentación antigua.

## Múltiples claves y otras operaciones

``` bash
> MSET key1 "val1" key2 "val2"
OK
> MGET key1 key2 key3
1) "val1"
2) "val2"
3) (nil)
```

| Comando | Qué hace |
|---|---|
| `MSET` / `MSETNX` | Asigna varias claves a la vez, atómicamente |
| `MGET` | Lee varias claves a la vez |
| `EXISTS` | 1 si la clave existe, 0 si no |
| `DEL` / `UNLINK` | Borra. `UNLINK` libera la memoria en segundo plano |
| `APPEND` | Concatena a la cadena existente |
| `COPY` | Copia una clave en otra |

# 4 · Listas y colas

## Las listas son listas enlazadas

- Insertar y extraer por los extremos es de **coste constante**
- El acceso por índice es **costoso**: hay que recorrer la lista
- Si hace falta acceso por posición, el tipo adecuado es el conjunto ordenado

| Comando | Qué hace |
|---|---|
| `RPUSH` / `LPUSH` | Añade por la derecha / izquierda |
| `RPOP` / `LPOP` | Extrae por la derecha / izquierda |
| `LRANGE` | Devuelve un rango. `LRANGE clave 0 -1` es la lista entera |
| `LLEN` | Longitud |
| `LTRIM` | Recorta la lista a un rango |
| `LPOS` | Posición de un elemento |

## Cola y pila

``` bash
> RPUSH cola "a" "b" "c"        # encolar
(integer) 3
> LPOP cola                     # FIFO: sale la primera que entró
"a"

> LPUSH pila "a" "b" "c"        # apilar
(integer) 3
> LPOP pila                     # LIFO: sale la última que entró
"c"
```

- Un **historial acotado** se mantiene con `LPUSH` + `LTRIM` en la misma operación:

``` bash
> LPUSH envivo:timeline:42 "evento nuevo"
> LTRIM envivo:timeline:42 0 49        # conserva solo los 50 más recientes
```

## Esperar a que llegue algo

``` bash
> BLPOP cola 0        # espera indefinidamente; con n, espera n segundos
1) "cola"             # devuelve DOS valores: la clave y el elemento
2) "a"
```

- `BLPOP` y `BRPOP` **bloquean** al cliente hasta que haya un elemento
- Devuelven dos valores porque se puede esperar en **varias colas a la vez**, y hay que saber de cuál salió

## El problema de la cola no fiable
Si el consumidor se cae **después** de extraer y **antes** de terminar el
trabajo, la petición se pierde: ya no está en la cola y nadie la ha atendido.

## Colas fiables

``` bash
> LMOVE  pendientes en_curso RIGHT LEFT     # mueve, atómicamente
> BLMOVE pendientes en_curso RIGHT LEFT 0   # y espera si está vacía
```

- La petición pasa de una lista a otra **en una sola operación atómica**
- Si el consumidor se cae, la petición sigue en `en_curso` y se puede recuperar
- `LPOP` seguido de `RPUSH` desde el cliente **no** es equivalente: entre los dos comandos la petición no está en ninguna de las dos listas

# 5 · Tablas hash

## Un objeto con campos bajo una sola clave

| Comando | Qué hace |
|---|---|
| `HSET` | Asigna uno o varios pares campo-valor |
| `HSETNX` | Asigna solo si el campo no existe |
| `HGET` | Devuelve el valor de **un** campo |
| `HMGET` | Devuelve los valores de **varios** campos |
| `HGETALL` | Devuelve todos los campos y valores |
| `HKEYS` / `HVALS` | Solo los campos / solo los valores |
| `HDEL`, `HEXISTS`, `HLEN`, `HSTRLEN` | Borrar, comprobar, contar, longitud |
| `HINCRBY` / `HINCRBYFLOAT` | Incrementar el valor de un campo |

`HMSET` hacía lo mismo que `HSET` con varios pares y está retirado desde Redis
4.0. Aparece en documentación antigua.

## Ejemplo

``` bash
> HSET hash "clave1" "valor1" "clave2" "valor2"
(integer) 2
> HGET hash "clave1"                    # UN campo
"valor1"
> HMGET hash "clave1" "clave2"          # VARIOS campos
1) "valor1"
2) "valor2"
> HGETALL hash
1) "clave1"  2) "valor1"  3) "clave2"  4) "valor2"
```

`HGET` acepta **exactamente un** campo. Para varios es `HMGET`. Es un error
frecuente porque el nombre no lo sugiere.

## Cuándo un hash y cuándo no

**Sí**, para una sesión: los campos se leen y escriben por separado, y `HGETALL`
recupera el objeto entero de una vez.

``` bash
> HSET envivo:sesion:9f3a usuario "ana" privilegios 2 creada 1789000000
> HINCRBY envivo:sesion:9f3a privilegios 1
> EXPIRE envivo:sesion:9f3a 2592000       # un mes
```

**No**, para una caché de documentos que necesite caducidad **por elemento**: la
caducidad de Redis es **por clave, no por campo**. Todos los campos de un hash
caducan juntos.

Desde Redis 7.4 existe `HEXPIRE`, que sí fija la caducidad por campo. Es
reciente y conviene saber que existe, pero el diseño habitual sigue siendo una
clave por documento cacheado.

# 6 · Conjuntos

## Pertenencia y operaciones de conjunto

| Comando | Qué hace |
|---|---|
| `SADD` / `SREM` | Añade / elimina miembros |
| `SISMEMBER` / `SMISMEMBER` | ¿Está? ¿Están? |
| `SMEMBERS` | Todos los miembros |
| `SCARD` | Cardinalidad |
| `SPOP` / `SRANDMEMBER` | Extrae / devuelve al azar |
| `SINTER`, `SUNION`, `SDIFF` | Intersección, unión, diferencia |
| `SINTERSTORE`, `SUNIONSTORE`, `SDIFFSTORE` | Lo mismo, guardando el resultado |
| `SINTERCARD` | Tamaño de la intersección, sin materializarla |

## Ejemplo: recomendar por intereses comunes

``` bash
> SADD envivo:intereses:33 "rock" "indie" "jazz"
> SADD envivo:intereses:41 "indie" "electronica"

> SINTER envivo:intereses:33 envivo:intereses:41     # comunes
1) "indie"

> SDIFF envivo:intereses:33 envivo:intereses:41      # candidatos para 41
1) "rock"
2) "jazz"

> SDIFFSTORE envivo:reco:41 envivo:intereses:33 envivo:intereses:41
> EXPIRE envivo:reco:41 3600
```

- Las variantes `...STORE` permiten **guardar el resultado y ponerle caducidad**:
  una recomendación calculada que se recalcula cada hora

# 7 · Conjuntos ordenados

## Cada miembro con una puntuación

- Miembros únicos, cada uno con una puntuación de tipo decimal
- Se mantienen **ordenados por puntuación**, y el acceso por posición es eficiente
- Es el tipo de los rankings y de las colas de prioridad

``` bash
> ZADD torneo 1200 "PlayerOne" 850 "Gamer99" 1500 "NightOwl"
(integer) 3
> ZRANGE torneo 0 -1 WITHSCORES
1) "Gamer99"    2) "850"
3) "PlayerOne"  4) "1200"
5) "NightOwl"   6) "1500"
```

- Opciones de `ZADD`: `NX`, `XX`, `GT`, `LT`, `CH`, `INCR`

## Consultar: todo con `ZRANGE`

``` bash
> ZRANGE ss 0 -1                          # por posición
> ZRANGE ss 0 2 REV                       # las tres mayores
> ZRANGE ss "-inf" "(3" BYSCORE LIMIT 1 2 # por puntuación, 3 excluido
> ZRANGE ss "[a" "+" BYLEX LIMIT 0 2      # por orden lexicográfico
```

- `(` hace el límite **exclusivo**; sin él es inclusivo. `-inf` y `+inf` valen como límites
- Con `BYLEX`, los límites usan `[` y `(`, y `-` y `+` para los extremos
- `WITHSCORES` añade las puntuaciones al resultado

`ZRANGEBYSCORE`, `ZRANGEBYLEX` y sus variantes `ZREV...` están **retirados desde
Redis 6.2** en favor de `ZRANGE` con `BYSCORE`, `BYLEX` y `REV`. Todos los
ejemplos antiguos usan la forma vieja.

## Posición, puntuación y recuento

| Comando | Qué devuelve |
|---|---|
| `ZSCORE` / `ZMSCORE` | Puntuación de uno / varios miembros |
| `ZRANK` / `ZREVRANK` | Posición desde el principio / desde el final |
| `ZCARD` | Número de miembros |
| `ZCOUNT` / `ZLEXCOUNT` | Cuántos hay en un rango de puntuación / lexicográfico |
| `ZINCRBY` | Incrementa la puntuación de un miembro |
| `ZREM` | Elimina miembros |
| `ZREMRANGEBYRANK` / `BYSCORE` / `BYLEX` | Elimina por rango |

- `ZRANK` cuenta desde 0: el primer clasificado es la posición 0, no la 1

## Combinar conjuntos ordenados

``` bash
> ZINTER 2 ss1 ss2 WEIGHTS 1 2 WITHSCORES      # devuelve el resultado
> ZINTERSTORE ss3 2 ss1 ss2 AGGREGATE SUM      # lo guarda en ss3
> ZUNION 2 ss1 ss2 AGGREGATE MAX WITHSCORES
> ZDIFF 2 ss1 ss2 WITHSCORES
> ZINTERCARD 2 ss1 ss2                          # solo el tamaño
```

- El número que sigue al comando es **`numkeys`**: cuántas claves se van a combinar. Tiene que coincidir con las que se listan
- `AGGREGATE` decide qué hacer con las puntuaciones de un miembro que está en varios: `SUM` (por defecto), `MIN` o `MAX`
- `WEIGHTS` multiplica la puntuación de cada conjunto antes de agregar

## Cola de prioridad

``` bash
> ZADD envivo:helpdesk 10 "usuario:7"
> ZADD envivo:helpdesk 23.2 "usuario:9"
> ZADD envivo:helpdesk "+inf" "usuario:12"    # prioridad absoluta

> ZPOPMAX envivo:helpdesk        # atiende al de mayor prioridad y lo elimina
1) "usuario:12"
2) "inf"

> BZPOPMAX envivo:helpdesk 0     # y espera indefinidamente si está vacía
```

- `ZPOPMAX` / `ZPOPMIN` extraen y eliminan en una sola operación
- `BZPOPMAX` / `BZPOPMIN` son sus versiones **bloqueantes**: con timeout `0`, esperan sin límite
- `+inf` como puntuación garantiza prioridad sobre cualquier petición, presente o futura

# 8 · Bits, HyperLogLog y coordenadas

## Bits: presencia con muy poca memoria

``` bash
> SETBIT activos:2026-09-16 1042 1     # el usuario 1042 estuvo activo
> GETBIT activos:2026-09-16 1042
(integer) 1
> BITCOUNT activos:2026-09-16          # cuántos activos
> BITOP AND activos:ambos activos:2026-09-16 activos:2026-09-17
> BITPOS activos:2026-09-16 1          # primer bit a 1
```

- Un bit por identificador: **un millón de usuarios ocupa 125 KB**
- Solo sirve cuando el identificador es un entero denso

## HyperLogLog: contar sin guardar

``` bash
> PFADD visitantes:2026-09-16 "ana" "luis" "marta"
> PFCOUNT visitantes:2026-09-16
(integer) 3
> PFMERGE visitantes:semana visitantes:2026-09-16 visitantes:2026-09-17
```

- Cuenta **elementos distintos** con un error de en torno al **0,81 %**
- Ocupa **12 KB fijos**, sean mil elementos o mil millones
- No guarda los elementos: no se puede preguntar si uno concreto está

Es el compromiso explícito de este tema: se cambia exactitud por memoria. Para
"cuántos visitantes únicos hemos tenido" es aceptable; para "¿ha entrado Ana?",
no sirve.

## Coordenadas

``` bash
> GEOADD envivo:recintos -3.7038 40.4168 "WiZink Center"
> GEOADD envivo:recintos 2.1734 41.3851 "Palau Sant Jordi"

> GEOSEARCH envivo:recintos FROMLONLAT -3.70 40.42 BYRADIUS 5 km ASC WITHDIST
1) 1) "WiZink Center"
   2) "0.6234"

> GEODIST envivo:recintos "WiZink Center" "Palau Sant Jordi" km
"504.1234"
```

- Por debajo es un conjunto ordenado cuya puntuación es un *geohash*
- El orden es **longitud, latitud**, igual que en GeoJSON
- `GEORADIUS` es la forma antigua, retirada en favor de `GEOSEARCH`

# 9 · Recorrer el espacio de claves

## `SCAN`, no `KEYS`

``` bash
> SCAN 0 MATCH "envivo:sesion:*" COUNT 100
1) "17"                       # cursor para la siguiente llamada
2) 1) "envivo:sesion:9f3a"
   2) "envivo:sesion:2b1c"
```

- `SCAN` devuelve un **cursor**: se itera hasta que devuelve `0`
- Variantes por tipo: `SSCAN`, `HSCAN`, `ZSCAN`

`KEYS *` recorre **todo** el espacio de claves en una sola operación, y Redis es
de un solo hilo: con millones de claves **bloquea el servidor** durante segundos.
En producción no se usa. `SCAN` reparte el trabajo en llamadas pequeñas.

# 10 · Transacciones y *pipelining*

## *Pipelining*: menos viajes

- Enviar varios comandos sin esperar la respuesta de cada uno
- No es una transacción: no da atomicidad, solo **ahorra latencia de red**
- Con muchos comandos pequeños, la diferencia es de un orden de magnitud

## Transacciones: `MULTI` / `EXEC`

``` bash
> MULTI
OK
> INCR contador
QUEUED
> INCR otro
QUEUED
> EXEC
1) (integer) 1
2) (integer) 1
```

- Los comandos se **encolan** y se ejecutan todos juntos en `EXEC`
- Ningún otro cliente se intercala entre ellos
- `DISCARD` cancela la transacción encolada

**No hay *rollback*.** Si un comando falla en tiempo de ejecución —por ejemplo,
`INCR` sobre una clave que contiene texto— los demás **se ejecutan igualmente**.
La atomicidad de Redis es "todo se ejecuta sin interrupciones", no "todo o nada".

## `WATCH`: bloqueo optimista

``` bash
> WATCH micontador          # vigila la clave
> GET micontador
"10"
                            # ...la aplicación calcula 10 + 1
> MULTI
> SET micontador 11
> EXEC
(nil)                       # otro cliente tocó micontador: NO se ejecutó
```

- `WATCH` vigila una o varias claves. Si alguna cambia antes del `EXEC`, la transacción **no se ejecuta** y `EXEC` devuelve `nil`
- La aplicación detecta el `nil` y **reintenta** el ciclo completo
- Es el mecanismo para implementar de forma segura un incremento si `INCR` no existiera

## Scripts: atomicidad de verdad

``` bash
> EVAL "local v = redis.call('GET', KEYS[1])
        if v == ARGV[1] then
          return redis.call('DEL', KEYS[1])
        end
        return 0" 1 envivo:lock:F12 "token-abc"
```

- El script se ejecuta **entero y sin interrupciones** en el servidor
- Resuelve lo que `MULTI` no puede: **decidir en función de lo leído**, sin dos viajes ni reintentos
- El caso canónico es liberar un bloqueo solo si sigue siendo tuyo

# 11 · Mensajería

## Pub/Sub

``` bash
# Cliente 1
> SUBSCRIBE envivo.notif.42
# o por patrón
> PSUBSCRIBE envivo.notif.*

# Cliente 2
> PUBLISH envivo.notif.42 "tu reserva ha caducado"
(integer) 1        # número de suscriptores que lo recibieron
```

Pub/Sub **no guarda nada**. Un mensaje publicado cuando no hay suscriptores se
pierde para siempre, y un suscriptor que se reconecta no recupera lo perdido.
Es difusión, no una cola.

## Streams

``` bash
> XADD envivo:eventos * tipo "venta" evento 88 asiento "F12"
"1789000000000-0"

> XGROUP CREATE envivo:eventos procesadores 0
> XREADGROUP GROUP procesadores consumidor1 COUNT 1 STREAMS envivo:eventos ">"
> XACK envivo:eventos procesadores "1789000000000-0"
```

- Registro de eventos **persistente y ordenado**, con identificador por entrada
- **Grupos de consumidores**: cada mensaje se entrega a un consumidor del grupo, y se confirma con `XACK`
- `XPENDING` y `XAUTOCLAIM` permiten recuperar los mensajes que un consumidor caído dejó sin confirmar

Es el sustituto moderno de la cola con `BRPOP` para todo lo que no se pueda
perder. `BRPOP` sigue valiendo cuando la pérdida es aceptable.

# 12 · Caché y desalojo

## Redis como caché

- El patrón se llama *cache-aside*: la aplicación consulta la caché, y solo va a la base de datos si falla
- Al escribir en la caché se le pone **caducidad**, de modo que el dato obsoleto desaparece solo

## Límite de memoria y política de desalojo

**Dos parámetros, no uno.** Es el error habitual:

``` bash
> CONFIG SET maxmemory 150mb            # cuánta memoria como máximo
> CONFIG SET maxmemory-policy volatile-ttl   # QUÉ hacer al llegar al límite
```

| Política | Qué desaloja |
|---|---|
| `noeviction` | Nada: devuelve error en las escrituras |
| `allkeys-lru` / `allkeys-lfu` | Menos usado recientemente / menos frecuentemente, entre **todas** las claves |
| `volatile-lru` / `volatile-lfu` | Lo mismo, pero solo entre las claves **con caducidad** |
| `allkeys-random` / `volatile-random` | Al azar |
| `volatile-ttl` | Las claves con caducidad cuyo **TTL restante sea menor** |

`maxmemory` sin `maxmemory-policy` deja la política por defecto, que es
`noeviction`: al llegar al límite Redis **empieza a rechazar escrituras** en
lugar de hacer sitio. Configurar solo el límite no convierte a Redis en caché.

## LRU frente a LFU

- **LRU** desaloja lo que hace más tiempo que no se usa
- **LFU** desaloja lo que se usa **menos veces**

LFU (Redis 4.0) suele ser mejor para una caché real: LRU descarta un dato muy
popular solo porque hace un rato que no se pide, mientras conserva algo que se
consultó una vez hace un segundo. Es el efecto de un barrido de datos poco
frecuentes.

- Las políticas `volatile-*` solo consideran claves **con caducidad**: si ninguna
  la tiene, se comportan como `noeviction`

# 13 · Persistencia

## Dos mecanismos, con distinto compromiso

| | **RDB** | **AOF** |
|---|---|---|
| Qué guarda | Una instantánea completa, cada cierto tiempo | Cada comando de escritura, en un registro |
| Arranque | Rápido: carga un fichero binario | Más lento: reejecuta el registro |
| Pérdida posible | Todo lo escrito desde la última instantánea | Según `appendfsync`: desde nada hasta un segundo |
| Coste | Un volcado periódico | Escritura continua, y reescrituras del registro |

``` bash
> CONFIG SET save "60 1"              # instantánea si hay 1 cambio en 60 s
> CONFIG SET appendonly yes           # activa AOF
> BGSAVE                              # fuerza una instantánea ahora
```

- Se pueden usar **los dos a la vez**, que es la configuración recomendada cuando importa la durabilidad
- Con la configuración por defecto **se puede perder lo escrito en el último minuto**

Las claves con caducidad se guardan con su instante de expiración absoluto, así
que al recuperar un volcado antiguo las que ya vencieron desaparecen.

## Licencia: por qué hay dos Redis

- Redis fue **BSD** desde el principio
- En **marzo de 2024** pasó a RSALv2/SSPL, licencias que restringen ofrecerlo como servicio gestionado
- La Linux Foundation creó **Valkey**, un fork del último Redis BSD, adoptado por AWS, Google Cloud y Oracle
- En **mayo de 2025** Redis 8 volvió a ofrecer también AGPLv3

Los comandos son los mismos y lo que se aprende aquí sirve para los dos. Se
cuenta porque es un caso real y reciente de cómo una licencia decide qué
tecnología se puede usar en un proyecto — y eso es una decisión de ingeniería,
no de abogados.

# 14 · Ejercicios propuestos

## Cadenas y caducidad

**T3-STR-01.** Guarde el perfil cacheado de la persona 42 en
`envivo:persona:42` con el valor `{"nombre":"Ana"}` y caducidad de 24 horas,
**solo si la clave no existe**. Devuelva el tiempo restante.

**T3-CACHE-04.** Cada vez que se consulta el perfil hay que contabilizar la
visita. Escriba los comandos para registrar una visita y devolver el total, y
para registrar cinco de una vez. Explique en dos líneas por qué leer con `GET`,
sumar uno en Python y reescribir con `SET` no es equivalente.

## Listas y hashes

**T3-LIST-10.** Si el operador se cae después de sacar una petición de la cola,
esa petición se pierde. Modifique la solución para que pase atómicamente de
`envivo:helpdesk:pendientes` a `envivo:helpdesk:en_curso`, y explique por qué
`LPOP` seguido de `RPUSH` desde el cliente no es equivalente.

**T3-HASH-07.** ¿Por qué un hash es mejor que N claves separadas para una
sesión? ¿Y por qué un hash **no** sirve para la caché de documentos que exige la
práctica 3?

## Conjuntos ordenados

**T3-ZSET-14.** Registre peticiones de los usuarios 7 (prioridad 10), 9
(prioridad 23,2) y 12 (**prioridad absoluta** sobre cualquier petición presente
o futura). Atienda la de mayor prioridad y elimínela; si no hay ninguna, espere
indefinidamente.

**T3-ZSET-15.** Muestre las peticiones con prioridad entre 10 incluido y 20
excluido, con sus puntuaciones. Escríbalo en la sintaxis actual **y** en la
anterior, e indique desde qué versión la anterior está obsoleta y si sigue
funcionando.

## Configuración y persistencia

**T3-CONF-20.** Configure la base de datos de caché para que no supere los
150 MB y desaloje primero las entradas cuyo tiempo restante sea menor. Compare
esa política con `allkeys-lru`, `volatile-lru` y `noeviction`, e indique cuál
rompería el requisito de la práctica 3 y por qué.

**T3-PERS-21.** Detenga el servidor y arránquelo de nuevo: ¿sobreviven los
datos con la configuración por defecto? Fuerce un `BGSAVE` y repita. Active AOF
y compare durabilidad y coste. ¿Qué ocurre con las claves que tenían caducidad?

## Concurrencia y mensajería

**T3-TX-19.** Suponga que `INCR` no existe. Implemente el incremento de un
contador de forma segura frente a otro cliente concurrente. Después
demuéstrelo: abra dos clientes y, desde el segundo, modifique la clave antes del
`EXEC` del primero. Compruebe qué devuelve.

**T3-STREAM-22.** Suscríbase a `envivo.notif.*` y publique en
`envivo.notif.42`. Mate el suscriptor, publique de nuevo y vuelva a
suscribirse: ¿recibe el mensaje perdido? Reimpleméntelo con un Stream y un
grupo de consumidores para que no se pierda.

## Cómo trabajar los ejercicios

``` bash
docker compose up -d redis
docker exec -it abd-redis-1 redis-cli
```

- Para los ejercicios de desalojo y persistencia hace falta el servidor real, no
  un simulador: `fakeredis` no emula ni `maxmemory` ni los comandos bloqueantes
- Enunciados completos, con solución y rúbrica, en `ejercicios.qmd`
