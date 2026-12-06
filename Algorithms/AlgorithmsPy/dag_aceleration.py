import argparse
from collections import deque
import csv
from datetime import datetime
from itertools import product
import json
from pathlib import Path
import sys
import time
from typing import Any, Dict, List, Optional, Tuple

RAIZ_PROYECTO = Path(__file__).resolve().parents[2]
CARPETA_DATOS = RAIZ_PROYECTO / "Test_Data"
CARPETA_RESULTADOS = RAIZ_PROYECTO / "Results" / "ResultsPy" / "DagAceleracion"


def construir_dag_y_orden_topologico(
    etapas: List[Dict[str, Any]], flujo: List[Dict[str, str]]
) -> Tuple[
    List[str],
    Dict[str, int],
    List[List[int]],
    List[List[int]],
    List[int],
]:
  """Construye las listas de predecesores/sucesores y calcula un orden topológico en O(n + m)."""
  n = len(etapas)
  ids = [etapa["id"] for etapa in etapas]
  idx_map = {nid: i for i, nid in enumerate(ids)}

  preds: List[List[int]] = [[] for _ in range(n)]
  succs: List[List[int]] = [[] for _ in range(n)]
  in_deg = [0] * n

  for arista in flujo:
    u_id = arista["origen"]
    v_id = arista["destino"]
    if u_id not in idx_map or v_id not in idx_map:
      raise ValueError(f"Arista con nodo desconocido: {u_id} -> {v_id}")
    u = idx_map[u_id]
    v = idx_map[v_id]
    preds[v].append(u)
    succs[u].append(v)
    in_deg[v] += 1

  cola = deque(i for i in range(n) if in_deg[i] == 0)
  topo: List[int] = []

  while cola:
    u = cola.popleft()
    topo.append(u)
    for v in succs[u]:
      in_deg[v] -= 1
      if in_deg[v] == 0:
        cola.append(v)

  if len(topo) != n:
    raise ValueError(
        "El grafo contiene un ciclo; no es un Grafo Acíclico Dirigido (DAG)."
    )

  return ids, idx_map, preds, succs, topo


def ruta_mas_larga_dag(
    etapas: List[Dict[str, Any]],
    ids: List[str],
    preds: List[List[int]],
    topo: List[int],
    acelerados: List[int],
) -> Tuple[int, List[str]]:
  """DP sobre orden topológico en O(n + m): retorna (duracion_total, ruta_critica)."""
  n = len(etapas)
  dist = [0] * n
  parent = [-1] * n

  for u in topo:
    etapa = etapas[u]
    dur_ef = etapa["duracion_normal"] - (
        etapa["reduccion_tiempo_si_acelera"] if acelerados[u] else 0
    )
    mejor_prev = 0
    mejor_p = -1
    for p in preds[u]:
      if dist[p] > mejor_prev:
        mejor_prev = dist[p]
        mejor_p = p
    dist[u] = mejor_prev + dur_ef
    parent[u] = mejor_p

  nodo_fin = max(range(n), key=lambda i: dist[i])
  camino_idx: List[int] = []
  actual = nodo_fin
  while actual != -1:
    camino_idx.append(actual)
    actual = parent[actual]
  camino_idx.reverse()

  return dist[nodo_fin], [ids[i] for i in camino_idx]


def enumeracion_exacta_subconjuntos(
    etapas: List[Dict[str, Any]],
    ids: List[str],
    preds: List[List[int]],
    topo: List[int],
    presupuesto: int,
) -> Dict[str, Any]:
  """Solución exacta por enumeración de 2^n subconjuntos en O(2^n * (n + m))."""
  n = len(etapas)
  t_inicio = time.perf_counter()

  mejor_duracion = float("inf")
  mejor_costo = 0
  mejor_mascara: Optional[Tuple[int, ...]] = None
  mejor_ruta: List[str] = []

  costos = [e["costo_aceleracion"] for e in etapas]

  for mascara in product([0, 1], repeat=n):
    costo_total = sum(costos[i] for i in range(n) if mascara[i])
    if costo_total <= presupuesto:
      duracion, ruta = ruta_mas_larga_dag(etapas, ids, preds, topo, list(mascara))
      if duracion < mejor_duracion or (
          duracion == mejor_duracion and costo_total < mejor_costo
      ):
        mejor_duracion = duracion
        mejor_costo = costo_total
        mejor_mascara = mascara
        mejor_ruta = ruta

  t_fin = time.perf_counter()
  etapas_aceleradas = (
      [ids[i] for i in range(n) if mejor_mascara[i]] if mejor_mascara else []
  )

  return {
      "duracion_minima": mejor_duracion,
      "costo_usado": mejor_costo,
      "etapas_aceleradas": etapas_aceleradas,
      "ruta_critica": mejor_ruta,
      "tiempo_ms": (t_fin - t_inicio) * 1000.0,
  }


def heuristica_ruta_critica(
    etapas: List[Dict[str, Any]],
    ids: List[str],
    idx_map: Dict[str, int],
    preds: List[List[int]],
    topo: List[int],
    presupuesto: int,
) -> Dict[str, Any]:
  """Heurística iterativa en O(n * (n + m)): en cada paso recalcula ruta crítica

  y acelera entre las etapas críticas factibles la de mejor razón d_i / c_i.
  """
  n = len(etapas)
  t_inicio = time.perf_counter()

  acelerados = [0] * n
  presupuesto_restante = presupuesto
  historial_pasos: List[str] = []

  while True:
    _, ruta_critica = ruta_mas_larga_dag(etapas, ids, preds, topo, acelerados)

    candidatos = []
    for nid in ruta_critica:
      i = idx_map[nid]
      costo_i = etapas[i]["costo_aceleracion"]
      red_i = etapas[i]["reduccion_tiempo_si_acelera"]
      if not acelerados[i] and costo_i <= presupuesto_restante:
        ratio = red_i / costo_i
        # Prioridad: mayor ratio d_i/c_i, luego mayor reducción, luego menor costo
        candidatos.append((ratio, red_i, -costo_i, i))

    if not candidatos:
      break

    mejor_candidato = max(candidatos)
    _, red_sel, neg_costo_sel, idx_sel = mejor_candidato
    costo_sel = -neg_costo_sel

    acelerados[idx_sel] = 1
    presupuesto_restante -= costo_sel
    historial_pasos.append(
        f"{ids[idx_sel]} (costo={costo_sel}, red={red_sel},"
        f" ratio={red_sel/costo_sel:.2f})"
    )

  duracion_final, ruta_final = ruta_mas_larga_dag(
      etapas, ids, preds, topo, acelerados
  )
  t_fin = time.perf_counter()

  return {
      "duracion_final": duracion_final,
      "costo_usado": presupuesto - presupuesto_restante,
      "presupuesto_restante": presupuesto_restante,
      "etapas_aceleradas": [ids[i] for i in range(n) if acelerados[i]],
      "pasos": historial_pasos,
      "ruta_critica": ruta_final,
      "tiempo_ms": (t_fin - t_inicio) * 1000.0,
  }


def construir_contraejemplo_no_optimo() -> Dict[str, Any]:
  """Retorna una instancia DAG mínima (n=3, m=1, B=4) donde la heurística no es óptima.

  - Ruta 1: E01 (dur=10, c=2, d=3, d/c=1.50) -> E02 (dur=10, c=4, d=5, d/c=1.25)
  - Ruta 2 (en paralelo): E03 (dur=16, c=2, d=1, d/c=0.50)
  Heurística elige E01 (mejor razón en ruta crítica) y agota B=2 -> dur=17.
  Exacto elige E02 (c=4) -> Ruta 1=15, Ruta 2=16 -> dur=16 < 17.
  """
  return {
      "parametros": {"presupuesto_aceleracion_B": 4},
      "etapas": [
          {
              "id": "E01",
              "duracion_normal": 10,
              "costo_aceleracion": 2,
              "reduccion_tiempo_si_acelera": 3,
          },
          {
              "id": "E02",
              "duracion_normal": 10,
              "costo_aceleracion": 4,
              "reduccion_tiempo_si_acelera": 5,
          },
          {
              "id": "E03",
              "duracion_normal": 16,
              "costo_aceleracion": 2,
              "reduccion_tiempo_si_acelera": 1,
          },
      ],
      "flujo": [{"origen": "E01", "destino": "E02"}],
  }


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


def guardar_csv(
    ruta_csv: Path,
    n: int,
    m: int,
    presupuesto: int,
    dur_base: int,
    ruta_base: List[str],
    res_exacto: Optional[Dict[str, Any]],
    res_heuristica: Dict[str, Any],
) -> None:
  """Exporta al CSV la comparación entre estado base, solución exacta y heurística."""
  columnas = [
      "metodo",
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
      "detalle_pasos",
  ]
  filas = [
      {
          "metodo": "base",
          "n_etapas": n,
          "m_aristas": m,
          "presupuesto_B": presupuesto,
          "duracion_final": dur_base,
          "reduccion_lograda": 0,
          "costo_usado": 0,
          "etapas_aceleradas": "",
          "ruta_critica_final": "->".join(ruta_base),
          "tiempo_ms": "0.0000",
          "brecha_vs_exacto": "",
          "es_optima": "",
          "detalle_pasos": "",
      }
  ]

  dur_opt = res_exacto["duracion_minima"] if res_exacto else None
  if res_exacto is not None:
    filas.append({
        "metodo": "exacto",
        "n_etapas": n,
        "m_aristas": m,
        "presupuesto_B": presupuesto,
        "duracion_final": dur_opt,
        "reduccion_lograda": dur_base - dur_opt,
        "costo_usado": res_exacto["costo_usado"],
        "etapas_aceleradas": ";".join(res_exacto["etapas_aceleradas"]),
        "ruta_critica_final": "->".join(res_exacto["ruta_critica"]),
        "tiempo_ms": f"{res_exacto['tiempo_ms']:.4f}",
        "brecha_vs_exacto": 0,
        "es_optima": True,
        "detalle_pasos": "",
    })

  dur_h = res_heuristica["duracion_final"]
  brecha = (dur_h - dur_opt) if dur_opt is not None else ""
  es_opt = (dur_h == dur_opt) if dur_opt is not None else ""
  filas.append({
      "metodo": "heuristica",
      "n_etapas": n,
      "m_aristas": m,
      "presupuesto_B": presupuesto,
      "duracion_final": dur_h,
      "reduccion_lograda": dur_base - dur_h,
      "costo_usado": res_heuristica["costo_usado"],
      "etapas_aceleradas": ";".join(res_heuristica["etapas_aceleradas"]),
      "ruta_critica_final": "->".join(res_heuristica["ruta_critica"]),
      "tiempo_ms": f"{res_heuristica['tiempo_ms']:.4f}",
      "brecha_vs_exacto": brecha,
      "es_optima": es_opt,
      "detalle_pasos": "; ".join(res_heuristica["pasos"]),
  })

  with open(ruta_csv, mode="w", newline="", encoding="utf-8") as archivo:
    writer = csv.DictWriter(archivo, fieldnames=columnas)
    writer.writeheader()
    writer.writerows(filas)


def ejecutar_analisis(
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

  ids, idx_map, preds, _, topo = construir_dag_y_orden_topologico(etapas, flujo)
  dur_base, ruta_base = ruta_mas_larga_dag(
      etapas, ids, preds, topo, [0] * n
  )

  res_exacto: Optional[Dict[str, Any]] = None
  if max_exacto == 0 or n <= max_exacto:
    res_exacto = enumeracion_exacta_subconjuntos(
        etapas, ids, preds, topo, presupuesto
    )

  res_heuristica = heuristica_ruta_critica(
      etapas, ids, idx_map, preds, topo, presupuesto
  )

  if ruta_csv_salida:
    ruta_csv = Path(ruta_csv_salida)
    ruta_csv.parent.mkdir(parents=True, exist_ok=True)
  else:
    CARPETA_RESULTADOS.mkdir(parents=True, exist_ok=True)
    fecha = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    ruta_csv = (
        CARPETA_RESULTADOS / f"resultados_dag_aceleracion_N{n}_{fecha}.csv"
    )

  guardar_csv(
      ruta_csv, n, m, presupuesto, dur_base, ruta_base, res_exacto, res_heuristica
  )

  print(f"=== Archivo: {nombre_origen} | n={n}, m={m} | Presupuesto B: {presupuesto} ===")
  print(
      f"Duración base (sin acelerar): {dur_base} | Ruta crítica:"
      f" {' -> '.join(ruta_base)}\n"
  )

  print("--- 1. Enumeración Exacta de Subconjuntos O(2^n * (n + m)) ---")
  if res_exacto is not None:
    print(f"Duración mínima:   {res_exacto['duracion_minima']}")
    print(f"Costo usado:       {res_exacto['costo_usado']}/{presupuesto}")
    print(f"Etapas aceleradas: {res_exacto['etapas_aceleradas']}")
    print(f"Ruta crítica final:{' -> '.join(res_exacto['ruta_critica'])}")
    print(f"Tiempo de cómputo: {res_exacto['tiempo_ms']:.4f} ms\n")
  else:
    print(
        f"Omitida (n={n} > max_exacto={max_exacto}; use --max-exacto 0 para"
        " forzar).\n"
    )

  print("--- 2. Heurística Iterativa sobre Ruta Crítica O(n * (n + m)) ---")
  print(f"Duración final:    {res_heuristica['duracion_final']}")
  print(f"Costo usado:       {res_heuristica['costo_usado']}/{presupuesto}")
  print(f"Etapas aceleradas: {res_heuristica['etapas_aceleradas']}")
  print(f"Selección paso a:  {res_heuristica['pasos']}")
  print(f"Ruta crítica final:{' -> '.join(res_heuristica['ruta_critica'])}")
  print(f"Tiempo de cómputo: {res_heuristica['tiempo_ms']:.4f} ms")

  if res_exacto is not None:
    brecha = res_heuristica["duracion_final"] - res_exacto["duracion_minima"]
    print("\n--- 3. Comparación Experimental ---")
    print(f"Óptima (heurística == exacta): {brecha == 0}")
    print(f"Brecha de duración:            +{brecha}")
  print(f"Persistencia en CSV:           {ruta_csv}")


def main() -> None:
  parser = argparse.ArgumentParser(
      description=(
          "Resuelve aceleración en DAG con Enumeración Exacta y Heurística de"
          " Ruta Crítica."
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
          "Máximo de etapas n para ejecutar enumeración exacta (0 para sin"
          " límite). Por defecto: 22."
      ),
  )
  parser.add_argument(
      "-o",
      "--salida",
      help=(
          "Ruta opcional del CSV de salida. Por defecto se guarda en"
          " Results/ResultsPy/DagAceleracion/."
      ),
  )
  parser.add_argument(
      "--contraejemplo",
      action="store_true",
      help="Ejecuta la instancia mínima donde la heurística no es óptima.",
  )
  args = parser.parse_args()

  if args.contraejemplo:
    ejecutar_analisis(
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
    ejecutar_analisis(
        datos, ruta_json.name, args.presupuesto, args.max_exacto, args.salida
    )
  except (FileNotFoundError, ValueError) as error:
    print(f"Error: {error}")
    sys.exit(1)


if __name__ == "__main__":
  main()