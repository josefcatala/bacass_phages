# Preparar INPHARED para KmerFinder y QUAST

## Edición fijada y estado

La edición prevista para construir la primera base completa de este fork es
**INPHARED `14Apr2025` (14 de abril de 2025)**, colección `excluding_refseq`.
Queda registrada en [assets/inphared_release.json](../assets/inphared_release.json),
con los dos nombres de archivo y sus URLs fechadas. Los enlaces proceden del
[repositorio de INPHARED](https://github.com/RyanCook94/inphared). Esta elección
fija una edición concreta, sin depender de un enlace `latest`.

**Estado real:** la colección completa todavía no se ha descargado ni validado
en este proyecto. Las pruebas realizadas usan `synthetic-v1`, con secuencias
inventadas. Las sumas SHA-256 de la colección completa se obtendrán al descargarla;
no se han supuesto valores para archivos que aún no tenemos. La disponibilidad
efectiva del servidor también debe comprobarse al realizar la descarga.
En la comprobación del 19 de diciembre de 2026 se localizaron los enlaces
fechados en el README oficial, pero la conexión HTTPS al archivo de metadatos
agotó su tiempo de espera. Por eso se registran como fuentes previstas y no como
descargas verificadas.

| Componente                     | Dato que se conserva                                                                  |
| ------------------------------ | ------------------------------------------------------------------------------------- |
| Colección INPHARED             | `14Apr2025`, variante `excluding_refseq`                                              |
| Entradas                       | `14Apr2025_genomes_excluding_refseq.fa.gz` y `14Apr2025_data_excluding_refseq.tsv.gz` |
| Búsqueda                       | KmerFinder 3.0.2, contenedor `kmerfinder:3.0.2--hdfd78af_0`                           |
| Indexación comprobada          | KMA 1.4.3, `-k 16 -Sparse ATG`                                                        |
| Evaluación de ensamblajes      | QUAST 5.3.0, imagen fijada en el módulo del pipeline                                  |
| Motor del pipeline             | `/home/egbiosca/Software/Nextflow_26.10.8/nextflow`                                   |
| Identidad exacta del contenido | Hashes de entradas, índice, FASTA y metadatos en `manifest.json`                      |

La fecha identifica la **edición de los datos**; no es la versión del programa
`inphared.pl`. Si se decide usar otra edición, hay que actualizar el registro,
conservar su FASTA/TSV concordantes y crear otro directorio de base.

## 1. Rutas y herramientas

Los siguientes bloques se ejecutan en Bash, en la misma sesión. Las rutas del
repositorio y los contenedores corresponden a este equipo. La ubicación de la
base es una propuesta; puede cambiarse antes de empezar. Se necesitan Python 3,
curl, gzip, sha256sum y Singularity.

```bash
BACASS_REPO=/home/jfcatala/Proyectos/bacass_phages
INPHARED_RELEASE=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["release"])' "$BACASS_REPO/assets/inphared_release.json")
INPHARED_ROOT="/home/jfcatala/Proyectos/fagos/databases/inphared/$INPHARED_RELEASE"
INPHARED_SOURCE="$INPHARED_ROOT/source"
INPHARED_DB="$INPHARED_ROOT/kmerfinder"
INPHARED_PROVENANCE="$INPHARED_ROOT/provenance"
KMERFINDER_IMAGE=/home/jfcatala/Proyectos/singularity/depot.galaxyproject.org-singularity-kmerfinder-3.0.2--hdfd78af_0.img
QUAST_IMAGE=/home/jfcatala/Proyectos/singularity/community-cr-prod.seqera.io-docker-registry-v2-blobs-sha256-a5-a515d04307ea3e0178af75132105cd36c87d0116c6f9daecf81650b973e870fd-data.img

mkdir -p "$INPHARED_SOURCE" "$INPHARED_PROVENANCE"
```

La base preparada no debe existir al ejecutar `prepare`. Para reutilizar una
base terminada, ir directamente a la verificación del paso 3. Los contenedores
deben estar disponibles; estos comandos no los descargan.

## 2. Descargar y conservar las entradas de la edición

El bloque lee los nombres y URLs del registro, descarga a archivos temporales y
comprueba la integridad gzip antes de renombrarlos. Se detiene si ya hay un
archivo de destino; no sustituye una descarga conservada de una ejecución anterior.
Si una descarga falla, resolver la disponibilidad del servidor antes de continuar.

```bash
python3 - "$BACASS_REPO/assets/inphared_release.json" "$INPHARED_SOURCE" <<'PY'
import json
import subprocess
import sys
from pathlib import Path

registry = json.loads(Path(sys.argv[1]).read_text())
source = Path(sys.argv[2])
for entry in registry["inputs"].values():
    destination = source / entry["filename"]
    if destination.exists():
        raise SystemExit(f"El archivo ya existe; conservarlo y verificarlo: {destination}")
    partial = destination.with_name(destination.name + ".part")
    subprocess.run([
        "curl", "--fail", "--location", "--retry", "3",
        "--connect-timeout", "30", "--max-time", "3600",
        "--output", str(partial), entry["url"],
    ], check=True)
    subprocess.run(["gzip", "-t", str(partial)], check=True)
    partial.rename(destination)
PY
```

Continuar cuando estén completos **ambos** archivos. Guardar sus hashes y el
registro utilizado. Si ya se dispone de las descargas, omitir el bloque anterior
y verificar esos mismos archivos antes de preparar la base:

```bash
gzip -t "$INPHARED_SOURCE/${INPHARED_RELEASE}_genomes_excluding_refseq.fa.gz"
gzip -t "$INPHARED_SOURCE/${INPHARED_RELEASE}_data_excluding_refseq.tsv.gz"

(
    cd "$INPHARED_SOURCE" || exit 1
    if [ ! -e SHA256SUMS ]; then
        sha256sum "${INPHARED_RELEASE}_genomes_excluding_refseq.fa.gz" \
            "${INPHARED_RELEASE}_data_excluding_refseq.tsv.gz" > SHA256SUMS
    fi
    sha256sum --check SHA256SUMS
)

cp "$BACASS_REPO/assets/inphared_release.json" "$INPHARED_PROVENANCE/"
cp "$BACASS_REPO/bin/kmerfinder_inphared.py" "$INPHARED_PROVENANCE/"
date -u +%FT%TZ > "$INPHARED_PROVENANCE/recorded_at_utc.txt"
git -C "$BACASS_REPO" rev-parse HEAD > "$INPHARED_PROVENANCE/pipeline_commit.txt"
git -C "$BACASS_REPO" status --short > "$INPHARED_PROVENANCE/pipeline_worktree_status.txt"
sha256sum "$KMERFINDER_IMAGE" "$QUAST_IMAGE" \
    "$INPHARED_PROVENANCE/kmerfinder_inphared.py" \
    "$INPHARED_PROVENANCE/inphared_release.json" \
    > "$INPHARED_PROVENANCE/tool_and_recipe_SHA256SUMS"
```

Crear `SHA256SUMS` registra la identidad de la descarga inicial. Para comprobarla
después, usar `sha256sum --check SHA256SUMS` **sin regenerar** ese archivo.
Conservar los comprimidos originales junto con el registro y las imágenes de
herramientas. Para una ejecución reproducible del pipeline completo, usar un
commit que incluya los cambios locales; `pipeline_worktree_status.txt` permite
advertir si el commit guardado por sí solo no describe todo el código utilizado.

## 3. Crear la base de KmerFinder y el almacén de referencias

La preparación usa los dos archivos de la misma edición y el KMA del contenedor
fijado. No requiere descomprimir las entradas previamente:

```bash
singularity exec -B "$BACASS_REPO" -B "$INPHARED_ROOT" \
    "$KMERFINDER_IMAGE" \
    "$BACASS_REPO/bin/kmerfinder_inphared.py" prepare \
    --fasta "$INPHARED_SOURCE/${INPHARED_RELEASE}_genomes_excluding_refseq.fa.gz" \
    --metadata "$INPHARED_SOURCE/${INPHARED_RELEASE}_data_excluding_refseq.tsv.gz" \
    --release "$INPHARED_RELEASE" \
    --outdir "$INPHARED_DB"

python3 "$BACASS_REPO/bin/kmerfinder_inphared.py" validate \
    --database "$INPHARED_DB" --verify-hashes \
    > "$INPHARED_PROVENANCE/database_validation.json"
```

Continuar solo si `prepare` y `validate` terminan correctamente. El segundo
comando puede tardar porque lee todos los archivos del índice y las referencias.

El resultado es un único directorio compartido por la búsqueda y la evaluación:

```text
14Apr2025/
├── source/                         # FASTA/TSV originales y SHA256SUMS
├── provenance/                     # Receta, herramientas y validación
└── kmerfinder/
    ├── phages.ATG.comp.b            # Índice KMA para KmerFinder
    ├── phages.ATG.length.b
    ├── phages.ATG.name
    ├── phages.ATG.seq.b
    ├── phages.tax                   # Metadatos de búsqueda compatibles
    ├── references.fna               # Secuencias locales para QUAST
    ├── references.tsv               # Accesiones, offsets y hashes por registro
    └── manifest.json                # Edición, versiones, comando y hashes
```

`manifest.json` guarda `release: "14Apr2025"`, los nombres y hashes de entrada,
el número de genomas, la versión de KMA, la compatibilidad con KmerFinder 3.0.2,
el comando de indexación y los hashes de los archivos generados. La edición y
los hashes efectivos proceden de esta preparación, no del nombre de la carpeta.

Tratar el directorio terminado como inmutable. Una edición distinta, otros
filtros o archivos diferentes requieren una base nueva, sin sobrescribir esta.

## 4. Usar la misma colección con KmerFinder y QUAST en el pipeline

Añadir estas líneas al YAML de parámetros, conservando las opciones independientes
de CheckV y Pharokka:

```yaml
skip_kmerfinder: false
kmerfinder_db_type: inphared
kmerfinderdb: /home/jfcatala/Proyectos/fagos/databases/inphared/14Apr2025/kmerfinder
kmerfinder_min_template_coverage: 0.0
kmerfinder_min_query_coverage: 0.0
```

Si se eligió otra ubicación en el paso 1, cambiar también `kmerfinderdb`.
Lanzar el **fork local**, utilizando
`/home/egbiosca/Software/Nextflow_26.10.8/nextflow run "$BACASS_REPO"` y los
demás argumentos de la ejecución. El repositorio remoto `nf-core/bacass -r 2.7.0`
no contiene esta integración.

**QUAST utiliza FASTA de referencia; no necesita una segunda base indexada.**
El pipeline busca con KmerFinder una vez por muestra, selecciona el primer hit
que pase ambos umbrales y extrae ese registro de `references.fna`. Después
compara sus ensamblajes con el FASTA seleccionado. No se debe pasar toda la
colección INPHARED como si fuera el genoma de referencia de cada muestra.
Los umbrales cero conservan el primer hit y no representan un criterio biológico
validado de aceptación.

En los resultados se conservan:

- `pipeline_info/kmerfinder_database.json`: manifiesto de la base utilizada.
- `taxonomy/kmerfinder/{muestra}/{muestra}_results.txt`: hits de KmerFinder.
- `taxonomy/kmerfinder/selected_references/{muestra}/{muestra}.reference.fna`:
  referencia extraída, solo si hay una selección aceptada.
- El `.reference.json` correspondiente: edición, accesión, hash del registro,
  posición en el ranking, coberturas y política de selección, o motivo de ausencia.
- `assembly_qc/quast/overall/`: evaluación general de todos los ensamblajes.
- `assembly_qc/quast/per_reference/`: comparaciones por referencia seleccionada.

Si no hay coincidencias aceptadas, sigue disponible QUAST sin referencia. No se
genera GFF: las métricas que requieren anotaciones no se habilitan con este
FASTA. Liftoff automático desde KmerFinder sigue sin estar disponible en este modo.

## 5. Recuperar una referencia y ejecutar QUAST por separado

Para repetir fuera del pipeline una comparación, lo más directo es usar el
`.reference.fna` publicado y conservar su `.reference.json`. También se puede
reproducir la extracción a partir del informe TXT nativo de KmerFinder y la misma
base. Sustituir `/ruta/resultados` y `/ruta/ensamblajes` por rutas reales:

```bash
INPHARED_SELECTED="$INPHARED_ROOT/selected_references"
mkdir -p "$INPHARED_SELECTED"

python3 "$BACASS_REPO/bin/kmerfinder_inphared.py" reference \
    --database "$INPHARED_DB" \
    --report /ruta/resultados/taxonomy/kmerfinder/MUESTRA/MUESTRA_results.txt \
    --out-prefix "$INPHARED_SELECTED/MUESTRA" \
    --min-template-coverage 0.0 \
    --min-query-coverage 0.0
```

Usar los mismos umbrales que en el análisis original. Revisar
`MUESTRA.reference.json`: si `selected` es `false`, no hay FASTA aceptado y no
debe lanzarse la comparación con referencia. Si `selected` es `true`:

```bash
singularity exec -B "$INPHARED_ROOT" -B /ruta/ensamblajes \
    "$QUAST_IMAGE" quast.py \
    --threads 4 \
    -r "$INPHARED_SELECTED/MUESTRA.reference.fna" \
    --output-dir "$INPHARED_ROOT/quast/MUESTRA" \
    /ruta/ensamblajes/MUESTRA.fasta
```

Se pueden añadir varios ensamblajes de la misma muestra al final del comando.
Para evaluar sin referencia, omitir `-r` y usar otro directorio de salida.
Conservar la versión e imagen de QUAST, los ensamblajes de entrada, el comando,
los umbrales, el JSON de selección y los resultados. Cambios de orientación,
divergencia o reordenamientos respecto de una referencia no demuestran por sí
solos un error de ensamblaje.

## Referencias y alcance de la comprobación

- [INPHARED: archivos de la edición y descripción de las colecciones](https://github.com/RyanCook94/inphared).
- [Manual oficial de QUAST: FASTA de referencia y anotaciones opcionales](https://quast.sourceforge.net/docs/manual.html).
- [Registro de implementación y pruebas sintéticas](development/kmerfinder_inphared_integration.md).

Se han comprobado las herramientas y el flujo con datos sintéticos. Este manual
no afirma que se haya descargado o evaluado ya la colección `14Apr2025` completa.
