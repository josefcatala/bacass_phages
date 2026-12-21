# Futuras mejoras: Phold y representación gráfica de genomas fágicos

**Proyecto:** [josefcatala/bacass_phages](https://github.com/josefcatala/bacass_phages)

**Fecha:** 21 de diciembre de 2026

**Estado:** Pharokka Plot implementado en `feature/pharokka-plot`; Phold y Phold Plot pendientes.

## 1. Objetivo

Ampliar la etapa de anotación fágica del fork de nf-core/bacass mediante dos funcionalidades independientes:

1. Mejora opcional de la anotación funcional con Phold.
2. Generación automática de representaciones gráficas del genoma anotado.

Mantener la filosofía nf-core, Nextflow DSL2, módulos oficiales, contenedores versionados, trazabilidad, configuración externa y pruebas reproducibles. No modificar el flujo de ensamblaje ni el módulo de Pharokka sin necesidad.

## 2. Integración de Phold después de Pharokka

Phold y Pharokka son herramientas independientes, pero sus desarrolladores han previsto su uso conjunto. Phold acepta el GenBank generado por Pharokka, aprovecha las CDS existentes, incorpora anotaciones derivadas de homología estructural y conserva otros elementos anotados en el GenBank de entrada, como tRNA, tmRNA y CRISPR.

No se ha identificado una opción nativa de Pharokka que ejecute Phold automáticamente. No es necesario fusionar manualmente las anotaciones ni desarrollar un algoritmo nuevo: la integración biológica está prevista en Phold. Lo que debemos implementar es su orquestación mediante Nextflow.

```mermaid
flowchart TD
    A["Genoma ensamblado (FASTA)"] --> B["Pharokka"]
    B --> C["GenBank anotado"]
    C --> D["Phold (opcional)"]
    D --> E["GenBank con anotación mejorada"]
    C --> F["Visualización de Pharokka"]
    E --> G["Visualización de Phold (si procede)"]
```

### Referencias técnicas

- [Pharokka](https://github.com/gbouras13/pharokka).
- [Phold](https://github.com/gbouras13/phold).
- [Documentación de Phold](https://phold.readthedocs.io/en/latest/run/).
- [Notebook oficial que ejecuta Pharokka y Phold conjuntamente](https://colab.research.google.com/github/gbouras13/pharokka/blob/master/run_pharokka_and_phold.ipynb).
- [Módulo oficial de Pharokka](https://nf-co.re/modules/pharokka_pharokka).
- [Catálogo de módulos nf-core](https://nf-co.re/modules/).

### Tareas pendientes

- [ ] Auditar el código actual del fork y comprobar la versión de Pharokka y las salidas expuestas por su módulo.
- [ ] Comprobar si existe un módulo o subworkflow oficial de Phold en nf-core en el momento de implementar. No se ha confirmado su disponibilidad.
- [ ] Investigar el notebook oficial y otros workflows existentes para reutilizar la integración cuando sea posible.
- [ ] Si no hay módulo oficial adecuado, desarrollar un módulo local mínimo siguiendo las convenciones nf-core, susceptible de contribución upstream.
- [ ] Conectar el GenBank de Pharokka con Phold manteniendo metadatos de muestra, ensamblador y método de pulido.
- [ ] Evaluar requisitos de bases de datos, modelos, CPU, GPU, RAM, tiempos de ejecución y perfiles Singularity/Apptainer.
- [ ] Valorar una ejecución conjunta de Phold o procesos separados de predicción y comparación según sus versiones, interfaces y recursos disponibles.
- [ ] Conservar los archivos originales de Pharokka y publicar la anotación de Phold por separado.
- [ ] Registrar versiones, logs y resultados; evaluar integración de estadísticas en MultiQC.
- [ ] Documentar limitaciones y resultados de pruebas.

Phold será opcional y estará inicialmente desactivado; su ejecución no debe bloquear ni alterar las salidas de Pharokka cuando no se solicite.

## 3. Representación gráfica del genoma anotado

### 3.1. Pharokka Plot

Pharokka incluye una herramienta de representación gráfica que requiere una ejecución específica. Por tanto, disponer del módulo de anotación de Pharokka no implica que el fork genere automáticamente el mapa genómico.

**Implementado:** módulo local que utiliza el multiplotter nativo de Pharokka 1.9.1 sobre el GenBank existente, sin repetir la anotación. Genera PNG y SVG por contig; se han comprobado casos multicontig, identificadores repetidos entre muestras y los GenBank de tres fagos de la ejecución `7c`.

Consulta la [guía de uso](../pharokka_plot.md) y el [registro de validación](pharokka_plot.md). Falta validar una ejecución completa del pipeline con plotting activado.

- [Documentación de plotting de Pharokka](https://pharokka.readthedocs.io/en/latest/plotting/).
- [Código fuente y documentación de plotting](https://github.com/gbouras13/pharokka/blob/master/docs/plotting.md).

Tareas:

- [x] Verificar el comando de plotting de la versión de Pharokka instalada y sus dependencias.
- [x] Comprobar si existe un módulo oficial de nf-core para Pharokka Plot.
- [x] Reutilizar el contenedor o crear un módulo local mínimo si está justificado.
- [x] Utilizar las salidas ya generadas por Pharokka.
- [x] Generar una figura por ensamblaje o contig según proceda y según las capacidades reales de la herramienta.
- [x] Publicar PNG y, si la versión lo permite, SVG o PDF.
- [x] Evaluar las opciones de leyenda, categorías funcionales PHROGs, orientación, escala, GC y otras pistas disponibles.
- [x] Representar el GenBank original sin sustituirlo por salidas reorientadas.
- [x] Documentar qué sucede con ensamblajes multicontig y con genomas lineales.

La visualización no debe modificar el FASTA ni implicar que el genoma sea físicamente circular.

### 3.2. Phold Plot

Phold Plot es una aplicación de visualización que puede aprovechar anotaciones fágicas. No debe confundirse con Phold, la herramienta de anotación.

La aplicación se presenta como una herramienta web/Wasm. Antes de decidir su incorporación, comprobar si dispone de una interfaz no interactiva, reproducible y compatible con contenedores y Nextflow. No automatizar una interfaz web como solución principal del pipeline.

Si no hay una interfaz adecuada, mantener Phold Plot como opción de visualización externa, documentando cómo abrir sus resultados, y valorar una herramienta local de representación que acepte el GenBank anotado por Phold.

Referencia: [documentación de Pharokka y herramientas complementarias](https://github.com/gbouras13/pharokka/blob/master/docs/run.md).

## 4. Parámetros implementados y propuestos

`pharokka_plot` ya está implementado y desactivado por defecto. Los nombres de Phold siguientes son candidatos pendientes de implementación:

```yaml
# Implementado: activación opcional del plotting
pharokka_plot: true
# Propuestas futuras; todavía no son parámetros del pipeline
# run_phold: false
# phold_args: ""
```

- `pharokka_plot`: activar la representación gráfica tras Pharokka; desactivado por defecto. Las opciones de DPI, etiquetas y estilo están documentadas en la guía de uso.
- `run_phold`: habilitar la anotación estructural opcional, desactivada por defecto.
- `phold_args`: argumentos adicionales para Phold siguiendo el mecanismo ext.args de nf-core.

Valorar además parámetros para las bases de datos y modelos, argumentos de plotting y selección de recursos, evitando opciones redundantes y rutas específicas de bacplant.

## 5. Resultados esperados

La ruta `annotation/plots/pharokka/<assembly-id>/` ya está implementada. Las rutas de Phold siguen siendo orientativas:

```text
annotation/
├── pharokka/
├── phold/
└── plots/
    ├── pharokka/
    └── phold/
```

Los resultados deben distinguir muestra, ensamblador y pulido, evitando colisiones. Mantener el GenBank original de Pharokka y el GenBank de Phold como ficheros independientes; no sobrescribir ninguno.

## 6. Instrucciones para Codex cuando se retome

Trabaja en el repositorio actual de bacass_phages siguiendo AGENTS.md. Audita primero las interfaces, parámetros, módulos, versiones y salidas existentes. Propón un plan breve y crea ramas independientes, por ejemplo:

- `feature/pharokka-plot`
- `feature/phold`

Prioriza los módulos oficiales de nf-core y evita modificar módulos upstream. Implementa primero la representación de Pharokka, con pruebas y documentación. Aborda Phold por separado, utilizando la integración nativa mediante GenBank. No presupongas la disponibilidad de Phold Plot como herramienta CLI.

Añade los parámetros al esquema, configura la publicación de resultados, registra versiones y prueba tanto las funcionalidades activadas como desactivadas mediante nf-test y lint. Usa datos públicos pequeños o sintéticos; no publiques datos propios sin autorización.

No hagas push, merge ni descargas grandes de modelos o bases de datos sin autorización. Presenta el diff, los resultados comprobados, las limitaciones y las decisiones técnicas pendientes antes de integrar los cambios.

**Nota de estado:** la sección de Pharokka Plot refleja la implementación y las pruebas realizadas en `feature/pharokka-plot`. Phold y Phold Plot siguen siendo mejoras futuras; sus parámetros, interfaces y estructura de resultados son propuestas. Las instrucciones anteriores describen el plan original; la rama de Pharokka Plot ya existe.
