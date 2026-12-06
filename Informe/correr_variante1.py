"""Experimentos reproducibles para la Variante 1 (Cobertura ponderada por costo).

Genera las instancias sintéticas con las mismas semillas que la parte base
(20261105 + n, n en {250, 500, 1000, 1500, 2000, 3000}), mide el tiempo mediano
del núcleo voraz de Chvátal (sin lectura de disco ni escritura de CSV), verifica
empíricamente la cota H(d) contra el óptimo exacto en instancias pequeñas y en el
caso docente entrada_G3_mochila_20_nodos.json, y guarda datos + gráficas en
Informe/datos/ e Informe/graficas/.

Uso desde la raíz del repositorio:
    python Informe/correr_variante1.py
"""

import csv
import importlib.util
import json
import math
import platform
import random
import tempfile
import time
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1]
PY_DIR = ROOT / "Algorithms" / "AlgorithmsPy"
GEN_DIR = ROOT / "Algorithms" / "DataGenerator"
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


def generar_instancia_en_memoria(generator, n: int, seed: int) -> tuple[dict, int]:
    """Genera una instancia sintética con semilla fija y repara cobertura si falta."""
    random.seed(seed)
    # Usamos la misma lógica exacta que data_generator.generar_datos_prueba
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

    # Reparar factibilidad exactamente como en correr_pruebas.py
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

    return {"categorias_riesgo": categorias_riesgo, "etapas": etapas}, len(faltantes)


def extraer_candidatos(datos: dict) -> tuple[list[dict], set[str]]:
    universo = {cat["id"] for cat in datos["categorias_riesgo"]}
    candidatos = []
    for etapa in datos["etapas"]:
        for var in etapa.get("variaciones_auditoria", []):
            candidatos.append({
                "id": f"{etapa['id']}_{var['id']}",
                "etapa": etapa["id"],
                "modalidad": var["id"],
                "costo": var["costo"],
                "riesgos": set(var["riesgos_cubiertos"]),
            })
    return candidatos, universo


def nucleo_voraz_ponderado(candidatos: list[dict], universo: set[str]) -> tuple[list[dict], int]:
    """Ejecuta únicamente el ciclo voraz de Chvátal (sin lectura de disco)."""
    cubiertos: set[str] = set()
    seleccionados: list[dict] = []
    costo_total = 0

    while cubiertos != universo:
        mejor_candidato = None
        mejor_ratio = float("inf")

        for cand in candidatos:
            cantidad_nuevos = len(cand["riesgos"] - cubiertos)
            if cantidad_nuevos > 0:
                ratio = cand["costo"] / cantidad_nuevos
                if ratio < mejor_ratio:
                    mejor_ratio = ratio
                    mejor_candidato = cand

        if mejor_candidato is None:
            raise ValueError("Instancia infactible.")

        nuevos_aportados = sorted(mejor_candidato["riesgos"] - cubiertos)
        cubiertos |= mejor_candidato["riesgos"]
        costo_total += mejor_candidato["costo"]
        seleccionados.append({
            "id": mejor_candidato["id"],
            "costo": mejor_candidato["costo"],
            "nuevos": nuevos_aportados,
            "ratio": mejor_ratio,
        })

    return seleccionados, costo_total


def harmonico(k: int) -> float:
    return sum(1.0 / j for j in range(1, k + 1))


def dibujar_graficas(resumen: list[dict]) -> None:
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
    tiempos_ms = [item["tiempo_mediano_s"] * 1000.0 for item in resumen]
    por_n2_ns = [item["tiempo_mediano_s"] / (item["n"] ** 2) * 1e9 for item in resumen]

    # 1. Tiempo vs n
    fig, ax = plt.subplots()
    ax.plot(ns, tiempos_ms, "o-", color="#C45911", label="Voraz ponderado (Python)")
    ax.set_xlabel("Número de etapas  n  (M = 2n candidatos)")
    ax.set_ylabel("Tiempo mediano (ms)")
    ax.legend()
    fig.tight_layout()
    fig.savefig(GRAFICAS / "weighted_setcover_tiempo.jpg", dpi=160)
    plt.close(fig)

    # 2. Tiempo / n^2 vs n
    fig, ax = plt.subplots()
    ax.plot(ns, por_n2_ns, "o-", color="#C45911", label="Voraz ponderado (Python)")
    ax.set_xlabel("Número de etapas  n  (M = 2n candidatos)")
    ax.set_ylabel("Tiempo / n²   (ns)")
    ax.set_ylim(0, max(por_n2_ns) * 1.25)
    ax.legend()
    fig.tight_layout()
    fig.savefig(GRAFICAS / "weighted_setcover_por_n2.jpg", dpi=160)
    plt.close(fig)


def main() -> None:
    DATOS.mkdir(parents=True, exist_ok=True)
    generator = load_module("generator", GEN_DIR / "data_generator.py")
    combinado = load_module(
        "combinado", PY_DIR / "weighted_set_cover_and_accelerate_stages.py"
    )

    # 1. Validación empírica de la cota H(d) en caso docente + instancias pequeñas
    validacion_rows = []

    with (TEST_DATA / "entrada_G3_mochila_20_nodos.json").open(encoding="utf-8") as f:
        g3_data = json.load(f)
    cands_g3, univ_g3 = extraer_candidatos(g3_data)
    d_g3 = max(len(c["riesgos"]) for c in cands_g3)
    t0 = time.perf_counter()
    sol_g3, costo_v_g3 = nucleo_voraz_ponderado(cands_g3, univ_g3)
    t_voraz_g3 = time.perf_counter() - t0
    costo_opt_g3, sel_opt_g3 = combinado.cobertura_ponderada_exacta(
        cands_g3, univ_g3, cota_inicial=(costo_v_g3, [s["id"] for s in sol_g3])
    )
    hd_g3 = harmonico(d_g3)
    hr_g3 = harmonico(len(univ_g3))
    validacion_rows.append({
        "instancia": "entrada_G3",
        "n": len(g3_data["etapas"]),
        "M": len(cands_g3),
        "r": len(univ_g3),
        "d": d_g3,
        "costo_voraz": costo_v_g3,
        "costo_optimo": costo_opt_g3,
        "razon": round(costo_v_g3 / costo_opt_g3, 4),
        "H_d": round(hd_g3, 4),
        "H_r": round(hr_g3, 4),
        "tiempo_voraz_ms": round(t_voraz_g3 * 1000.0, 4),
    })

    for n_small in SMALL_SIZES:
        seed_s = SEED + n_small
        datos_s, _ = generar_instancia_en_memoria(generator, n_small, seed_s)
        cands_s, univ_s = extraer_candidatos(datos_s)
        d_s = max(len(c["riesgos"]) for c in cands_s)
        t0 = time.perf_counter()
        sol_s, costo_v_s = nucleo_voraz_ponderado(cands_s, univ_s)
        t_v_s = time.perf_counter() - t0
        costo_opt_s, _ = combinado.cobertura_ponderada_exacta(
            cands_s, univ_s, cota_inicial=(costo_v_s, [s["id"] for s in sol_s])
        )
        validacion_rows.append({
            "instancia": f"sintetica_N{n_small}",
            "n": n_small,
            "M": len(cands_s),
            "r": len(univ_s),
            "d": d_s,
            "costo_voraz": costo_v_s,
            "costo_optimo": costo_opt_s,
            "razon": round(costo_v_s / costo_opt_s, 4),
            "H_d": round(harmonico(d_s), 4),
            "H_r": round(harmonico(len(univ_s)), 4),
            "tiempo_voraz_ms": round(t_v_s * 1000.0, 4),
        })

    val_csv = DATOS / "validacion_cota_variante1.csv"
    with val_csv.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(validacion_rows[0].keys()))
        writer.writeheader()
        writer.writerows(validacion_rows)

    print("=== Validación empírica de cota H(d) ===")
    for row in validacion_rows:
        print(
            f"{row['instancia']:<14} n={row['n']:<2} M={row['M']:<2} r={row['r']:<2} "
            f"d={row['d']} voraz={row['costo_voraz']:<3} opt={row['costo_optimo']:<3} "
            f"razon={row['razon']:.4f} <= H(d)={row['H_d']:.4f} <= H_r={row['H_r']:.4f}"
        )

    # 2. Escalamiento en los 6 tamaños de la parte base
    resumen = []
    machine = platform.node() or "maquina"
    print("\n=== Escalamiento Variante 1 (Voraz ponderado) ===")
    for n in SIZES:
        used_seed = SEED + n
        datos, rep_count = generar_instancia_en_memoria(generator, n, used_seed)
        cands, univ = extraer_candidatos(datos)
        tiempos = []
        sol_final = None
        costo_final = 0
        for _ in range(REPS):
            t0 = time.perf_counter()
            sol_final, costo_final = nucleo_voraz_ponderado(cands, univ)
            tiempos.append(time.perf_counter() - t0)
        t_med = median(tiempos)
        d_max = max(len(c["riesgos"]) for c in cands)
        resumen.append({
            "n": n,
            "M": len(cands),
            "r": len(univ),
            "d": d_max,
            "semilla": used_seed,
            "riesgos_agregados": rep_count,
            "conjuntos_elegidos": len(sol_final),
            "costo_voraz": costo_final,
            "tiempo_mediano_s": t_med,
            "tiempo_mediano_ms": round(t_med * 1000.0, 3),
            "ns_por_n2": round(t_med / (n ** 2) * 1e9, 2),
            "maquina": machine,
        })
        print(
            f"n={n:<4} M={len(cands):<4} r={len(univ):<4} |V|={len(sol_final):<4} "
            f"costo={costo_final:<5} tiempo={t_med*1000.0:8.2f} ms  "
            f"t/n^2={t_med/(n**2)*1e9:6.2f} ns  reparados={rep_count}"
        )

    # Exponente empírico punta a punta
    exp_emp = math.log(resumen[-1]["tiempo_mediano_s"] / resumen[0]["tiempo_mediano_s"]) / math.log(
        resumen[-1]["n"] / resumen[0]["n"]
    )
    print(f"\nExponente empírico (n={SIZES[0]} -> n={SIZES[-1]}): {exp_emp:.2f}")

    tiempos_csv = DATOS / "tiempos_variante1.csv"
    with tiempos_csv.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(resumen[0].keys()))
        writer.writeheader()
        writer.writerows(resumen)

    dibujar_graficas(resumen)
    print(f"CSV guardado en: {tiempos_csv}")
    print(f"CSV cota guardado en: {val_csv}")
    print("Gráficas guardadas en Informe/graficas/weighted_setcover_*.jpg")


if __name__ == "__main__":
    main()
