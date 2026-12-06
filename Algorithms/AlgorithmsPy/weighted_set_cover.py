import argparse
import csv
import json
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple

RAIZ_PROYECTO = Path(__file__).resolve().parents[2]
CARPETA_DATOS = RAIZ_PROYECTO / "Test_Data"
CARPETA_RESULTADOS = RAIZ_PROYECTO / "Results" / "ResultsPy" / "WeightedSetCover"


def verificar_factibilidad(
    candidatos: List[Dict[str, Any]], universo: Set[str]
) -> None:
    """Verifica en O(m * r) que la unión de candidatos cubra todo el universo."""
    alcanzables: Set[str] = set()
    for cand in candidatos:
        alcanzables |= cand["riesgos"]
    faltantes = universo - alcanzables
    if faltantes:
        raise ValueError(
            "Instancia infactible. Riesgos no cubribles: "
            f"{sorted(faltantes)}"
        )


def _construir_pasos_desde_ids(
    ids_seleccionados: List[str],
    candidatos_por_id: Dict[str, Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """Reconstruye el detalle paso a paso para una lista de IDs elegidos."""
    cubiertos: Set[str] = set()
    pasos: List[Dict[str, Any]] = []
    for cid in ids_seleccionados:
        cand = candidatos_por_id[cid]
        nuevos = sorted(cand["riesgos"] - cubiertos)
        cubiertos |= cand["riesgos"]
        costo_u = round(cand["costo"] / len(nuevos), 4) if nuevos else 0.0
        pasos.append({
            "candidato": cand["id_candidato"],
            "etapa": cand["etapa"],
            "modalidad": cand["modalidad"],
            "costo": cand["costo"],
            "nuevos_cubiertos": nuevos,
            "costo_unitario": costo_u,
        })
    return pasos


def cobertura_ponderada_voraz(
    candidatos: List[Dict[str, Any]], universo: Set[str]
) -> Tuple[List[Dict[str, Any]], int, Set[str]]:
    """Heurística voraz de Chvátal (1979): minimiza a_j / |S_j \\ C|."""
    cubiertos: Set[str] = set()
    seleccionados: List[Dict[str, Any]] = []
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
            raise ValueError(
                "Instancia infactible: el universo de riesgos no puede ser"
                " cubierto por completo."
            )

        nuevos_aportados = sorted(mejor_candidato["riesgos"] - cubiertos)
        cubiertos |= mejor_candidato["riesgos"]
        costo_total += mejor_candidato["costo"]

        seleccionados.append({
            "candidato": mejor_candidato["id_candidato"],
            "etapa": mejor_candidato["etapa"],
            "modalidad": mejor_candidato["modalidad"],
            "costo": mejor_candidato["costo"],
            "nuevos_cubiertos": nuevos_aportados,
            "costo_unitario": round(mejor_ratio, 4),
        })

    return seleccionados, costo_total, cubiertos


def cobertura_ponderada_exacta(
    candidatos: List[Dict[str, Any]],
    universo: Set[str],
    cota_inicial: Tuple[int, List[str]] = None,
) -> Tuple[List[Dict[str, Any]], int]:
    """Encuentra la cobertura ponderada de costo mínimo exacto a* mediante
    Ramificación y Poda (Branch & Bound). Diseñado para instancias pequeñas (n <= 25).
    """
    cands_ord = sorted(
        candidatos, key=lambda c: c["costo"] / max(1, len(c["riesgos"]))
    )
    m = len(cands_ord)

    sufijo_riesgos: List[Set[str]] = [set() for _ in range(m + 1)]
    for i in range(m - 1, -1, -1):
        sufijo_riesgos[i] = sufijo_riesgos[i + 1] | cands_ord[i]["riesgos"]

    if cota_inicial is not None:
        mejor_costo = float(cota_inicial[0])
        mejor_seleccion = list(cota_inicial[1])
    else:
        mejor_costo = float("inf")
        mejor_seleccion = []

    def backtrack(
        idx: int, cubiertos: Set[str], costo_actual: int, elegidos: List[str]
    ) -> None:
        nonlocal mejor_costo, mejor_seleccion

        if costo_actual >= mejor_costo:
            return

        if cubiertos == universo:
            mejor_costo = costo_actual
            mejor_seleccion = list(elegidos)
            return

        if idx == m:
            return

        if not universo.issubset(cubiertos | sufijo_riesgos[idx]):
            return

        cand = cands_ord[idx]
        if cand["riesgos"] - cubiertos:
            elegidos.append(cand["id_candidato"])
            backtrack(
                idx + 1,
                cubiertos | cand["riesgos"],
                costo_actual + cand["costo"],
                elegidos,
            )
            elegidos.pop()

        backtrack(idx + 1, cubiertos, costo_actual, elegidos)

    backtrack(0, set(), 0, [])
    if mejor_costo == float("inf"):
        raise ValueError(
            "No existe cobertura factible para el universo de riesgos."
        )

    candidatos_por_id = {c["id_candidato"]: c for c in candidatos}
    pasos = _construir_pasos_desde_ids(mejor_seleccion, candidatos_por_id)
    return pasos, int(mejor_costo)


def resolver_cobertura_ponderada(
    ruta_json: str,
    max_etapas_exacto: int = 25,
) -> Dict[str, Any]:
    """Ejecuta la heurística voraz y, si n <= max_etapas_exacto, también la solución exacta."""
    with open(ruta_json, "r", encoding="utf-8") as archivo:
        datos = json.load(archivo)

    universo: Set[str] = {cat["id"] for cat in datos["categorias_riesgo"]}
    etapas = datos["etapas"]
    n_etapas = len(etapas)

    candidatos: List[Dict[str, Any]] = []
    for etapa in etapas:
        variaciones = etapa.get("variaciones_auditoria") or []
        if variaciones:
            for var in variaciones:
                candidatos.append({
                    "id_candidato": f"{etapa['id']}_{var['id']}",
                    "etapa": etapa["id"],
                    "modalidad": var["id"],
                    "costo": var["costo"],
                    "riesgos": set(var["riesgos_cubiertos"]),
                })
        elif "costo_auditoria" in etapa:
            candidatos.append({
                "id_candidato": f"{etapa['id']}_completa",
                "etapa": etapa["id"],
                "modalidad": "completa",
                "costo": etapa["costo_auditoria"],
                "riesgos": set(
                    etapa.get("riesgos_cubiertos_auditoria_completa", [])
                ),
            })

    verificar_factibilidad(candidatos, universo)

    t0_v = time.perf_counter()
    sol_voraz, costo_voraz, cubiertos = cobertura_ponderada_voraz(
        candidatos, universo
    )
    tiempo_voraz = time.perf_counter() - t0_v

    sol_exacta = None
    costo_exacto = None
    tiempo_exacto = None
    nota_exacto = ""
    if max_etapas_exacto == 0 or n_etapas <= max_etapas_exacto:
        t0_e = time.perf_counter()
        sol_exacta, costo_exacto = cobertura_ponderada_exacta(
            candidatos,
            universo,
            cota_inicial=(costo_voraz, [p["candidato"] for p in sol_voraz]),
        )
        tiempo_exacto = time.perf_counter() - t0_e
    else:
        nota_exacto = (
            f"Omitido: para más de {max_etapas_exacto} etapas puede tardar"
            " bastante tiempo en comprobar"
        )

    d_max = max((len(c["riesgos"]) for c in candidatos), default=0)
    H_d = sum(1.0 / k for k in range(1, d_max + 1))

    return {
        "n_etapas": n_etapas,
        "m_candidatos": len(candidatos),
        "r_riesgos": len(universo),
        "d_max": d_max,
        "H_d": H_d,
        "cubiertos": cubiertos,
        "max_etapas_exacto": max_etapas_exacto,
        "nota_exacto": nota_exacto,
        "voraz": {
            "pasos": sol_voraz,
            "costo": costo_voraz,
            "tiempo_ms": tiempo_voraz * 1000.0,
        },
        "exacto": (
            {
                "pasos": sol_exacta,
                "costo": costo_exacto,
                "tiempo_ms": tiempo_exacto * 1000.0,
            }
            if sol_exacta is not None
            else None
        ),
    }


def guardar_csv(resultado: Dict[str, Any], ruta_csv: Path) -> None:
    """Persiste la solución voraz y la exacta (o su aviso si se omitió) en CSV."""
    columnas = [
        "metodo",
        "orden_seleccion",
        "id_candidato",
        "etapa",
        "modalidad",
        "costo",
        "costo_unitario",
        "nuevos_riesgos_cubiertos",
        "cantidad_nuevos_riesgos",
        "costo_acumulado",
        "costo_total_metodo",
        "tiempo_ms",
        "observacion",
    ]
    with open(ruta_csv, mode="w", newline="", encoding="utf-8") as archivo:
        writer = csv.DictWriter(archivo, fieldnames=columnas)
        writer.writeheader()

        for nombre_metodo in ("voraz", "exacto"):
            bloque = resultado[nombre_metodo]
            if bloque is None:
                if nombre_metodo == "exacto" and resultado["nota_exacto"]:
                    writer.writerow({
                        "metodo": "exacto",
                        "orden_seleccion": "",
                        "id_candidato": "",
                        "etapa": "",
                        "modalidad": "",
                        "costo": "",
                        "costo_unitario": "",
                        "nuevos_riesgos_cubiertos": "",
                        "cantidad_nuevos_riesgos": "",
                        "costo_acumulado": "",
                        "costo_total_metodo": "",
                        "tiempo_ms": "",
                        "observacion": resultado["nota_exacto"],
                    })
                continue
            acumulado = 0
            for idx, paso in enumerate(bloque["pasos"], 1):
                acumulado += paso["costo"]
                writer.writerow({
                    "metodo": nombre_metodo,
                    "orden_seleccion": idx,
                    "id_candidato": paso["candidato"],
                    "etapa": paso["etapa"],
                    "modalidad": paso["modalidad"],
                    "costo": paso["costo"],
                    "costo_unitario": paso["costo_unitario"],
                    "nuevos_riesgos_cubiertos": ";".join(
                        paso["nuevos_cubiertos"]
                    ),
                    "cantidad_nuevos_riesgos": len(paso["nuevos_cubiertos"]),
                    "costo_acumulado": acumulado,
                    "costo_total_metodo": bloque["costo"],
                    "tiempo_ms": f"{bloque['tiempo_ms']:.3f}",
                    "observacion": "",
                })


def resolver_ruta_entrada(nombre_archivo: str) -> Path:
    """Acepta una ruta directa o un nombre de archivo ubicado en Test_Data."""
    ruta = Path(nombre_archivo)
    if ruta.is_file():
        return ruta
    candidato = CARPETA_DATOS / ruta.name
    if candidato.is_file():
        return candidato
    raise FileNotFoundError(
        f"No se encontró el archivo de prueba: {nombre_archivo}"
    )


def parsear_argumentos() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Cobertura de Conjuntos Ponderada (voraz de Chvátal)."
    )
    parser.add_argument(
        "archivo",
        nargs="?",
        help="Nombre del JSON en Test_Data o ruta al archivo. Si se omite,"
        " se solicita de forma interactiva.",
    )
    parser.add_argument(
        "-o",
        "--salida",
        help="Ruta opcional del CSV de salida. Por defecto se guarda en"
        " Results/ResultsPy/WeightedSetCover/.",
    )
    parser.add_argument(
        "--max-exacto",
        type=int,
        default=25,
        help="Máximo de etapas n permitidas para el solver exacto (0 para sin"
        " límite). Por defecto: 25.",
    )
    return parser.parse_args()


def main() -> None:
    args = parsear_argumentos()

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
        resultado = resolver_cobertura_ponderada(
            str(ruta_json), args.max_exacto
        )
    except (FileNotFoundError, ValueError) as error:
        print(f"Error: {error}")
        sys.exit(1)

    m = resultado["m_candidatos"]
    r = resultado["r_riesgos"]
    voraz = resultado["voraz"]
    exacto = resultado["exacto"]

    if args.salida:
        ruta_csv = Path(args.salida)
        ruta_csv.parent.mkdir(parents=True, exist_ok=True)
    else:
        CARPETA_RESULTADOS.mkdir(parents=True, exist_ok=True)
        fecha = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        ruta_csv = (
            CARPETA_RESULTADOS
            / f"resultados_weighted_setcover_M{m}_{fecha}.csv"
        )
    guardar_csv(resultado, ruta_csv)

    print("\n" + "=" * 65)
    print("   RESULTADOS DE COBERTURA PONDERADA (WEIGHTED SET COVER)")
    print("=" * 65)
    print(f"• Archivo de entrada           : {ruta_json.name}")
    print(f"• Etapas (n) / Candidatos (m)  : {resultado['n_etapas']} / {m}")
    print(f"• Categorías de riesgo (r)     : {r}")
    print(f"• Riesgos cubiertos            : {len(resultado['cubiertos'])}/{r}")
    print(f"• Conjuntos seleccionados (V)  : {len(voraz['pasos'])}")
    print(f"• Costo Total (Voraz)          : {voraz['costo']}")
    print(f"• Tiempo Voraz                 : {voraz['tiempo_ms']:.3f} ms")
    print("-" * 65)
    for idx, paso in enumerate(voraz["pasos"], 1):
        print(
            f"  {idx:>3}. {paso['candidato']:<18} costo={paso['costo']:<3}"
            f" c/u={paso['costo_unitario']:<7} nuevos={paso['nuevos_cubiertos']}"
        )

    if exacto is not None:
        ratio = (
            voraz["costo"] / exacto["costo"] if exacto["costo"] > 0 else 1.0
        )
        print("-" * 65)
        print(f"• Conjuntos seleccionados (OPT): {len(exacto['pasos'])}")
        print(f"• Costo Total (Exacto B&B)     : {exacto['costo']}")
        print(f"• Tiempo Exacto (B&B)          : {exacto['tiempo_ms']:.3f} ms")
        print(
            f"• Ratio (Voraz/Exacto)         : {ratio:.4f} <= H({resultado['d_max']}) = {resultado['H_d']:.4f}"
            f" ({ratio <= resultado['H_d']})"
        )
        for idx, paso in enumerate(exacto["pasos"], 1):
            print(
                f"  {idx:>3}. {paso['candidato']:<18} costo={paso['costo']:<3}"
                f" c/u={paso['costo_unitario']:<7} nuevos={paso['nuevos_cubiertos']}"
            )
    elif resultado["nota_exacto"]:
        print("-" * 65)
        print(f"• Exacto (B&B)                 : {resultado['nota_exacto']}")

    print("-" * 65)
    print(f"• Persistencia en CSV          : {ruta_csv}")
    print("=" * 65)


if __name__ == "__main__":
    main()
