# Porechop: identificación de muestras en MultiQC

Rama: `fix/porechop-multiqc-sample-names`, creada desde `dev`.

## Causa y corrección

El parser de Porechop de MultiQC 1.19 identifica la muestra mediante la línea
posterior a `Loading reads`. Si los FASTQ de distintas muestras se llaman
`merged.fastq.gz`, todos los resultados se guardan bajo `merged` y se
sobrescriben. El nombre del log ya es distinto para cada muestra:
`<meta.id>.porechop.log`.

`assets/multiqc_config.yml` configura Porechop para usar el nombre del log y
eliminar únicamente su sufijo `.porechop.log`. La regla de eliminación se
aplica al módulo Porechop. Esto permite regenerar informes con logs existentes.

## Validación

La prueba `tests/test_porechop_multiqc.py` ejecuta MultiQC con la configuración
del pipeline y varios logs cuyo FASTQ de entrada se llama `merged.fastq.gz`.
Comprueba los identificadores y los recuentos de lecturas, recorte inicial,
recorte final y división por adaptadores internos. Incluye el identificador
`control.porechop` para verificar que se conserva esa parte del nombre.

La prueba falló antes de la corrección (solo aparecía `merged`) y pasó después
con el contenedor fijado de MultiQC 1.19. Las ocho pruebas de
`python3 -m unittest discover -s tests -p 'test_*multiqc*.py' -v` también pasaron
con MultiQC 1.18 instalado en el sistema.

Se regeneró el informe completo de `resultados_fagos20250409_9a` con MultiQC
1.19, los resultados existentes y las dos pasadas del proceso de informes:

| Muestra | Lecturas de entrada | Recorte inicial | Recorte final | Divididas |
| ------- | ------------------: | --------------: | ------------: | --------: |
| 8BA     |                1802 |             242 |            99 |         0 |
| 4AA     |                3569 |             762 |           422 |         0 |
| 14B     |                3385 |             471 |           208 |         0 |

Los tres gráficos contienen las tres muestras. La comparación de
`report_saved_raw_data` entre los informes original y corregido solo detecta
cambios en `porechop`.

Copia local para revisión, dentro del directorio ignorado `testing/`:
`testing/porechop-multiqc-review/multiqc_report.html`.

## Revisión de los bloques de cobertura

El informe contiene tres gráficos de Mosdepth, tres paneles de SAMtools y
un selector de perfiles más dos tablas personalizadas de Coverage. Las tablas
tienen 21 filas cada una y 18/15 columnas, respectivamente. En este conjunto
cada ensamblaje tiene un único contig, por lo que ambas tablas repiten gran
parte de las métricas. Los nombres de los módulos nativos también muestran
los identificadores técnicos con digest.

La revisión acordada conserva seis subapartados bajo un único bloque
**ASSEMBLY QC: Coverage**: Cumulative depth, Mean contig depth, Mapped reads,
Genomic profiles, Contig statistics y Assembly comparison. Se retiran
Coverage distribution, Alignment metrics y Samtools Flagstat de la vista
del informe, manteniendo sus archivos y datos exportados.

`bin/bacass_multiqc.py` utiliza el hook `after_modules` de MultiQC 1.19 para
reagrupar las secciones nativas ya generadas junto al contenido personalizado.
No vuelve a calcular ni reconstruye los gráficos. El proceso de informes usa
este ejecutable en ambas pasadas; la detección de versiones conserva el
ejecutable original de MultiQC.

Los perfiles tienen tres desplegables dependientes: Assembly, Technology y
Contig. Las opciones se limitan a combinaciones incluidas en el informe y
respetan `coverage_multiqc_max_profiles`. Los identificadores de contig
repetidos se mantienen dentro de su assembly y tecnología. Si dos muestras
comparten un assembly ID, el selector añade el nombre de muestra.

La copia actualizada del informe está en
`testing/coverage-multiqc-review/multiqc_report.html`. Frente a la copia que
solo corregía Porechop, todos los conjuntos de `report_saved_raw_data` y los
datos de los tres gráficos nativos conservados son idénticos.

Las pruebas Python ejercitan el límite global de perfiles y la navegación
de los selectores en Chromium, con distintas tecnologías, contigs repetidos,
assembly IDs compartidos entre muestras y caracteres especiales. Las pruebas
Nextflow de cobertura comprueban también la jerarquía y el orden del índice,
los paneles retirados y la conservación de los datos nativos exportados.

Validación de esta revisión: 37 pruebas Python, 3 pruebas reales de cobertura
y 4 pruebas de informes virales satisfactorias. Nextflow Lint y los controles
de formato también pasan. En Chromium se recorrieron los 20 perfiles del
informe completo, comprobando que cada combinación muestra un único perfil
correspondiente. En esa primera validación se mantuvo el límite previo de
20 perfiles de 21 disponibles.

El valor por defecto de `coverage_multiqc_max_profiles` se amplía después a
25 en la configuración y en el esquema de parámetros. La descripción de
Genomic profiles muestra el límite efectivo y explica cómo cambiarlo mediante
el YAML de parámetros o `--coverage_multiqc_max_profiles`. Con el nuevo valor,
el informe de revisión incluye los 21 perfiles disponibles.

El porcentaje de lecturas mapeadas y el porcentaje de bases cubiertas miden
propiedades distintas. Conviene conservar ambos y etiquetarlos claramente.
