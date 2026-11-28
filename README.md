# Aceleración de una ruta bajo presupuesto y cobertura mínima de auditoría

Proyecto de Análisis y Diseño de Algoritmos, Universidad de Caldas, 2026-2. Grupo 03.

Michael Ramirez — 63421 — Grupo 03  
Manuela Vallejo Toro — 28239 — Grupo 01

La cadena en serie se acelera con la mochila 0/1. La auditoría se cubre con el voraz de *set cover*. Hay implementación en Python y en C++. Las dos usan la biblioteca estándar. C++ se compila con C++17. El script de pruebas, además, usa `matplotlib`.

## Cómo ejecutarlo

Desde la raíz del repositorio.

Python:

```powershell
python Algorithms/AlgorithmsPy/0_1_knapsack.py
python Algorithms/AlgorithmsPy/set_cover.py
```

C++:

```powershell
g++ -std=c++17 -O3 Algorithms/AlgorithmsCpp/0_1_knapsack.cpp -o Algorithms/AlgorithmsCpp/0_1_knapsack.exe
g++ -std=c++17 -O3 Algorithms/AlgorithmsCpp/set_cover.cpp -o Algorithms/AlgorithmsCpp/set_cover.exe
.\Algorithms\AlgorithmsCpp\0_1_knapsack.exe
.\Algorithms\AlgorithmsCpp\set_cover.exe
```

Cada programa pide el nombre de un JSON que esté en `Test_Data/`. El caso docente es `entrada_G3_mochila_20_nodos.json`.

El detalle de campos, salidas y supuestos está en `MANUAL_TECNICO.md`. El informe corregido está en `Informe/informe_grupo03.tex`. Las gráficas están en `Informe/graficas/`.

## Caso docente

La evidencia de `entrada_G3_mochila_20_nodos.json` no está en los CSV de las instancias sintéticas. Está en `Informe/caso_docente/`. Para regenerarla:

```powershell
python Informe/generar_caso_docente.py
```

Ahí quedan, en Python y en C++, el tiempo de esa corrida, las etapas aceleradas con su costo, la traza de la programación dinámica y la traza de la auditoría.

## Instancias de la experimentación

`Informe/correr_pruebas.py` genera los tamaños 250, 500, 1000, 1500, 2000 y 3000, con semilla `20261105 + n`, y guarda medianas en `Informe/datos/`. Esas corridas no reemplazan la salida de `entrada_G3`.
