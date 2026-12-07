# Manual Técnico: Optimización de Aceleración de Etapas (Mochila 0/1) y Cobertura Mínima de Auditoría (Set Cover)

Este documento describe la arquitectura del proyecto, los requisitos de software, el flujo de trabajo completo (desde la generación de datos sintéticos hasta la exportación de resultados), el proceso detallado de compilación y ejecución, el diseño algorítmico a nivel de código y la comparativa técnica entre las implementaciones en **C++** y **Python**.

---

## 1. Estructura del Proyecto

El repositorio está organizado de forma modular separando el código fuente por lenguaje, los conjuntos de datos de entrada y los reportes generados:

```text
Proyecto_ADAG3/
├── README.md                      # Entrada del repositorio, comandos de control y reproducibilidad
├── MANUAL_TECNICO.md              # Manual técnico (Base + Sección 8 con formatos y módulos nuevos)
├── requirements.txt               # Dependencias de Python (solo biblioteca estándar para algoritmos)
├── Informe___Proyecto_Análisis_2026___02.pdf # Informe final compilado (Base + Variantes 1, 2 y 3)
├── Algorithms/
│   ├── AlgorithmsCpp/
│   │   ├── 0_1_knapsack.cpp       # Mochila 0/1 (Programación Dinámica) en C++
│   │   └── set_cover.cpp          # Cobertura de Conjuntos (Voraz) en C++
│   ├── AlgorithmsPy/
│   │   ├── acceleration_stages.py # Mochila 0/1 (Programación Dinámica) en Python
│   │   ├── set_cover.py           # Cobertura de Conjuntos (Voraz + Fuerza Bruta n <= 25) en Python
│   │   ├── weighted_set_cover.py  # Variante 1: Cobertura ponderada (Chvátal + B&B n <= 25)
│   │   ├── weighted_set_cover_and_accelerate_stages.py # Variante 2: Presupuesto conjunto
│   │   ├── dag_aceleration.py     # Variante 3: Ruta más larga O(n+m), exacto y heurística ruta crítica
│   │   ├── dag_heuristicas_bb.py  # Variante 3: Heurística ganancia/holgura y Branch & Bound exacto
│   │   └── dag_comparativa.py     # Variante 3: Ejecución y exportación comparativa en CSV
│   └── DataGenerator/
│       └── data_generator.py      # Generador de instancias sintéticas en formato JSON
├── Test_Data/                     # Directorio de conjuntos de datos de entrada (.json)
│   ├── entrada_G3_mochila_20_nodos.json
│   ├── entrada_G3_dag_20_nodos.json
│   ├── caso_control_variante_3.json
│   ├── variante_1.json
│   ├── variante_2.json
│   └── variante_3.json
├── Informe/
│   ├── proyecto_latex_g3/
│   │   ├── main.tex               # Fuente LaTeX unificado (Base + Variantes 1, 2 y 3)
│   │   ├── logoU.jpg              # Escudo institucional
│   │   └── figuras/               # Generador y 6 figuras vectoriales PDF
│   ├── caso_docente/              # Salida fija de entrada_G3 (tiempos, traza DP, costos, auditoría)
│   ├── datos/                     # Mediciones reproducibles en CSV (semilla 20261105 + n)
│   └── evidencias_segunda_entrega/# Trazas CSV y log de consola de los controles y variantes
└── Results/                       # Directorio de salida generado automáticamente (.csv)
    ├── ResultsCpp/
    │   ├── Aceleracion/           # Resultados de 0_1_knapsack.cpp
    │   └── SetCover/              # Resultados de set_cover.cpp
    └── ResultsPy/
        ├── Aceleracion/           # Resultados de acceleration_stages.py
        ├── SetCover/              # Resultados de set_cover.py
        ├── WeightedSetCover/      # Resultados de weighted_set_cover.py
        ├── WeightedSetCoverAceleracion/ # Resultados de weighted_set_cover_and_accelerate_stages.py
        ├── DagAceleracion/        # Resultados de dag_aceleration.py
        └── DagComparativa/        # Resultados de dag_comparativa.py
```

---

## 2. Requisitos Previos: ¿Qué se debe descargar e instalar?

Una característica de diseño clave de este proyecto es que **no requiere librerías externas de terceros** en ninguno de los dos lenguajes (ni gestores de paquetes como `vcpkg`/`conan` en C++, ni paquetes de `pip` en Python). Todo funciona utilizando exclusivamente las bibliotecas estándar.

### 2.1. Para los algoritmos en C++ (`AlgorithmsCpp`)
Se requiere un compilador compatible con el estándar **C++17** o superior, dado que el código utiliza la biblioteca `<filesystem>` (`std::filesystem`) para la resolución de rutas y creación automática de directorios, `<chrono>` para medición de tiempos de alta precisión y `<windows.h>` para configurar la salida UTF-8 en consolas de Windows.

* **En Windows (Opción A - Recomendada: MinGW-w64 / GCC):**
  1. Descargar **MSYS2** desde [https://www.msys2.org/](https://www.msys2.org/) o una distribución directa de **WinLibs MinGW-w64** desde [https://winlibs.com/](https://winlibs.com/).
  2. Si se usa MSYS2, instalar la cadena de herramientas ejecutando en su terminal:
     ```bash
     pacman -S --needed base-devel mingw-w64-ucrt-x86_64-toolchain
     ```
  3. Agregar la ruta de los binarios (por ejemplo, `C:\msys64\ucrt64\bin` o `C:\mingw64\bin`) a la variable de entorno `PATH` del sistema.
  4. Verificar en PowerShell o CMD con:
     ```powershell
     g++ --version
     ```
* **En Windows (Opción B: Microsoft Visual C++ - MSVC):**
  1. Descargar **Build Tools para Visual Studio** desde la página oficial de Microsoft.
  2. Seleccionar la carga de trabajo **"Desarrollo para el escritorio con C++"** (*Desktop development with C++*).
  3. Ejecutar los comandos desde la **Consola de herramientas nativas de x64 para Visual Studio** (`cl.exe`).
* **En Linux / macOS:**
  * **Ubuntu/Debian:** `sudo apt update && sudo apt install build-essential`
  * **macOS:** `xcode-select --install`

### 2.2. Para los algoritmos en Python y el Generador de Datos (`AlgorithmsPy` y `DataGenerator`)
* **Intérprete de Python (Versión 3.8 o superior):**
  1. Descargar el instalador oficial desde [https://www.python.org/downloads/](https://www.python.org/downloads/).
  2. **Importante en Windows:** Durante la instalación, marcar la casilla **"Add python.exe to PATH"**.
  3. Verificar la instalación ejecutando en la terminal:
     ```powershell
     python --version
     ```
  4. **Dependencias:** Ninguna adicional. Los scripts emplean únicamente módulos integrados en la librería estándar (`json`, `csv`, `pathlib`, `datetime`, `time`, `random`, `math`, `itertools`, `sys`).

---

## 3. Flujo de Trabajo General (Pipeline de Ejecución)

El flujo operativo que debe seguirse para realizar pruebas y comparaciones experimentales consta de tres etapas secuenciales:

```mermaid
flowchart TD
    A["1. Generación de Datos Sintéticos<br/>(Algorithms/DataGenerator/data_generator.py)"] -->|"Crea archivo .json"| B[("Carpeta Test_Data/<br/>Instancias JSON")]
    B -->|"Lectura por nombre de archivo"| C["2A. Algoritmos en C++<br/>(0_1_knapsack.cpp / set_cover.cpp)"]
    B -->|"Lectura por nombre de archivo"| D["2B. Algoritmos en Python<br/>(0_1_knapsack.py / set_cover.py)"]
    C -->|"Exporta métricas y decisiones"| E[("Carpeta Results/ResultsCpp/<br/>Archivos .csv")]
    D -->|"Exporta métricas y decisiones"| F[("Carpeta Results/ResultsPy/<br/>Archivos .csv")]
    E --> G["3. Análisis Comparativo<br/>(Tiempos, Eficiencia, Cotas y Lenguajes)"]
    F --> G
```

1. **Fase 1 — Producción del Dataset (`DataGenerator`):** Se genera un archivo `.json` con $N$ etapas (o se utiliza uno existente en `Test_Data/`). El archivo queda almacenado automáticamente en la carpeta `Test_Data/`.
2. **Fase 2 — Compilación y Ejecución de Algoritmos:** Se compilan los programas en C++ y se ejecutan tanto las versiones en C++ como en Python. Cada programa solicita por consola el nombre del archivo `.json` ubicado en `Test_Data/` (sin necesidad de escribir la ruta completa, solo el nombre del archivo).
3. **Fase 3 — Recolección de Resultados (`Results/`):** Cada ejecución muestra un resumen en consola y crea de forma automática los archivos `.csv` con marca de tiempo (*timestamp*) en su subcarpeta correspondiente dentro de `Results/ResultsCpp/` o `Results/ResultsPy/`.

---

## 4. Producción de Datos Sintéticos con `DataGenerator`

El módulo [`data_generator.py`](Algorithms/DataGenerator/data_generator.py) permite construir instancias de prueba sintéticas de cualquier escala (por ejemplo, $N = 1000, 2000, 3000$ etapas) manteniendo coherencia matemática y estructural para ambos problemas (Mochila 0/1 y Set Cover).

### 4.1. Cómo ejecutar el generador
Desde la raíz del proyecto (`Proyecto_ADAG3`), ejecutar en la terminal:

```powershell
python Algorithms/DataGenerator/data_generator.py
```

El programa solicitará dos parámetros interactivos:
1. **Cantidad de etapas a generar ($N$):** Número entero (si se presiona `ENTER` en blanco, toma `1000` por defecto).
2. **Nombre del archivo `.json`:** Nombre base opcional. El sistema le concatenará automáticamente la fecha y hora exacta (`YYYYMMDD_HHMMSS_ffffff`) y lo guardará en `Test_Data/`.

### 4.2. Lógica interna y parametrización de los datos sintéticos
La función [`generar_datos_prueba`](Algorithms/DataGenerator/data_generator.py#L7-L141) construye un único archivo JSON unificado bajo las siguientes reglas de modelado:

1. **Relación 80/100 para Categorías de Riesgo ($r$):**
   * El número total de categorías de riesgo se calcula como el **80% del total de etapas**:
     $$r = \max(1, \lfloor 0.80 \times N \rfloor)$$
   * Se generan identificadores formateados (`R01`, `R02`, ..., `Rr`), asignando a cada uno una categoría aleatoria entre 12 dominios de auditoría (`sesgo`, `privacidad`, `formato`, `seguridad`, `trazabilidad`, `equidad`, `coherencia`, `robustez`, `disponibilidad`, `cumplimiento`, `integridad`, `transparencia`) y un nivel de importancia entre `1` y `5`.
2. **Topología de Flujo Secuencial:**
   * Construye la lista `flujo` conectando secuencialmente cada etapa con la siguiente: $E_1 \to E_2 \to \dots \to E_N$.
3. **Atributos de Tiempo, Costo y Auditoría por Etapa:**
   Para cada etapa $E_i$ ($1 \le i \le N$) se generan valores acotados que garantizan instancias realistas:
   * `duracion_normal`: Entero aleatorio en $[15, 35]$.
   * `costo_aceleracion`: Entero aleatorio en $[5, 18]$.
   * `reduccion_tiempo_si_acelera`: Entero aleatorio en $[3, \max(3, \min(\text{duracion\_normal} - 5, \text{costo\_aceleracion} + 2))]$, evitando que una etapa acelerada reduzca su duración a cero o valores negativos.
   * `riesgos_cubiertos_auditoria_completa`: Subconjunto aleatorio de entre $2$ y $5$ riesgos tomados del universo de riesgos disponibles.
   * `variaciones_auditoria`: Define dos modalidades (`parcial`, que cubre la mitad de los riesgos de la etapa a menor costo, y `completa`, que cubre la totalidad de riesgos asignados a la etapa).
4. **Cálculo del Presupuesto de Aceleración ($B$):**
   * Se suma el `costo_aceleracion` de las $N$ etapas y se asigna como presupuesto máximo $B$ el **35%** (`porcentaje_presupuesto = 0.35`) de dicho costo total:
     $$B = \left\lfloor 0.35 \times \sum_{i=1}^{N} \text{costo\_aceleracion}_i \right\rfloor$$
   * Esto garantiza que el presupuesto sea restrictivo (no es posible acelerar todas las etapas) y obligue al algoritmo de programación dinámica a seleccionar la combinación óptima.

---

## 5. Compilación y Ejecución Paso a Paso

Todos los programas están diseñados para buscar automáticamente el archivo JSON indicado dentro de `Test_Data/` (incluso si el ejecutable se invoca desde la raíz del proyecto o desde su propia subcarpeta).

### 5.1. Compilación y Ejecución en C++

Se recomienda compilar utilizando la bandera `-std=c++17` (obligatoria para `<filesystem>`) y `-O3` (optimización máxima del compilador para comparaciones de tiempo de ejecución justas).

#### A. Algoritmo Mochila 0/1 (`0_1_knapsack.cpp`)
* **Compilar con MinGW-w64 (`g++`) desde la raíz del proyecto:**
  ```powershell
  g++ -std=c++17 -O3 Algorithms/AlgorithmsCpp/0_1_knapsack.cpp -o Algorithms/AlgorithmsCpp/0_1_knapsack.exe
  ```
* **Compilar con MSVC (`cl.exe`) (Alternativa en consola de Visual Studio):**
  ```powershell
  cl /std:c++17 /O2 /EHsc Algorithms\AlgorithmsCpp\0_1_knapsack.cpp /Fe:Algorithms\AlgorithmsCpp\0_1_knapsack.exe
  ```
* **Ejecutar:**
  ```powershell
  .\Algorithms\AlgorithmsCpp\0_1_knapsack.exe
  ```
  *Cuando el programa lo solicite en consola, ingresar únicamente el nombre del archivo (por ejemplo: `entrada_G3_mochila_20_nodos.json`).*

#### B. Algoritmo Cobertura de Conjuntos (`set_cover.cpp`)
* **Compilar con MinGW-w64 (`g++`) desde la raíz del proyecto:**
  ```powershell
  g++ -std=c++17 -O3 Algorithms/AlgorithmsCpp/set_cover.cpp -o Algorithms/AlgorithmsCpp/set_cover.exe
  ```
* **Compilar con MSVC (`cl.exe`) (Alternativa en consola de Visual Studio):**
  ```powershell
  cl /std:c++17 /O2 /EHsc Algorithms\AlgorithmsCpp\set_cover.cpp /Fe:Algorithms\AlgorithmsCpp\set_cover.exe
  ```
* **Ejecutar:**
  ```powershell
  .\Algorithms\AlgorithmsCpp\set_cover.exe
  ```
  *Ingresar el nombre del archivo JSON ubicado en `Test_Data` cuando se solicite.*

---

### 5.2. Ejecución en Python

Al ser un lenguaje interpretado, los scripts de Python no requieren paso previo de compilación manual. Desde la raíz del proyecto:

#### A. Algoritmo Mochila 0/1 (`0_1_knapsack.py`)
```powershell
python Algorithms/AlgorithmsPy/0_1_knapsack.py
```

#### B. Algoritmo Cobertura de Conjuntos (`set_cover.py`)
```powershell
python Algorithms/AlgorithmsPy/set_cover.py
```

En ambos casos, el script pedirá por entrada estándar el nombre del archivo JSON ubicado en `Test_Data/` (por ejemplo, `entrada_G3_mochila_20_nodos.json`).

### 5.3. Evidencia del caso docente

El archivo oficial es `Test_Data/entrada_G3_mochila_20_nodos.json`. Sus resultados no son los CSV de `Informe/datos/`, que miden otras instancias. La salida identificada de ese caso, en Python y en C++, está en `Informe/caso_docente/`:

* `entrada_G3_tiempos.csv`: tiempo de la mochila y del voraz en cada lenguaje.
* `entrada_G3_py_etapas.csv` y `entrada_G3_cpp_etapas.csv`: cada etapa, la decisión, el costo, la reducción y el presupuesto antes y después.
* `entrada_G3_py_traza_dp.csv` y `entrada_G3_cpp_traza_dp.csv`: estados DP comparados al reconstruir la solución.
* `entrada_G3_py_tabla_dp.csv`: tabla completa `DP[i][b]` del caso.
* `entrada_G3_py_setcover.csv` y `entrada_G3_cpp_setcover.csv`: orden de elección y riesgos nuevos cubiertos.

Para volver a generarla, desde la raíz:

```powershell
python Informe/generar_caso_docente.py
```

---

## 6. Explicación de la Solución a Nivel de Código y Algorítmico

Aunque ambos problemas leen exactamente el mismo archivo `.json` de entrada ubicado en `Test_Data/`, cada algoritmo extrae únicamente las propiedades relevantes para su modelo matemático.

### 6.1. Estructura del Set de Datos Utilizado
Cada archivo en `Test_Data/` contiene cuatro bloques principales:
* `parametros`: Metadatos globales (`numero_etapas`, `presupuesto_aceleracion_B`, `presupuesto_conjunto_aceleracion_y_auditoria`, `numero_categorias_riesgo`).
* `flujo`: Lista de aristas dirigidas que definen el orden cronológico de las etapas ($E_1 \to E_2 \to \dots \to E_N$).
* `categorias_riesgo`: Lista del universo de riesgos $U = \{R_1, R_2, \dots, R_r\}$ que deben ser auditados.
* `etapas`: Arreglo de objetos con los datos de duración, costos de aceleración, reducción de tiempo y riesgos cubiertos por cada etapa.

---

### 6.2. Problema 1: Optimización de Aceleración de Etapas (`0_1_knapsack`)

* **Archivos asociados:** [`0_1_knapsack.cpp`](Algorithms/AlgorithmsCpp/0_1_knapsack.cpp) y [`0_1_knapsack.py`](Algorithms/AlgorithmsPy/0_1_knapsack.py).
* **Subconjunto de datos que consume:** Lee el límite `presupuesto_aceleracion_B` ($B$) del bloque `parametros` y, por cada elemento en `etapas`, extrae `id`, `duracion_normal`, `costo_aceleracion` ($c_i$) y `reduccion_tiempo_si_acelera` ($r_i$).

#### Cómo se resuelve el problema a nivel general en el código:
El problema consiste en seleccionar qué etapas de un pipeline secuencial deben acelerarse (decisión binaria $x_i \in \{0, 1\}$) para **maximizar el tiempo total reducido** sin superar el presupuesto disponible $B$. La solución en código se estructura en **cuatro fases bien diferenciadas**:

1. **Fase de Ingesta y Preparación:**
   Se lee el archivo JSON y se transforma cada etapa en una estructura en memoria con su costo de aceleración y su beneficio (reducción de tiempo).
2. **Fase de Programación Dinámica (Tabulación *Bottom-Up*):**
   En [`optimizarAceleracionMochila`](Algorithms/AlgorithmsCpp/0_1_knapsack.cpp#L129-L230) (C++) y [`optimizar_aceleracion_mochila`](Algorithms/AlgorithmsPy/0_1_knapsack.py#L30-L137) (Python), se construye una tabla bidimensional `dp` de dimensiones $(n + 1) \times (B + 1)$ inicializada en `0`.
   * Se itera sobre cada etapa $i \in \{1, \dots, n\}$ y sobre cada nivel de presupuesto $w \in \{0, \dots, B\}$ aplicando la ecuación de recurrencia de Bellman:
     $$DP[i][w] = \begin{cases} \max\big(DP[i-1][w],\; DP[i-1][w - c_i] + r_i\big) & \text{si } c_i \le w \\ DP[i-1][w] & \text{si } c_i > w \end{cases}$$
   * **Aislamiento del cronometraje:** El temporizador de alta precisión envuelve exclusivamente la creación y llenado de la matriz `dp` (complejidad temporal y espacial $\mathcal{O}(n \cdot B)$), evitando contaminar la métrica con tiempos de lectura de disco o reconstrucción.
3. **Fase de Reconstrucción de Decisiones (*Backtracking*):**
   Una vez hallada la reducción máxima óptima en `dp[n][B]`, el algoritmo recorre las etapas en sentido inverso (desde $i = n$ hasta $1$) manteniendo un puntero al presupuesto restante $w$:
   * Si `dp[i][w] != dp[i - 1][w]`, significa que la etapa $i$ fue incluida en la solución óptima: se marca `decisiones[i - 1] = true` y se descuenta su costo ($w \leftarrow w - c_i$).
   * En caso contrario, la etapa no fue acelerada y $w$ permanece intacto.
4. **Fase de Simulación Cronológica Progresiva y Exportación:**
   Con el vector de decisiones ya determinado, el código recorre las etapas en orden cronológico real ($E_1 \to E_n$) simulando la ejecución del pipeline: calcula la duración final de cada etapa, el presupuesto disponible antes y después de cada nodo y las métricas agregadas (duración inicial total, reducción lograda, duración final, costo acumulado y eficiencia global $\text{reducción}/\text{costo}$). Finalmente, exporta dos archivos CSV en `Results/.../Aceleracion/`:
   * `resultados_aceleracion_N<n>_<timestamp>.csv`: Trazabilidad paso a paso de cada etapa.
   * `resumen_optimizacion_N<n>_<timestamp>.csv`: Métricas consolidadas y tiempo de ejecución de la programación dinámica.

---

### 6.3. Problema 2: Cobertura Mínima de Auditoría (`set_cover`)

* **Archivos asociados:** [`set_cover.cpp`](Algorithms/AlgorithmsCpp/set_cover.cpp) y [`set_cover.py`](Algorithms/AlgorithmsPy/set_cover.py).
* **Subconjunto de datos que consume:** Lee todos los identificadores de `categorias_riesgo` para conformar el universo requerido $U = \{R_1, \dots, R_r\}$, y de cada elemento en `etapas` extrae su `id` y la lista `riesgos_cubiertos_auditoria_completa` ($S_i \subseteq U$).

#### Cómo se resuelve el problema a nivel general en el código:
Dado que el Problema de Cobertura de Conjuntos (*Set Cover*) es **NP-Hard**, encontrar el subconjunto mínimo de etapas cuyas auditorías cubran el 100% de los riesgos requeridos mediante búsqueda exhaustiva es computacionalmente intratable para instancias grandes. La solución en código se divide en las siguientes etapas:

1. **Fase de Verificación de Factibilidad en $\mathcal{O}(n \cdot r)$:**
   Antes de ejecutar la optimización, las funciones [`verificarFactibilidad`](Algorithms/AlgorithmsCpp/set_cover.cpp#L96-L109) (C++) y [`verificar_factibilidad`](Algorithms/AlgorithmsPy/set_cover.py#L11-L22) (Python) calculan la unión de los riesgos cubiertos por todas las $n$ etapas ($\bigcup_{i=1}^{n} S_i$) y comprueban si contiene a todo el universo requerido $U$. Si algún riesgo no es cubierto por ninguna etapa, el programa reporta que la instancia es `INFACTIBLE` y aborta de forma controlada.
2. **Fase de Selección Voraz (*Greedy Set Cover*):**
   En [`ejecutarSetCoverVoraz`](Algorithms/AlgorithmsCpp/set_cover.cpp#L112-L144) (C++) y [`cobertura_voraz_set_cover`](Algorithms/AlgorithmsPy/set_cover.py#L25-L60) (Python), se mantiene un conjunto de riesgos `pendientes` inicialmente igual a $U$:
   * En cada iteración del bucle `while`, se evalúan todas las etapas candidatas y se calcula cuántos riesgos **nuevos** (aún presentes en `pendientes`) aporta cada etapa: $|S_i \cap \text{pendientes}|$.
   * Se selecciona de forma voraz la etapa que maximiza la cantidad de nuevos riesgos cubiertos, se registra el paso de selección y se eliminan dichos riesgos del conjunto `pendientes` ($\text{pendientes} \leftarrow \text{pendientes} \setminus S_{\text{mejor}}$).
   * El ciclo termina cuando `pendientes` queda vacío. Su complejidad temporal es $\mathcal{O}(n \cdot r \cdot \min(n, r))$.
3. **Fase de Verificación Teórica (Cotas Armónicas de Chvátal / Johnson) y Validación Empírica:**
   * Ambas implementaciones calculan la cardinalidad máxima cubierta por un solo nodo ($d_{\max} = \max_i |S_i|$) y obtienen las cotas armónicas teóricas del factor de aproximación:
     $$H(d_{\max}) = \sum_{k=1}^{d_{\max}} \frac{1}{k}, \qquad H(r) = \sum_{k=1}^{r} \frac{1}{k}$$
   * Adicionalmente, la versión de Python incluye la función [`cobertura_optima_fuerza_bruta`](Algorithms/AlgorithmsPy/set_cover.py#L63-L83), que se activa automáticamente cuando $n \le 25$: explora en orden creciente de tamaño $k = 1, \dots, n$ todas las combinaciones posibles $\binom{n}{k}$ hasta hallar el óptimo exacto $|\text{OPT}|$, permitiendo verificar empíricamente en consola que el ratio de aproximación cumple $\frac{|V|}{|\text{OPT}|} \le H(d_{\max})$.
4. **Fase de Persistencia en CSV:**
   Exporta en `Results/.../SetCover/resultados_setcover_N<n>_<timestamp>.csv` el orden exacto en que se eligieron las etapas, su identificador, la lista de riesgos nuevos cubiertos separados por punto y coma (`;`) y la cantidad aportada en cada paso.

---

## 7. Comparación entre las Implementaciones: C++ vs. Python

Más allá de que ambas implementaciones ejecutan la misma lógica algorítmica y las mismas complejidades asintóticas ($\mathcal{O}(n \cdot B)$ para Mochila 0/1 y $\mathcal{O}(n \cdot r \cdot \min(n, r))$ para Set Cover), existen diferencias profundas derivadas del diseño de cada lenguaje de programación:

### 7.1. Tabla Comparativa General

| Dimensión de Análisis | Implementación en C++ (`AlgorithmsCpp`) | Implementación en Python (`AlgorithmsPy`) |
| :--- | :--- | :--- |
| **Modelo de Ejecución** | Compilado *Ahead-of-Time* (AOT) directamente a código máquina nativo del procesador. | Interpretado sobre *bytecode* ejecutado por la máquina virtual CPython. |
| **Tipado y Estructuras** | Tipado estático fuerte con `struct` contiguos (`Etapa`, `Interaccion`, `PasoReconstruccion`). | Tipado dinámico basado en diccionarios (`dict`) y listas (`list`) de alto nivel. |
| **Representación de la Matriz DP (`0_1_knapsack`)** | `std::vector<std::vector<int>>`: cada fila es un bloque contiguo de enteros de 32 bits (`4 bytes` por celda), favoreciendo la localidad espacial en la caché L1/L2 del CPU. | Lista de listas `[[0] * (B + 1) ...]`: cada celda almacena una referencia (puntero de 8 bytes) hacia un objeto `PyLongObject` (28 bytes), incrementando el consumo de memoria y la indirección. |
| **Operaciones de Conjuntos (`set_cover`)** | Uso de `std::unordered_set<std::string>` e iteración explícita mediante bucles `for` anidados con `pendientes.count(r)` y vector booleano `usadas[i]`. | Uso del tipo nativo `set` con operadores algebraicos de conjuntos (`c["riesgos"] & pendientes` para intersección y `pendientes -= mejor_cobertura` para diferencia). |
| **Lectura y Parsing de JSON** | Analizador léxico propio sobre `std::string` ([`cargarDatosJSON`](Algorithms/AlgorithmsCpp/0_1_knapsack.cpp#L67-L115) y [`cargarJSONAuditoria`](Algorithms/AlgorithmsCpp/set_cover.cpp#L35-L93)) basado en búsqueda de tokens (`find`, `rfind`, `substr`) sin librerías externas. | Deserialización directa a estructuras nativas mediante el módulo estándar `json.load()`, delegando el parsing al motor en C de la librería estándar de Python. |
| **Alcance de Validación (`set_cover`)** | Enfoque exclusivo en el algoritmo voraz y cálculo de cotas armónicas $H(d)$ y $H(r)$ para máxima escalabilidad. | Incluye además búsqueda exacta por fuerza bruta ([`cobertura_optima_fuerza_bruta`](Algorithms/AlgorithmsPy/set_cover.py#L63-L83)) usando `itertools.combinations` cuando $n \le 25$. |
| **Instrumentación Temporal** | `std::chrono::high_resolution_clock` con resolución de nanosegundos. | `time.perf_counter()` con el reloj monotónico de mayor resolución disponible en el sistema operativo. |

### 7.2. Diferencias Clave a Nivel de Lenguaje y Comportamiento

1. **Sobrecarga de Bucles Anidados vs. Operaciones Nativas:**
   * En **Mochila 0/1**, el núcleo algorítmico consiste en un doble bucle `for` de $n \times B$ iteraciones con sumas y comparaciones enteras. En **C++**, el compilador con `-O3` desenrolla el bucle y mantiene las variables en registros del procesador (e incluso vectoriza con instrucciones SIMD). En **Python**, cada iteración del bucle interno ejecuta múltiples instrucciones de *bytecode* (búsqueda de índices en listas, despacho dinámico de tipos y llamada a `max()`), lo que hace que C++ sea entre **50 y 150 veces más rápido** al escalar a $N = 1000, 2000, 3000$ nodos.
   * En **Set Cover**, la brecha relativa es menor que en Mochila 0/1 porque en Python la operación crítica de intersección de conjuntos (`c["riesgos"] & pendientes`) se ejecuta internamente en código C precompilado dentro del intérprete CPython, reduciendo el costo del bucle interpretado.
2. **Orden de Iteración en Tablas Hash (`unordered_set` vs `set`):**
   * Al comparar los archivos CSV generados por [`set_cover.cpp`](Algorithms/AlgorithmsCpp/set_cover.cpp) y [`set_cover.py`](Algorithms/AlgorithmsPy/set_cover.py) sobre la misma entrada (por ejemplo, `entrada_G3_mochila_20_nodos.json`), se observa que **ambos seleccionan exactamente las mismas etapas en el mismo orden** (`E01`, `E16`, `E06`, `E03`) y con la misma cantidad de riesgos cubiertos (`4`, `4`, `3`, `1`), pero el orden en que se listan los riesgos dentro de la cadena separada por `;` puede diferir (ej. `"R10;R03;R02;R01"` en C++ frente a `"R01;R10;R03;R02"` en Python).
   * Esto ocurre porque `std::unordered_set` en C++ utiliza una función hash determinista dependiente de la implementación de la STL, mientras que `set` en Python aplica *hash randomization* por sesión (PEP 456) por motivos de seguridad, alterando el orden de recorrido interno de los elementos sin afectar el resultado matemático del conjunto.
3. **Mantenibilidad y Expresividad vs. Control de Bajo Nivel:**
   * **Python** permite expresar el algoritmo de Mochila 0/1 en 245 líneas y Set Cover (incluyendo fuerza bruta) en 207 líneas, con manejo nativo de JSON y CSV (`csv.DictWriter`).
   * **C++** requiere mayor verbosidad (385 líneas para Mochila 0/1 y 289 líneas para Set Cover) debido a la definición explícita de tipos (`struct`), el formateo manual de flujos (`std::ostringstream`, `std::ifstream`) y la extracción manual de campos JSON, a cambio de ofrecer control total sobre el uso de memoria y un tiempo de respuesta de microsegundos o pocos milisegundos incluso en instancias masivas.

---

## 8. Actualización de Segunda Entrega: Variantes y Módulos Nuevos (G3 · 2 integrantes)

Todos los módulos de la segunda entrega se implementaron en Python usando exclusivamente la biblioteca estándar (`argparse`, `collections`, `csv`, `datetime`, `fractions`, `itertools`, `json`, `pathlib`, `sys`, `time`), conservando intactos los ejecutables y resultados de la primera entrega.

### 8.1. Extensiones en el formato JSON de entrada

Además de los bloques descritos en la sección 6.1, los módulos nuevos consumen los siguientes campos (cuando están presentes en el archivo de `Test_Data/`):

* **`parametros.presupuesto_conjunto_aceleracion_y_auditoria`** *(entero $\ge 0$)*: presupuesto único $B$ usado por la Variante 2 para cubrir simultáneamente auditoría y aceleración.
* **`etapas[i].variaciones_auditoria`** *(lista de `{id, costo, riesgos_cubiertos}`)*: modalidades de auditoría con costo positivo $a_j > 0$. Si una entrada omite este arreglo, los módulos de Variantes 1 y 2 toman automáticamente como respaldo **`etapas[i].costo_auditoria`** junto con **`etapas[i].riesgos_cubiertos_auditoria_completa`**.
* **`flujo`** *(lista de `{origen, destino}`)*: en la Variante 3 define un grafo acíclico dirigido (DAG) general o paralelo (no necesariamente una cadena secuencial). La presencia de ciclos se detecta al construir el orden topológico (Kahn) y aborta con `ValueError`.

---

### 8.2. Ejecución Paso a Paso de las Variantes en Python

Al igual que los scripts de la primera entrega, todos los módulos de la segunda entrega aceptan el nombre del archivo ubicado en `Test_Data/` como argumento posicional en la terminal, o bien lo solicitan de forma interactiva por consola (`input()`) si se ejecutan sin argumentos.

#### A. Variante 1 — Cobertura Ponderada (`weighted_set_cover.py`)
```powershell
python Algorithms/AlgorithmsPy/weighted_set_cover.py
python Algorithms/AlgorithmsPy/weighted_set_cover.py variante_1.json
python Algorithms/AlgorithmsPy/weighted_set_cover.py variante_1.json --max-exacto 26 -o salida.csv
```

#### B. Variante 2 — Presupuesto Conjunto (`weighted_set_cover_and_accelerate_stages.py`)
```powershell
python Algorithms/AlgorithmsPy/weighted_set_cover_and_accelerate_stages.py
python Algorithms/AlgorithmsPy/weighted_set_cover_and_accelerate_stages.py variante_2.json
python Algorithms/AlgorithmsPy/weighted_set_cover_and_accelerate_stages.py variante_2.json --max-exacto 25 -o salida.csv
```

#### C. Variante 3 — DAG en Paralelo (`dag_aceleration.py`, `dag_heuristicas_bb.py`, `dag_comparativa.py`)
```powershell
# Script principal de la Variante 3 (Exacto por enumeración + Heurística voraz sobre ruta crítica)
python Algorithms/AlgorithmsPy/dag_aceleration.py
python Algorithms/AlgorithmsPy/dag_aceleration.py variante_3.json
python Algorithms/AlgorithmsPy/dag_aceleration.py --contraejemplo

# Heurísticas y métodos alternativos complementarios (Ganancia/Holgura + Branch & Bound)
python Algorithms/AlgorithmsPy/dag_heuristicas_bb.py -a Test_Data/variante_3.json

# Ejecución conjunta y comparativa unificada en CSV
python Algorithms/AlgorithmsPy/dag_comparativa.py
python Algorithms/AlgorithmsPy/dag_comparativa.py caso_control_variante_3.json
python Algorithms/AlgorithmsPy/dag_comparativa.py variante_3.json
python Algorithms/AlgorithmsPy/dag_comparativa.py entrada_G3_mochila_20_nodos.json
```

---

### 8.3. Explicación Detallada de las Soluciones a Nivel de Código y Algorítmico

#### 8.3.1. Variante 1: Cobertura Ponderada de Auditoría (`weighted_set_cover.py`)

* **Archivo asociado:** [`weighted_set_cover.py`](Algorithms/AlgorithmsPy/weighted_set_cover.py).
* **Subconjunto de datos que consume:** Lee `categorias_riesgo` para formar el universo $U = \{R_1, \dots, R_r\}$ y, por cada etapa en `etapas`, extrae las modalidades de `variaciones_auditoria` (`id`, `costo` $a_j$ y `riesgos_cubiertos` $S_j$), o el respaldo `costo_auditoria` + `riesgos_cubiertos_auditoria_completa`.

##### Cómo se resuelve el problema a nivel general en el código:
A diferencia del `set_cover.py` base (donde cada conjunto tiene peso unitario), aquí cada candidato `(etapa, modalidad)` tiene un costo asociado y el objetivo es **minimizar el costo total de auditoría** cubriendo el 100% de los riesgos:

1. **Verificación de Factibilidad en $\mathcal{O}(M \cdot r)$ (`verificar_factibilidad`):**
   Comprueba que la unión de todos los $M$ candidatos cubra el universo $U$. Si falta algún riesgo, detiene la ejecución indicando exactamente cuáles no son cubribles.
2. **Heurística Voraz Ponderada de Chvátal (`cobertura_ponderada_voraz`):**
   En cada iteración selecciona el candidato que minimiza el **costo marginal por riesgo nuevo cubierto**, $a_j / |S_j \setminus C|$, acumulando el costo y eliminando los riesgos cubiertos hasta completar $U$. Su complejidad es $\mathcal{O}(M \cdot r \cdot \min(M, r))$ y garantiza un costo de a lo sumo $H(d_{\max}) \cdot a^*$.
3. **Solución Exacta por Ramificación y Poda (`cobertura_ponderada_exacta`):**
   Se ejecuta automáticamente cuando la instancia tiene $n \le 25$ etapas (configurable con `--max-exacto`, o `0` para forzar sin límite):
   * Ordena los candidatos por eficiencia ($a_j / |S_j|$) y toma la solución voraz como **cota superior inicial**.
   * Precomputa un arreglo de sufijos (`sufijo_riesgos`) para podar ramas desde las cuales ya no es posible cubrir los riesgos faltantes, además de podar por costo acumulado $\ge$ mejor costo hallado.
   * Si $n > \text{max\_exacto}$, el programa **no lanza error**: resuelve con el método voraz y registra en consola y en el CSV el aviso de que se omitió el exacto por el tiempo de comprobación.
4. **Persistencia en CSV (`Results/ResultsPy/WeightedSetCover/`):**
   Exporta `resultados_weighted_setcover_M<m>_<timestamp>.csv` con las filas de `voraz` y `exacto` (o su fila de observación si se omitió) y las columnas: `metodo`, `orden_seleccion`, `id_candidato`, `etapa`, `modalidad`, `costo`, `costo_unitario`, `nuevos_riesgos_cubiertos`, `cantidad_nuevos_riesgos`, `costo_acumulado`, `costo_total_metodo`, `tiempo_ms`, `observacion`.

---

#### 8.3.2. Variante 2: Presupuesto Conjunto Auditoría + Aceleración (`weighted_set_cover_and_accelerate_stages.py`)

* **Archivo asociado:** [`weighted_set_cover_and_accelerate_stages.py`](Algorithms/AlgorithmsPy/weighted_set_cover_and_accelerate_stages.py).
* **Subconjunto de datos que consume:** Lee `parametros.presupuesto_conjunto_aceleracion_y_auditoria` ($B$), `categorias_riesgo`, las variaciones de auditoría por etapa y los atributos de aceleración (`costo_aceleracion`, `reduccion_tiempo_si_acelera`).

##### Cómo se resuelve el problema a nivel general en el código:
Modela un único presupuesto global $B$ compartido entre auditoría (cobertura obligatoria de todos los riesgos) y aceleración de etapas (el presupuesto sobrante):

1. **Cobertura Ponderada (Voraz y Exacta $a^*$):**
   Tras verificar factibilidad, ejecuta `cobertura_ponderada_voraz` (costo $a_{\text{voraz}}$) y, si $n \le \text{max\_exacto}$ (por defecto `25`, configurable con `--max-exacto`), ejecuta `cobertura_ponderada_exacta` obteniendo el óptimo $a^*$. Valida además que $a^* \le B$ para que el problema conjunto sea factible. Si $n > \text{max\_exacto}$, no falla: continúa con el análisis voraz y deja constancia en el CSV.
2. **Cálculo Único de Programación Dinámica hasta $B$ (`mochila_aceleracion_dp`):**
   Construye una **única** tabla `dp[n+1][B+1]` de Mochila 0/1 en $\mathcal{O}(n \cdot B)$. Como la última fila `dp[n][·]` almacena la máxima reducción posible para **todo** presupuesto entre $0$ y $B$, permite consultar en $\mathcal{O}(1)$ los tres escenarios sin recalcular la DP:
   * **Escenario exacto:** presupuesto restante $B - a^*$ $\rightarrow$ reducción `dp[n][B - a*]`.
   * **Escenario voraz:** presupuesto restante $B - a_{\text{voraz}}$ $\rightarrow$ reducción `dp[n][B - a_voraz]` (o `0` si $a_{\text{voraz}} > B$).
   * **Peor caso teórico:** costo máximo de auditoría $H(d) \cdot a^*$, presupuesto mínimo $\max(0, \lfloor B - H(d)\cdot a^*\rfloor)$.
3. **Reconstrucción y Análisis de Pérdida (`reconstruir_etapas_aceleradas`):**
   Reconstruye en $\mathcal{O}(n)$ las etapas aceleradas y calcula tanto la **pérdida experimental** ($\text{red}_{\text{exacta}} - \text{red}_{\text{voraz}}$) como la **pérdida teórica máxima** ($\text{red}_{\text{exacta}} - \text{red}_{\text{peor\_caso}}$).
4. **Persistencia en CSV (`Results/ResultsPy/WeightedSetCoverAceleracion/`):**
   Exporta `resultados_wsc_aceleracion_N<n>_<timestamp>.csv` con las filas `exacto`, `voraz` y `peor_caso_teorico`, incluyendo `escenario`, `presupuesto_conjunto_B`, `costo_auditoria`, `seleccion_auditoria`, `presupuesto_mochila`, `etapas_aceleradas`, `costo_aceleracion_usado`, `reduccion_tiempo`, `perdida_vs_exacto`, `H_d` y `observacion`.

---

#### 8.3.3. Variante 3: Etapas en Paralelo / DAG (`dag_aceleration.py`, `dag_heuristicas_bb.py`, `dag_comparativa.py`)

* **Archivos asociados:** [`dag_aceleration.py`](Algorithms/AlgorithmsPy/dag_aceleration.py), [`dag_heuristicas_bb.py`](Algorithms/AlgorithmsPy/dag_heuristicas_bb.py) y [`dag_comparativa.py`](Algorithms/AlgorithmsPy/dag_comparativa.py).
* **Subconjunto de datos que consume:** Lee `parametros.presupuesto_aceleracion_B` ($B$, sobrescribible con `-b`), `flujo` (aristas de precedencia del DAG) y, de `etapas`, los campos `id`, `duracion_normal`, `costo_aceleracion` y `reduccion_tiempo_si_acelera`.

##### Distinción de roles entre los módulos de la Variante 3:
Es importante distinguir qué implementa cada archivo dentro de esta variante:

1. **Casos principales exigidos por el enunciado ([`dag_aceleration.py`](Algorithms/AlgorithmsPy/dag_aceleration.py)):**
   Contiene los dos métodos base solicitados para la Variante 3 junto con la evaluación del DAG y el contraejemplo teórico-experimental:
   * **Cálculo de ruta más larga en $\mathcal{O}(n + m)$ (`construir_dag_y_orden_topologico` y `ruta_mas_larga_dag`):**
     Construye las listas de adyacencia y obtiene un orden topológico mediante el algoritmo de Kahn (verificando ausencia de ciclos). Luego aplica programación dinámica sobre el orden topológico inverso en $\mathcal{O}(n + m)$ para hallar la duración de la ruta más larga y reconstruir la ruta crítica (ante empates de duración máxima, elige la ruta **lexicográficamente menor** según el índice de etapa).
   * **Solución exacta por enumeración de subconjuntos en $\mathcal{O}(2^n(n + m))$ (`enumeracion_exacta_subconjuntos`):**
     Evalúa todas las combinaciones binarias $2^n$ de etapas aceleradas cuyo costo no supere $B$, recalculando la ruta más larga del DAG para cada subconjunto factible (activado para instancias pequeñas con $n \le 22$ por defecto, configurable con `--max-exacto`).
   * **Heurística voraz sobre ruta crítica en $\mathcal{O}(n \cdot (n + m))$ (`heuristica_ruta_critica`):**
     En cada iteración recalcula la ruta crítica actual del DAG y selecciona, entre las etapas de esa ruta que aún caben en el presupuesto restante, la de mejor razón exacta $d_i / c_i$ (implementada con `fractions.Fraction`; en empate, mayor $d_i$ y luego menor índice).
   * **Instancia donde la heurística no es óptima (`construir_contraejemplo_no_optimo`, `--contraejemplo`):**
     Incluye un DAG mínimo ($n = 3$, $m = 1$, $B = 4$) con dos ramas paralelas donde la heurística voraz agota parte del presupuesto en `E01` (mejor razón $1.50$) y queda en duración `17`, mientras que la solución exacta acelera `E02` y alcanza duración `16` (brecha `+1`).

2. **Heurísticas y opciones alternativas complementarias ([`dag_heuristicas_bb.py`](Algorithms/AlgorithmsPy/dag_heuristicas_bb.py)):**
   Los métodos implementados en este archivo **no sustituyen** a los casos principales de `dag_aceleration.py`, sino que se agregan como **heurísticas y formas alternativas de resolver el problema** para contar con más opciones de solución y análisis comparativo:
   * **Heurística de Ganancia Efectiva y Holgura CPM (`heuristica_ganancia_holgura`):**
     Utiliza evaluación CPM completa (`evaluar_cpm_dag` con tiempos más tempranos `EFT`, más tardíos `LFT` y holguras `slack` en $\mathcal{O}(n + m)$). En cada paso prueba acelerar cada etapa factible y mide la **ganancia efectiva** sobre la duración global del DAG ($D_{\text{actual}} - D_{\text{nueva}}$), priorizando mayor ganancia por costo, mayor ganancia absoluta y menor holgura (complejidad $\mathcal{O}(n^2(n + m))$). Esto suele evitar desperdiciar presupuesto en nodos críticos cuya reducción queda bloqueada por una rama paralela casi crítica.
   * **Branch and Bound exacto (`branch_and_bound_dag`):**
     Alternativa exacta a la enumeración exhaustiva: ordena las variables de decisión de mayor a menor reducción, parte con la cota superior de `heuristica_ganancia_holgura` y aplica poda por presupuesto y por una cota inferior topológica admisible (con desempate estricto para conservar el menor costo).

3. **Ejecución conjunta y comparación en CSV ([`dag_comparativa.py`](Algorithms/AlgorithmsPy/dag_comparativa.py)):**
   Importa y ejecuta sobre exactamente la misma instancia los algoritmos de ambos scripts (`base`, `exacto_enumeracion`, `exacto_branch_and_bound`, `heuristica_ruta_critica` y `heuristica_ganancia_holgura`) y exporta un único reporte comparativo en `Results/ResultsPy/DagComparativa/resultados_dag_comparativa_N<n>_<timestamp>.csv` con columnas `metodo`, `origen`, `n_etapas`, `m_aristas`, `presupuesto_B`, `duracion_final`, `reduccion_lograda`, `costo_usado`, `etapas_aceleradas`, `ruta_critica_final`, `tiempo_ms`, `brecha_vs_exacto`, `es_optima`, métricas de nodos/podas de B&B (`nodos_explorados_bb`, `podas_presupuesto_bb`, `podas_cota_bb`) y `detalle_pasos`.

---

### 8.4. Scripts reproducibles de experimentación y evidencias

* `Informe/correr_variante1.py`, `Informe/correr_variante2.py` y `Informe/correr_variante3.py`: ejecutan las validaciones y mediciones de escalamiento con semilla fija `20261105 + n` (6 tamaños por pieza, mediana de 3 repeticiones), guardan los resultados en `Informe/datos/` y las trazas fijas en `Informe/evidencias_segunda_entrega/` (junto con el log consolidado `log_ejecucion_controles.log`).
* `Informe/proyecto_latex_g3/figuras/generar_figuras.py`: genera las 6 figuras vectoriales PDF de contraste contra $T(\cdot)$ (`matplotlib` y `numpy`).


