# Aceleración de una ruta bajo presupuesto y cobertura mínima de auditoría

Proyecto de Análisis y Diseño de Algoritmos, Universidad de Caldas, 2026-2. Grupo 03 (2 integrantes).

Michael Ramirez — 63421 — Grupo 03  
Manuela Vallejo Toro — 28239 — Grupo 01

La cadena en serie se acelera con programación dinámica (mochila 0/1) y la auditoría base se resuelve con el algoritmo voraz de *set cover* (implementados en Python y C++17 usando únicamente la biblioteca estándar). Las tres variantes obligatorias de la segunda entrega —cobertura ponderada por costo, presupuesto conjunto y etapas en paralelo sin cruce (DAG)— están implementadas en Python (biblioteca estándar; `matplotlib` y `numpy` solo para regenerar las figuras vectoriales).

## Cómo ejecutarlo

Desde la raíz del repositorio.

### Algoritmos base (Primera entrega)

Python:

```powershell
python Algorithms/AlgorithmsPy/acceleration_stages.py entrada_G3_mochila_20_nodos.json
python Algorithms/AlgorithmsPy/set_cover.py entrada_G3_mochila_20_nodos.json
```

C++:

```powershell
g++ -std=c++17 -O3 Algorithms/AlgorithmsCpp/0_1_knapsack.cpp -o Algorithms/AlgorithmsCpp/0_1_knapsack.exe
g++ -std=c++17 -O3 Algorithms/AlgorithmsCpp/set_cover.cpp -o Algorithms/AlgorithmsCpp/set_cover.exe
.\Algorithms\AlgorithmsCpp\0_1_knapsack.exe
.\Algorithms\AlgorithmsCpp\set_cover.exe
```

### Variantes obligatorias y casos de prueba (Segunda entrega, G3 · 2 integrantes)

Cada programa acepta el nombre de un archivo JSON en `Test_Data/` (o una ruta directa) y permite fijar el CSV de salida con `-o`. Los solucionadores exactos de referencia corren automáticamente para instancias pequeñas ($n \le 25$ en Variantes 1 y 2; $n \le 22$ en Variante 3, configurables con `--max-exacto`).

1. **Variante 1 — Auditoría ponderada por costo (`weighted_set_cover.py`):**

```powershell
python Algorithms/AlgorithmsPy/weighted_set_cover.py variante_1.json
python Algorithms/AlgorithmsPy/weighted_set_cover.py entrada_G3_mochila_20_nodos.json
```

2. **Variante 2 — Presupuesto conjunto $B$ (`weighted_set_cover_and_accelerate_stages.py`):**

```powershell
python Algorithms/AlgorithmsPy/weighted_set_cover_and_accelerate_stages.py variante_2.json
python Algorithms/AlgorithmsPy/weighted_set_cover_and_accelerate_stages.py entrada_G3_mochila_20_nodos.json
```

3. **Variante 3 — Paralelo sin cruce / DAG (`dag_aceleration.py`, `dag_heuristicas_bb.py`, `dag_comparativa.py`):**

```powershell
# Caso de control oficial Tabla 4.1 (A->B, A->C, B->C, C->D, B=4: heurística {B}=35, exacto {C}=28)
python Algorithms/AlgorithmsPy/dag_comparativa.py caso_control_variante_3.json
# (Equivalente directo sin archivo externo)
python Algorithms/AlgorithmsPy/dag_aceleration.py --contraejemplo

# Caso de prueba docente (paralelo sin cruce, 3 ramas, n=10, B=20)
python Algorithms/AlgorithmsPy/dag_comparativa.py variante_3.json

# DAG de 20 nodos (n=20, m=29, B=72)
python Algorithms/AlgorithmsPy/dag_comparativa.py entrada_G3_dag_20_nodos.json

# Comprobación sobre cadena: debe coincidir exactamente con la mochila de la primera entrega (501 -> 446)
python Algorithms/AlgorithmsPy/dag_comparativa.py entrada_G3_mochila_20_nodos.json
```

El detalle de dependencias está en `requirements.txt`, los formatos y módulos nuevos en `MANUAL_TECNICO.md`, y el informe actualizado en `Informe/Informe_Proyecto_Análisis_2026_02.pdf` (fuente LaTeX en `Informe/proyecto_latex_g3/main.tex`).

## Evidencias fijas y casos de referencia

* **Caso docente base (`entrada_G3_mochila_20_nodos.json`):** `Informe/caso_docente/` (tiempos, etapas aceleradas, traza DP y traza de auditoría en Python y C++). Para regenerarla:

```powershell
python Informe/generar_caso_docente.py
```

* **Trazas y logs de la segunda entrega (`caso_control_variante_3.json`, `variante_1.json`, `variante_2.json`, `variante_3.json`):** `Informe/evidencias_segunda_entrega/` (`log_ejecucion_controles.txt`, `traza_caso_control_tabla_4_1.csv`, `traza_variante_1.csv`, `traza_variante_2.csv`, `traza_variante_3.csv` y `resumen_segunda_entrega.csv`), junto con la verificación cadena vs. mochila (DP, enumeración exacta y B&B) en `Informe/datos/verificacion_cadena_mochila.csv`.

## Reproducción de experimentos y figuras (semilla fija `20261105 + n`)

* **Modelo base:** `python Informe/correr_pruebas.py` → `Informe/datos/tiempos.csv` (6 tamaños: 250 a 3000; requiere `g++`).
* **Variante 1 (cobertura ponderada):** `python Informe/correr_variante1.py` → `Informe/datos/validacion_cota_variante1.csv` y `Informe/datos/tiempos_variante1.csv`.
* **Variante 2 (presupuesto conjunto):** `python Informe/correr_variante2.py` → `Informe/datos/comparacion_variante2.csv` y `Informe/datos/tiempos_variante2.csv`.
* **Variante 3 (paralelo sin cruce / DAG) y trazas de segunda entrega:** `python Informe/correr_variante3.py` → `Informe/datos/comparacion_variante3.csv`, `Informe/datos/verificacion_cadena_mochila.csv`, `Informe/datos/tiempos_variante3.csv` y `Informe/evidencias_segunda_entrega/`.
* **Figuras vectoriales PDF:** `python Informe/proyecto_latex_g3/figuras/generar_figuras.py` → genera las 6 figuras en `Informe/proyecto_latex_g3/figuras/` (requiere `matplotlib` y `numpy`).
