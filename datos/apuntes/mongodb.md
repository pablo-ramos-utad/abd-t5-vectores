## Índice

1. El modelo documental
2. Diseño y rendimiento
3. Consultar: `find`
4. Escribir, actualizar y borrar
5. Operadores de filtro
6. Arrays
7. Operadores de modificación
8. Índices y planes de ejecución
9. Ejercicios propuestos

El material está escrito contra **MongoDB 8** y `mongosh`. El intérprete
antiguo `mongo` se retiró en la versión 6.

# 1 · El modelo documental

## Qué es un documento

- Modelado de datos similar a JSON
  - **Documento**: conjunto de datos pertenecientes a una entidad
- Modelado más accesible para las personas que el relacional
  - Se pueden agrupar y anidar datos dentro de un mismo documento (modelo agregado)
- Acceso eficiente por claves
  - Identificador
  - Campos indexados

Referencia de operadores, para consultar en clase:
<https://www.mongodb.com/docs/manual/reference/operator/>

## Un documento

``` js
{
  _id: ObjectId("..."),
  nombre: "Perico",
  contacto: [{
      telefono: ["123-456-789", "987-654-321"],
      email: "perico@correo.com"
  }],
  direccion: [{
      calle: "Calle principal",
      numero: 2
  }]
}
```

- Campos indexables a cualquier profundidad
- Sin esquema declarado de antemano

Aquí conviene parar y hacer el ejercicio de modelado con el dataset de
alojamientos: que los alumnos propongan ellos la estructura antes de ver la
que trae el dataset.

## Sin esquema no significa sin validación

- Se pueden establecer validaciones de esquema y de tipos, de forma **opcional**, con `$jsonSchema`

``` js
{ $jsonSchema: {
    required: [ "name", "major", "gpa", "address" ],
    properties: {
      name: {
        bsonType: "string",
        description: "must be a string and is required"
      },
      address: {
        bsonType: "object",
        required: [ "zipcode" ],
        properties: {
          street:  { bsonType: "string" },
          zipcode: { bsonType: "string" }
        }
      }
    }
}}
```

- La diferencia con el relacional no es *tener o no tener* esquema, sino **quién lo impone y cuándo**

# 2 · Diseño y rendimiento

## Reglas de diseño

- Usar **índices** en los campos que aparecen en el filtro
- Reducir el uso de `$lookup`: anidar la información siempre que lo anidado no crezca sin límite
- Para búsquedas sobre texto —parciales o con expresiones regulares— usar **Atlas Search** (índice invertido) en lugar de `$regex`

## Indicios de un problema de diseño

- Base de datos con **muchas colecciones**
- Arrays con **muchos elementos**
- Un solo documento con **demasiada información**
- **Muchos índices** en la misma colección

Estos cuatro síntomas suelen aparecer al trasladar un esquema relacional tal
cual: una colección por tabla, y `$lookup` haciendo de `JOIN`.

# 3 · Consultar

## `find` y `findOne`

- `find` devuelve un **cursor** al listado de documentos que cumplen el criterio. `findOne` devuelve un solo documento

``` js
db.collection.find(<criterio>, <proyección>)
db.collection.findOne(<criterio>, <proyección>)
```

``` js
db.students.find(
    { "name.first": "Perico" },
    { name: 1 }
).sort({ name: 1 })
```

- La proyección `{ name: 1 }` limita los campos devueltos. Con `{ _id: 0 }` se excluye el identificador

Consultas para ejecutar en vivo sobre el dataset de alojamientos:

    db.listingsAndReviews.find({name: "Soho Cozy, Spacious and Convenient"}, {name: 1})
    db.listingsAndReviews.find({"review_scores.review_scores_accuracy": 10})

# 4 · Escribir, actualizar y borrar

## Escritura

``` js
db.collection.insertOne(<documento>)
db.collection.insertMany(<array de documentos>)
```

- Devuelven el identificador del documento insertado, o la lista de identificadores

``` js
db.students.insertOne({ name: "Perico" })

db.students.insertMany([
    { name: "Perico" },
    { name: "Paquito" },
    { name: "Luisito" }
])
```

## Actualización

``` js
db.collection.updateOne(<criterio>, <modificación>, <opciones>)
db.collection.updateMany(<criterio>, <modificación>, <opciones>)
db.collection.replaceOne(<criterio>, <documento>,    <opciones>)
```

- Opción **`upsert`**: si no existe, lo inserta
- Devuelven el resultado de la operación, con el número de documentos afectados

``` js
db.students.updateOne(
    { name: "Perico" },
    { $set: { name: "Pablito", age: 21 } }
)
```

`updateOne` exige operadores de modificación: no deja pasar un documento
suelto. `replaceOne` sí, porque sustituye el documento completo. Y `updateOne`
admite además un pipeline de agregación como segundo argumento.

El método antiguo `update()` está deprecado desde la 4.2 y **eliminado de los
drivers**: en PyMongo 4 no existe. Conviene decirlo porque hay mucho código y
muchos tutoriales antiguos que lo usan.

## Modificar y recuperar en una sola operación

``` js
db.collection.findOneAndUpdate(<criterio>, <modificación>, <opciones>)
db.collection.findOneAndReplace(<criterio>, <documento>,   <opciones>)
db.collection.findOneAndDelete(<criterio>, <opciones>)
```

- Modifican o eliminan **un único documento** y lo devuelven
- Por defecto devuelven el documento **antes** de modificarlo. Para obtener el modificado: `returnDocument: "after"`

``` js
db.students.findOneAndUpdate(
    { name: "Perico" },
    { $set: { branch: "Health" } },
    { returnDocument: "after" }
)
```

El método `findAndModify()` es la forma antigua de esto mismo. Sigue existiendo
en el intérprete pero **está desaconsejado** y no se usa en código nuevo. En
apuntes de años anteriores aparece con la opción `new: true`, que era su forma
de pedir el documento ya modificado; hoy eso es `returnDocument: "after"`.

## Eliminación

``` js
db.collection.deleteOne(<criterio>)
db.collection.deleteMany(<criterio>)
```

``` js
db.students.deleteOne({ branch: "Health" })
```

`deleteMany({})` con el criterio vacío **borra la colección entera**. No hay
confirmación ni deshacer.

# 5 · Operadores de filtro

## Comparación

| Operador | Significado |
|---|---|
| `$gt` / `$gte` | mayor que / mayor o igual que |
| `$lt` / `$lte` | menor que / menor o igual que |
| `$ne` | distinto de |
| `$in` / `$nin` | está / no está en la lista |

``` js
db.students.find({ age: { $gt: 18 } })
db.students.find({ branch: { $in: ["Health", "Science"] } })
```

    db.listingsAndReviews.findOne({"review_scores.review_scores_rating": {$lt: 50}})
    db.listingsAndReviews.find({property_type: {$in: ["Apartment", "Guesthouse"]}}, {property_type: 1})

## Lógicos y de elemento

**Lógicos**

- `$and`, `$or`, `$nor`, `$not`

``` js
db.students.find({ $and: [
    { subject: "Math" },
    { subject: "Science" }
]})
```
**De elemento**

- `$exists`: el campo existe
- `$type`: el campo es de un tipo dado

``` js
db.students.find({
    class: { $exists: true }
})
```

    db.listingsAndReviews.find({$and: [{property_type: {$in: ["Apartment", "Guesthouse"]}}, {room_type: "Entire home/apt"}]}, {property_type: 1, room_type: 1})
    db.listingsAndReviews.findOne({property_type: {$exists: 1}})
    db.listingsAndReviews.find({"review_scores.review_scores_rating": { $not: { $gt: 50 } } })

La última es la interesante: `$not: {$gt: 50}` NO es lo mismo que `$lte: 50`,
porque también devuelve los documentos donde el campo **no existe**. Es un
ejercicio propuesto.

## Evaluación

- `$mod`: aplica el módulo al campo y compara el resto
- `$regex`: expresiones regulares. Requiere índice; en Atlas, usar Atlas Search
- `$text`: búsqueda en índices de tipo texto. Requiere índice
- `$expr`: compara **dos campos del mismo documento**

``` js
db.students.find({ $text: { $search: "Perico" } })
db.eventos.find({ $expr: { $gt: ["$vendidas", "$aforo"] } })
```

Existe también `$where`, que evalúa JavaScript arbitrario. **No usarlo**: no
aprovecha índices, es un riesgo de inyección y está prohibido en colecciones de
series temporales. Para comparar campos entre sí, `$expr`.

## Búsqueda de texto: los tres modos

``` js
db.listingsAndReviews.createIndex({ name: "text" })
```

``` js
// Documentos que contengan 15 O min
db.listingsAndReviews.find({ $text: { $search: "15 min" } }, { name: 1 })

// La frase exacta "15 min"
db.listingsAndReviews.find({ $text: { $search: "\"15 min\"" } }, { name: 1 })

// Que NO contengan 15
db.listingsAndReviews.find({ $text: { $search: "-15 min" } }, { name: 1 })
```

Una colección solo admite **un** índice de tipo texto, pero ese índice puede
cubrir varios campos, y la búsqueda se realiza sobre todos los incluidos.

## Geoespaciales

- `$geoIntersects`: documentos que intersecan una geometría (`2dsphere`)
- `$geoWithin`: documentos contenidos en una geometría (`2d` y `2dsphere`)
- Documentos cercanos a un punto, ordenados por distancia, entre `$minDistance` y `$maxDistance`:
  - **`$nearSphere`**: distancia geodésica, sobre la esfera
  - `$near`: distancia cartesiana

``` js
db.students.find({ loc: {
    $geoIntersects: {
        $geometry: {
            type: "Polygon",
            coordinates: [[ [0,0], [3,6], [6,1], [0,0] ]]
        }
    }
}})
```

- En GeoJSON el orden es **longitud, latitud** — al revés de como se dicta una coordenada

    db.listingsAndReviews.createIndex({ "address.location": "2dsphere" })
    db.listingsAndReviews.find({"address.location": {$nearSphere: {$geometry: {type: "Point", coordinates: [-73.59111, 45.51889]}, $maxDistance: 5000}}})

El primer y último vértice de un polígono deben coincidir: el anillo se cierra.

# 6 · Arrays

## Consultar arrays

- **Consulta normal**: documentos con un array donde **al menos un elemento** cumpla la condición
- **`$elemMatch`**: documentos con un array donde **un mismo elemento** cumpla **varias** condiciones a la vez
- `$all`: todos los elementos de la lista están en el array
- `$size`: el array tiene exactamente ese tamaño

``` js
db.students.find({ grades: { $elemMatch: { $gt: 8, $lte: 10 } } })
```

La diferencia entre la consulta normal y `$elemMatch` es la pregunta de examen
recurrente: `{ "grades.grade": "C", "grades.score": { $gt: 30 } }` acepta que
una inspección tenga grado C y **otra distinta** tenga más de 30 puntos.

    db.listingsAndReviews.find({"reviews.reviewer_id": "3577571"})
    db.listingsAndReviews.find({reviews: {$elemMatch: {reviewer_id: "3577571", listing_id: "10108388"}}})
    db.restaurants.find({grades: {$elemMatch: {grade: "C", score: {$gt: 30}}}})
    db.bios.find({awards: {$elemMatch: {award: "W.W. McDowell Award", year: 1967}}})

## Proyectar sobre arrays

- **`$`**: devuelve únicamente la **primera coincidencia** del array que cumpla el criterio de la consulta
- **`$elemMatch` en la proyección**: devuelve la primera coincidencia según una condición **propia de la proyección**, que puede ser distinta de la del filtro
- **`$slice`**: devuelve los elementos dentro de los índices indicados

``` js
db.students.find(
    { subject: { $all: ["Biology", "Maths"] } },
    { "subject.$": 1 }
)
```

    db.listingsAndReviews.find({reviews: {$elemMatch: {reviewer_id: "3577571", listing_id: "10108388"}}}, {"reviews.$": 1})
    db.bios.find({awards: {$elemMatch: {award: "W.W. McDowell Award", year: 1967}}}, {"awards.$": 1})
    db.bios.find({awards: {$elemMatch: {award: "W.W. McDowell Award", year: 1967}}}, {awards: {$elemMatch: {year: 1975}}})
    db.restaurants.findOne({grades: {$elemMatch: {grade: "C"}}}, {grades: {$slice: [1, 2]}})

La penúltima es la que enseña la diferencia: se filtra por el premio de 1967
pero se proyecta el de 1975. Con `{"awards.$": 1}` eso no se puede hacer,
porque `$` devuelve la coincidencia **del filtro**.

## Un error que no avisa

``` js
// MAL: la clave "year" aparece dos veces
db.bios.find({ awards: { $elemMatch: { year: { $gt: 1966 },
                                       year: { $lt: 1970 } } } })
```

- El documento del filtro es un objeto de JavaScript, así que **la segunda clave sobrescribe la primera**
- La consulta que se ejecuta es solo `year < 1970`. No hay error ni aviso

``` js
// BIEN
db.bios.find({ awards: { $elemMatch: { year: { $gt: 1966, $lt: 1970 } } } })
```

# 7 · Operadores de modificación

## Sobre campos

| Operador | Efecto |
|---|---|
| `$set` / `$unset` | Asigna un campo / lo elimina |
| `$inc` / `$mul` | Incrementa / multiplica |
| `$min` / `$max` | Actualiza solo si es menor / mayor |
| `$rename` | Cambia el nombre del campo |
| `$currentDate` | Introduce la fecha actual |
| `$setOnInsert` | Asigna solo si la operación acaba insertando |

``` js
db.students.updateOne(
    { name: "Perico" },
    { $setOnInsert: { freshmen: true } },
    { upsert: true }
)
```

## Sobre arrays

| Operador | Efecto |
|---|---|
| `$` | Afecta a la **primera coincidencia** del array |
| `$[]` | Afecta a **todos** los elementos |
| `$push` / `$addToSet` | Añade / añade solo si no existe |
| `$pop` | Elimina el primero o el último |
| `$pull` / `$pullAll` | Elimina los que cumplen una condición / los de una lista |

``` js
db.students.updateOne(
    { name: "Perico", subjects: "Maths" },
    { $set: { "subjects.$": "Applied Maths" } }
)
```

    db.listingsAndReviews.updateOne({reviews: {$elemMatch: {reviewer_id: "3577571", listing_id: "10108388"}}}, {$set: {"reviews.$.sentiment": "+"}})
    db.listingsAndReviews.updateOne({reviews: {$elemMatch: {reviewer_id: "3577571", listing_id: "10108388"}}}, {$push: {reviews: {reviewer_id: "3577571", listing_id: "10108382", inventado: "si"}}})

Y después, repetir la misma operación con `$addToSet`: no hará nada, porque el
elemento ya está. Es la forma de ver la diferencia en vivo.

## Modificadores de arrays

- `$each`: añade cada elemento de una lista. Se usa con `$push` y `$addToSet`
- `$position`: inserta en una posición concreta (`$push` + `$each`)
- `$slice`: limita el tamaño del array durante la inserción
- `$sort`: ordena el array durante la inserción

``` js
db.students.updateOne(
    { name: "Perico" },
    { $push: { sport_preferences: {
        $each: [ { name: "Football", priority: 2 },
                 { name: "Basket",   priority: 1 } ],
        $position: 2,
        $sort: { priority: 1 }
    }}}
)
```

- `$push` + `$slice` es la forma de mantener un histórico acotado: añade y recorta en la misma operación

## Cinco fallos que no dan error

1. **`$elemMatch` olvidado.** `{ "awards.year": 1969, "awards.by": "NTS" }` lo
   cumplen dos premios **distintos**. Si tiene que ser el mismo, hace falta
   `$elemMatch`
2. **`returnDocument` olvidado.** `findOneAndUpdate` devuelve por defecto el
   documento **anterior**, y el código sigue trabajando con datos viejos
3. **Comparar tipos distintos.** `{ age: "21" }` no encuentra al que tiene el
   número `21`. Sin esquema declarado, nadie avisa
4. **`insertMany` ordenado.** Con `ordered: true`, que es el valor por defecto,
   un fallo a mitad **deja insertado lo anterior**: no es una transacción
5. **`updateMany` con filtro vago.** `matchedCount` es la señal de que se ha
   tocado más de lo previsto, y se lee *después* de haber escrito

Antes de un `update` o `delete` masivo, ejecutar el filtro solo, con `find` y
`countDocuments`. Si el número no es el esperado, el filtro está mal y todavía
no se ha roto nada.

# 8 · Índices y planes de ejecución

## Crear y consultar índices

``` js
db.students.createIndex({ name: 1 }, { unique: true })
db.students.dropIndex("name_1")
db.students.getIndexes()
```

| Tipo | Para qué |
|---|---|
| Ascendente (`1`) / descendente (`-1`) | Igualdad, rangos y ordenación |
| Compuesto | Varios campos, en un orden que importa |
| `text` | Búsqueda de palabras |
| `2d` / `2dsphere` | Consultas geoespaciales |
| `hashed` | Distribución en colecciones repartidas |
| Parcial / disperso | Solo los documentos que cumplen una condición |
| TTL | Caducidad automática de documentos |
| `vector` | Búsqueda por similitud (tema 5) |

## Medir antes de optimizar

``` js
db.restaurants.find({ cuisine: "Bakery", borough: "Bronx" })
              .explain("executionStats")
```

Lo que hay que mirar en la salida:

| Campo | Qué dice |
|---|---|
| `stage` | `COLLSCAN` recorre la colección; `IXSCAN` usa un índice |
| `totalKeysExamined` | Entradas de índice leídas |
| `totalDocsExamined` | Documentos leídos |
| `nReturned` | Documentos devueltos |
| `executionTimeMillis` | Tiempo |

- El objetivo es que `totalDocsExamined` se acerque a `nReturned`

## La regla del prefijo

Con un índice compuesto `{ cuisine: 1, borough: 1 }`:

| Consulta | ¿Usa el índice? |
|---|---|
| Filtra por `cuisine` | Sí |
| Filtra por `cuisine` y `borough` | Sí |
| Filtra por `cuisine`, ordena por `borough` | Sí |
| Filtra **solo** por `borough` | **No** |

- Un índice compuesto sirve para los **prefijos** de su lista de campos, no para cualquier subconjunto
- De ahí el orden recomendado: primero los campos de **igualdad**, después el de **ordenación**, y por último los de **rango**

# 9 · Ejercicios propuestos

## Consultas básicas

**T2C-05.** Devuelva los alojamientos que **no** tengan una puntuación superior
a 50. Cuente cuántos son con `$not: { $gt: 50 }` y cuántos con `$lte: 50`. Los
números no coinciden: explique exactamente por qué.

**T2C-07.** Restaurantes con alguna inspección de grado `C`. Después, los que
tengan una inspección que sea de grado `C` **y** con más de 30 puntos **en la
misma inspección**. Ejecute las dos y explique la diferencia.

## Arrays y proyección

**T2C-11.** Filtre los documentos de `bios` por el premio *W. W. McDowell
Award* de 1967, pero devuelva en la proyección el premio de **1975**. Explique
por qué `{ "awards.$": 1 }` no sirve para esto.

**T2C-14.** Inserte en la posición 2 del array `sport_preferences` dos
elementos y deje el array ordenado por `priority` ascendente, **en una sola
consulta**.

## Índices y rendimiento

**T2C-17.** Ejecute `explain("executionStats")` sobre una consulta que filtre
por `cuisine` y `borough` antes y después de crear el índice adecuado. Anote
`stage`, `totalKeysExamined`, `totalDocsExamined` y `executionTimeMillis` en
las dos ejecuciones, y explique la transición `COLLSCAN` → `IXSCAN`.

**T2C-18.** Con un índice compuesto `{ cuisine: 1, borough: 1 }`, compruebe con
`explain()` si sirve para una consulta que filtra solo por `borough`, y para una
que filtra por `cuisine` y ordena por `borough`. Enuncie la regla del prefijo.

## Cómo trabajar los ejercicios

- La base de datos se levanta desde la raíz del repositorio:

``` bash
docker compose up -d mongo
```

- Los datasets y cómo cargarlos están en `datasets/README.md`
- Las consultas de estas diapositivas están en `consultas/`, ejecutables desde `mongosh`
- El enunciado completo, con solución y rúbrica, en `ejercicios.qmd`
