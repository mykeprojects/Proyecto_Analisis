"""Genera la evidencia del caso docente entrada_G3.

Desde la raíz del proyecto:

    python Informe/generar_caso_docente.py

Escribe en Informe/caso_docente/ los tiempos, la lista de etapas,
la traza DP y la cobertura de auditoría de ese archivo, en Python y en C++.
Hace falta g++ en el PATH.
"""

import csv
import importlib.util
import platform
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY_DIR = ROOT / "Algorithms" / "AlgorithmsPy"
CPP_DIR = ROOT / "Algorithms" / "AlgorithmsCpp"
CASO = "entrada_G3_mochila_20_nodos.json"
ENTRADA = ROOT / "Test_Data" / CASO
SALIDA = Path(__file__).resolve().parent / "caso_docente"


def load_module(alias: str, path: Path):
    spec = importlib.util.spec_from_file_location(alias, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def write_csv(path: Path, header: list[str], rows: list[list]):
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        writer.writerows(rows)


def newest(directory: Path, pattern: str) -> Path:
    files = list(directory.glob(pattern))
    if not files:
        raise FileNotFoundError(f"No apareció {pattern} en {directory}")
    return max(files, key=lambda item: item.stat().st_mtime)


def run_cpp(exe: Path) -> str:
    completed = subprocess.run(
        [str(exe)],
        input=CASO + "\n",
        text=True,
        capture_output=True,
        cwd=ROOT,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if completed.returncode != 0:
        raise RuntimeError(completed.stderr or completed.stdout)
    return completed.stdout


def seconds_from_stdout(stdout: str, label: str) -> float:
    for line in stdout.splitlines():
        if label in line:
            token = line.split(":")[-1].strip().split()[0].replace(",", ".")
            return float(token)
    raise RuntimeError(f"No se encontró '{label}' en la salida de C++")


def main() -> None:
    if not ENTRADA.is_file():
        raise FileNotFoundError(ENTRADA)
    SALIDA.mkdir(parents=True, exist_ok=True)

    knapsack = load_module("knapsack_g3", PY_DIR / "0_1_knapsack.py")
    cover = load_module("cover_g3", PY_DIR / "set_cover.py")
    datos = knapsack.cargar_datos_json(str(ENTRADA))
    resultado = knapsack.optimizar_aceleracion_mochila(datos, incluir_tabla=True)
    resumen = resultado["resumen"]

    write_csv(
        SALIDA / "entrada_G3_py_etapas.csv",
        [
            "id_etapa",
            "duracion_normal",
            "duracion_final",
            "decision",
            "costo_aceleracion",
            "reduccion_obtenida",
            "presupuesto_disponible_antes",
            "presupuesto_restante_despues",
        ],
        [
            [
                paso["id_etapa"],
                paso["duracion_normal"],
                paso["duracion_final"],
                paso["decision"],
                paso["costo_aceleracion"],
                paso["reduccion_obtenida"],
                paso["presupuesto_disponible_antes"],
                paso["presupuesto_restante_despues"],
            ]
            for paso in resultado["detalle_etapas"]
        ],
    )
    write_csv(
        SALIDA / "entrada_G3_py_resumen.csv",
        [
            "duracion_inicial_total",
            "reduccion_lograda_total",
            "duracion_final_total",
            "costo_acumulado_total",
            "presupuesto_maximo_B",
            "etapas_seleccionadas",
            "eficiencia_global",
            "tiempo_programacion_dinamica_s",
        ],
        [[
            resumen["duracion_inicial_total"],
            resumen["reduccion_lograda_total"],
            resumen["duracion_final_total"],
            resumen["costo_acumulado_total"],
            resumen["presupuesto_maximo_B"],
            " ".join(resumen["etapas_seleccionadas"]),
            resumen["eficiencia_global"],
            f"{resultado['tiempo_programacion_dinamica']:.9f}",
        ]],
    )
    write_csv(
        SALIDA / "entrada_G3_py_traza_dp.csv",
        [
            "i",
            "id_etapa",
            "presupuesto",
            "dp_i",
            "dp_anterior",
            "decision",
            "presupuesto_siguiente",
        ],
        [
            [
                fila["i"],
                fila["id_etapa"],
                fila["presupuesto"],
                fila["dp_i"],
                fila["dp_anterior"],
                fila["decision"],
                fila["presupuesto_siguiente"],
            ]
            for fila in resultado["traza_dp"]
        ],
    )
    tabla = resultado["tabla_dp"]
    write_csv(
        SALIDA / "entrada_G3_py_tabla_dp.csv",
        ["i", "b", "dp"],
        [
            [i, b, tabla[i][b]]
            for i in range(len(tabla))
            for b in range(len(tabla[0]))
        ],
    )

    import json

    with ENTRADA.open(encoding="utf-8") as handle:
        crudo = json.load(handle)
    etapas = crudo["etapas"]
    categorias = crudo["categorias_riesgo"]
    factible, universo, cubierto = cover.verificar_factibilidad(etapas, categorias)
    if not factible:
        raise RuntimeError(f"entrada_G3 no es factible. Faltan {universo - cubierto}")
    import time

    inicio = time.perf_counter()
    voraz = cover.cobertura_voraz_set_cover(etapas, universo)
    segundos_cover = time.perf_counter() - inicio
    optimo = cover.cobertura_optima_fuerza_bruta(etapas, universo)
    write_csv(
        SALIDA / "entrada_G3_py_setcover.csv",
        [
            "orden_seleccion",
            "id_interaccion",
            "nuevos_riesgos_cubiertos",
            "cantidad_nuevos_riesgos",
        ],
        [
            [
                indice,
                paso["id"],
                ";".join(paso["cobertura_nueva"]),
                len(paso["cobertura_nueva"]),
            ]
            for indice, paso in enumerate(voraz, 1)
        ],
    )

    subprocess.run(
        [
            "g++",
            "-std=c++17",
            "-O3",
            str(CPP_DIR / "0_1_knapsack.cpp"),
            "-o",
            str(CPP_DIR / "0_1_knapsack.exe"),
        ],
        check=True,
        cwd=ROOT,
    )
    subprocess.run(
        [
            "g++",
            "-std=c++17",
            "-O3",
            str(CPP_DIR / "set_cover.cpp"),
            "-o",
            str(CPP_DIR / "set_cover.exe"),
        ],
        check=True,
        cwd=ROOT,
    )
    salida_mochila = run_cpp(CPP_DIR / "0_1_knapsack.exe")
    salida_cover = run_cpp(CPP_DIR / "set_cover.exe")
    segundos_cpp_mochila = seconds_from_stdout(
        salida_mochila, "Tiempo de programación dinámica"
    )
    segundos_cpp_cover = seconds_from_stdout(
        salida_cover, "Tiempo de ejecución Voraz"
    ) / 1000.0

    cpp_acel = ROOT / "Results" / "ResultsCpp" / "Aceleracion"
    cpp_cover = ROOT / "Results" / "ResultsCpp" / "SetCover"
    shutil.copy(
        newest(cpp_acel, "resultados_aceleracion_N20_*.csv"),
        SALIDA / "entrada_G3_cpp_etapas.csv",
    )
    shutil.copy(
        newest(cpp_acel, "resumen_optimizacion_N20_*.csv"),
        SALIDA / "entrada_G3_cpp_resumen.csv",
    )
    shutil.copy(
        newest(cpp_acel, "traza_dp_N20_*.csv"),
        SALIDA / "entrada_G3_cpp_traza_dp.csv",
    )
    ruta_cpp_resumen = SALIDA / "entrada_G3_cpp_resumen.csv"
    ruta_cpp_cover = SALIDA / "entrada_G3_cpp_setcover.csv"
    shutil.copy(
        newest(cpp_cover, "resultados_setcover_N20_*.csv"),
        ruta_cpp_cover,
    )
    with ruta_cpp_resumen.open(encoding="utf-8") as handle:
        cpp_reduccion = list(csv.DictReader(handle))[0]["reduccion_lograda_total"]
    with ruta_cpp_cover.open(encoding="utf-8") as handle:
        cpp_cobertura = sum(1 for _ in csv.DictReader(handle))

    maquina = platform.node() or "esta-maquina"
    write_csv(
        SALIDA / "entrada_G3_tiempos.csv",
        ["caso", "archivo", "maquina", "lenguaje", "algoritmo", "segundos", "resultado"],
        [
            [
                "entrada_G3",
                CASO,
                maquina,
                "Python",
                "mochila",
                f"{resultado['tiempo_programacion_dinamica']:.9f}",
                resumen["reduccion_lograda_total"],
            ],
            [
                "entrada_G3",
                CASO,
                maquina,
                "C++",
                "mochila",
                f"{segundos_cpp_mochila:.9f}",
                cpp_reduccion,
            ],
            [
                "entrada_G3",
                CASO,
                maquina,
                "Python",
                "set_cover",
                f"{segundos_cover:.9f}",
                len(voraz),
            ],
            [
                "entrada_G3",
                CASO,
                maquina,
                "C++",
                "set_cover",
                f"{segundos_cpp_cover:.9f}",
                cpp_cobertura,
            ],
        ],
    )

    cubiertos = set()
    for paso in voraz:
        cubiertos.update(paso["cobertura_nueva"])
    nota = SALIDA / "entrada_G3_identificacion.txt"
    nota.write_text(
        "\n".join([
            f"caso: entrada_G3",
            f"archivo: Test_Data/{CASO}",
            f"fecha: {datetime.now().isoformat(timespec='seconds')}",
            f"maquina: {maquina}",
            f"procesador: {platform.processor()}",
            f"n: {len(etapas)}",
            f"B: {datos['presupuesto_B']}",
            f"r: {len(universo)}",
            f"python_etapas_aceleradas: {' '.join(resumen['etapas_seleccionadas'])}",
            f"python_reduccion: {resumen['reduccion_lograda_total']}",
            f"python_costo: {resumen['costo_acumulado_total']}",
            f"python_duracion_final: {resumen['duracion_final_total']}",
            f"python_auditoria: {' '.join(paso['id'] for paso in voraz)}",
            f"python_auditoria_optima: {' '.join(optimo)}",
            f"python_auditoria_cubre_universo: {cubiertos == universo}",
            "",
            "Estos archivos son la salida de entrada_G3, no de las instancias sintéticas.",
            "La tabla DP de Python está en entrada_G3_py_tabla_dp.csv.",
            "La traza recorre las celdas que compara la reconstrucción, de la etapa n a la 1.",
            "El desglose de costos está en entrada_G3_py_etapas.csv y entrada_G3_cpp_etapas.csv.",
            "La cobertura de auditoría está en los CSV setcover.",
            "",
        ]),
        encoding="utf-8",
    )
    print(f"Evidencia escrita en {SALIDA}")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"Error: {error}", file=sys.stderr)
        sys.exit(1)
