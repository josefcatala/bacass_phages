# Integración inicial de KmerFinder con INPHARED

Fecha: 19 de diciembre de 2026. Rama: `feature/kmerfinder-phages`.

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

## Pendiente de evaluar con datos reales

- Preparar una edición fijada de INPHARED, con FASTA/TSV concordantes; registrar
  consumo de memoria, espacio y tiempo de indexación y búsqueda.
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
