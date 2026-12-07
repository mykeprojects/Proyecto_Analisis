import argparse
from collections import deque
import csv
from datetime import datetime
from fractions import Fraction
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
    succs: Optional[List[List[int]]] = None,
) -> Tuple[int, List[str]]:
  """DP en orden topológico inverso en O(n + m): retorna (duracion_total, ruta_critica).

  Cuando existen múltiples rutas críticas de igual duración máxima, devuelve
  la ruta lexicográficamente menor según el orden de los índices de las etapas.
  """
  n = len(etapas)
  if n == 0:
    return 0, []

  if succs is None:
    succs = [[] for _ in range(n)]
    for v in range(n):
      for u in preds[v]:
        succs[u].append(v)

  dist_desde = [0] * n
  siguiente = [-1] * n

  for u in reversed(topo):
    etapa = etapas[u]
    dur_ef = etapa["duracion_normal"] - (
        etapa["reduccion_tiempo_si_acelera"] if acelerados[u] else 0
    )
    mejor_sig_dist = 0
    mejor_sig = -1
    for v in succs[u]:
      dv = dist_desde[v]
      if dv > mejor_sig_dist or (
          dv == mejor_sig_dist
          and dv > 0
          and (mejor_sig == -1 or v < mejor_sig)
      ):
        mejor_sig_dist = dv
        mejor_sig = v
    dist_desde[u] = dur_ef + mejor_sig_dist
    siguiente[u] = mejor_sig

  max_dist = max(dist_desde)
  nodo_ini = min(i for i in range(n) if dist_desde[i] == max_dist)

  camino_idx: List[int] = []
  actual = nodo_ini
  while actual != -1:
    camino_idx.append(actual)
    actual = siguiente[actual]

  return max_dist, [ids[i] for i in camino_idx]


def enumeracion_exacta_subconjuntos(
    etapas: List[Dict[str, Any]],
    ids: List[str],
    preds: List[List[int]],
    topo: List[int],
    presupuesto: int,
    succs: Optional[List[List[int]]] = None,
) -> Dict[str, Any]:
  """Solución exacta por enumeración de 2^n subconjuntos en O(2^n * (n + m))."""
  n = len(etapas)
  t_inicio = time.perf_counter()

  if succs is None:
    succs = [[] for _ in range(n)]
    for v in range(n):
      for u in preds[v]:
        succs[u].append(v)

  mejor_duracion = float("inf")
  mejor_costo = 0
  mejor_mascara: Optional[Tuple[int, ...]] = None
  mejor_ruta: List[str] = []

  costos = [e["costo_aceleracion"] for e in etapas]

  for mascara in product([0, 1], repeat=n):
    costo_total = sum(costos[i] for i in range(n) if mascara[i])
    if costo_total <= presupuesto:
      duracion, ruta = ruta_mas_larga_dag(
          etapas, ids, preds, topo, list(mascara), succs
      )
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

def regla_2_exploracion(etapas: List[Dict[str, Any]],
    ids: List[str],
    idx_map: Dict[str, int],
    preds: List[List[int]],
    topo: List[int],
    succs: List[List[int]],
    acelerados: List[int],
    presupuesto_restante: int,
    historial_pasos: List[str],
    presupuesto_total: int,
) -> Dict[str, Any]:
  
  _, ruta_critica = ruta_mas_larga_dag(
      etapas, ids, preds, topo, acelerados, succs
  )

  candidatos = []
  vistos = set()
  for nid in ruta_critica:
    i = idx_map[nid]
    if i in vistos:
      continue
    vistos.add(i)
    costo_i = etapas[i]["costo_aceleracion"]
    red_i = etapas[i]["reduccion_tiempo_si_acelera"]
    if not acelerados[i] and red_i > 0 and costo_i <= presupuesto_restante:
      ratio = Fraction(red_i, costo_i) if costo_i > 0 else Fraction(10**18, 1)
      clave = (ratio, red_i, -i)
      candidatos.append((clave, costo_i, red_i, i))

  candidatos.sort(key=lambda x: x[0], reverse=True)
  top_dos = candidatos[:2]

  if top_dos:
    mejores_resultados: List[Dict[str, Any]] = []
    for _, costo_sel, red_sel, idx_sel in top_dos:
      rama_acel = acelerados.copy()
      rama_acel[idx_sel] = 1
      rama_pres = presupuesto_restante - costo_sel
      ratio_str = f"{red_sel / costo_sel:.2f}" if costo_sel > 0 else "inf"
      rama_hist = historial_pasos + [
          f"{ids[idx_sel]} (costo={costo_sel}, red={red_sel}, ratio={ratio_str})"
      ]
      res_rama = regla_2_exploracion(etapas, ids, idx_map, preds,topo, succs,rama_acel, rama_pres,rama_hist, presupuesto_total,)
      mejores_resultados.append(res_rama)

    return min(mejores_resultados, key=lambda r: r["duracion_final"])

  # Si no hay más aceleraciones directas, intenta Regla 1 (swap)
  hubo_swap, acelerados, presupuesto_restante = regla_1_swap(
      etapas,
      ids,
      idx_map,
      preds,
      topo,
      succs,
      acelerados,
      presupuesto_restante,
      historial_pasos,
  )
  if hubo_swap:
    return regla_2_exploracion(
        etapas,
        ids,
        idx_map,
        preds,
        topo,
        succs,
        acelerados,
        presupuesto_restante,
        historial_pasos,
        presupuesto_total,
    )

  n = len(etapas)
  duracion_final, ruta_final = ruta_mas_larga_dag(
      etapas, ids, preds, topo, acelerados, succs
  )
  return {
      "duracion_final": duracion_final,
      "costo_usado": presupuesto_total - presupuesto_restante,
      "presupuesto_restante": presupuesto_restante,
      "etapas_aceleradas": [ids[i] for i in range(n) if acelerados[i]],
      "pasos": historial_pasos,
      "ruta_critica": ruta_final,
  }

def regla_1_swap( etapas: List[Dict[str, Any]],
    ids: List[str],
    idx_map: Dict[str, int],
    preds: List[List[int]],
    topo: List[int],
    succs: List[List[int]],
    acelerados: List[int],
    presupuesto_restante: int,
    historial_pasos: List[str],
) -> Tuple[bool, List[int], int]:
  n = len(etapas)
  duracion_actual, ruta_critica = ruta_mas_larga_dag(etapas, ids, preds,topo, acelerados,succs)
  candidatos_rc: List[int] = []
  for nid in ruta_critica:
    i = idx_map[nid]
    if not acelerados[i] and etapas[i]["reduccion_tiempo_si_acelera"] > 0:
      if i not in candidatos_rc:
        candidatos_rc.append(i)
  mejor_swap = None 
  for j in range(n):
    if acelerados[j]:
      presupuesto_con_swap = presupuesto_restante + etapas[j]["costo_aceleracion"]
      for i in candidatos_rc:
        if i == j:
          continue
        costo_i = etapas[i]["costo_aceleracion"]
        if costo_i <= presupuesto_con_swap:
          prueba = acelerados.copy()
          prueba[j] = 0
          prueba[i] = 1
          nueva_dur, _ = ruta_mas_larga_dag(etapas, ids, preds, topo, prueba, succs)
          if nueva_dur < duracion_actual:
            if mejor_swap is None or nueva_dur < mejor_swap[0]:
              mejor_swap = (nueva_dur, presupuesto_con_swap - costo_i,j,i,)

  if mejor_swap is not None:
    _, nuevo_presupuesto, j_quitar, i_poner = mejor_swap
    acelerados[j_quitar] = 0
    acelerados[i_poner] = 1
    historial_pasos.append(f"SWAP: -{ids[j_quitar]} / +{ids[i_poner]} "
        f"(costo_nuevo={etapas[i_poner]['costo_aceleracion']})"
    )
    return True, acelerados, nuevo_presupuesto
  return False, acelerados, presupuesto_restante

def mitades(
    etapas: List[Dict[str, Any]],
    ids: List[str],
    preds: List[List[int]],
) -> Tuple[List[str], Dict[str, int], List[List[int]], List[int], List[List[int]]]:
  m = len(etapas)
  sub_ids = list(ids)
  sub_idx_map = {nid: idx for idx, nid in enumerate(sub_ids)}
  sub_preds: List[List[int]] = [[] for _ in range(m)]
  sub_succs: List[List[int]] = [[] for _ in range(m)]
  in_deg = [0] * m

  for v in range(m):
    for u in preds[v]:
      if 0 <= u < m:
        sub_preds[v].append(u)
        sub_succs[u].append(v)
        in_deg[v] += 1

  cola = [i for i in range(m) if in_deg[i] == 0]
  topo: List[int] = []
  while cola:
    u = cola.pop(0)
    topo.append(u)
    for v in sub_succs[u]:
      in_deg[v] -= 1
      if in_deg[v] == 0:
        cola.append(v)

  if len(topo) < m:
    topo = list(range(m))

  return sub_ids, sub_idx_map, sub_preds, topo, sub_succs

def heuristica_ruta_critica(
    etapas: List[Dict[str, Any]],
    ids: List[str],
    idx_map: Dict[str, int],
    preds: List[List[int]],
    topo: List[int],
    presupuesto: int,
    succs: Optional[List[List[int]]] = None,
    partir_en_dos: bool = True,
) -> Dict[str, Any]:
  n = len(etapas)
  t_inicio = time.perf_counter()

  if partir_en_dos and n > 1:
    mitad = n // 2
    mitades_info = [
        (
            "mitad_1",
            etapas[:mitad],
            ids[:mitad],
            preds[:mitad],
        ),
        (
            "mitad_2",
            etapas[mitad:],
            ids[mitad:],
            [
                [u - mitad for u in preds[v] if u >= mitad]
                for v in range(mitad, n)
            ],
        ),
    ]

    resultados_mitades: List[Dict[str, Any]] = []
    for nombre_mitad, sub_etapas, sub_ids_raw, sub_preds_raw in mitades_info:
      s_ids, s_idx_map, s_preds, s_topo, s_succs = mitades(sub_etapas, sub_ids_raw, sub_preds_raw)
      res_m = regla_2_exploracion(sub_etapas, s_ids, s_idx_map, s_preds, s_topo, s_succs, [0] * len(sub_etapas), presupuesto, [], presupuesto,)
      res_m["mitad_ganadora"] = nombre_mitad
      resultados_mitades.append(res_m)

    ganador = min(resultados_mitades, key=lambda r: r["duracion_final"])
    t_fin = time.perf_counter()
    ganador["tiempo_ms"] = (t_fin - t_inicio) * 1000.0
    ganador["resultados_mitades"] = resultados_mitades
    return ganador

  if succs is None:
    succs = [[] for _ in range(n)]
    for v in range(n):
      for u in preds[v]:
        succs[u].append(v)

  resultado = regla_2_exploracion(etapas, ids, idx_map, preds, topo, succs, [0] * n, presupuesto,[],presupuesto,)
  t_fin = time.perf_counter()
  resultado["tiempo_ms"] = (t_fin - t_inicio) * 1000.0
  return resultado


def construir_contraejemplo_no_optimo() -> Dict[str, Any]:
  """Retorna el caso de control oficial de la Variante 3 (Tabla 4.1, B=4).

  Aristas (paralelo sin cruce): A -> B, A -> C, B -> C, C -> D.
  Índices: A(t=10, c=6, d=2), B(t=11, c=1, d=4), C(t=12, c=4, d=11), D(t=6, c=5, d=4).
  - Base: A -> B -> C -> D mide 39 (A -> C -> D mide 28).
  - Heurística: elige {B} (razón 4 > 11/4, costo 1) y se detiene -> duración 35.
  - Exacto: elige {C} (costo 4) -> duración 28.
  """
  return {
      "parametros": {"presupuesto_aceleracion_B": 4},
      "etapas": [
          {
              "id": "A",
              "duracion_normal": 10,
              "costo_aceleracion": 6,
              "reduccion_tiempo_si_acelera": 2,
          },
          {
              "id": "B",
              "duracion_normal": 11,
              "costo_aceleracion": 1,
              "reduccion_tiempo_si_acelera": 4,
          },
          {
              "id": "C",
              "duracion_normal": 12,
              "costo_aceleracion": 4,
              "reduccion_tiempo_si_acelera": 11,
          },
          {
              "id": "D",
              "duracion_normal": 6,
              "costo_aceleracion": 5,
              "reduccion_tiempo_si_acelera": 4,
          },
      ],
      "flujo": [
          {"origen": "A", "destino": "B"},
          {"origen": "A", "destino": "C"},
          {"origen": "B", "destino": "C"},
          {"origen": "C", "destino": "D"},
      ],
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

  ids, idx_map, preds, succs, topo = construir_dag_y_orden_topologico(
      etapas, flujo
  )
  dur_base, ruta_base = ruta_mas_larga_dag(
      etapas, ids, preds, topo, [0] * n, succs
  )

  res_exacto: Optional[Dict[str, Any]] = None
  if max_exacto == 0 or n <= max_exacto:
    res_exacto = enumeracion_exacta_subconjuntos(
        etapas, ids, preds, topo, presupuesto, succs
    )

  res_heuristica = heuristica_ruta_critica(
      etapas, ids, idx_map, preds, topo, presupuesto, succs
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