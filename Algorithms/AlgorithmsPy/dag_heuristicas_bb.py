import argparse
from collections import deque
import json
import time
from typing import Any, Dict, List, Tuple


def construir_dag(
    etapas: List[Dict[str, Any]], flujo: List[Dict[str, str]]
) -> Tuple[
    List[str],
    Dict[str, int],
    List[List[int]],
    List[List[int]],
    List[int],
]:
  """Construye el DAG y retorna (ids, idx_map, preds, succs, topo) en O(n + m)."""
  n = len(etapas)
  ids = [e["id"] for e in etapas]
  idx_map = {nid: i for i, nid in enumerate(ids)}

  preds: List[List[int]] = [[] for _ in range(n)]
  succs: List[List[int]] = [[] for _ in range(n)]
  in_deg = [0] * n

  for ar in flujo:
    u_id, v_id = ar["origen"], ar["destino"]
    if u_id not in idx_map or v_id not in idx_map:
      raise ValueError(f"Arista con nodo inválido: {u_id} -> {v_id}")
    u, v = idx_map[u_id], idx_map[v_id]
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
    raise ValueError("El grafo contiene un ciclo; no es un DAG.")

  return ids, idx_map, preds, succs, topo


def evaluar_cpm_dag(
    etapas: List[Dict[str, Any]],
    preds: List[List[int]],
    succs: List[List[int]],
    topo: List[int],
    acelerados: List[int],
) -> Tuple[int, List[int], List[int]]:
  """Calcula duración total D, EFT y holgura total (slack) para cada nodo en O(n + m)."""
  n = len(etapas)
  durs = [
      e["duracion_normal"]
      - (e["reduccion_tiempo_si_acelera"] if acelerados[i] else 0)
      for i, e in enumerate(etapas)
  ]

  eft = [0] * n
  for u in topo:
    max_prev = max((eft[p] for p in preds[u]), default=0)
    eft[u] = max_prev + durs[u]

  duracion_total = max(eft) if eft else 0

  lft = [duracion_total] * n
  for u in reversed(topo):
    if succs[u]:
      lft[u] = min(lft[v] - durs[v] for v in succs[u])

  slack = [lft[i] - eft[i] for i in range(n)]
  return duracion_total, eft, slack


def heuristica_ganancia_holgura(
    etapas: List[Dict[str, Any]],
    ids: List[str],
    preds: List[List[int]],
    succs: List[List[int]],
    topo: List[int],
    presupuesto: int,
) -> Dict[str, Any]:
  """Heurística iterativa basada en ganancia efectiva sobre duración global y holgura."""
  n = len(etapas)
  t0 = time.perf_counter()

  acelerados = [0] * n
  presup_restante = presupuesto
  pasos: List[str] = []

  while True:
    d_act, _, slack = evaluar_cpm_dag(etapas, preds, succs, topo, acelerados)

    mejor_opcion = None
    for i in range(n):
      c = etapas[i]["costo_aceleracion"]
      if not acelerados[i] and c <= presup_restante:
        acel_prueba = acelerados[:]
        acel_prueba[i] = 1
        d_nueva, _, _ = evaluar_cpm_dag(
            etapas, preds, succs, topo, acel_prueba
        )
        ganancia = d_act - d_nueva
        ganancia_por_costo = ganancia / c

        # Prioridad: mayor ganancia efectiva/costo, mayor ganancia absoluta, menor holgura, menor costo
        clave = (ganancia_por_costo, ganancia, -slack[i], -c)
        if mejor_opcion is None or clave > mejor_opcion[0]:
          mejor_opcion = (clave, i, ganancia, d_nueva)

    if mejor_opcion is None:
      break

    _, idx_sel, ganancia_sel, d_nueva_sel = mejor_opcion

    # Si ninguna etapa reduce directamente D_act en este paso,
    # aceleramos la etapa crítica (slack == 0) de mayor razón red/costo que quepa
    if ganancia_sel == 0:
      cands_criticos = []
      for i in range(n):
        c = etapas[i]["costo_aceleracion"]
        r = etapas[i]["reduccion_tiempo_si_acelera"]
        if not acelerados[i] and c <= presup_restante and slack[i] == 0:
          cands_criticos.append((r / c, r, -c, i))
      if not cands_criticos:
        break
      cands_criticos.sort(reverse=True)
      idx_sel = cands_criticos[0][3]

    costo_sel = etapas[idx_sel]["costo_aceleracion"]
    red_sel = etapas[idx_sel]["reduccion_tiempo_si_acelera"]
    acelerados[idx_sel] = 1
    presup_restante -= costo_sel
    pasos.append(
        f"{ids[idx_sel]} (costo={costo_sel}, red={red_sel},"
        f" holgura_prev={slack[idx_sel]})"
    )

  d_final, _, _ = evaluar_cpm_dag(etapas, preds, succs, topo, acelerados)
  t1 = time.perf_counter()

  return {
      "duracion_final": d_final,
      "costo_usado": presupuesto - presup_restante,
      "presupuesto_restante": presup_restante,
      "etapas_aceleradas": [ids[i] for i in range(n) if acelerados[i]],
      "pasos": pasos,
      "tiempo_ms": (t1 - t0) * 1000.0,
  }


def branch_and_bound_dag(
    etapas: List[Dict[str, Any]],
    ids: List[str],
    preds: List[List[int]],
    succs: List[List[int]],
    topo: List[int],
    presupuesto: int,
) -> Dict[str, Any]:
  """Branch and Bound exacto con poda por presupuesto y cota inferior optimista."""
  n = len(etapas)
  t0 = time.perf_counter()

  # Ordenar en orden topológico para evaluar de forma natural y calcular cotas
  orden_eval = topo[:]

  # Cota superior inicial con la heurística de ganancia/holgura
  sol_inicial = heuristica_ganancia_holgura(
      etapas, ids, preds, succs, topo, presupuesto
  )
  mejor_duracion = sol_inicial["duracion_final"]
  mejor_costo = sol_inicial["costo_usado"]
  mejor_acel = [
      1 if nid in sol_inicial["etapas_aceleradas"] else 0 for nid in ids
  ]

  nodos_explorados = 0
  podas_presupuesto = 0
  podas_cota = 0

  # Reducción máxima posible en el grafo si todo lo factible se acelerara
  reduccion_max_restante_sufijo = [0] * (n + 1)
  for k in range(n - 1, -1, -1):
    idx_nodo = orden_eval[k]
    reduccion_max_restante_sufijo[k] = (
        reduccion_max_restante_sufijo[k + 1]
        + etapas[idx_nodo]["reduccion_tiempo_si_acelera"]
    )

  acel_actual = [0] * n

  def cota_inferior(k: int, costo_actual: int) -> int:
    """Cota inferior: duración si se fijan las decisiones [0..k-1] y las restantes [k..n-1]

    no se aceleran (d_sin_mas), acotada por no bajar más que la suma máxima de reducciones restantes.
    """
    d_sin_mas, _, _ = evaluar_cpm_dag(etapas, preds, succs, topo, acel_actual)
    # Estimación conservadora: en un DAG, a lo sumo se reduce lo que resta en las etapas no decididas
    # (sin garantizar que todas estén en ruta crítica, por lo que d_sin_mas - max_red_restante es cota inferior válida)
    cota_opt = d_sin_mas - reduccion_max_restante_sufijo[k]
    return max(0, cota_opt)

  def dfs(k: int, costo_actual: int) -> None:
    nonlocal mejor_duracion, mejor_costo, mejor_acel
    nonlocal nodos_explorados, podas_presupuesto, podas_cota

    nodos_explorados += 1

    if costo_actual > presupuesto:
      podas_presupuesto += 1
      return

    if k == n:
      d_act, _, _ = evaluar_cpm_dag(etapas, preds, succs, topo, acel_actual)
      if d_act < mejor_duracion or (
          d_act == mejor_duracion and costo_actual < mejor_costo
      ):
        mejor_duracion = d_act
        mejor_costo = costo_actual
        mejor_acel = acel_actual[:]
      return

    # Poda por cota inferior
    if cota_inferior(k, costo_actual) >= mejor_duracion:
      podas_cota += 1
      return

    idx_nodo = orden_eval[k]
    costo_nodo = etapas[idx_nodo]["costo_aceleracion"]

    # Rama 1: Acelerar etapa (si cabe en presupuesto)
    if costo_actual + costo_nodo <= presupuesto:
      acel_actual[idx_nodo] = 1
      dfs(k + 1, costo_actual + costo_nodo)
      acel_actual[idx_nodo] = 0

    # Rama 2: No acelerar etapa
    dfs(k + 1, costo_actual)

  dfs(0, 0)
  t1 = time.perf_counter()

  return {
      "duracion_minima": mejor_duracion,
      "costo_usado": mejor_costo,
      "etapas_aceleradas": [ids[i] for i in range(n) if mejor_acel[i]],
      "nodos_explorados": nodos_explorados,
      "podas_presupuesto": podas_presupuesto,
      "podas_cota": podas_cota,
      "tiempo_ms": (t1 - t0) * 1000.0,
  }


def main() -> None:
  parser = argparse.ArgumentParser(
      description=(
          "Ejecuta Heurística de Ganancia/Holgura y Branch and Bound sobre un"
          " DAG."
      )
  )
  parser.add_argument(
      "--archivo",
      "-a",
      required=True,
      help="Ruta al archivo JSON de entrada.",
  )
  parser.add_argument(
      "--presupuesto",
      "-b",
      type=int,
      default=None,
      help="Presupuesto de aceleración B (opcional).",
  )
  args = parser.parse_args()

  with open(args.archivo, "r", encoding="utf-8") as f:
    datos = json.load(f)

  etapas = datos["etapas"]
  flujo = datos["flujo"]
  presupuesto = (
      args.presupuesto
      if args.presupuesto is not None
      else datos["parametros"]["presupuesto_aceleracion_B"]
  )

  ids, _, preds, succs, topo = construir_dag(etapas, flujo)
  d_base, _, _ = evaluar_cpm_dag(etapas, preds, succs, topo, [0] * len(etapas))

  res_heur = heuristica_ganancia_holgura(
      etapas, ids, preds, succs, topo, presupuesto
  )
  res_bb = branch_and_bound_dag(
      etapas, ids, preds, succs, topo, presupuesto
  )

  print(f"=== Archivo: {args.archivo} | Presupuesto B: {presupuesto} ===")
  print(f"Duración base (sin acelerar): {d_base}\n")

  print("--- 1. Heurística por Ganancia Efectiva y Holgura ---")
  print(f"Duración final:    {res_heur['duracion_final']}")
  print(f"Costo usado:       {res_heur['costo_usado']}/{presupuesto}")
  print(f"Etapas aceleradas: {res_heur['etapas_aceleradas']}")
  print(f"Pasos:             {res_heur['pasos']}")
  print(f"Tiempo de cómputo: {res_heur['tiempo_ms']:.2f} ms\n")

  print("--- 2. Branch and Bound con Poda (Exacto) ---")
  print(f"Duración mínima:   {res_bb['duracion_minima']}")
  print(f"Costo usado:       {res_bb['costo_usado']}/{presupuesto}")
  print(f"Etapas aceleradas: {res_bb['etapas_aceleradas']}")
  print(f"Nodos explorados:  {res_bb['nodos_explorados']}")
  print(
      f"Podas:             presupuesto={res_bb['podas_presupuesto']},"
      f" cota={res_bb['podas_cota']}"
  )
  print(f"Tiempo de cómputo: {res_bb['tiempo_ms']:.2f} ms")


if __name__ == "__main__":
  main()