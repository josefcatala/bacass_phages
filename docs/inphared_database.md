# Preparar INPHARED2 y la instantánea NCBI para KmerFinder y QUAST

## Colección y procedencia

La instalación de este equipo utiliza **metadatos de INPHARED2 `29Nov2026`**
y **secuencias recuperadas de NCBI en una instantánea nueva**, iniciada el
19 de diciembre de 2026. Su etiqueta es
`INPHARED2-29Nov2026-excluding_refseq-NCBI-2026-12-19`.
El registro está en [assets/inphared2_release.json](../assets/inphared2_release.json).

Se conservó una exportación de [PhageBank](https://phagebank.uk/inphared2/)
del 19 de diciembre con 38.053 registros y 25 campos. La selección contiene
32.432 accesiones: se excluyeron las 5.621 que empiezan por `NC_`, siguiendo
la función `is_refseq()` del código oficial fijado en el commit
`09ed8d86dd36485289ebd6ab45492534faae4f5f`.

La identidad de esta exportación con el TSV fechado de S3 **no está verificada**.
Tampoco se afirma que las secuencias recuperadas de NCBI sean idénticas a los
FASTA de la edición oficial: CLIMB agotaba el tiempo de conexión desde este
equipo al preparar la instalación. La tabla curada selecciona las accesiones;
NCBI proporciona las secuencias y sus versiones concretas.

La propuesta anterior `14Apr2025` queda conservada en
[su registro histórico](../assets/inphared_release.json); no se ha sustituido
silenciosamente ni se ha descargado como parte de esta instalación.

## 1. Rutas y herramientas

Los bloques siguientes se ejecutan en Bash. Los contenedores ya deben estar
disponibles. Python 3 usa únicamente la biblioteca estándar para la adquisición.

```bash
BACASS_REPO=/home/jfcatala/Proyectos/bacass_phages
INPHARED_ROOT=/home/egbiosca/Databases/inphared
INPHARED_LABEL=INPHARED2-29Nov2026-excluding_refseq-NCBI-2026-12-19
INPHARED_SNAPSHOT="$INPHARED_ROOT/ncbi-2026-12-19_inphared2-29Nov2026_excluding-refseq"
INPHARED_SELECTION="$INPHARED_ROOT/29Nov2026/derived/phagebank_2026-12-19_excluding_refseq.tsv"
INPHARED_DB="$INPHARED_SNAPSHOT/kmerfinder"
KMERFINDER_IMAGE=/home/jfcatala/Proyectos/singularity/depot.galaxyproject.org-singularity-kmerfinder-3.0.2--hdfd78af_0.img
QUAST_IMAGE=/home/jfcatala/Proyectos/singularity/community-cr-prod.seqera.io-docker-registry-v2-blobs-sha256-a5-a515d04307ea3e0178af75132105cd36c87d0116c6f9daecf81650b973e870fd-data.img
MASH_IMAGE=/home/jfcatala/Proyectos/singularity/depot.galaxyproject.org-singularity-pharokka-1.9.1--pyhdfd78af_0.img
```

Las secuencias, respuestas de NCBI e índices se guardan fuera de Git. Conservar
espacio para las respuestas FASTA, el FASTA combinado, las referencias locales
y los índices; la suma de longitudes del TSV seleccionado es 2.163.690.907 bases.

## 2. Recuperar las secuencias o reanudar la adquisición

Usar la selección archivada, cuyo SHA-256 es
`6b023691bb74424ad928ebd39febd8a9de1d499b9050de446fed83c00b7c97f3`.
La exportación original completa tiene SHA-256
`ae6d88ace191bbe65ba92bde0875c1ed49977d11582a3b0708b716be270eb2f5`.
La URL exacta de exportación, fecha y filtro se conservan en
`29Nov2026/manifests/phagebank_snapshot_2026-12-19.json` y en la carpeta
`provenance/` de la instantánea. Una exportación futura de la web puede cambiar;
para reproducir esta selección se necesita el TSV archivado.

```bash
python3 "$BACASS_REPO/bin/inphared_ncbi_snapshot.py" \
    --metadata "$INPHARED_SELECTION" \
    --outdir "$INPHARED_SNAPSHOT" \
    --label "$INPHARED_LABEL" \
    --workers 3
```

El descargador usa ESummary para resolver cada `accession.version` y longitud,
y EFetch para recuperar exactamente esas versiones. Trabaja en lotes de hasta
100 genomas, con un límite compartido de 2,5 peticiones por segundo y reintentos
con espera. Guarda las respuestas originales, hashes SHA-256 y fechas UTC.
Rechaza accesiones sustituidas, duplicados, secuencias incompletas y caracteres
inválidos. Las longitudes de los FASTA deben coincidir con las de NCBI.

El mismo comando reanuda una adquisición interrumpida: verifica los lotes
terminados y conserva las versiones ya resueltas. Un bloqueo impide ejecutar dos
adquisiciones sobre el mismo directorio. No se pueden cambiar la selección, su
hash, etiqueta o tamaño de lote al reanudar. Si hay registros no recuperados,
`progress.json` recoge sus lotes y el proceso termina con error; no publica
`manifest.json` ni presenta la colección como completa.

Después de completarse, repetir el comando verifica los hashes del FASTA,
metadatos y tabla de accesiones sin volver a descargarlos. Una adquisición
nueva desde accesiones sin versión puede resolver versiones distintas: debe
tener otra etiqueta y otro directorio. Archivar los archivos exactos es necesario
para reproducir el contenido, además de conservar los identificadores.

La estructura resultante es:

```text
ncbi-2026-12-19_inphared2-29Nov2026_excluding-refseq/
├── selection.tsv                 # Selección original sin modificar
├── plan.json                     # Identidad y hash de la selección
├── batches/                      # ESummary, EFetch, resolución y hashes por lote
├── runs/                         # Código y registro de las ejecuciones del descargador
├── genomes.fna                   # FASTA combinado, accession.version de NCBI
├── metadata.tsv                  # Metadatos de búsqueda con claves versionadas
├── accessions.tsv                # Correspondencia original/versionada y hash de secuencia
├── manifest.json                 # Finalización, archivos, hashes y discrepancias
├── provenance/                   # Exportación, manifiestos, código e imágenes utilizados
├── acquisition_context.json      # Procedencia combinada para la base preparada
├── kmerfinder/                   # Índice KMA y referencias locales para QUAST
├── mash/                         # Sketch independiente por genoma
└── validation/                   # Pruebas reales y sus resultados
```

`metadata.tsv` conserva los campos originales de PhageBank y guarda su clave en
`INPHARED_Accession`; `Accession` pasa a ser la versión resuelta en NCBI.
`NCBI_Length`, `NCBI_TaxID` y `NCBI_Description` identifican los datos actuales.
`Genome Length (bp)` conserva el dato original: las diferencias de longitud se
enumeran en `manifest.json`. Los resultados curados, como CheckV y TaxMyPhage,
son los de PhageBank y no se han vuelto a calcular para las secuencias de NCBI.
La clasificación para KmerFinder se compone de los rangos taxonómicos originales;
no se deriva del hospedador ni se confunde con las predicciones de TaxMyPhage.

## 3. Preparar KmerFinder y las referencias de QUAST

Conservar conjuntamente el manifiesto de adquisición, el origen de los metadatos
y las herramientas utilizadas. En esta instalación se archivan en `provenance/`.
Crear el contexto combinado una sola vez, después de completar la descarga:

```bash
python3 - "$INPHARED_SNAPSHOT" <<'PY'
import hashlib
import json
import sys
from pathlib import Path

root = Path(sys.argv[1])
destination = root / "acquisition_context.json"
if destination.exists():
    raise SystemExit("El contexto ya existe; conservarlo y verificarlo")
sources = [root / "manifest.json", root / "provenance/phagebank_snapshot_2026-12-19.json", root / "provenance/tools.json"]
context = {"metadata_release_claim": "29Nov2026", "sequence_provider": "NCBI nuccore",
           "official_release_sequence_identity": "unverified", "sources": {}}
for path in sources:
    data = path.read_bytes()
    context["sources"][str(path.relative_to(root))] = {
        "sha256": hashlib.sha256(data).hexdigest(), "data": json.loads(data)}
destination.write_text(json.dumps(context, indent=2) + "\n")
PY

singularity exec -B "$BACASS_REPO" -B "$INPHARED_SNAPSHOT" \
    "$KMERFINDER_IMAGE" python3 "$BACASS_REPO/bin/kmerfinder_inphared.py" prepare \
    --fasta "$INPHARED_SNAPSHOT/genomes.fna" \
    --metadata "$INPHARED_SNAPSHOT/metadata.tsv" \
    --release "$INPHARED_LABEL" \
    --source inphared2 --sequence-source ncbi \
    --source-manifest "$INPHARED_SNAPSHOT/acquisition_context.json" \
    --outdir "$INPHARED_DB"

python3 "$BACASS_REPO/bin/kmerfinder_inphared.py" validate \
    --database "$INPHARED_DB" --verify-hashes \
    > "$INPHARED_SNAPSHOT/provenance/database_validation.json"
```

Para otra instalación, registrar también el commit y estado de Git, copiar la
receta y guardar los hashes de las imágenes con `sha256sum`. `tools.json` conserva
esos datos para esta instalación; los scripts guardados y sus hashes identifican
también el código pendiente de commit. No regenerar sumas para ocultar diferencias:
las verificaciones se hacen contra los hashes archivados.

El preparador usa KMA **1.4.3**, del contenedor de KmerFinder **3.0.2**, con
`kma index -k 16 -Sparse ATG`. Crea `phages.ATG.*`, `phages.tax`,
`references.fna`, `references.tsv` y `manifest.json`. Este último conserva la
etiqueta, proveedor real, hashes de entradas y salidas, comando y contexto de
adquisición. Conserva todas las accesiones suministradas, aunque compartan secuencia.

El directorio de salida de `prepare` debe ser nuevo. Para reutilizar una base
terminada ejecutar solo `validate`. Una selección o contenido distinto requiere
otro directorio; conservar las bases terminadas como inmutables.

## 4. Utilizar la base en el pipeline

Añadir al YAML de parámetros:

```yaml
skip_kmerfinder: false
kmerfinder_db_type: inphared
kmerfinderdb: /home/egbiosca/Databases/inphared/ncbi-2026-12-19_inphared2-29Nov2026_excluding-refseq/kmerfinder
kmerfinder_min_template_coverage: 0.0
kmerfinder_min_query_coverage: 0.0
```

El valor del selector sigue siendo `inphared`, también para esta colección de
metadatos INPHARED2 y secuencias NCBI. CheckV y Pharokka conservan sus propios
parámetros y bases. Lanzar el fork local con
`/home/egbiosca/Software/Nextflow_26.10.8/nextflow run "$BACASS_REPO"` y los
demás argumentos de la ejecución. El remoto `nf-core/bacass -r 2.7.0` no contiene
esta integración. Nextflow no descarga ni actualiza esta base durante el análisis.

**QUAST utiliza FASTA de referencia; no necesita un segundo índice.** El pipeline
busca con KmerFinder una vez por muestra, selecciona el primer hit que pase ambos
umbrales y extrae su FASTA de `references.fna`. Después agrupa los ensamblajes
por referencia seleccionada. No se debe pasar toda la colección como un único
genoma de referencia de cada muestra. Los umbrales cero conservan el primer hit;
no constituyen un criterio biológico validado de aceptación.

Se conservan el manifiesto en `pipeline_info/kmerfinder_database.json`, informes
de búsqueda, `taxonomy/kmerfinder/selected_references/{muestra}/*.reference.fna`
y el JSON de selección con accesión, hash, edición, ranking y coberturas.
QUAST general sigue en `assembly_qc/quast/overall/` y las comparaciones en
`assembly_qc/quast/per_reference/`. Sin hit aceptable continúa QUAST sin referencia.
No se genera GFF; Liftoff automático desde KmerFinder no está disponible en este modo.

## 5. Extraer una referencia y ejecutar QUAST por separado

Usar el FASTA y JSON publicados por el pipeline, o repetir la selección desde
el informe nativo utilizando la misma base y umbrales:

```bash
mkdir -p "$INPHARED_SNAPSHOT/selected_references"
python3 "$BACASS_REPO/bin/kmerfinder_inphared.py" reference \
    --database "$INPHARED_DB" \
    --report /ruta/resultados/taxonomy/kmerfinder/MUESTRA/MUESTRA_results.txt \
    --out-prefix "$INPHARED_SNAPSHOT/selected_references/MUESTRA" \
    --min-template-coverage 0.0 --min-query-coverage 0.0
```

Comprobar que `selected` es `true` en el JSON antes de ejecutar:

```bash
singularity exec -B "$INPHARED_SNAPSHOT" -B /ruta/ensamblajes \
    "$QUAST_IMAGE" quast.py --threads 4 \
    -r "$INPHARED_SNAPSHOT/selected_references/MUESTRA.reference.fna" \
    --output-dir "$INPHARED_SNAPSHOT/quast/MUESTRA" \
    /ruta/ensamblajes/MUESTRA.fasta
```

Se pueden añadir varios ensamblajes de la muestra. Para QUAST sin referencia,
omitir `-r` y utilizar otra salida. Conservar comandos, imágenes, ensamblajes,
umbrales y JSON. Las diferencias respecto de una referencia no demuestran por
sí solas un error de ensamblaje.

## 6. Crear un sketch MASH independiente

El sketch MASH y el índice KMA son formatos distintos. Para construir un sketch
por genoma a partir de las mismas secuencias:

```bash
mkdir -p "$INPHARED_SNAPSHOT/mash"
singularity exec -B "$INPHARED_SNAPSHOT" "$MASH_IMAGE" \
    mash sketch -i -p 4 -o "$INPHARED_SNAPSHOT/mash/references" \
    "$INPHARED_SNAPSHOT/genomes.fna"
singularity exec -B "$INPHARED_SNAPSHOT" "$MASH_IMAGE" \
    mash info -t "$INPHARED_SNAPSHOT/mash/references.msh" \
    > "$INPHARED_SNAPSHOT/mash/info.tsv"
```

La imagen indicada contiene MASH **2.3**. `-i` produce un sketch por secuencia,
con identificadores `accession.version` que se pueden cruzar con `metadata.tsv`.
Conservar el comando, versión y hash de `.msh` en su manifiesto. Este sketch no
sustituye la base completa de Pharokka y todavía no incorpora una ruta de
identificación MASH al pipeline.

## Validación y límites

El 19 de diciembre de 2026 se completó la adquisición de **32.432/32.432**
genomas, sin accesiones ausentes. Se registraron **25 diferencias de longitud**
respecto de PhageBank; la lista completa está en `manifest.json`. Los nombres de
los índices KMA y MASH coinciden exactamente con las 32.432 accesiones versionadas.

La búsqueda del genoma incluido `AB008550.1` contra la base completa recuperó esa
misma accesión con 100 % de cobertura de consulta y plantilla. La referencia
extraída produjo en QUAST 100 % de fracción genómica y cero sustituciones e
indels; MASH devolvió distancia cero. Los comandos y resultados están en
`validation/summary.json`. Han pasado 26 pruebas Python y cuatro pruebas nativas
Nextflow/Singularity de KmerFinder. Esta comprobación de la base completa no
sustituye una ejecución completa con lecturas experimentales.

Las búsquedas contra secuencias incluidas en la propia base verifican
compatibilidad técnica, no la identificación de muestras nuevas, pureza,
especificidad de especie ni umbrales biológicos. Los datos curados de PhageBank
no se han recalculado para esta instantánea NCBI.

- [Código oficial INPHARED2 y descargadores](https://github.com/amillard/INPHARED2).
- [NCBI: uso de E-utilities y límites de peticiones](https://www.ncbi.nlm.nih.gov/books/NBK25497/).
- [NCBI: ESummary y EFetch](https://www.ncbi.nlm.nih.gov/books/NBK25499/).
- [Manual oficial de QUAST](https://quast.sourceforge.net/docs/manual.html).
- [Registro de implementación](development/kmerfinder_inphared_integration.md).
