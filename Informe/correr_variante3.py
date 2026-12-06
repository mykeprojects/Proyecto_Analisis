"""Experimentos reproducibles y evidencias para la Variante 3 (Paralelo sin cruce / DAG)
y los casos de prueba de la segunda entrega (variante_1.json, variante_2.json, variante_3.json).

1. Evalúa instancias pequeñas comparando Enumeración Exacta, Branch & Bound,
   Heurística de Ruta Crítica (con desempate oficial) y Heurística Ganancia/Holgura:
   - Contraejemplo interno (n=3, m=1, B=4)
   - Caso docente variante_3.json (n=10, m=11, B=20, paralelo sin cruce)
   - Caso docente entrada_G3_dag_20_nodos.json (n=20, m=29, B=72)
   - Seis DAGs sintéticos paralelo sin cruce (n en {8, 10, 12, 14, 16, 18}, semilla 20261105 + n)
2. Verifica sobre cadena (entrada_G3_mochila_20_nodos.json, n=20, B=72) la coincidencia exacta
   entre Mochila 0/1 (Entrega 1) y el solver exacto DAG (B&B).
3. Mide el escalamiento de la heurística de ruta crítica en 6 tamaños
   (n en {100, 250, 500, 1000, 1500, 2000}, mediana de 3 repeticiones, semilla 20261105 + n)
   sobre DAGs paralelo sin cruce (3 ramas independientes entre E01 y En, m = n + 1).
4. Genera las trazas fijas en CSV de variante_1.json, variante_2.json y variante_3.json en
   Informe/evidencias_segunda_entrega/.

Uso desde la raíz del repositorio:
    python Informe/correr_variante3.py
"""

import csv
import importlib.util
import json
import math
import platform
import random
import sys
import time
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1]
PY_DIR = ROOT / "Algorithms" / "AlgorithmsPy"
TEST_DATA = ROOT / "Test_Data"
DATOS = Path(__file__).resolve().parent / "datos"
EVIDENCIAS = Path(__file__).resolve().parent / "evidencias_segunda_entrega"

SMALL_SIZES = [8, 10, 12, 14, 16, 18]
SCALE_SIZES = [100, 250, 500, 1000, 1500, 2000]
REPS = 3
SEED = 20261105

# Permite que dag_comparativa / módulos internos resuelvan sus imports locales
if str(PY_DIR) not in sys.path:
    sys.path.insert(0, str(PY_DIR))


def load_module(alias: str, path: Path):
    spec = importlib.util.spec_from_file_location(alias, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def generar_dag_paralelo_sin_cruce(n: int, seed: int, ramas: int = 3) -> dict:
    """Genera un DAG paralelo sin cruce de n etapas con semilla fija.

    Estructura: E01 abre `ramas` cadenas independientes que convergen en En.
    Tiene exactamente m = n - 2 + ramas aristas (m = n + 1 para 3 ramas) y cero cruces.
    """
    if n < ramas + 2:
        raise ValueError(f"Se requieren al menos {ramas + 2} etapas para {ramas} ramas.")
    rng = random.Random(seed)
    digitos = max(2, len(str(n)))

    etapas = []
    costo_total = 0
    for i in range(1, n + 1):
        dur = rng.randint(12, 30)
        costo = rng.randint(3, 12)
        red = rng.randint(2, max(2, min(dur - 4, costo + 3)))
        etapas.append({
            "id": f"E{i:0{digitos}d}",
            "duracion_normal": dur,
            "costo_aceleracion": costo,
            "reduccion_tiempo_si_acelera": red,
        })
        costo_total += costo

    internos = [etapas[i]["id"] for i in range(1, n - 1)]
    inicio = etapas[0]["id"]
    fin = etapas[-1]["id"]

    # Repartir nodos internos equitativamente entre las ramas
    buckets = [[] for _ in range(ramas)]
    for idx, nid in enumerate(internos):
        buckets[idx % ramas].append(nid)

    flujo = []
    for rama in buckets:
        prev = inicio
        for nid in rama:
            flujo.append({"origen": prev, "destino": nid})
            prev = nid
        flujo.append({"origen": prev, "destino": fin})

    presupuesto = max(4, int(costo_total * 0.35))
    return {
        "parametros": {
            "variante": "paralelo_sin_cruce",
            "numero_etapas": n,
            "presupuesto_aceleracion_B": presupuesto,
        },
        "flujo": flujo,
        "etapas": etapas,
    }


def evaluar_instancia_pequena(da, dh, nombre: str, datos: dict) -> dict:
    etapas = datos["etapas"]
    flujo = datos["flujo"]
    n = len(etapas)
    m = len(flujo)
    B = datos["parametros"]["presupuesto_aceleracion_B"]

    ids, idx_map, preds, succs, topo = da.construir_dag_y_orden_topologico(etapas, flujo)
    dur_base, ruta_base = da.ruta_mas_larga_dag(etapas, ids, preds, topo, [0] * n, succs)

    res_ex = da.enumeracion_exacta_subconjuntos(etapas, ids, preds, topo, B, succs)
    res_bb = dh.branch_and_bound_dag(etapas, ids, preds, succs, topo, B)
    res_rc = da.heuristica_ruta_critica(etapas, ids, idx_map, preds, topo, B, succs)
    res_gh = dh.heuristica_ganancia_holgura(etapas, ids, preds, succs, topo, B)

    assert res_bb["duracion_minima"] == res_ex["duracion_minima"], (
        f"Desacuerdo duración en {nombre}: BB={res_bb['duracion_minima']} vs EX={res_ex['duracion_minima']}"
    )
    assert res_bb["costo_usado"] == res_ex["costo_usado"], (
        f"Desacuerdo costo en {nombre}: BB={res_bb['costo_usado']} vs EX={res_ex['costo_usado']}"
    )

    return {
        "instancia": nombre,
        "n": n,
        "m": m,
        "B": B,
        "dur_base": dur_base,
        "dur_exacto": res_ex["duracion_minima"],
        "costo_exacto": res_ex["costo_usado"],
        "t_exacto_ms": round(res_ex["tiempo_ms"], 4),
        "t_bb_ms": round(res_bb["tiempo_ms"], 4),
        "nodos_bb": res_bb["nodos_explorados"],
        "podas_pres_bb": res_bb["podas_presupuesto"],
        "podas_cota_bb": res_bb["podas_cota"],
        "dur_heur_rc": res_rc["duracion_final"],
        "costo_heur_rc": res_rc["costo_usado"],
        "brecha_rc": res_rc["duracion_final"] - res_ex["duracion_minima"],
        "t_heur_rc_ms": round(res_rc["tiempo_ms"], 4),
        "dur_heur_gh": res_gh["duracion_final"],
        "costo_heur_gh": res_gh["costo_usado"],
        "brecha_gh": res_gh["duracion_final"] - res_ex["duracion_minima"],
        "t_heur_gh_ms": round(res_gh["tiempo_ms"], 4),
        "etapas_exacto": ";".join(res_ex["etapas_aceleradas"]),
        "etapas_heur_rc": ";".join(res_rc["etapas_aceleradas"]),
        "ruta_base": "->".join(ruta_base),
        "ruta_exacto": "->".join(res_ex["ruta_critica"]),
        "ruta_heur_rc": "->".join(res_rc["ruta_critica"]),
    }


def main() -> None:
    DATOS.mkdir(parents=True, exist_ok=True)
    EVIDENCIAS.mkdir(parents=True, exist_ok=True)

    da = load_module("dag_aceleration", PY_DIR / "dag_aceleration.py")
    dh = load_module("dag_heuristicas_bb", PY_DIR / "dag_heuristicas_bb.py")
    dcmp = load_module("dag_comparativa", PY_DIR / "dag_comparativa.py")
    knap = load_module("acceleration_stages", PY_DIR / "acceleration_stages.py")
    wsc = load_module("weighted_set_cover", PY_DIR / "weighted_set_cover.py")
    wsca = load_module("weighted_set_cover_and_accelerate_stages", PY_DIR / "weighted_set_cover_and_accelerate_stages.py")

    # 1. Comparación en instancias pequeñas (caso de control Tabla 4.1 + fijas + sintéticas)
    comp_rows = []
    with (TEST_DATA / "caso_control_variante_3.json").open(encoding="utf-8") as f:
        ctrl_v3_data = json.load(f)
    row_ctrl = evaluar_instancia_pequena(
        da, dh, "control_tabla_4_1", ctrl_v3_data
    )
    assert row_ctrl["dur_base"] == 39, row_ctrl
    assert row_ctrl["dur_exacto"] == 28 and row_ctrl["etapas_exacto"] == "C", row_ctrl
    assert row_ctrl["dur_heur_rc"] == 35 and row_ctrl["etapas_heur_rc"] == "B", row_ctrl
    comp_rows.append(row_ctrl)

    with (TEST_DATA / "variante_3.json").open(encoding="utf-8") as f:
        v3_data = json.load(f)
    comp_rows.append(evaluar_instancia_pequena(da, dh, "variante_3", v3_data))

    with (TEST_DATA / "entrada_G3_dag_20_nodos.json").open(encoding="utf-8") as f:
        g3_dag_data = json.load(f)
    comp_rows.append(
        evaluar_instancia_pequena(da, dh, "entrada_G3_dag_20", g3_dag_data)
    )

    for n in SMALL_SIZES:
        datos_s = generar_dag_paralelo_sin_cruce(n, SEED + n, ramas=3)
        comp_rows.append(
            evaluar_instancia_pequena(da, dh, f"sintetica_dag_N{n}", datos_s)
        )

    comp_csv = DATOS / "comparacion_variante3.csv"
    with comp_csv.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(comp_rows[0].keys()))
        writer.writeheader()
        writer.writerows(comp_rows)

    # 2. Verificación cadena = mochila (entrada_G3_mochila_20_nodos.json)
    ruta_chain = TEST_DATA / "entrada_G3_mochila_20_nodos.json"
    with ruta_chain.open(encoding="utf-8") as f:
        g3_chain = json.load(f)
    B_chain = g3_chain["parametros"]["presupuesto_aceleracion_B"]
    etapas_chain = g3_chain["etapas"]
    dur_base_chain = sum(e["duracion_normal"] for e in etapas_chain)

    datos_knap = knap.cargar_datos_json(str(ruta_chain))
    t0 = time.perf_counter()
    res_knap = knap.optimizar_aceleracion_mochila(datos_knap)
    t_dp_ms = (time.perf_counter() - t0) * 1000.0
    dp_red = res_knap["resumen"]["reduccion_lograda_total"]
    dp_cost = res_knap["resumen"]["costo_acumulado_total"]
    dp_ids = res_knap["resumen"]["etapas_seleccionadas"]

    ids_c, imap_c, preds_c, succs_c, topo_c = da.construir_dag_y_orden_topologico(
        etapas_chain, g3_chain["flujo"]
    )
    dur_base_dag_chain, _ = da.ruta_mas_larga_dag(
        etapas_chain, ids_c, preds_c, topo_c, [0] * len(etapas_chain), succs_c
    )
    assert dur_base_dag_chain == dur_base_chain, (
        "La ruta más larga sobre la cadena debe coincidir con la suma de duraciones."
    )
    res_ex_chain = da.enumeracion_exacta_subconjuntos(
        etapas_chain, ids_c, preds_c, topo_c, B_chain, succs_c
    )
    res_bb_chain = dh.branch_and_bound_dag(
        etapas_chain, ids_c, preds_c, succs_c, topo_c, B_chain
    )
    res_rc_chain = da.heuristica_ruta_critica(
        etapas_chain, ids_c, imap_c, preds_c, topo_c, B_chain, succs_c
    )

    assert dur_base_chain - dp_red == res_ex_chain["duracion_minima"], (
        "La enumeración exacta DAG sobre la cadena debe coincidir con la mochila DP."
    )
    assert dp_cost == res_ex_chain["costo_usado"]
    assert dur_base_chain - dp_red == res_bb_chain["duracion_minima"]
    assert dp_cost == res_bb_chain["costo_usado"]

    chain_csv = DATOS / "verificacion_cadena_mochila.csv"
    with chain_csv.open("w", newline="", encoding="utf-8") as f:
        cols = [
            "metodo",
            "duracion_base",
            "duracion_final",
            "reduccion_tiempo",
            "costo_usado",
            "presupuesto_B",
            "etapas_aceleradas",
            "tiempo_ms",
            "coincide_con_mochila",
        ]
        writer = csv.DictWriter(f, fieldnames=cols)
        writer.writeheader()
        writer.writerow({
            "metodo": "mochila_dp_entrega1",
            "duracion_base": dur_base_chain,
            "duracion_final": dur_base_chain - dp_red,
            "reduccion_tiempo": dp_red,
            "costo_usado": dp_cost,
            "presupuesto_B": B_chain,
            "etapas_aceleradas": ";".join(dp_ids),
            "tiempo_ms": f"{t_dp_ms:.4f}",
            "coincide_con_mochila": True,
        })
        writer.writerow({
            "metodo": "dag_exacto_enumeracion",
            "duracion_base": dur_base_dag_chain,
            "duracion_final": res_ex_chain["duracion_minima"],
            "reduccion_tiempo": dur_base_dag_chain - res_ex_chain["duracion_minima"],
            "costo_usado": res_ex_chain["costo_usado"],
            "presupuesto_B": B_chain,
            "etapas_aceleradas": ";".join(res_ex_chain["etapas_aceleradas"]),
            "tiempo_ms": f"{res_ex_chain['tiempo_ms']:.4f}",
            "coincide_con_mochila": True,
        })
        writer.writerow({
            "metodo": "dag_exacto_bb",
            "duracion_base": dur_base_dag_chain,
            "duracion_final": res_bb_chain["duracion_minima"],
            "reduccion_tiempo": dur_base_dag_chain - res_bb_chain["duracion_minima"],
            "costo_usado": res_bb_chain["costo_usado"],
            "presupuesto_B": B_chain,
            "etapas_aceleradas": ";".join(res_bb_chain["etapas_aceleradas"]),
            "tiempo_ms": f"{res_bb_chain['tiempo_ms']:.4f}",
            "coincide_con_mochila": True,
        })
        writer.writerow({
            "metodo": "dag_heuristica_ruta_critica",
            "duracion_base": dur_base_chain,
            "duracion_final": res_rc_chain["duracion_final"],
            "reduccion_tiempo": dur_base_chain - res_rc_chain["duracion_final"],
            "costo_usado": res_rc_chain["costo_usado"],
            "presupuesto_B": B_chain,
            "etapas_aceleradas": ";".join(res_rc_chain["etapas_aceleradas"]),
            "tiempo_ms": f"{res_rc_chain['tiempo_ms']:.4f}",
            "coincide_con_mochila": (
                res_rc_chain["duracion_final"] == dur_base_chain - dp_red
            ),
        })

    # 3. Escalamiento de la heurística de ruta crítica en 6 tamaños (semilla 20261105 + n)
    scale_rows = []
    for n in SCALE_SIZES:
        datos_g = generar_dag_paralelo_sin_cruce(n, SEED + n, ramas=3)
        etapas_g = datos_g["etapas"]
        flujo_g = datos_g["flujo"]
        B_g = datos_g["parametros"]["presupuesto_aceleracion_B"]
        m_g = len(flujo_g)

        ids_g, imap_g, preds_g, succs_g, topo_g = da.construir_dag_y_orden_topologico(
            etapas_g, flujo_g
        )
        dur_base_g, _ = da.ruta_mas_larga_dag(
            etapas_g, ids_g, preds_g, topo_g, [0] * n, succs_g
        )

        # Medición de ruta_mas_larga_dag O(n+m) (mediana de 5 reps)
        tiempos_dp = []
        for _ in range(5):
            t0 = time.perf_counter()
            da.ruta_mas_larga_dag(etapas_g, ids_g, preds_g, topo_g, [0] * n, succs_g)
            tiempos_dp.append((time.perf_counter() - t0) * 1000.0)
        t_dp_dag_ms = median(tiempos_dp)

        # Medición de heuristica_ruta_critica O(n(n+m)) (mediana de REPS reps)
        tiempos_h = []
        res_h = None
        for _ in range(REPS):
            t0 = time.perf_counter()
            res_h = da.heuristica_ruta_critica(
                etapas_g, ids_g, imap_g, preds_g, topo_g, B_g, succs_g
            )
            tiempos_h.append((time.perf_counter() - t0) * 1000.0)
        t_h_ms = median(tiempos_h)
        t_h_s = t_h_ms / 1000.0
        n_nm = n * (n + m_g)

        scale_rows.append({
            "n": n,
            "m": m_g,
            "B": B_g,
            "dur_base": dur_base_g,
            "dur_heur": res_h["duracion_final"],
            "reduccion": dur_base_g - res_h["duracion_final"],
            "aceleradas": len(res_h["etapas_aceleradas"]),
            "t_dp_dag_ms": round(t_dp_dag_ms, 4),
            "t_heur_ms": round(t_h_ms, 3),
            "t_por_n_nm_ns": round((t_h_s / n_nm) * 1e9, 2),
        })

    scale_csv = DATOS / "tiempos_variante3.csv"
    with scale_csv.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(scale_rows[0].keys()))
        writer.writeheader()
        writer.writerows(scale_rows)

    # 4. Evidencias y trazas fijas para variante_1.json, variante_2.json y variante_3.json
    res_v1 = wsc.resolver_cobertura_ponderada(str(TEST_DATA / "variante_1.json"), 25)
    wsc.guardar_csv(res_v1, EVIDENCIAS / "traza_variante_1.csv")

    t0 = time.perf_counter()
    res_v2 = wsca.analizar_problema_conjunto(str(TEST_DATA / "variante_2.json"), 25)
    t_v2_ms = (time.perf_counter() - t0) * 1000.0
    wsca.guardar_csv(res_v2, EVIDENCIAS / "traza_variante_2.csv")

    dcmp.ejecutar_comparativa(
        ctrl_v3_data,
        "caso_control_variante_3.json",
        None,
        22,
        str(EVIDENCIAS / "traza_caso_control_tabla_4_1.csv"),
    )

    dcmp.ejecutar_comparativa(
        v3_data,
        "variante_3.json",
        None,
        22,
        str(EVIDENCIAS / "traza_variante_3.csv"),
    )

    resumen_csv = EVIDENCIAS / "resumen_segunda_entrega.csv"
    with resumen_csv.open("w", newline="", encoding="utf-8") as f:
        cols = [
            "pieza",
            "archivo",
            "resultado_exacto",
            "resultado_heuristica_o_voraz",
            "brecha_o_perdida",
            "tiempo_ms",
            "archivo_traza",
        ]
        writer = csv.DictWriter(f, fieldnames=cols)
        writer.writeheader()
        writer.writerow({
            "pieza": "variante_1_auditoria_ponderada",
            "archivo": "Test_Data/variante_1.json",
            "resultado_exacto": f"a*={res_v1['exacto']['costo']} ({';'.join(p['candidato'] for p in res_v1['exacto']['pasos'])})",
            "resultado_heuristica_o_voraz": f"a_voraz={res_v1['voraz']['costo']} ({';'.join(p['candidato'] for p in res_v1['voraz']['pasos'])})",
            "brecha_o_perdida": f"ratio={res_v1['voraz']['costo']/res_v1['exacto']['costo']:.4f} <= H({res_v1['d_max']})={res_v1['H_d']:.4f}",
            "tiempo_ms": f"voraz={res_v1['voraz']['tiempo_ms']:.4f}; exacto={res_v1['exacto']['tiempo_ms']:.4f}",
            "archivo_traza": "Informe/evidencias_segunda_entrega/traza_variante_1.csv",
        })
        writer.writerow({
            "pieza": "variante_2_presupuesto_conjunto",
            "archivo": "Test_Data/variante_2.json",
            "resultado_exacto": f"a*={res_v2['exacto']['costo_auditoria']}, b*={res_v2['exacto']['presupuesto_mochila']}, R*={res_v2['exacto']['reduccion_tiempo']}",
            "resultado_heuristica_o_voraz": f"a_V={res_v2['voraz']['costo_auditoria']}, b_V={res_v2['voraz']['presupuesto_mochila']}, R_V={res_v2['voraz']['reduccion_tiempo']}",
            "brecha_o_perdida": f"DeltaR={res_v2['perdida_experimental']} (max_teorica={res_v2['perdida_teorica_maxima']})",
            "tiempo_ms": f"{t_v2_ms:.4f}",
            "archivo_traza": "Informe/evidencias_segunda_entrega/traza_variante_2.csv",
        })
        writer.writerow({
            "pieza": "variante_3_control_tabla_4_1",
            "archivo": "Test_Data/caso_control_variante_3.json",
            "resultado_exacto": f"dur*={row_ctrl['dur_exacto']}, costo={row_ctrl['costo_exacto']}/4 ({row_ctrl['etapas_exacto']})",
            "resultado_heuristica_o_voraz": f"dur_rc={row_ctrl['dur_heur_rc']}, costo={row_ctrl['costo_heur_rc']}/4 ({row_ctrl['etapas_heur_rc']})",
            "brecha_o_perdida": f"brecha_rc=+{row_ctrl['brecha_rc']} (base={row_ctrl['dur_base']})",
            "tiempo_ms": f"ex={row_ctrl['t_exacto_ms']}; bb={row_ctrl['t_bb_ms']}; rc={row_ctrl['t_heur_rc_ms']}",
            "archivo_traza": "Informe/evidencias_segunda_entrega/traza_caso_control_tabla_4_1.csv",
        })
        v3_row = [r for r in comp_rows if r["instancia"] == "variante_3"][0]
        writer.writerow({
            "pieza": "variante_3_paralelo_sin_cruce",
            "archivo": "Test_Data/variante_3.json",
            "resultado_exacto": f"dur*={v3_row['dur_exacto']}, costo={v3_row['costo_exacto']}/20 ({v3_row['etapas_exacto']})",
            "resultado_heuristica_o_voraz": f"dur_rc={v3_row['dur_heur_rc']}, costo={v3_row['costo_heur_rc']}/20 ({v3_row['etapas_heur_rc']})",
            "brecha_o_perdida": f"brecha_rc=+{v3_row['brecha_rc']} (brecha_gh=+{v3_row['brecha_gh']})",
            "tiempo_ms": f"ex={v3_row['t_exacto_ms']}; bb={v3_row['t_bb_ms']}; rc={v3_row['t_heur_rc_ms']}",
            "archivo_traza": "Informe/evidencias_segunda_entrega/traza_variante_3.csv",
        })

    # Reporte en consola
    p_exp = math.log(scale_rows[-1]["t_heur_ms"] / scale_rows[0]["t_heur_ms"]) / math.log(
        scale_rows[-1]["n"] / scale_rows[0]["n"]
    )
    ratios = [r["t_por_n_nm_ns"] for r in scale_rows]
    print("\n=== RESUMEN VARIANTE 3 ===")
    print(f"Entorno: Python {platform.python_version()} | {platform.platform()}")
    print(f"Exponente empírico heurística (n={SCALE_SIZES[0]}..{SCALE_SIZES[-1]}): {p_exp:.2f}")
    print(f"t / (n*(n+m)) [ns]: min={min(ratios):.2f}, max={max(ratios):.2f}, cociente={max(ratios)/min(ratios):.2f}")
    print("\nComparación instancias pequeñas:")
    for r in comp_rows:
        print(
            f"  {r['instancia']:<20} n={r['n']:>2} m={r['m']:>2} B={r['B']:>2} | "
            f"base={r['dur_base']:>3} ex={r['dur_exacto']:>3} ({r['t_exacto_ms']:>7.2f} ms) "
            f"bb={r['t_bb_ms']:>6.2f} ms ({r['nodos_bb']:>4} nodos) | "
            f"rc={r['dur_heur_rc']:>3} (+{r['brecha_rc']:>2}, {r['t_heur_rc_ms']:.3f} ms) "
            f"gh={r['dur_heur_gh']:>3} (+{r['brecha_gh']:>2}, {r['t_heur_gh_ms']:.3f} ms)"
        )
    print("\nEscalamiento heurística ruta crítica (paralelo sin cruce, 3 ramas):")
    for r in scale_rows:
        print(
            f"  n={r['n']:>4} m={r['m']:>4} B={r['B']:>4} | base={r['dur_base']:>5} -> {r['dur_heur']:>5} "
            f"(acel={r['aceleradas']:>4}) | DP_DAG={r['t_dp_dag_ms']:>6.3f} ms | "
            f"Heur={r['t_heur_ms']:>8.3f} ms | t/(n(n+m))={r['t_por_n_nm_ns']:>6.2f} ns"
        )


if __name__ == "__main__":
    main()
