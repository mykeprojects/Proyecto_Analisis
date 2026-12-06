"""Experimentos reproducibles para la Variante 2 (Presupuesto conjunto).

1. Evalúa el caso docente entrada_G3_mochila_20_nodos.json y cinco instancias
   sintéticas pequeñas (n en {8, 10, 12, 15, 18}, semillas 20261105 + n)
   comparando la solución exacta (a*, B - a*), la híbrida con voraz (a(V), B - a(V))
   y el peor caso teórico (H(d) * a*), leyendo los tres escenarios de la última
   fila DP[n][·].
2. Mide el escalamiento de la solución híbrida (voraz ponderado + DP conjunta)
   en los 6 tamaños n en {250, 500, 1000, 1500, 2000, 3000} (mediana de 3 reps).
3. Guarda CSV en Informe/datos/ y gráficas en Informe/graficas/.

Uso desde la raíz del repositorio:
    python Informe/correr_variante2.py
"""

import csv
import importlib.util
import json
import math
import platform
import random
import time
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1]
PY_DIR = ROOT / "Algorithms" / "AlgorithmsPy"
TEST_DATA = ROOT / "Test_Data"
DATOS = Path(__file__).resolve().parent / "datos"
GRAFICAS = Path(__file__).resolve().parent / "graficas"

SIZES = [250, 500, 1000, 1500, 2000, 3000]
SMALL_SIZES = [8, 10, 12, 15, 18]
REPS = 3
SEED = 20261105


def load_module(alias: str, path: Path):
    spec = importlib.util.spec_from_file_location(alias, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def generar_instancia_conjunta(n: int, seed: int) -> tuple[dict, int]:
    """Replica data_generator.py con semilla fija y repara cobertura si falta."""
    random.seed(seed)
    numero_riesgos = max(1, int(n * 0.80))
    nombres_categorias = [
        "sesgo", "privacidad", "formato", "seguridad",
        "trazabilidad", "equidad", "coherencia", "robustez",
        "disponibilidad", "cumplimiento", "integridad", "transparencia",
    ]
    digitos_e = max(2, len(str(n)))
    digitos_r = max(2, len(str(numero_riesgos)))

    categorias_riesgo = [
        {
            "id": f"R{i:0{digitos_r}d}",
            "categoria": random.choice(nombres_categorias),
            "importancia": random.randint(1, 5),
        }
        for i in range(1, numero_riesgos + 1)
    ]
    ids_riesgos = [r["id"] for r in categorias_riesgo]

    etapas = []
    costo_aceleracion_total = 0
    for i in range(1, n + 1):
        id_etapa = f"E{i:0{digitos_e}d}"
        duracion_normal = random.randint(15, 35)
        costo_aceleracion = random.randint(5, 18)
        reduccion_tiempo = random.randint(
            3, max(3, min(duracion_normal - 5, costo_aceleracion + 2))
        )
        riesgos_completa = random.sample(
            ids_riesgos, min(len(ids_riesgos), random.randint(2, 5))
        )
        riesgos_parcial = riesgos_completa[: max(1, len(riesgos_completa) // 2)]
        c_completa = random.randint(5, 10)
        c_parcial = random.randint(2, max(2, c_completa - 2))
        etapas.append({
            "id": id_etapa,
            "duracion_normal": duracion_normal,
            "costo_aceleracion": costo_aceleracion,
            "reduccion_tiempo_si_acelera": reduccion_tiempo,
            "riesgos_cubiertos_auditoria_completa": list(riesgos_completa),
            "variaciones_auditoria": [
                {
                    "id": "parcial",
                    "costo": c_parcial,
                    "riesgos_cubiertos": list(riesgos_parcial),
                },
                {
                    "id": "completa",
                    "costo": c_completa,
                    "riesgos_cubiertos": list(riesgos_completa),
                },
            ],
        })
        costo_aceleracion_total += costo_aceleracion

    presupuesto_b = int(costo_aceleracion_total * 0.35)
    presupuesto_conjunto = int(presupuesto_b * 1.4)

    requeridos = {c["id"] for c in categorias_riesgo}
    cubiertos = set()
    for etapa in etapas:
        for var in etapa["variaciones_auditoria"]:
            cubiertos.update(var["riesgos_cubiertos"])
    faltantes = sorted(requeridos - cubiertos)
    for riesgo in faltantes:
        etapa = random.choice(etapas)
        etapa["riesgos_cubiertos_auditoria_completa"].append(riesgo)
        for var in etapa["variaciones_auditoria"]:
            if var["id"] == "completa":
                var["riesgos_cubiertos"].append(riesgo)

    datos = {
        "parametros": {
            "numero_etapas": n,
            "presupuesto_aceleracion_B": presupuesto_b,
            "presupuesto_conjunto_aceleracion_y_auditoria": presupuesto_conjunto,
            "numero_categorias_riesgo": numero_riesgos,
        },
        "categorias_riesgo": categorias_riesgo,
        "etapas": etapas,
    }
    return datos, len(faltantes)


def extraer(datos: dict):
    B_total = datos["parametros"]["presupuesto_conjunto_aceleracion_y_auditoria"]
    universo = {r["id"] for r in datos["categorias_riesgo"]}
    etapas = datos["etapas"]
    candidatos = [
        {
            "id": f"{etapa['id']}_{var['id']}",
            "costo": var["costo"],
            "riesgos": set(var["riesgos_cubiertos"]),
        }
        for etapa in etapas
        for var in etapa["variaciones_auditoria"]
    ]
    return B_total, universo, etapas, candidatos


def dibujar_curva_dp_g3(ultima_fila: list[int], res_g3: dict) -> None:
    import matplotlib.pyplot as plt

    GRAFICAS.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update(
        {
            "font.family": "DejaVu Serif",
            "font.size": 11,
            "axes.labelsize": 12,
            "legend.fontsize": 10,
            "figure.figsize": (7.4, 4.3),
            "axes.grid": True,
            "grid.alpha": 0.35,
            "axes.axisbelow": True,
        }
    )

    bs = list(range(len(ultima_fila)))
    fig, ax = plt.subplots()
    ax.plot(bs, ultima_fila, "-", color="#1F4E79", linewidth=2.0, label="Última fila DP[n][b]")

    b_ex = res_g3["b_exacto"]
    r_ex = res_g3["red_exacta"]
    b_vz = res_g3["b_voraz"]
    r_vz = res_g3["red_voraz"]
    b_pc = res_g3["b_peor"]
    r_pc = res_g3["red_peor"]

    ax.scatter([b_ex], [r_ex], color="#2E7D32", s=75, zorder=5,
               label=f"Exacto: b={b_ex}, red={r_ex}")
    ax.scatter([b_vz], [r_vz], color="#C45911", s=75, marker="s", zorder=6,
               label=f"Voraz: b={b_vz}, red={r_vz}")
    ax.scatter([b_pc], [r_pc], color="#B71C1C", s=75, marker="^", zorder=5,
               label=f"Peor caso H(d)·a*: b={b_pc}, red={r_pc}")

    ax.axvline(b_pc, color="#B71C1C", linestyle="--", alpha=0.5)
    ax.axvline(b_ex, color="#2E7D32", linestyle=":", alpha=0.6)

    ax.set_xlabel("Presupuesto disponible para aceleración  b")
    ax.set_ylabel("Máxima reducción de tiempo  DP[n][b]")
    ax.legend(loc="lower right")
    fig.tight_layout()
    fig.savefig(GRAFICAS / "variante2_curva_dp_g3.jpg", dpi=160)
    plt.close(fig)


def dibujar_escalamiento(resumen: list[dict]) -> None:
    import matplotlib.pyplot as plt

    GRAFICAS.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update(
        {
            "font.family": "DejaVu Serif",
            "font.size": 11,
            "axes.labelsize": 12,
            "legend.fontsize": 10,
            "figure.figsize": (7.4, 4.3),
            "axes.grid": True,
            "grid.alpha": 0.35,
            "axes.axisbelow": True,
        }
    )

    ns = [item["n"] for item in resumen]
    t_voraz = [item["t_voraz_ms"] for item in resumen]
    t_dp = [item["t_dp_ms"] for item in resumen]
    t_tot = [item["t_total_ms"] for item in resumen]

    fig, ax = plt.subplots()
    ax.plot(ns, t_tot, "o-", color="#1F4E79", label="Total híbrido (Voraz + DP)")
    ax.plot(ns, t_dp, "s--", color="#C45911", label="DP conjunta (hasta B)")
    ax.plot(ns, t_voraz, "^:", color="#2E7D32", label="Auditoría voraz (Chvátal)")
    ax.set_xlabel("Número de etapas  n")
    ax.set_ylabel("Tiempo mediano (ms)")
    ax.legend()
    fig.tight_layout()
    fig.savefig(GRAFICAS / "variante2_escalamiento.jpg", dpi=160)
    plt.close(fig)


def main() -> None:
    DATOS.mkdir(parents=True, exist_ok=True)
    mod = load_module("combinado", PY_DIR / "weighted_set_cover_and_accelerate_stages.py")

    # 1. Comparación exacto vs voraz vs peor caso teórico en G3 + instancias pequeñas
    comp_rows = []
    ultima_fila_g3 = None
    res_g3_plot = None

    with (TEST_DATA / "entrada_G3_mochila_20_nodos.json").open(encoding="utf-8") as f:
        g3_datos = json.load(f)

    instancias_pequenas = [("entrada_G3", g3_datos)]
    for n_s in SMALL_SIZES:
        datos_s, _ = generar_instancia_conjunta(n_s, SEED + n_s)
        instancias_pequenas.append((f"sintetica_N{n_s}", datos_s))

    print("=== Comparación Exacto vs Voraz vs Peor Caso Teórico (Variante 2) ===")
    for nombre, datos in instancias_pequenas:
        B_tot, univ, etapas, cands = extraer(datos)
        a_vz, sel_vz = mod.cobertura_ponderada_voraz(cands, univ)
        a_ex, sel_ex = mod.cobertura_ponderada_exacta(
            cands, univ, cota_inicial=(a_vz, sel_vz)
        )
        d = max(len(c["riesgos"]) for c in cands)
        H_d = sum(1.0 / k for k in range(1, d + 1))
        costo_pc = H_d * a_ex

        # Si el presupuesto conjunto del generador no alcanzara para a_ex en alguna
        # instancia pequeña, lo garantizamos; pero primero verificamos si alcanza solo.
        tabla_dp = mod.mochila_aceleracion_dp(etapas, B_tot)
        u_fila = tabla_dp[len(etapas)]

        b_ex = max(0, B_tot - a_ex)
        b_vz = max(0, B_tot - a_vz)
        b_pc = max(0, int(B_tot - costo_pc))

        r_ex = u_fila[b_ex] if a_ex <= B_tot else 0
        r_vz = u_fila[b_vz] if a_vz <= B_tot else 0
        r_pc = u_fila[b_pc]

        perdida_exp = r_ex - r_vz
        perdida_pct = (perdida_exp / r_ex * 100.0) if r_ex > 0 else 0.0
        perdida_pc = r_ex - r_pc

        # Cota teórica analítica: rho_max * (delta_a + c_max - 1)
        rho_max = max(
            e["reduccion_tiempo_si_acelera"] / e["costo_aceleracion"] for e in etapas
        )
        c_max = max(e["costo_aceleracion"] for e in etapas)
        cota_analitica_exp = (
            rho_max * ((a_vz - a_ex) + c_max - 1) if a_vz > a_ex else 0.0
        )

        row = {
            "instancia": nombre,
            "n": len(etapas),
            "M": len(cands),
            "B": B_tot,
            "d": d,
            "H_d": round(H_d, 4),
            "a_exacto": a_ex,
            "a_voraz": a_vz,
            "delta_a": a_vz - a_ex,
            "b_exacto": b_ex,
            "b_voraz": b_vz,
            "b_peor": b_pc,
            "red_exacta": r_ex,
            "red_voraz": r_vz,
            "red_peor": r_pc,
            "perdida_exp": perdida_exp,
            "perdida_pct": round(perdida_pct, 2),
            "perdida_teorica_dp": perdida_pc,
            "cota_analitica": round(cota_analitica_exp, 2),
        }
        comp_rows.append(row)
        if nombre == "entrada_G3":
            ultima_fila_g3 = u_fila
            res_g3_plot = row

        print(
            f"{nombre:<14} B={B_tot:<3} a*={a_ex:<2} aV={a_vz:<2} "
            f"b*={b_ex:<3} bV={b_vz:<3} bPC={b_pc:<3} | "
            f"R*={r_ex:<3} RV={r_vz:<3} RPC={r_pc:<3} | "
            f"perd_exp={perdida_exp:<2} ({perdida_pct:5.2f}%)  perd_PC={perdida_pc:<2}"
        )

    comp_csv = DATOS / "comparacion_variante2.csv"
    with comp_csv.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(comp_rows[0].keys()))
        writer.writeheader()
        writer.writerows(comp_rows)

    dibujar_curva_dp_g3(ultima_fila_g3, res_g3_plot)

    # 2. Escalamiento de la solución híbrida (Voraz + DP hasta B_conjunto)
    # Para n=250..3000, el presupuesto conjunto B_conj = floor(1.4 * B_acel) ~ 5.6*n
    esc_rows = []
    machine = platform.node() or "maquina"
    print("\n=== Escalamiento Variante 2 (Solución híbrida: Voraz + DP) ===")
    for n in SIZES:
        used_seed = SEED + n
        datos, _ = generar_instancia_conjunta(n, used_seed)
        B_tot, univ, etapas, cands = extraer(datos)
        t_v_list, t_dp_list, t_tot_list = [], [], []
        a_vz_final = 0
        red_vz_final = 0
        for _ in range(REPS):
            t0 = time.perf_counter()
            a_vz, _ = mod.cobertura_ponderada_voraz(cands, univ)
            t1 = time.perf_counter()
            # Para la solución híbrida en producción basta correr DP hasta B - a(V)
            # (o hasta B si se desea toda la curva DP[n][0..B]). Medimos hasta B
            # para reflejar la construcción completa de la última fila DP[n][0..B].
            dp = mod.mochila_aceleracion_dp(etapas, B_tot)
            t2 = time.perf_counter()
            t_v_list.append(t1 - t0)
            t_dp_list.append(t2 - t1)
            t_tot_list.append(t2 - t0)
            a_vz_final = a_vz
            red_vz_final = dp[n][max(0, B_tot - a_vz)]

        tv = median(t_v_list)
        tdp = median(t_dp_list)
        ttot = median(t_tot_list)
        esc_rows.append({
            "n": n,
            "M": len(cands),
            "r": len(univ),
            "B_conjunto": B_tot,
            "a_voraz": a_vz_final,
            "b_remanente": max(0, B_tot - a_vz_final),
            "reduccion_voraz": red_vz_final,
            "t_voraz_ms": round(tv * 1000.0, 2),
            "t_dp_ms": round(tdp * 1000.0, 2),
            "t_total_ms": round(ttot * 1000.0, 2),
            "pct_dp": round(tdp / ttot * 100.0, 1),
            "maquina": machine,
        })
        print(
            f"n={n:<4} B={B_tot:<5} aV={a_vz_final:<4} b_rem={max(0, B_tot-a_vz_final):<5} "
            f"red={red_vz_final:<5} | voraz={tv*1000:7.2f} ms  dp={tdp*1000:8.2f} ms  "
            f"total={ttot*1000:8.2f} ms ({tdp/ttot*100:.1f}% DP)"
        )

    exp_tot = math.log(esc_rows[-1]["t_total_ms"] / esc_rows[0]["t_total_ms"]) / math.log(
        esc_rows[-1]["n"] / esc_rows[0]["n"]
    )
    print(f"\nExponente empírico total híbrido (n={SIZES[0]} -> n={SIZES[-1]}): {exp_tot:.2f}")

    esc_csv = DATOS / "tiempos_variante2.csv"
    with esc_csv.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(esc_rows[0].keys()))
        writer.writeheader()
        writer.writerows(esc_rows)

    dibujar_escalamiento(esc_rows)
    print(f"CSV comparación: {comp_csv}")
    print(f"CSV escalamiento: {esc_csv}")
    print("Gráficas: Informe/graficas/variante2_curva_dp_g3.jpg y variante2_escalamiento.jpg")


if __name__ == "__main__":
    main()
