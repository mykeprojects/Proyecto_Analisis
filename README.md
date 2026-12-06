# Aceleración de una ruta bajo presupuesto y cobertura mínima de auditoría

Proyecto de Análisis y Diseño de Algoritmos, Universidad de Caldas, 2026-2. Grupo 03.

Michael Ramirez — 63421 — Grupo 03  
Manuela Vallejo Toro — 28239 — Grupo 01

La cadena en serie se acelera con programación dinámica (mochila 0/1) y la auditoría base se resuelve con el algoritmo voraz de *set cover* (implementados en Python y C++17 usando únicamente la biblioteca estándar). Las variantes obligatorias —cobertura ponderada por costo de auditoría y combinación bajo presupuesto conjunto— están implementadas en Python.

## Cómo ejecutarlo

Desde la raíz del repositorio.

### Algoritmos base

Python:

```powershell
python Algorithms/AlgorithmsPy/acceleration_stages.py
python Algorithms/AlgorithmsPy/set_cover.py
```

C++:

```powershell
g++ -std=c++17 -O3 Algorithms/AlgorithmsCpp/0_1_knapsack.cpp -o Algorithms/AlgorithmsCpp/0_1_knapsack.exe
g++ -std=c++17 -O3 Algorithms/AlgorithmsCpp/set_cover.cpp -o Algorithms/AlgorithmsCpp/set_cover.exe
.\Algorithms\AlgorithmsCpp\0_1_knapsack.exe
.\Algorithms\AlgorithmsCpp\set_cover.exe
```

### Variantes (Python)

```powershell
python Algorithms/AlgorithmsPy/weighted_set_cover.py entrada_G3_mochila_20_nodos.json
python Algorithms/AlgorithmsPy/weighted_set_cover_and_accelerate_stages.py entrada_G3_mochila_20_nodos.json
```

Cada programa acepta el nombre de un archivo JSON ubicado en `Test_Data/` (o lo solicita de forma interactiva). El caso docente de referencia es `entrada_G3_mochila_20_nodos.json`.

El detalle de campos, salidas y supuestos está en `MANUAL_TECNICO.md`. El informe actualizado está en `Informe/Informe_Proyecto_Análisis_2026_02.pdf`.

## Caso docente

La evidencia de `entrada_G3_mochila_20_nodos.json` está en `Informe/caso_docente/`. Para regenerarla:

```powershell
python Informe/generar_caso_docente.py
```

Ahí quedan, en Python y en C++, el tiempo de esa corrida, las etapas aceleradas con su costo, la traza de la programación dinámica y la traza de la auditoría.

## Reproducción de experimentos

- **Modelo base:** `Informe/correr_pruebas.py` genera los tamaños 250, 500, 1000, 1500, 2000 y 3000 con semilla `20261105 + n` y guarda las mediciones en `Informe/datos/tiempos.csv` (requiere `g++` y `matplotlib`).
- **Variante 1 (cobertura ponderada):** `python Informe/correr_variante1.py` valida la cota $H(d)$ en instancias pequeñas y mide el escalamiento en `Informe/datos/validacion_cota_variante1.csv` y `Informe/datos/tiempos_variante1.csv`.
- **Variante 2 (presupuesto conjunto):** `python Informe/correr_variante2.py` contrasta los escenarios exacto, voraz y peor caso teórico sobre la última fila `DP[n][·]` y mide el escalamiento híbrido en `Informe/datos/comparacion_variante2.csv` y `Informe/datos/tiempos_variante2.csv`.
