# KmerFinder con bases de fagos: estudio para desarrollo futuro

Fecha de revisión: 19 de diciembre de 2026.
Rama revisada: `feature/pharokka`, después de la integración con MultiQC.

Estado de esta revisión inicial: análisis de código y documentación. La
investigación se realizó sin modificar el pipeline ni el análisis del usuario.
Este documento conserva los hallazgos para retomar el trabajo después de revisar
los detalles de CheckV y Pharokka. Las propuestas siguientes no son parámetros
ni funcionalidades disponibles actualmente.

Actualización posterior: el usuario eligió INPHARED y se ha desarrollado un
[primer incremento en `feature/kmerfinder-phages`](kmerfinder_inphared_integration.md).
Las referencias a «pendiente» y «flujo actual» de este estudio describen el estado
anterior a ese incremento; consultar el documento enlazado para el estado nuevo.

## Objetivo

Permitir búsquedas de KmerFinder contra referencias de fagos, manteniendo la
trazabilidad de los resultados y adaptando los consumidores de las referencias.
Cambiar únicamente la ruta `kmerfinderdb` no es suficiente: el flujo actual
contiene supuestos bacterianos sobre el índice, taxonomía y accesiones.

## Opciones de base de datos

| Opción                                    | Interés                                                                                                        | Preparación y límites                                                                                                                                                                                |
| ----------------------------------------- | -------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Base viral de CGE para KmerFinder         | Conserva la procedencia original de las bases de la herramienta.                                               | El portal histórico contempla una base viral, con virus en general. Queda por confirmar una descarga disponible, versión, contenido y compatibilidad con el contenedor fijado.                       |
| INPHARED convertido a una base compatible | Colección orientada a fagos con FASTA y metadatos asociados. Primera candidata para una evaluación controlada. | Requiere construir un índice KMA compatible y transformar los metadatos al formato esperado por KmerFinder. Debe fijarse una edición concreta y decidir el tratamiento de duplicados GenBank/RefSeq. |
| Colección propia desde RefSeq/GenBank     | Permite seleccionar referencias por calidad, taxonomía, hospedador y otros criterios explícitos.               | Requiere definir y documentar esos filtros, obtener secuencias y metadatos coherentes y mantener el índice. Una descarga de todos los virus no equivale a una selección de fagos.                    |

INPHARED distribuye archivos para distintos usos. Un FASTA o un índice Mash
`.msh` no puede pasarse directamente como base de KmerFinder: hay que preparar
el índice KMA y sus metadatos. Los parámetros de indexación, incluidos tamaño de
k-mer y configuración sparse/prefijo, deben verificarse para la versión usada;
no se debe asumir que el sufijo bacteriano `.ATG` es universal.

La primera propuesta sería evaluar una edición de INPHARED manteniendo
KmerFinder 3.0.2. Esto permite estudiar el cambio de base por separado de una
migración de herramienta o versión. No se ha construido ni probado ese índice.

## Flujo actual confirmado en el código

```text
Lecturas procesadas por muestra
  -> KmerFinder
     -> resultados TXT/JSON -> resumen CSV/YAML -> MultiQC
     -> agrupación por Species
        -> referencia ganadora por grupo
           -> descarga de FASTA y GFF desde NCBI
              -> QUAST con referencia
              -> Liftoff, si se solicita esa modalidad
```

KmerFinder recibe lecturas: cortas para `short`/`hybrid`, largas filtradas para
`long`, y selección equivalente por muestra en `auto`. Sus resultados se asocian
a los ensamblajes finales mediante `meta.sample`. No es actualmente una búsqueda
independiente por contig ni por ensamblador.

### Índice y taxonomía

- `subworkflows/local/kmerfinder_summary_download/main.nf` pasa literalmente
  `'bacteria'` al módulo de búsqueda.
- `modules/local/kmerfinder/kmerfinder/main.nf` fija KmerFinder 3.0.2 y construye
  la ruta `${tax_group}.ATG`. Busca `${tax_group}.name` o `${tax_group}.tax` y
  solicita salida extendida con `-x`.
- `nextflow_schema.json` describe `kmerfinderdb` como exclusivo para bacterias.
- Se inspeccionó el código del contenedor fijado: KmerFinder invoca KMA en modo
  sparse y distingue formatos de metadatos. Su salida taxonómica puede omitir
  las columnas `Species` y `TAXID Species` según el formato de la tabla.
- Nuestro subworkflow presupone `Species` para agrupar los resultados. Esa
  suposición debe revisarse antes de conectar una base viral.

### Selección y recuperación de referencias

- El subworkflow agrupa por especie y elige una referencia común para el grupo.
- `bin/find_common_reference.py` cuenta la primera coincidencia de cada informe
  usando las columnas `# Assembly` y `Description`; el ganador se determina por
  frecuencia, sin evaluar conjuntamente cobertura y similitud entre muestras.
- La extracción de accesión usa la estructura
  `GCF_002795805.1_ASM279580v1 -> GCF_002795805.1`, separando por `_`.
  Esto no es un tratamiento general de accesiones virales o identificadores
  propios. Debe conservarse la accesión de secuencia completa, incluida versión.
- `modules/local/ncbi_datasets_download/main.nf` ejecuta
  `datasets download genome accession` y extrae archivos de la estructura de
  paquetes de ensamblajes. Declara FASTA y GFF como salidas obligatorias.
- El subworkflow exige ambos archivos al unir los canales. Un GFF ausente no
  debería impedir una comparación QUAST que solo necesite la secuencia.

NCBI distingue la recuperación viral por accesión de secuencia de la recuperación
por accesión de ensamblaje `GCA_`/`GCF_`. La ruta de descarga y la estructura del
paquete deben adaptarse si se mantienen descargas remotas. Otra opción es
recuperar la secuencia directamente del FASTA local usado para construir la base.

## Mapa de cambios y dependencias

| Paso o componente                                                                                                  | Revisión necesaria                                                                                                                                                                                                                                             |
| ------------------------------------------------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `nextflow.config`, `nextflow_schema.json`, validación en `subworkflows/local/utils_nfcore_bacass_pipeline/main.nf` | Generalizar la configuración y validar índice, tabla taxonómica, ubicación y procedencia. Conservar compatibilidad bacteriana cuando se solicite.                                                                                                              |
| Preparación de base en `subworkflows/local/kmerfinder_summary_download/main.nf`                                    | Admitir índices locales o empaquetados con una estructura explícita. Evitar inferencias basadas únicamente en el nombre `bacteria`.                                                                                                                            |
| `modules/local/kmerfinder/kmerfinder/main.nf`                                                                      | Separar raíz de la base, prefijo del índice y metadatos. Confirmar compatibilidad de formatos con la versión fijada.                                                                                                                                           |
| Interpretación de TXT/JSON y `bin/kmerfinder_summary.py`                                                           | Normalizar nombre, taxid, accesión y métricas; tratar campos opcionales, taxonomía incompleta, cero hits y columnas distintas.                                                                                                                                 |
| `bin/find_common_reference.py` y módulo `find_winner_reference`                                                    | Decidir referencia por muestra, ensamblaje o contig; revisar agrupación, votos, empates y criterios de aceptación. Evitar que el número de ensambladores distorsione una selección por muestra.                                                                |
| Recuperación de referencias y canales de salida                                                                    | Resolver accesiones de secuencia o identificadores locales sin perder su versión; permitir FASTA sin GFF donde sea suficiente. Definir el comportamiento si no existe referencia adecuada.                                                                     |
| QUAST en `workflows/bacass.nf` y `conf/modules.config`                                                             | Mantener evaluación sin referencia y añadir comparación con referencia solo cuando sea apropiada. Actualmente, activar KmerFinder determina la ruta automática de referencias; hay que revisar también su interacción con `reference_fasta` y `reference_gff`. |
| Liftoff en `workflows/bacass.nf`                                                                                   | Afectado cuando se usa `annotation_tool=liftoff` con `liftoff_ref_from_kmerfinder`. Requiere secuencia y anotaciones compatibles; no forzar su uso con una referencia distante o sin GFF.                                                                      |
| `bin/multiqc_to_custom_csv.py`, resumen de KmerFinder y documentación de salida                                    | Sustituir supuestos sobre `Species` y «assembly ID» por campos apropiados. Mostrar base, accesión, taxonomía disponible y métricas sin convertir un hit en una identificación confirmada.                                                                      |
| Publicación en `conf/modules.config`                                                                               | Conservar identificación por muestra y procedencia de la referencia. Revisar rutas y qué archivos se publican si el GFF es opcional.                                                                                                                           |
| Perfiles de prueba y datos sintéticos                                                                              | Mantener regresión bacteriana y añadir pruebas de toda la ruta viral. Las pruebas recientes de CheckV/Pharokka omiten KmerFinder y no demuestran esta compatibilidad.                                                                                          |

El ensamblaje, el pulido, CheckV y Pharokka parten de canales independientes de
la referencia seleccionada por KmerFinder. No necesitan cambiar sus comandos o
bases por este motivo. La integración con Pharokka sigue siendo independiente
de la modalidad de Liftoff.

## Decisiones de diseño pendientes

1. **Función de la búsqueda.** Distinguir identificación de lecturas, detección
   de posibles mezclas y selección de un genoma próximo para comparar ensamblajes.
2. **Colección y edición.** Elegir fuente, fecha, filtros de inclusión, tratamiento
   de duplicados y correspondencia exacta entre identificadores, secuencias y
   metadatos. No restringir todos los fagos a un único grupo como Caudoviricetes.
3. **Unidad de referencia.** Evaluar selección por muestra frente a selección
   por contig, especialmente con mezclas o ensamblajes fragmentados. No imponer
   una referencia común a todas las muestras de una especie sin justificarlo.
4. **Aceptación de coincidencias.** Definir criterios verificables de cobertura,
   similitud y ambigüedad, sin fijar umbrales universales sin validación. La
   cobertura del informe de KmerFinder no equivale automáticamente a fracción de
   lecturas, identidad, pureza o completitud del genoma.
5. **Obtención de archivos.** Preferir secuencias locales de la edición fijada
   cuando estén disponibles; hacer explícitas las descargas adicionales y la
   disponibilidad de anotaciones. Los ficheros INPHARED requeridos actualmente
   por Pharokka son sketch y metadatos; no se ha verificado que incluyan el FASTA
   completo necesario para recuperar referencias.
6. **Ausencia de referencia.** Conservar clasificación, ensamblajes y QUAST sin
   referencia; comunicar la ausencia de comparación en vez de bloquear el flujo.
7. **Interpretación de QUAST.** Una referencia divergente, reordenamientos o una
   orientación distinta pueden afectar las métricas. Diferencias respecto de una
   referencia no demuestran por sí solas errores del ensamblaje.
8. **Control de ADN del hospedador.** Una base exclusiva de fagos no sustituye
   una búsqueda bacteriana. Considerar conservar esa búsqueda como opción o
   apoyarse en clasificación de lecturas con una base apropiada de Kraken2.
   La contaminación estimada por CheckV se evalúa sobre contigs y no equivale a
   una medición general de lecturas bacterianas residuales.

## Desarrollo propuesto

1. Preparar fuera del pipeline una colección pequeña y versionada de INPHARED,
   índice KMA compatible y metadatos; verificar formatos e identificadores.
2. Separar clasificación, selección de referencia y recuperación de archivos.
   Proponer un resultado normalizado que conserve muestra, accesión, nombre,
   taxid opcional, métricas y procedencia. Esta interfaz aún no está diseñada.
3. Conectar referencias locales y GFF opcional a QUAST, manteniendo la ruta
   independiente de evaluación sin referencia. Adaptar Liftoff solo cuando se
   solicite y existan los archivos adecuados.
4. Actualizar resúmenes, MultiQC, validación y documentación. Registrar fuente,
   edición, filtros, número de registros, versiones de herramientas, parámetros
   de indexación y sumas de comprobación de secuencias y metadatos.
5. Validar con la colección pequeña antes de preparar y evaluar la base completa.

Como alternativa posterior se podría estudiar Mash contra INPHARED para buscar
referencias próximas a los ensamblajes. INPHARED distribuye un sketch para ese
uso y Pharokka ya expone resultados Mash/INPHARED. Esa alternativa cambia la
herramienta y el momento de la búsqueda; no es una sustitución directa del índice
de KmerFinder. Si se explora, evitar acoplar obligatoriamente el QC con referencia
a la ejecución completa de la anotación.

## Validación futura

- Índice y taxonomía compatibles con el contenedor fijado; prefijos distintos de
  `bacteria.ATG` y accesiones con/sin `_`, siempre conservando la versión.
- Muestras cortas, largas, híbridas y modo `auto`; varios ensambladores sin
  duplicación de resultados o pérdida de asociación por `meta.sample`.
- Fago presente en la colección, pariente distante y muestra sin coincidencias.
- Cero hits, un hit, empates, varios fagos y posibles mezclas con ADN bacteriano.
- Taxonomía sin `Species`, descripciones con espacios y campos opcionales.
- Recuperación de FASTA local, referencia sin GFF y fallo de una descarga opcional.
- QUAST sin referencia, QUAST con una referencia aceptada y selección opcional
  de Liftoff. CheckV y Pharokka deben seguir ejecutándose independientemente.
- Exportación a CSV/MultiQC, procedencia de base y referencia, regresiones de
  los resúmenes existentes y comportamiento de `-resume` al cambiar de base.

No se han ejecutado búsquedas con una base viral, construido índices ni descargado
colecciones completas como parte de esta revisión. Las opciones no deben
presentarse como una integración ya validada.

## Fuentes consultadas y límites de disponibilidad

- [CGE KmerFinder](https://cge.food.dtu.dk/services/KmerFinder/): portal histórico
  con opción viral y aviso de migración a la nueva plataforma.
- [Instrucciones CGE](https://cge.food.dtu.dk/services/KmerFinder/instructions.php):
  entradas admitidas y parámetros de k-mer/prefijo dependientes de la base.
- [INPHARED](https://github.com/RyanCook94/inphared): genomas filtrados, metadatos,
  tratamiento de duplicados GenBank/RefSeq y sketch Mash.
- [KMA](https://github.com/genomicepidemiology/kma/blob/master/README.md): herramienta
  de indexación/búsqueda; también se consultó su ayuda dentro del contenedor.
- [NCBI: descarga de genomas virales](https://www.ncbi.nlm.nih.gov/datasets/docs/v2/how-tos/virus/virus-download/):
  accesiones virales de secuencia y comandos específicos de descarga.
- Código del repositorio y `/usr/local/bin/kmerfinder.py` del contenedor
  `kmerfinder:3.0.2--hdfd78af_0`.

Durante la revisión no se pudieron consultar correctamente los recursos históricos
de `kmerfinder_db` en Bitbucket; las consultas API indicadas por esas rutas
devolvieron 404. La consulta del listado HTTPS del servidor de bases DTU agotó
su tiempo de espera. No se ha confirmado un paquete viral descargable y vigente;
esa incertidumbre debe resolverse antes de elegir la base CGE. Los enlaces y
ediciones de los proveedores deben verificarse nuevamente al retomar el trabajo.
