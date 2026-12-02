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


def resolver_cobertura_ponderada(
    ruta_json: str,
) -> Tuple[List[Dict[str, Any]], int, Set[str], int, int]:
    """Resuelve el problema de Cobertura de Conjuntos Ponderada mediante la
    heurística voraz de Chvátal (1979): selecciona en cada paso el conjunto
    que minimiza el costo por elemento nuevo cubierto: a_j / |S_j \\ C|.

    Cada candidato es un par (etapa, modalidad de auditoría) con su costo.
    Retorna (pasos seleccionados, costo total, riesgos cubiertos,
    número de candidatos, tamaño del universo).
    """
    with open(ruta_json, "r", encoding="utf-8") as archivo:
        datos = json.load(archivo)

    # 1. Universo U: todas las categorías de riesgo
    universo: Set[str] = {cat["id"] for cat in datos["categorias_riesgo"]}

    # 2. Familia de subconjuntos ponderados (etapa + modalidad)
    candidatos: List[Dict[str, Any]] = []
    for etapa in datos["etapas"]:
        for var in etapa.get("variaciones_auditoria", []):
            candidatos.append({
                "id_candidato": f"{etapa['id']}_{var['id']}",
                "etapa": etapa["id"],
                "modalidad": var["id"],
                "costo": var["costo"],
                "riesgos": set(var["riesgos_cubiertos"]),
            })

    # Verificación de factibilidad O(m * r)
    alcanzables: Set[str] = set()
    for cand in candidatos:
        alcanzables |= cand["riesgos"]
    faltantes = universo - alcanzables
    if faltantes:
        raise ValueError(
            "Instancia infactible. Riesgos no cubribles: "
            f"{sorted(faltantes)}"
        )

    cubiertos: Set[str] = set()
    seleccionados: List[Dict[str, Any]] = []
    costo_total = 0

    # 3. Ciclo voraz
    while cubiertos != universo:
        mejor_candidato = None
        mejor_ratio = float("inf")

        for cand in candidatos:
            cantidad_nuevos = len(cand["riesgos"] - cubiertos)
            if cantidad_nuevos > 0:
                # Criterio voraz ponderado: costo marginal por categoría nueva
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

    return seleccionados, costo_total, cubiertos, len(candidatos), len(universo)


def guardar_csv(
    seleccionados: List[Dict[str, Any]], ruta_csv: Path
) -> None:
    """Persiste la solución encontrada (paso a paso) en formato CSV."""
    columnas = [
        "orden_seleccion",
        "id_candidato",
        "etapa",
        "modalidad",
        "costo",
        "costo_unitario",
        "nuevos_riesgos_cubiertos",
        "cantidad_nuevos_riesgos",
        "costo_acumulado",
    ]
    acumulado = 0
    with open(ruta_csv, mode="w", newline="", encoding="utf-8") as archivo:
        writer = csv.DictWriter(archivo, fieldnames=columnas)
        writer.writeheader()
        for idx, paso in enumerate(seleccionados, 1):
            acumulado += paso["costo"]
            writer.writerow({
                "orden_seleccion": idx,
                "id_candidato": paso["candidato"],
                "etapa": paso["etapa"],
                "modalidad": paso["modalidad"],
                "costo": paso["costo"],
                "costo_unitario": paso["costo_unitario"],
                "nuevos_riesgos_cubiertos": ";".join(paso["nuevos_cubiertos"]),
                "cantidad_nuevos_riesgos": len(paso["nuevos_cubiertos"]),
                "costo_acumulado": acumulado,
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
        t0 = time.perf_counter()
        solucion, costo, cubiertos, m, r = resolver_cobertura_ponderada(
            str(ruta_json)
        )
        tiempo = time.perf_counter() - t0
    except (FileNotFoundError, ValueError) as error:
        print(f"Error: {error}")
        sys.exit(1)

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
    guardar_csv(solucion, ruta_csv)

    print("\n" + "=" * 65)
    print("   RESULTADOS DE COBERTURA PONDERADA (WEIGHTED SET COVER)")
    print("=" * 65)
    print(f"• Archivo de entrada           : {ruta_json.name}")
    print(f"• Candidatos evaluados (m)     : {m}")
    print(f"• Categorías de riesgo (r)     : {r}")
    print(f"• Riesgos cubiertos            : {len(cubiertos)}/{r}")
    print(f"• Conjuntos seleccionados      : {len(solucion)}")
    print(f"• Costo Total (Voraz)          : {costo}")
    print("-" * 65)
    for idx, paso in enumerate(solucion, 1):
        print(
            f"  {idx:>3}. {paso['candidato']:<18} costo={paso['costo']:<3}"
            f" c/u={paso['costo_unitario']:<7} nuevos={paso['nuevos_cubiertos']}"
        )
    print("-" * 65)
    print(f"• Tiempo de ejecución          : {tiempo * 1000:.3f} ms")
    print(f"• Persistencia en CSV          : {ruta_csv}")
    print("=" * 65)


if __name__ == "__main__":
    main()
