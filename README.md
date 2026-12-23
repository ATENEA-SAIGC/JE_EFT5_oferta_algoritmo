# Mecanismo de Asignación de Cupos: Quinta Convocatoria Jóvenes a la E - Educación y Formación para el Trabajo (JE-EFT5) - Oferta

**Agencia Distrital para la Educación Superior, la Ciencia y la Tecnología (ATENEA)**
*Subgerencia de Análisis de Información y Gestión del Conocimiento*

Python 3.12+ · sin dependencias externas · Licencia CC BY

## Tabla de Contenidos

1. [Ficha de Transparencia Algorítmica](#1-ficha-de-transparencia-algorítmica)
2. [Arquitectura del Proyecto](#2-arquitectura-del-proyecto)
3. [Requisitos Técnicos](#3-requisitos-técnicos)
4. [Lógica Detallada del Algoritmo](#4-lógica-detallada-del-algoritmo)
5. [Criterios de Interpretación](#5-criterios-de-interpretación)
6. [Resultados](#6-resultados)
7. [Diccionario de Datos](#7-diccionario-de-datos)
8. [Instrucciones de Ejecución](#8-instrucciones-de-ejecución)
9. [Garantía de Reproducibilidad](#9-garantía-de-reproducibilidad)
10. [Preguntas Frecuentes y Glosario](#10-preguntas-frecuentes-y-glosario)
11. [Uso del Código](#11-uso-del-código)

---

## 1. Ficha de Transparencia Algorítmica

| Campo | Contenido |
|---|---|
| **Tipo de algoritmo** | Regla de negocio determinística. No usa aprendizaje automático ni inferencia estadística. |
| **Nombre** | Asignación de cupos a programas de formación para el trabajo, ciclo largo - quinta convocatoria (JE-EFT5). |
| **Objetivo** | Definir cuántos cupos se financian en cada programa y sede habilitados, sin exceder el presupuesto. |
| **Función institucional** | Asignar cupos a programas técnicos laborales de la línea de Educación y Formación para el Trabajo del programa Jóvenes a la E. |
| **Corte** | Oferta habilitada al 21 de diciembre de 2026. |
| **Datos personales** | No procesa datos personales. Opera sobre atributos de instituciones, sedes y programas. |
| **Insumo normativo** | Lineamiento operativo L58_EP, versión 2, numeral 5.4.2.3 (páginas 31 a 37). |
| **Universo procesado** | 20 programas habilitados (13 antiguos y 7 nuevos) de 4 instituciones y 5 sedes; 2.135 cupos ofertados. |
| **Presupuesto** | $6.274.425.749 COP. |
| **Desarrollador** | ATENEA - Subgerencia de Análisis de Información y Gestión del Conocimiento (SAIGC). |

> **Alcance.** Este repositorio documenta el cálculo. No reemplaza el informe definitivo de resultados que se publica en SECOP II. El lineamiento prevé que las instituciones acepten o rechacen los cupos y que los recursos rechazados se reasignen, por lo que la asignación final puede cambiar.

**Resumen:** el algoritmo (1) **valida** la oferta habilitada, (2) **divide el presupuesto** en partes iguales entre programas antiguos y nuevos, (3) **reparte** cada parte entre ocupaciones según su IPO ponderado, (4) **ordena** los programas, (5) **asigna** cupos respetando el mínimo de apertura de grupo y (6) **redistribuye** los saldos en una bolsa común.

---

## 2. Arquitectura del Proyecto

```text
JE_EFT5_oferta_algoritmo/
|-- JE_EFT5_Main.py                  # ORQUESTADOR: parámetros y ejecución
|-- validar.py                       # Recalcula y compara con resultados/
|-- reporte_validacion.txt           # Salida de la última validación
|-- data/
|   |-- oferta_VF.csv                # Oferta habilitada (20 programas)
|   +-- catalogo_programas.json      # Nombres de ocupaciones y programas
|-- modules/
|   |-- mecanismo.py                 # Reglas de asignación
|   +-- vistas.py                    # Tablas de consulta
|-- resultados/                      # Asignación de referencia (CSV y XLSX)
|-- output/                          # Se llena al ejecutar
|-- tests/test_mecanismo.py          # 12 pruebas
+-- docs/
```

`mecanismo.py` es una copia exacta del código usado en el cálculo. Está dividido en bloques `# %% 01` a `# %% 07`, que se citan en la sección 4.

**Qué no se incluye.** Los formatos de oferta, dictámenes, visitas y demás soportes internos se excluyen porque contienen datos de contacto o información del proceso contractual. Por eso el repositorio parte de la oferta ya consolidada. La función `cotejar_indices` de `mecanismo.py` contrasta la oferta con esos soportes y aquí no se ejecuta.

---

## 3. Requisitos Técnicos

Python 3.12 o superior. El cálculo usa solo la biblioteca estándar, así que no hay que instalar paquetes.

---

## 4. Lógica Detallada del Algoritmo

### Fase 1: Validación (bloque 01)

Rechaza datos faltantes, duplicados o fuera de rango. Participan los programas habilitados, con visita aprobada e IPO igual o superior a **0,41**.

### Fase 2: División por ruta (bloque 02)

50 % para programas antiguos (Ruta 1) y 50 % para nuevos (Ruta 2). El peso que no se puede dividir queda en la Ruta 2.

### Fase 3: Reparto por ocupación (bloque 03)

$$Cuota_i = \frac{IPO_i \times Cupos_i}{\sum_j IPO_j \times Cupos_j} \times Presupuesto_{ruta}$$

Las ocupaciones se identifican con su código CUOC. Cada cuota se redondea hacia abajo al peso entero.

### Fase 4: Orden de prioridad (bloque 04)

| Orden | Ruta 1: antiguos | Ruta 2: nuevos |
|---:|---|---|
| 1 | Mayor ISOEFT | Mayor puntaje |
| 2 | Menor matrícula | Más cupos ofertados |
| 3 | Más cupos ofertados | Mayor puntaje en tránsito al mercado laboral |
| 4 | Menos horas | Menor matrícula |
| 5 | Factores de la Ley 2069 de 2020, art. 35 | Menos horas |
| 6 | Sorteo con semilla | Factores de la Ley 2069 de 2020, art. 35 |
| 7 | - | Sorteo con semilla |

La semilla es `20261208`, el día siguiente al cierre de presentación de ofertas. El puntaje de tránsito laboral y los factores legales no están en el insumo; el código marca los empates que dependan de un dato ausente. El único caso son P025 y P026, y su orden no cambia el resultado porque la cuota alcanza para ambos.

### Fase 5: Asignación por ruta (bloque 05)

```text
PARA CADA programa, en orden de prioridad:
  posibles = mínimo entre cupos pendientes y (saldo de la ocupación / matrícula)
  SI el programa aún no abre grupo y posibles < mínimo de apertura:
      no se asigna y se pasa al siguiente
  SINO:
      se asignan los cupos posibles y se descuenta el gasto
```

En la Ruta 1, los saldos de todas las ocupaciones se juntan y se ofrecen a los programas que no recibieron cupos.

### Fase 6: Bolsa común (bloque 06)

Los saldos de ambas rutas forman una bolsa que pasa primero por la Ruta 2 y luego por la Ruta 1, con las mismas reglas (Nota 12 del lineamiento). Se repite hasta que se agoten los cupos, el saldo no alcance o una ronda completa no asigne cupos.

### Fase 7: Conciliación y rechazos (bloque 07)

Comprueba que gasto más saldo sea igual al presupuesto, que ningún programa supere su oferta y que todo grupo abierto cumpla su mínimo. La función `ejecutar` también admite rechazos de cupos por institución y ruta, y reasigna esos recursos. En este cálculo no se aplicó ninguno.

---

## 5. Criterios de Interpretación

El lineamiento admite más de una lectura en algunos puntos. Esta tabla muestra la que aplica el cálculo y el resultado que daría la alternativa, cambiando un solo criterio a la vez.

| Punto | Criterio aplicado | Alternativa | Cupos con la alternativa |
|---|---|---|---:|
| Peso de cada ocupación en la bolsa común | Cupos **pendientes** de financiar | Cupos de la oferta **inicial** | 948 |
| Mínimo de apertura | Se exige **una vez** por programa y sede | Se exige en **cada** asignación | 936 |
| Saldo interno de la Ruta 1 | Programas con cero cupos **acumulados** | Programas con cero cupos **en la ronda** | 937 |
| Financiación en la Ruta 1 | **Parcial**, desde el mínimo de apertura | Solo si cubre **toda** la oferta pendiente | 810 |

Sobre el primer punto, el lineamiento define el IPO ponderado con «la oferta de cupos presentada para dicha ocupación» y no precisa si en la bolsa común ese peso se recalcula con los cupos pendientes.

Salvo la del mínimo de apertura, las alternativas están en [`resultados/sensibilidad.csv`](resultados/sensibilidad.csv) y se recalculan en cada ejecución.

---

## 6. Resultados

**935 cupos en 13 programas**, por $6.258.154.384. Quedan $16.271.365 sin asignar.

| Etapa | Antiguos | Nuevos | Total | Gasto (COP) |
|---|---:|---:|---:|---:|
| Asignación inicial | 568 | 315 | 883 | 5.628.747.844 |
| Bolsa común | 17 | 35 | 52 | 629.406.540 |
| **Total** | **585** | **350** | **935** | **6.258.154.384** |

| Institución | Sede (SIET) | Cupos ofertados | Cupos asignados | Gasto (COP) |
|---|---:|---:|---:|---:|
| INCAP | 117 | 1.600 | 545 | 2.976.144.864 |
| FEE | 1236 | 80 | 40 | 261.639.320 |
| FEE | 975 | 80 | 0 | 0 |
| Tec Alianza | 8702 | 25 | 0 | 0 |
| Universidad de La Sabana | 11474 | 350 | 350 | 3.020.370.200 |

Archivos principales en [`resultados/`](resultados/):

| Archivo | Contenido |
|---|---|
| `EFT5_Asignacion_cupos_por_programa.xlsx` / `resultados.csv` | Cupos y gasto por programa |
| `EFT5_Asignacion_cupos_por_sede.xlsx` / `sedes.csv` | Cupos y gasto por sede |
| `decisiones.csv` | Cada decisión: saldo, mínimo exigido, cupos y motivo |
| `ocupaciones.csv`, `rondas.csv`, `etapas.csv` | Reparto por ocupación y recorrido de los saldos |
| `sensibilidad.csv` | Resultado con criterios alternativos |

Los CSV usan UTF-8 y punto y coma como separador.

---

## 7. Diccionario de Datos

**`data/oferta_VF.csv`**

| Campo | Descripción |
|---|---|
| `id` | Identificador del programa en la convocatoria |
| `institucion`, `sede`, `programa`, `nombre` | Institución, código de sede, código y nombre del programa |
| `ruta` | 1 = antiguo, 2 = nuevo |
| `cuoc` | Código de la ocupación (CUOC) |
| `cupos`, `maximo`, `minimo` | Cupos ofertados, máximo permitido y mínimo para abrir un grupo |
| `semestres`, `horas` | Duración del programa (horas solo para nuevos) |
| `costo` | Matrícula por cupo, en COP. No se multiplica por semestres |
| `ipo` | Índice de Priorización Ocupacional |
| `isoeft` | Índice de desempeño del programa (solo antiguos) |
| `puntaje` | Puntaje de los criterios evaluados (solo nuevos) |
| `transito`, `orden_legal` | Datos de desempate, vacíos en este corte |
| `habilitada`, `visita_apta` | 1 = cumple |
| `fila_vf`, `fuente` | Trazabilidad con el consolidado interno |

**Campos calculados en los resultados**

| Campo | Descripción |
|---|---|
| `inicial`, `saldo_r1`, `comun` | Cupos por asignación inicial, saldo interno de la Ruta 1 y bolsa común |
| `devueltos`, `adicionales` | Cupos por rechazo y por reasignación (cero en este corte) |
| `asignados`, `gasto` | Total de cupos y su costo |

---

## 8. Instrucciones de Ejecución

Desde la raíz del repositorio:

```sh
python JE_EFT5_Main.py            # calcula y escribe output/actual/
python validar.py                 # recalcula y compara con resultados/
python tests/test_mecanismo.py    # 12 pruebas
```

---

## 9. Garantía de Reproducibilidad

* **Determinístico:** las mismas entradas producen siempre el mismo resultado, sin importar el orden de las filas.
* **Aritmética decimal exacta:** no depende del redondeo de punto flotante.
* **Validación:** las 11 tablas se recalcularon desde este repositorio y coinciden byte a byte con las del cálculo original ([reporte](reporte_validacion.txt)).

La validación comprueba que el código reproduce los resultados. No sustituye la revisión institucional de los criterios de la sección 5.

---

## 10. Preguntas Frecuentes y Glosario

**¿Por qué un programa puede recibir menos cupos de los ofertados?** Porque se asignan mientras alcance el saldo de su ocupación y, después, el de la bolsa común.

**¿Por qué un programa habilitado puede quedar en cero?** Porque la habilitación permite participar, pero no garantiza cupos. Si el saldo no cubre el mínimo de apertura, no se asigna.

**¿Por qué queda dinero sin asignar?** Porque en la última ronda la cuota de ninguna ocupación alcanzó para un cupo adicional o para abrir un grupo.

| Término | Definición |
|---|---|
| **EFT** | Educación y Formación para el Trabajo |
| **IPO** | Índice de Priorización Ocupacional |
| **ISOEFT** | Índice usado para ordenar los programas antiguos por desempeño |
| **CUOC** | Clasificación Única de Ocupaciones para Colombia |
| **SIET** | Sistema de Información de la Educación para el Trabajo y el Desarrollo Humano |
| **Ruta** | Grupo de programas: antiguos (1) o nuevos (2) |

---

## 11. Uso del Código

Obra institucional de ATENEA (artículo 91 de la Ley 23 de 1982) publicada bajo **Creative Commons Attribution 4.0 (CC BY 4.0)**. Cualquier persona puede reproducirla, distribuirla y transformarla citando a ATENEA como autora institucional. Consulte [LICENSE](LICENSE).

(c) 2026 ATENEA - Agencia Distrital para la Educación Superior, la Ciencia y la Tecnología.
