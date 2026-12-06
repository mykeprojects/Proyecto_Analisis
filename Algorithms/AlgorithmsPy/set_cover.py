import argparse
import csv
import json
import sys
import time
from datetime import datetime
from itertools import combinations
from pathlib import Path


def verificar_factibilidad(etapas: list, categorias_riesgo: list) -> tuple:
    """Verifica en O(n * r) si la unión de todas las interacciones cubre las r categorías."""
    universo_requerido = set(r["id"] for r in categorias_riesgo)
    universo_cubierto = set()

    for e in etapas:
        universo_cubierto.update(
            e.get("riesgos_cubiertos_auditoria_completa", [])
        )

    es_factible = universo_requerido.issubset(universo_cubierto)
    return es_factible, universo_requerido, universo_cubierto


def cobertura_voraz_set_cover(etapas: list, universo_riesgos: set) -> list:
    """Algoritmo Voraz para Cobertura de Conjuntos (Set Cover).

    Complejidad: O(n * r * min(n, r)).
    """
    pendientes = set(universo_riesgos)
    seleccionadas = []
    candidatas = [
        {
            "id": e["id"],
            "riesgos": set(e.get("riesgos_cubiertos_auditoria_completa", [])),
        }
        for e in etapas
    ]

    while pendientes:
        mejor_etapa = None
        mejor_cobertura = set()

        for c in candidatas:
            cobertura_nueva = c["riesgos"] & pendientes
            if len(cobertura_nueva) > len(mejor_cobertura):
                mejor_cobertura = cobertura_nueva
                mejor_etapa = c

        if not mejor_etapa or len(mejor_cobertura) == 0:
            break

        seleccionadas.append({
            "id": mejor_etapa["id"],
            "cobertura_nueva": list(mejor_cobertura),
            "total_cubiertos_etapa": len(mejor_etapa["riesgos"]),
        })
        pendientes -= mejor_cobertura

    return seleccionadas


def cobertura_optima_fuerza_bruta(
    etapas: list, universo_riesgos: set
) -> list:
    """Calcula la solución óptima exacta mediante fuerza bruta / combinación mínima.

    Diseñado para validación empírica en instancias pequeñas (n <= 25).
    """
    if not universo_riesgos:
        return []

    n = len(etapas)
    cand_ids = [e["id"] for e in etapas]
    cand_sets = [
        set(e.get("riesgos_cubiertos_auditoria_completa", [])) for e in etapas
    ]

    for k in range(1, n + 1):
        for combo in combinations(range(n), k):
            union_set = set()
            for idx in combo:
                union_set.update(cand_sets[idx])
            if universo_riesgos.issubset(union_set):
                return [cand_ids[idx] for idx in combo]
    return []


def ejecutar_auditoria(ruta_json: str, ruta_csv: str = None):
    with open(ruta_json, "r", encoding="utf-8") as f:
        data = json.load(f)

    etapas = data["etapas"]
    categorias = data["categorias_riesgo"]
    n = len(etapas)
    r = len(categorias)

    # 1. Verificación de Factibilidad O(n * r)
    factible, universo_req, universo_cub = verificar_factibilidad(
        etapas, categorias
    )
    print(
        f"2. Verificación de Factibilidad O(n·r):"
        f" {'FACTIBLE' if factible else 'INFACTIBLE'}"
    )
    print(f"   • Categorías requeridas (r) : {r}")
    print(f"   • Categorías alcanzables   : {len(universo_cub)}")

    if not factible:
        faltantes = universo_req - universo_cub
        print(
            f"ERROR: La instancia es INFACTIBLE. Riesgos no cubiertos:"
            f" {faltantes}"
        )
        sys.exit(1)

    # 2. Ejecución Voraz
    t0 = time.perf_counter()
    sol_voraz = cobertura_voraz_set_cover(etapas, universo_req)
    tiempo_setcover = time.perf_counter() - t0

    ids_voraz = [s["id"] for s in sol_voraz]
    d_max = max(
        len(e.get("riesgos_cubiertos_auditoria_completa", [])) for e in etapas
    )
    H_d = sum(1.0 / i for i in range(1, d_max + 1))
    H_r = sum(1.0 / i for i in range(1, r + 1))

    # 3. Validación empírica con óptimo exacto (Solo si n <= 25)
    sol_optima = []
    tiempo_fb = None
    ratio = None
    if n <= 25:
        t0_fb = time.perf_counter()
        sol_optima = cobertura_optima_fuerza_bruta(etapas, universo_req)
        tiempo_fb = time.perf_counter() - t0_fb
        ratio = len(ids_voraz) / len(sol_optima) if sol_optima else 1.0

    fecha_ejecucion = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    carpeta_resultados = (
        Path(__file__).resolve().parents[2]
        / "Results"
        / "ResultsPy"
        / "SetCover"
    )
    carpeta_resultados.mkdir(parents=True, exist_ok=True)
    if ruta_csv is None:
        ruta_csv = str(
            carpeta_resultados
            / f"resultados_setcover_N{n}_{fecha_ejecucion}.csv"
        )

    # 4. Guardar resultados a CSV
    riesgos_por_id = {
        e["id"]: set(e.get("riesgos_cubiertos_auditoria_completa", []))
        for e in etapas
    }
    columnas = [
        "metodo",
        "orden_seleccion",
        "id_interaccion",
        "nuevos_riesgos_cubiertos",
        "cantidad_nuevos_riesgos",
        "tamano_cobertura",
        "tiempo_ms",
    ]
    with open(ruta_csv, mode="w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=columnas)
        writer.writeheader()
        for idx, paso in enumerate(sol_voraz, 1):
            nuevos = sorted(paso["cobertura_nueva"])
            writer.writerow({
                "metodo": "voraz",
                "orden_seleccion": idx,
                "id_interaccion": paso["id"],
                "nuevos_riesgos_cubiertos": ";".join(nuevos),
                "cantidad_nuevos_riesgos": len(nuevos),
                "tamano_cobertura": len(ids_voraz),
                "tiempo_ms": f"{tiempo_setcover * 1000:.3f}",
            })
        if n <= 25 and sol_optima:
            pendientes_fb = set(universo_req)
            for idx, id_etapa in enumerate(sol_optima, 1):
                nuevos_fb = sorted(riesgos_por_id[id_etapa] & pendientes_fb)
                pendientes_fb -= riesgos_por_id[id_etapa]
                writer.writerow({
                    "metodo": "fuerza_bruta",
                    "orden_seleccion": idx,
                    "id_interaccion": id_etapa,
                    "nuevos_riesgos_cubiertos": ";".join(nuevos_fb),
                    "cantidad_nuevos_riesgos": len(nuevos_fb),
                    "tamano_cobertura": len(sol_optima),
                    "tiempo_ms": f"{tiempo_fb * 1000:.3f}",
                })

    # 5. Salida por Consola
    print("\n" + "=" * 65)
    print("      RESULTADOS DE COBERTURA MÍNIMA DE AUDITORÍA (SET COVER)")
    print("=" * 65)
    print(f"• Interacciones evaluadas (n)  : {n}")
    print(f"• Categorías de riesgo (r)     : {r}")
    print(f"• Máximo coberturas por nodo (d): {d_max}")
    print(
        f"• Tamaño Cobertura Voraz       : {len(ids_voraz)} interacciones"
        f" -> {ids_voraz}"
    )

    if n <= 25 and sol_optima:
        print(
            f"• Tamaño Cobertura Óptima (FB) : {len(sol_optima)} interacciones"
            f" -> {sol_optima}"
        )
        print(f"• Tiempo Fuerza Bruta (Exacto) : {tiempo_fb * 1000:.3f} ms")
        print(f"• Ratio de Aproximación (|V|/|OPT|): {ratio:.4f}")

    print("-" * 65)
    print("VERIFICACIÓN TEOREMA 4.3.1 (COTA DE JOHNSON / CHVÁTAL):")
    print(f"  - Cota armónica H(d)         = {H_d:.4f}")
    print(f"  - Cota armónica global H(r)  = {H_r:.4f}")
    if ratio is not None:
        print(f"  - ¿Cumple ratio <= H(d)?     = {ratio <= H_d} ({ratio:.4f} <= {H_d:.4f})")
    print(f"• Tiempo de ejecución Voraz    : {tiempo_setcover * 1000:.3f} ms")
    print(f"• Persistencia en CSV          : {ruta_csv}")
    print("=" * 65)


def resolver_ruta_entrada(nombre_archivo: str) -> Path:
    """Acepta una ruta directa o un nombre de archivo ubicado en Test_Data."""
    ruta = Path(nombre_archivo)
    if ruta.is_file():
        return ruta
    candidato = Path(__file__).resolve().parents[2] / "Test_Data" / ruta.name
    if candidato.is_file():
        return candidato
    raise FileNotFoundError(
        f"No se encontró el archivo de prueba: {nombre_archivo}"
    )


def parsear_argumentos() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Cobertura de Conjuntos (Set Cover) voraz."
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
        " Results/ResultsPy/SetCover/.",
    )
    return parser.parse_args()


if __name__ == "__main__":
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
        archivo_input = resolver_ruta_entrada(nombre_archivo)
    except FileNotFoundError as error:
        print(f"Error: {error}")
        sys.exit(1)

    if args.salida:
        Path(args.salida).parent.mkdir(parents=True, exist_ok=True)
    ejecutar_auditoria(str(archivo_input), args.salida)