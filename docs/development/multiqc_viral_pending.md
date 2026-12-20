# Integración de CheckV y Pharokka en MultiQC

Revisión inicial: 18 de diciembre de 2026. Implementación: 19 de diciembre de 2026. El nombre del archivo conserva el enlace de las notas iniciales.

## Diagnóstico

Los resultados de CheckV y Pharokka se publicaban en sus carpetas, pero no se
enviaban a `CUSTOM_MULTIQC`. Tampoco había secciones para estas herramientas.
La ausencia en el informe no era un problema de los parámetros del análisis.

## Implementación

- `modules/local/viral_multiqc/main.nf` convierte las tablas pequeñas de cada
  ensamblaje usando dos alias: `CHECKV_MULTIQC` y `PHAROKKA_MULTIQC`.
- `bin/viral_to_multiqc.py` genera contenido personalizado para MultiQC 1.19.
  CheckV aporta una tabla por contig y un gráfico de categorías de calidad;
  Pharokka, una tabla por contig y un gráfico de funciones de CDS por ensamblaje.
- `workflows/bacass.nf` conecta los conversores con `CUSTOM_MULTIQC`, que recibe
  sus archivos bajo `viral/`. Las secciones aparecen en el mismo informe que
  BUSCO, Prokka y las otras herramientas.
- `assets/multiqc_config.yml` coloca CheckV y después Pharokka tras las
  secciones estándar de las herramientas. Se usan órdenes numéricos explícitos
  porque MultiQC 1.19 invierte `after` para módulos completos y puede omitir esa
  regla si la herramienta de referencia no está presente.
- Las filas usan `assembly-id :: contig-id`. MultiQC limpia las claves como
  nombres de archivo: usar `/` como separador descartaría el ensamblaje y
  provocaría colisiones entre muestras. La prueba real de exportación cubre
  ese caso.
- Las estimaciones ausentes no se convierten en cero. No se promedia ni suma
  la completitud de distintos contigs. CheckV conserva método, calidad y avisos.
- El GC fraccional de Pharokka se muestra como porcentaje; se verificó
  `gc_fraction` en `pharokka_runner/post_processing.py` del contenedor 1.9.1.
- La tabla de Pharokka muestra CDS, funciones desconocidas, RNAs, CRISPRs y
  coincidencias CARD/VFDB. El gráfico suma categorías de CDS por ensamblaje,
  separando esos recuentos de los de RNA y otras anotaciones.
- Los archivos vacíos de los stubs no generan métricas ficticias. Omitir una
  herramienta no bloquea la ejecución del informe ni crea su sección.

Se conservan los comandos de CheckV/Pharokka, bases de datos, ensamblajes y tablas
heredadas de resumen de QUAST/KmerFinder. Solo se envían las tablas necesarias
para el informe, sin las bases de datos ni los directorios completos de anotación.
La documentación de usuario, incluidos los datos exportados y la explicación de
`-resume`, está en `docs/output.md`.

Referencia de formato: [contenido personalizado de MultiQC](https://docs.seqera.io/multiqc/custom_content).

## Validación

Con Nextflow `/home/egbiosca/Software/Nextflow_26.10.8/nextflow` y Singularity:

- 22 pruebas nf-test correctas: las 18 regresiones existentes de CheckV/Pharokka
  y cuatro pruebas reales de informe con MultiQC 1.19 (ambos módulos, cada uno
  por separado y ambos omitidos).
- Seis pruebas Python correctas: cinco del conversor viral y una de regresión
  del resumen heredado. Cubren valores ausentes, GC, recuentos, archivos vacíos,
  errores de formato y contigs con el mismo nombre en distintas muestras.
- Pruebas reales de HTML y exportación: cuatro filas por tabla para dos
  ensamblajes con dos contigs cada uno. Se comprueba que las muestras no se
  sobrescriben y que los valores numéricos sobreviven a las dos pasadas.
- Nextflow Lint y formato de la configuración/documentación correctos.
- El lint completo verificó 559 comprobaciones y mostró 54 avisos heredados;
  detectó que su comprobación estática exige el literal `versions.yml` en la
  prueba, aunque ya se estaba guardando la instantánea del canal de versiones.
  Se añadió una comprobación explícita de ese nombre y se repitió
  `nf-core pipelines lint --key nf_test_content`: todas sus comprobaciones
  pasan. No se añadieron excepciones ni se modificaron módulos oficiales.

Comandos de prueba (tras activar el entorno de desarrollo):

```bash
python -m unittest discover -s tests -p 'test_*multiqc*.py'
nf-test test tests/viral_multiqc.nf.test tests/pharokka_pipeline.nf.test \
    subworkflows/local/fasta_pharokka/tests tests/checkv_pipeline.nf.test \
    subworkflows/local/fasta_checkv/tests --ci --profile +singularity
```

Los archivos de prueba son sintéticos y no contienen secuencias ni bases de datos
reales. La prueba del informe registra la versión de MultiQC en una instantánea.

## Informe con resultados reales

Se reutilizaron tablas de tres ensamblajes (`4AA-unicycler-medaka`,
`8BA-unicycler-medaka` y `14B-unicycler-medaka`) del análisis situado en:

```text
/home/jfcatala/Proyectos/fagos/20261215_test_v2.7.0_BORRAR/work_fagos20250409_pharokka/
```

Se generó una copia del informe completo conservando NanoPlot, Porechop, QUAST,
BUSCO y las tablas previas de resumen, y añadiendo las cuatro secciones virales.
Se verificaron los tres identificadores de ensamblaje y los valores exportados.
Por ejemplo, `4AA-unicycler-medaka` conserva completitud 100 %, contaminación
0 %, 82 CDS y GC 63 %.

Informe de revisión, fuera del repositorio:

```text
/home/jfcatala/Proyectos/.bacass-phages-dev/viral-multiqc-review/full-results/multiqc/multiqc_report.html
```

Los resultados originales permanecen intactos. No se han repetido ensamblajes,
anotaciones ni descargas; no se han copiado datos reales al repositorio.
Los logs están en `.bacass-phages-dev/logs/viral-multiqc-*`, en el directorio
padre del repositorio. La carpeta de resultados original puede borrarse;
comprobar su existencia antes de repetir esta revisión.

## Alcance pendiente

- Validación de `-resume` en el análisis completo del usuario; se ha probado
  la generación del informe con sus resultados, no el reinicio del análisis.
- Docker, Conda y Apptainer: únicamente se ha ejecutado Singularity.

## Ajuste de agrupación de secciones (19 de diciembre de 2026)

La primera integración generaba cuatro secciones principales independientes.
Se corrige para reproducir la organización de módulos como QUAST:

- `ASSEMBLY QC: CheckV`: subsecciones `Quality categories` y `Contigs`.
- `ANNOTATION: Pharokka`: subsecciones `CDS functions` y `Contigs`.

El conversor incluye `parent_id`, `parent_name` y `parent_description` en cada
archivo de contenido personalizado. Se conservan los identificadores de los
cuatro bloques y de sus gráficos, así como las claves de los datos exportados.
La configuración ordena los módulos principales y sus subsecciones por separado;
MultiQC 1.19 ordena los módulos y las subsecciones en sentidos distintos.

Las pruebas reales de informe comprueban un único encabezado y enlace principal
por herramienta, los enlaces subordinados dentro de su menú y la conservación
de las métricas. Se usa el mecanismo documentado de
[agrupación de contenido personalizado](https://docs.seqera.io/multiqc/custom_content#grouping-sections-and-subsections),
comprobado también en el código del contenedor 1.19.

Para revisar el resultado se reutilizan las entradas del informe del usuario en
`resultados_fagos20250409_pharokka2/multiqc/multiqc_report.html` y se genera una
copia separada en:

```text
/home/jfcatala/Proyectos/.bacass-phages-dev/viral-multiqc-grouped-review/results/multiqc/multiqc_report.html
```

El cambio afecta a la presentación del informe. Se conservan los ensamblajes,
las tablas originales y los resultados de CheckV y Pharokka. El informe original
del análisis permanece intacto; para actualizarlo con el pipeline se mantiene la
instrucción de repetir el comando original con `-resume`.

Validación del ajuste: cuatro pruebas reales de informe y seis pruebas Python
correctas. En la copia del informe del usuario se comprobó la jerarquía del menú
y la igualdad completa de `report_saved_raw_data` respecto del informe original.

## Orden final de Software Versions

Se corrige la clave de `report_section_order` de `software_versions` a
`multiqc_software_versions`, que es el identificador real del módulo nativo de
MultiQC 1.19. La clave anterior no se aplicaba y la sección podía aparecer antes
de CheckV y Pharokka. Se conserva el orden numérico para colocarla como penúltima
sección, inmediatamente antes de `nf-core-bacass-summary`.

El workflow de prueba incluye ahora un archivo de versiones en el formato nativo
y un resumen con el identificador del pipeline. Las cuatro variantes del informe
(ambos módulos, cada uno por separado y ambos omitidos) comprueban que los dos
últimos encabezados principales son `multiqc_software_versions` y
`nf-core-bacass-summary`. Las métricas y los gráficos no cambian.
