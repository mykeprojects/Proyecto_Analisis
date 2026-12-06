import argparse
import csv
from datetime import datetime
import json
from pathlib import Path
import sys
from typing import Any, Dict, List, Optional

from dag_aceleration import (
    construir_contraejemplo_no_optimo,
    construir_dag_y_orden_topologico,
    enumeracion_exacta_subconjuntos,
    heuristica_ruta_critica,
    resolver_ruta_entrada,
    ruta_mas_larga_dag,
)
from dag_heuristicas_bb import (
    branch_and_bound_dag,
    heuristica_ganancia_holgura,
)

RAIZ_PROYECTO = Path(__file__).resolve().parents[2]
CARPETA_RESULTADOS = RAIZ_PROYECTO / "Results" / "ResultsPy" / "DagComparativa"


def _ruta_critica_desde_aceleradas(
    etapas: List[Dict[str, Any]],
    ids: List[str],
    preds: List[List[int]],
    topo: List[int],
    etapas_aceleradas: List[str],
    succs: Optional[List[List[int]]] = None,
) -> List[str]:
    """Obtiene la ruta crítica resultante dado el conjunto de IDs acelerados."""
    sel = set(etapas_aceleradas)
    acelerados = [1 if nid in sel else 0 for nid in ids]
    _, ruta = ruta_mas_larga_dag(etapas, ids, preds, topo, acelerados, succs)
    return ruta


def guardar_csv(
    ruta_csv: Path,
    n: int,
    m: int,
    presupuesto: int,
    dur_base: int,
    ruta_base: List[str],
    res_exacto_enum: Optional[Dict[str, Any]],
    res_bb: Optional[Dict[str, Any]],
    res_heur_rc: Dict[str, Any],
    res_heur_gh: Dict[str, Any],
) -> None:
    """Exporta en un único CSV los resultados de ambos scripts."""
    columnas = [
        "metodo",
        "origen",
        "n_etapas",
        "m_aristas",
        "presupuesto_B",
        "duracion_final",
        "reduccion_lograda",
        "costo_usado",
        "etapas_aceleradas",
        "ruta_critica_final",
        "tiempo_ms",
        "brecha_vs_exacto",
        "es_optima",
        "nodos_explorados_bb",
        "podas_presupuesto_bb",
        "podas_cota_bb",
        "detalle_pasos",
    ]

    dur_opt: Optional[int] = None
    if res_exacto_enum is not None:
        dur_opt = res_exacto_enum["duracion_minima"]
    elif res_bb is not None:
        dur_opt = res_bb["duracion_minima"]

    def fila_comun(
        metodo: str,
        origen: str,
        dur_final: int,
        costo: int,
        aceleradas: List[str],
        ruta_crit: List[str],
        tiempo_ms: float,
        pasos: str = "",
        nodos_bb: Any = "",
        podas_p: Any = "",
        podas_c: Any = "",
        comparar_opt: bool = True,
    ) -> Dict[str, Any]:
        brecha = (
            (dur_final - dur_opt)
            if (comparar_opt and dur_opt is not None)
            else ""
        )
        es_opt = (
            (dur_final == dur_opt)
            if (comparar_opt and dur_opt is not None)
            else ""
        )
        return {
            "metodo": metodo,
            "origen": origen,
            "n_etapas": n,
            "m_aristas": m,
            "presupuesto_B": presupuesto,
            "duracion_final": dur_final,
            "reduccion_lograda": dur_base - dur_final,
            "costo_usado": costo,
            "etapas_aceleradas": ";".join(aceleradas),
            "ruta_critica_final": "->".join(ruta_crit),
            "tiempo_ms": f"{tiempo_ms:.4f}",
            "brecha_vs_exacto": brecha,
            "es_optima": es_opt,
            "nodos_explorados_bb": nodos_bb,
            "podas_presupuesto_bb": podas_p,
            "podas_cota_bb": podas_c,
            "detalle_pasos": pasos,
        }

    filas: List[Dict[str, Any]] = [
        fila_comun(
            "base",
            "dag_aceleration.py",
            dur_base,
            0,
            [],
            ruta_base,
            0.0,
            comparar_opt=False,
        )
    ]

    if res_exacto_enum is not None:
        filas.append(
            fila_comun(
                "exacto_enumeracion",
                "dag_aceleration.py",
                res_exacto_enum["duracion_minima"],
                res_exacto_enum["costo_usado"],
                res_exacto_enum["etapas_aceleradas"],
                res_exacto_enum["ruta_critica"],
                res_exacto_enum["tiempo_ms"],
            )
        )

    if res_bb is not None:
        filas.append(
            fila_comun(
                "exacto_branch_and_bound",
                "dag_heuristicas_bb.py",
                res_bb["duracion_minima"],
                res_bb["costo_usado"],
                res_bb["etapas_aceleradas"],
                res_bb["ruta_critica"],
                res_bb["tiempo_ms"],
                nodos_bb=res_bb["nodos_explorados"],
                podas_p=res_bb["podas_presupuesto"],
                podas_c=res_bb["podas_cota"],
            )
        )

    filas.append(
        fila_comun(
            "heuristica_ruta_critica",
            "dag_aceleration.py",
            res_heur_rc["duracion_final"],
            res_heur_rc["costo_usado"],
            res_heur_rc["etapas_aceleradas"],
            res_heur_rc["ruta_critica"],
            res_heur_rc["tiempo_ms"],
            pasos="; ".join(res_heur_rc["pasos"]),
        )
    )

    filas.append(
        fila_comun(
            "heuristica_ganancia_holgura",
            "dag_heuristicas_bb.py",
            res_heur_gh["duracion_final"],
            res_heur_gh["costo_usado"],
            res_heur_gh["etapas_aceleradas"],
            res_heur_gh["ruta_critica"],
            res_heur_gh["tiempo_ms"],
            pasos="; ".join(res_heur_gh["pasos"]),
        )
    )

    with open(ruta_csv, mode="w", newline="", encoding="utf-8") as archivo:
        writer = csv.DictWriter(archivo, fieldnames=columnas)
        writer.writeheader()
        writer.writerows(filas)


def ejecutar_comparativa(
    datos: Dict[str, Any],
    nombre_origen: str,
    presupuesto_override: Optional[int],
    max_exacto: int,
    ruta_csv_salida: Optional[str],
) -> None:
    etapas = datos["etapas"]
    flujo = datos["flujo"]
    n = len(etapas)
    m = len(flujo)
    presupuesto = (
        presupuesto_override
        if presupuesto_override is not None
        else datos["parametros"]["presupuesto_aceleracion_B"]
    )

    ids, idx_map, preds, succs, topo = construir_dag_y_orden_topologico(
        etapas, flujo
    )
    dur_base, ruta_base = ruta_mas_larga_dag(
        etapas, ids, preds, topo, [0] * n, succs
    )

    ejecutar_exactos = max_exacto == 0 or n <= max_exacto
    res_exacto_enum: Optional[Dict[str, Any]] = None
    res_bb: Optional[Dict[str, Any]] = None

    if ejecutar_exactos:
        res_exacto_enum = enumeracion_exacta_subconjuntos(
            etapas, ids, preds, topo, presupuesto, succs
        )
        res_bb = branch_and_bound_dag(
            etapas, ids, preds, succs, topo, presupuesto
        )
        res_bb["ruta_critica"] = _ruta_critica_desde_aceleradas(
            etapas, ids, preds, topo, res_bb["etapas_aceleradas"], succs
        )

    res_heur_rc = heuristica_ruta_critica(
        etapas, ids, idx_map, preds, topo, presupuesto, succs
    )
    res_heur_gh = heuristica_ganancia_holgura(
        etapas, ids, preds, succs, topo, presupuesto
    )
    res_heur_gh["ruta_critica"] = _ruta_critica_desde_aceleradas(
        etapas, ids, preds, topo, res_heur_gh["etapas_aceleradas"], succs
    )

    if ruta_csv_salida:
        ruta_csv = Path(ruta_csv_salida)
        ruta_csv.parent.mkdir(parents=True, exist_ok=True)
    else:
        CARPETA_RESULTADOS.mkdir(parents=True, exist_ok=True)
        fecha = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        ruta_csv = (
            CARPETA_RESULTADOS
            / f"resultados_dag_comparativa_N{n}_{fecha}.csv"
        )

    guardar_csv(
        ruta_csv,
        n,
        m,
        presupuesto,
        dur_base,
        ruta_base,
        res_exacto_enum,
        res_bb,
        res_heur_rc,
        res_heur_gh,
    )

    print(
        f"=== Archivo: {nombre_origen} | n={n}, m={m} | Presupuesto B:"
        f" {presupuesto} ==="
    )
    print(
        f"Duración base (sin acelerar): {dur_base} | Ruta crítica:"
        f" {' -> '.join(ruta_base)}\n"
    )

    if ejecutar_exactos:
        print("--- 1. Enumeración Exacta (dag_aceleration.py) ---")
        print(f"Duración mínima:   {res_exacto_enum['duracion_minima']}")
        print(f"Costo usado:       {res_exacto_enum['costo_usado']}/{presupuesto}")
        print(f"Etapas aceleradas: {res_exacto_enum['etapas_aceleradas']}")
        print(f"Tiempo de cómputo: {res_exacto_enum['tiempo_ms']:.4f} ms\n")

        print("--- 2. Branch and Bound (dag_heuristicas_bb.py) ---")
        print(f"Duración mínima:   {res_bb['duracion_minima']}")
        print(f"Costo usado:       {res_bb['costo_usado']}/{presupuesto}")
        print(f"Etapas aceleradas: {res_bb['etapas_aceleradas']}")
        print(
            f"Nodos / Podas:     nodos={res_bb['nodos_explorados']},"
            f" pres={res_bb['podas_presupuesto']},"
            f" cota={res_bb['podas_cota']}"
        )
        print(f"Tiempo de cómputo: {res_bb['tiempo_ms']:.4f} ms\n")
    else:
        print(
            f"Métodos exactos omitidos (n={n} > max_exacto={max_exacto}; use"
            " --max-exacto 0 para forzar).\n"
        )

    print("--- 3. Heurística Ruta Crítica (dag_aceleration.py) ---")
    print(f"Duración final:    {res_heur_rc['duracion_final']}")
    print(f"Costo usado:       {res_heur_rc['costo_usado']}/{presupuesto}")
    print(f"Etapas aceleradas: {res_heur_rc['etapas_aceleradas']}")
    print(f"Tiempo de cómputo: {res_heur_rc['tiempo_ms']:.4f} ms\n")

    print("--- 4. Heurística Ganancia/Holgura (dag_heuristicas_bb.py) ---")
    print(f"Duración final:    {res_heur_gh['duracion_final']}")
    print(f"Costo usado:       {res_heur_gh['costo_usado']}/{presupuesto}")
    print(f"Etapas aceleradas: {res_heur_gh['etapas_aceleradas']}")
    print(f"Tiempo de cómputo: {res_heur_gh['tiempo_ms']:.4f} ms\n")

    print(f"Persistencia en CSV: {ruta_csv}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Ejecuta conjuntamente los algoritmos de dag_aceleration.py y"
            " dag_heuristicas_bb.py y exporta la comparativa a CSV."
        )
    )
    parser.add_argument(
        "archivo",
        nargs="?",
        help=(
            "Nombre del JSON en Test_Data o ruta al archivo. Si se omite, se"
            " solicita por consola."
        ),
    )
    parser.add_argument(
        "--presupuesto",
        "-b",
        type=int,
        default=None,
        help=(
            "Presupuesto de aceleración B (si se omite, usa"
            " parametros.presupuesto_aceleracion_B)."
        ),
    )
    parser.add_argument(
        "--max-exacto",
        type=int,
        default=22,
        help=(
            "Máximo de etapas n para ejecutar los métodos exactos (0 para sin"
            " límite). Por defecto: 22."
        ),
    )
    parser.add_argument(
        "-o",
        "--salida",
        help=(
            "Ruta opcional del CSV de salida. Por defecto se guarda en"
            " Results/ResultsPy/DagComparativa/."
        ),
    )
    parser.add_argument(
        "--contraejemplo",
        action="store_true",
        help="Ejecuta la instancia mínima donde la heurística no es óptima.",
    )
    args = parser.parse_args()

    if args.contraejemplo:
        ejecutar_comparativa(
            construir_contraejemplo_no_optimo(),
            "contraejemplo_no_optimo",
            args.presupuesto,
            args.max_exacto,
            args.salida,
        )
        return

    nombre_archivo = args.archivo
    if not nombre_archivo:
        nombre_archivo = input(
            "Ingrese el nombre del archivo de datos de prueba "
            "(ubicado en Test_Data): "
        ).strip()
    if not nombre_archivo:
        print("Error: Debe ingresar el nombre de un archivo de prueba.")
        sys.exit(1)

    try:
        ruta_json = resolver_ruta_entrada(nombre_archivo)
        with open(ruta_json, "r", encoding="utf-8") as f:
            datos = json.load(f)
        ejecutar_comparativa(
            datos,
            ruta_json.name,
            args.presupuesto,
            args.max_exacto,
            args.salida,
        )
    except (FileNotFoundError, ValueError) as error:
        print(f"Error: {error}")
        sys.exit(1)


if __name__ == "__main__":
    main()
