# Integración inicial de KmerFinder con INPHARED

Fecha: 19 de diciembre de 2026. Rama: `feature/kmerfinder-phages`.

## Corrección del aviso de `.first()`, 20 de diciembre de 2026

- [x] Corregir el aviso redundante de `.first()` al validar la base INPHARED.

El aviso se originaba en `subworkflows/local/reads_kmerfinder_inphared/main.nf`,
donde se aplicaba `.first()` después de validar la base:

```text
The operator `first` is useless when applied to a value channel which returns a single value by definition
```

Lo introdujimos en el commit `654bf36` al integrar INPHARED; no procede del
repositorio original.

El pipeline principal entrega la base mediante `channel.value(...)`. Las pruebas
nativas también reciben un canal valor: el proceso que prepara la base se invoca
con dos entradas de tipo valor, y los logs anteriores confirmaban el mismo aviso.
Se elimina únicamente el `.first()` redundante; `map` conserva el canal valor y
la validación de la base. No se añade otra conversión en las pruebas.

La entrada `database` queda documentada como un canal valor con una única base
reutilizable por todas las muestras. Las cuatro pruebas nativas comprueban la
ausencia del aviso; la de varias muestras exige tres búsquedas y tres estados de
selección independientes, incluyendo una muestra sin hit. La prueba del pipeline
principal comprueba también la ausencia del aviso con su `channel.value(...)`.

Validación de la corrección en `fix/inphared-value-channel`: **ocho pruebas
nf-test correctas** con Nextflow 26.10.8 y Singularity: cuatro pruebas nativas,
tres del pipeline principal y una de compatibilidad bacteriana. Pasan también
los controles de formato y Nextflow Lint. Comando utilizado:

```bash
nf-test test tests/kmerfinder_inphared.nf.test \
    tests/kmerfinder_inphared_pipeline.nf.test \
    tests/kmerfinder_bacteria_compat.nf.test --ci --profile +singularity
```

## Contexto del incremento inicial

Este incremento implementa la opción INPHARED elegida por el usuario tras el
[estudio de alternativas](kmerfinder_phage_database_options.md). La configuración
bacteriana sigue siendo la predeterminada. Se han usado herramientas reales con
secuencias sintéticas; todavía no se ha preparado ni evaluado una edición completa
de INPHARED ni los datos del usuario.

La edición prevista para la primera construcción completa queda fijada en
**14Apr2025**, colección `excluding_refseq`, en
[assets/inphared_release.json](../../assets/inphared_release.json). Se ha añadido
una [guía reproducible de preparación para KmerFinder y QUAST](../inphared_database.md).
La etiqueta validada en los ensayos sigue siendo `synthetic-v1`; la fijación de
una edición real no implica que ya se haya descargado o evaluado.

## Preparación y contrato de la base

`bin/kmerfinder_inphared.py prepare` consume FASTA y TSV locales de una misma
edición, opcionalmente comprimidos. El TSV requiere `Accession` y `Description`;
se conserva `Classification` y, si existen, TaxID y Species. Los campos ausentes
se registran como `unknown`; no se asigna taxonomía a partir del hospedador.

La herramienta rechaza accesiones duplicadas, secuencias inválidas, genomas sin
metadatos y destinos existentes. Construye en un directorio temporal y publica
el directorio terminado mediante un renombrado. No elimina secuencias idénticas
con distintas accesiones: para omitir duplicados RefSeq se recomienda el par de
entradas `excluding_refseq` de INPHARED. Se conserva exactamente la accesión
recibida, tenga o no sufijo de versión.

La compatibilidad se comprobó con KmerFinder 3.0.2 y KMA 1.4.3 del contenedor
`kmerfinder:3.0.2--hdfd78af_0`. El comando probado es:

```bash
kma index -i references.fna -o phages.ATG -k 16 -Sparse ATG
```

El directorio preparado contiene:

- `phages.ATG.{comp.b,length.b,name,seq.b}`: índice sparse compatible.
- `phages.tax`: metadatos compatibles con la salida extendida de KmerFinder.
- `references.fna`: FASTA normalizado, sin GFF.
- `references.tsv`: accesiones, metadatos, offsets y hashes de cada registro FASTA.
- `manifest.json`: formato `bacass-inphared-kmerfinder-v1`, etiqueta de edición,
  fuente, entradas, número de registros, versiones, comando y hashes.

La etiqueta de edición la proporciona el usuario; los hashes identifican los
archivos concretos. `validate --verify-hashes` permite comprobar toda la base.
El arranque del pipeline comprueba estructura y formato; cada extracción verifica
el hash de la tabla de offsets y del registro seleccionado. No se recalculan todos
los hashes binarios en cada muestra. Para conservar la reproducibilidad y el
comportamiento de `-resume`, tratar cada directorio preparado como inmutable y
usar otro directorio al cambiar de colección o edición.

## Búsqueda y consumidores

`READS_KMERFINDER_INPHARED` recibe los mismos canales de lecturas y ensamblajes
que el flujo anterior. El módulo de búsqueda existente recibe `phages` en lugar
de `bacteria` y una base reutilizable por todas las muestras. La selección usa el
TXT para preservar la accesión; no depende de las claves por descripción del JSON
nativo, que pueden coincidir entre referencias.

La política es elegir, por muestra, el primer hit del orden nativo que supere
ambos umbrales de cobertura configurados. Cero es el valor predeterminado: no se
ha establecido un umbral biológico universal. Se conserva la clasificación aunque
ningún hit pase los filtros. Los ensamblajes se asocian mediante `meta.sample`,
conservando ensamblador y pulido, y se agrupan por la accesión seleccionada para
QUAST. No hay votación por especie entre muestras ni descarga de NCBI.

QUAST general sigue ejecutándose; la comparación con referencia solo recibe
ensamblajes con una referencia aceptada. El GFF es una lista vacía. La modalidad
automática de Liftoff se rechaza por carecer de anotaciones; la modalidad con
FASTA/GFF proporcionados por el usuario sigue disponible. CheckV y Pharokka
conservan sus canales y bases independientes.

El resumen de KmerFinder conserva el formato nativo para no romper consumidores.
En INPHARED, `# Assembly` significa accesión de secuencia y `Species` es la
descripción de la referencia. CSV y MultiQC muestran «reference accession» y
explican que la descripción no es una asignación de especie. La selección real,
que puede diferir del primer hit al filtrar coberturas, queda en el JSON por
muestra. La procedencia de la base queda en `pipeline_info/kmerfinder_database.json`.

## Validación reproducible

Se utiliza el Nextflow solicitado por el usuario:
`/home/egbiosca/Software/Nextflow_26.10.8/nextflow`.

```bash
python -m unittest discover -s tests -p 'test_*.py'
nf-test test tests/kmerfinder_inphared.nf.test \
    tests/kmerfinder_inphared_pipeline.nf.test \
    tests/kmerfinder_bacteria_compat.nf.test --ci --profile +singularity
```

Las pruebas unitarias cubren integridad, accesiones con/sin guion bajo, selección
por ambas coberturas, ausencia de hits, corrupción, metadatos incompletos y
conservación de bases existentes. Las pruebas nativas construyen el índice con
KMA, ejecutan KmerFinder, recuperan el FASTA y generan QUAST y el MultiQC de dos
pasadas. Cubren lecturas FASTQ pareadas, varias muestras sobre una base, hits
parciales y cero hits. Las pruebas del pipeline principal usan stubs y comprueban
las rutas de procesos, publicación y errores de configuración.

Se comprueban también las regresiones existentes de CheckV, Pharokka y MultiQC.
Resultado del incremento: 15 pruebas Python y 30 pruebas nf-test correctas,
incluyendo esas regresiones y la ruta bacteriana predeterminada con stubs.
Estas pruebas demuestran formatos y conexiones; no constituyen una validación
biológica ni una medición de memoria, tiempo o precisión sobre la base completa.

## Instantánea INPHARED2/NCBI del 19 de diciembre de 2026

Se revisaron los descargadores oficiales de `amillard/INPHARED2`, fijando el
commit `09ed8d86dd36485289ebd6ab45492534faae4f5f`. El descargador original omite
accesiones si su directorio ya existe, incluso vacío, y puede finalizar con
archivos ausentes; su `--dry-run` no escribe el informe TSV. El descargador
genérico permite seleccionar FNA, pero sigue dependiendo del endpoint de CLIMB.
Ambos endpoints HTTPS comprobados agotaban el tiempo de conexión desde este equipo.

Se archivó una exportación completa de PhageBank: 38.053 filas y 25 campos.
La exclusión de accesiones `NC_`, siguiendo el código oficial, produjo 32.432
filas. Su identidad con el TSV fechado de S3 sigue sin verificarse. Tras
autorización explícita, `bin/inphared_ncbi_snapshot.py` recuperó todas las
secuencias desde NCBI como una instantánea nueva, sin sustituir el registro
histórico de `14Apr2025` ni modificar las bases anteriores.

El descargador resuelve versiones y longitudes con ESummary, conserva respuestas
de EFetch, verifica secuencias y hashes, aplica reintentos y un límite global de
2,5 peticiones/s, y reanuda por lotes bajo bloqueo exclusivo. Las versiones ya
resueltas quedan fijadas. No publica un manifiesto final si falta algún lote.
La correspondencia original/versionada y 25 discrepancias de longitud se
conservan junto con los metadatos originales. No se recalculan sus anotaciones.

Instalación: `/home/egbiosca/Databases/inphared/ncbi-2026-12-19_inphared2-29Nov2026_excluding-refseq`.
Etiqueta: `INPHARED2-29Nov2026-excluding_refseq-NCBI-2026-12-19`.
Las 32.432 claves del índice KMA y del sketch MASH coinciden exactamente con las
accesiones versionadas de la instantánea. KmerFinder recuperó `AB008550.1` con
100 % de ambas coberturas; su FASTA seleccionado produjo en QUAST 100 % de
fracción genómica y cero sustituciones/indels; MASH devolvió distancia cero.
Esta búsqueda de un genoma incluido prueba compatibilidad técnica de la base
completa, no rendimiento de identificación de muestras nuevas.

El helper conserva el proveedor real y el contexto de adquisición en el
manifiesto preparado; admite `NCBI_TaxID` sin reemplazar los campos originales.
El formato de base y el selector `kmerfinder_db_type: inphared` siguen siendo
compatibles. MASH dispone de un sketch independiente; no se ha añadido una ruta
MASH al pipeline ni se ha sustituido la base de Pharokka.

Validación de este incremento: **26 pruebas Python y cuatro pruebas nativas
nf-test/Singularity** correctas. Código, respuestas, versiones, imágenes, comandos
y hashes están archivados fuera de Git. La [guía](../inphared_database.md) explica
adquisición, reanudación, reconstrucción y uso. El registro reproducible está en
[assets/inphared2_release.json](../../assets/inphared2_release.json).

## Validación con tres fagos, 20 de diciembre de 2026

Se revisó en modo lectura la ejecución `pharokka7b`, realizada por el usuario con
lecturas largas de `8BA`, `4AA` y `14B`, submuestreo Rasusa y los siete
ensambladores compatibles: Autocycler, Canu, Dragonflye, Flye, Miniasm, Raven y
Unicycler. Los resultados y tareas se conservan en:

- `/home/jfcatala/Proyectos/fagos/20261215_test_v2.7.0_BORRAR/resultados_fagos20250409_pharokka7b`.
- `/home/jfcatala/Proyectos/fagos/20261215_test_v2.7.0_BORRAR/work_fagos20250409_pharokka7b`.
- Traza: `pipeline_info/execution_trace_2026-12-20_07-47-25.txt`.
- Parámetros: `pipeline_info/params_2026-12-20_07-47-30.json`.

La ejecución terminó con **339 tareas completadas, cero fallos, cero tareas
ignoradas y cero tareas recuperadas de caché**. El aviso de `.first()` apareció,
pero no se observó pérdida de muestras ni asignación cruzada de referencias:

Las coberturas de la tabla son las de KmerFinder.

| Muestra | Referencia | Consulta (%) | Plantilla (%) | Ensamblajes QUAST |
| ------- | ---------- | ------------ | ------------- | ----------------- |
| 8BA     | PZ019800.1 | 65,00        | 100,00        | 7                 |
| 4AA     | PZ019799.1 | 65,26        | 99,65         | 7                 |
| 14B     | PZ019802.1 | 68,04        | 99,73         | 7                 |

Se contrastaron las tres tareas de KmerFinder y las tres extracciones de
referencia con sus comandos y enlaces de `work`: cada muestra usó sus propias
lecturas Rasusa y la misma instalación INPHARED2/NCBI. Los hashes de los tres
FASTA publicados coinciden con sus JSON de selección. Cada tarea QUAST por
referencia recibió exclusivamente los siete ensamblajes de la muestra asociada.
MultiQC contiene las tres filas de muestra, las tres accesiones seleccionadas y
las 21 filas de comparación de ensamblajes.

Esta comprobación valida el recorrido completo para estas tres muestras y esta
configuración. No demuestra equivalencia entre todos los ensambladores ni cubre
los modos de lecturas cortas, híbridas o `auto`. Esta ejecución es la referencia
anterior a la corrección del aviso descrita al principio del documento; sus
resultados y su directorio de trabajo se conservan sin cambios.

## Pendiente de ampliar con datos reales

- Recuperar los FASTA oficiales fechados de INPHARED2 cuando estén accesibles
  y comparar su identidad con esta instantánea independiente. Medir de forma
  sistemática memoria, espacio, tiempo de búsqueda y precisión.
- Probar fagos presentes, parientes distantes, mezclas y ADN del hospedador;
  evaluar ambigüedad y umbrales antes de interpretar una referencia como apropiada.
- Comprobar la ejecución real completa con lecturas largas, `hybrid`, modo `auto`
  y varios ensambladores. La conexión de canales es compartida, pero los nuevos
  ensayos nativos de este incremento no sustituyen esa evaluación.
- Considerar búsqueda por contig y una colección complementaria del hospedador
  como desarrollos separados. No se han incorporado en este incremento.

## Fuentes

- [INPHARED](https://github.com/RyanCook94/inphared): archivos FASTA/TSV y política
  sobre duplicados; el código `inphared.pl` permite verificar sus cabeceras TSV.
- [KMA](https://github.com/genomicepidemiology/kma/blob/master/README.md): indexación;
  la ayuda y los binarios del contenedor fijado se probaron directamente.
- `kmerfinder.py` del contenedor fijado: formato taxonómico y columnas extendidas.
- [Uso y parámetros](../usage.md#kmerfinder-with-inphared-phage-references).
