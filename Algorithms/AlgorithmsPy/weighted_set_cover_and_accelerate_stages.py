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
CARPETA_RESULTADOS = (
    RAIZ_PROYECTO / "Results" / "ResultsPy" / "WeightedSetCoverAceleracion"
)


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
        "Instancia infactible: los siguientes riesgos no pueden cubrirse: "
        f"{sorted(faltantes)}"
    )


def cobertura_ponderada_exacta(
    candidatos: List[Dict[str, Any]],
    universo: Set[str],
    cota_inicial: Tuple[int, List[str]] = None,
) -> Tuple[int, List[str]]:
  """Encuentra la cobertura de costo mínimo exacto a* mediante Ramificación y Poda."""
  # Ordenar por eficiencia (costo / tamaño) para encontrar cotas superiores rápidas
  cands_ord = sorted(
      candidatos, key=lambda c: c["costo"] / max(1, len(c["riesgos"]))
  )
  m = len(cands_ord)

  # Precomputar unión de riesgos alcanzables desde cada índice para podar ramas muertas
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

    # Poda por costo
    if costo_actual >= mejor_costo:
      return

    # Caso base: universo completamente cubierto
    if cubiertos == universo:
      mejor_costo = costo_actual
      mejor_seleccion = list(elegidos)
      return

    if idx == m:
      return

    # Poda por factibilidad restante
    if not universo.issubset(cubiertos | sufijo_riesgos[idx]):
      return

    cand = cands_ord[idx]
    nuevos = cand["riesgos"] - cubiertos

    # Rama 1: Incluir candidato (solo si aporta al menos un riesgo nuevo)
    if nuevos:
      elegidos.append(cand["id"])
      backtrack(
          idx + 1,
          cubiertos | cand["riesgos"],
          costo_actual + cand["costo"],
          elegidos,
      )
      elegidos.pop()

    # Rama 2: Excluir candidato
    backtrack(idx + 1, cubiertos, costo_actual, elegidos)

  backtrack(0, set(), 0, [])
  if mejor_costo == float("inf"):
    raise ValueError("No existe cobertura factible para el universo de riesgos.")
  return int(mejor_costo), mejor_seleccion


def cobertura_ponderada_voraz(
    candidatos: List[Dict[str, Any]], universo: Set[str]
) -> Tuple[int, List[str]]:
  """Encuentra una cobertura factible mediante la heurística voraz de Chvátal."""
  cubiertos: Set[str] = set()
  costo_total = 0
  seleccionados: List[str] = []

  while cubiertos != universo:
    mejor = min(
        (c for c in candidatos if len(c["riesgos"] - cubiertos) > 0),
        key=lambda c: c["costo"] / len(c["riesgos"] - cubiertos),
    )
    cubiertos |= mejor["riesgos"]
    costo_total += mejor["costo"]
    seleccionados.append(mejor["id"])

  return costo_total, seleccionados


def cobertura_ponderada_voraz_por_cobertura(
    candidatos: List[Dict[str, Any]], universo: Set[str]
) -> Tuple[int, List[str]]:
  """Prioriza la mayor cantidad de ruesgos nuevos

  Desempate por menor costo
  """
  cubiertos: Set[str] = set()
  costo_total = 0
  seleccionados: List[str] = []

  while cubiertos != universo:
    mejor = max(
        (c for c in candidatos if len(c["riesgos"] - cubiertos) > 0),
        key=lambda c: (len(c["riesgos"] - cubiertos), -c["costo"]),
    )
    cubiertos |= mejor["riesgos"]
    costo_total += mejor["costo"]
    seleccionados.append(mejor["id"])

  return costo_total, seleccionados


def aplicar_regla_1_busqueda_local(
    etapas: List[Dict[str, Any]],
    candidatos: List[Dict[str, Any]],
    universo: Set[str],
    B_total: int,
    duracion_base: int,
    sol_auditoria_inicial: List[str],
    etapas_acel_iniciales: List[str],
    tabla_dp: List[List[int]],
) -> Dict[str, Any]:
  """Se busa local por interambio con el plan ya armado

  Intentamos probar una etapa acelerada por otra, si se llega al universo de categorias de riesgo se acepta
  """
  n = len(etapas)
  ultima_fila = tabla_dp[n]
  etapa_por_id = {e["id"]: e for e in etapas}
  cand_por_id = {c["id"]: c for c in candidatos}

  aud_set: Set[str] = set(sol_auditoria_inicial)
  a_act = sum(cand_por_id[cid]["costo"] for cid in aud_set)

  acel_set: Set[str] = set(etapas_acel_iniciales)
  c_act = sum(etapa_por_id[eid]["costo_aceleracion"] for eid in acel_set)
  r_act = sum(etapa_por_id[eid]["reduccion_tiempo_si_acelera"] for eid in acel_set)
  d_inicial = duracion_base - r_act
  d_act = d_inicial

  cambios: List[Dict[str, Any]] = []
  pasadas = 0

  while True:
    pasadas += 1
    mejoro = False

    # 1) Probar cambiar una etapa acelerada (u) por una no acelerada (v)
    no_acel = [e["id"] for e in etapas if e["id"] not in acel_set]
    for u in list(acel_set):
      eu = etapa_por_id[u]
      for v in no_acel:
        ev = etapa_por_id[v]
        nuevo_c_acel = c_act - eu["costo_aceleracion"] + ev["costo_aceleracion"]
        nueva_red = (
            r_act
            - eu["reduccion_tiempo_si_acelera"]
            + ev["reduccion_tiempo_si_acelera"]
        )
        nueva_dur = duracion_base - nueva_red
        if a_act + nuevo_c_acel <= B_total and nueva_dur < d_act:
          acel_set.remove(u)
          acel_set.add(v)
          c_act = nuevo_c_acel
          r_act = nueva_red
          cambios.append({
              "tipo": "intercambio_etapa_acelerada",
              "sale": u,
              "entra": v,
              "duracion_antes": d_act,
              "duracion_despues": nueva_dur,
          })
          d_act = nueva_dur
          mejoro = True
          break
      if mejoro:
        break

    if mejoro:
      continue

    # Probamos cambiar p por q
    # p = interacción auditada 
    # q = interacción no auditada 
    no_aud = [c for c in candidatos if c["id"] not in aud_set]
    for p in list(aud_set):
      riesgos_sin_p: Set[str] = set()
      for cid in aud_set:
        if cid != p:
          riesgos_sin_p |= cand_por_id[cid]["riesgos"]
      faltantes = universo - riesgos_sin_p
      costo_sin_p = a_act - cand_por_id[p]["costo"]

      for cand_q in no_aud:
        if not faltantes.issubset(cand_q["riesgos"]):
          continue
        a_nuevo = costo_sin_p + cand_q["costo"]
        if a_nuevo > B_total:
          continue
        b_nuevo = B_total - a_nuevo
        nueva_red = ultima_fila[b_nuevo]
        nueva_dur = duracion_base - nueva_red
        if nueva_dur < d_act:
          aud_set.remove(p)
          aud_set.add(cand_q["id"])
          a_act = a_nuevo
          nuevas_etapas, nuevo_c_acel = reconstruir_etapas_aceleradas(
              etapas, tabla_dp, b_nuevo
          )
          acel_set = set(nuevas_etapas)
          c_act = nuevo_c_acel
          r_act = nueva_red
          cambios.append({
              "tipo": "intercambio_interaccion_auditada",
              "sale": p,
              "entra": cand_q["id"],
              "costo_auditoria_nuevo": a_act,
              "presupuesto_mochila_nuevo": b_nuevo,
              "duracion_antes": d_act,
              "duracion_despues": nueva_dur,
          })
          d_act = nueva_dur
          mejoro = True
          break
      if mejoro:
        break

    if not mejoro:
      break

  etapas_ordenadas = [e["id"] for e in etapas if e["id"] in acel_set]
  aud_ordenada = [c["id"] for c in candidatos if c["id"] in aud_set]
  return {
      "duracion_antes": d_inicial,
      "duracion_final": d_act,
      "mejora_duracion": d_inicial - d_act,
      "costo_auditoria": a_act,
      "seleccion_auditoria": aud_ordenada,
      "presupuesto_mochila": B_total - a_act,
      "etapas_aceleradas": etapas_ordenadas,
      "costo_aceleracion_usado": c_act,
      "reduccion_tiempo": r_act,
      "pasadas": pasadas,
      "cambios_aceptados": cambios,
  }


def aplicar_regla_2_dos_costos_auditoria(
    etapas: List[Dict[str, Any]],
    B_total: int,
    duracion_base: int,
    tabla_dp: List[List[int]],
    opcion_1: Tuple[str, int, List[str]],
    opcion_2: Tuple[str, int, List[str]],
) -> Dict[str, Any]:
  """Guardamos costos de auditoria y se acelera con lo que le sbra a b
  B = presupuesto

  en cada uno y devuelve el plan mas corto
  """
  n = len(etapas)
  ultima_fila = tabla_dp[n]

  evaluaciones = []
  for nombre, costo_aud, sel_aud in (opcion_1, opcion_2):
    b_sobrante = B_total - costo_aud
    if b_sobrante >= 0:
      red = ultima_fila[b_sobrante]
      etapas_acel, costo_acel = reconstruir_etapas_aceleradas(
          etapas, tabla_dp, b_sobrante
      )
      dur_final = duracion_base - red
      factible = True
    else:
      red = 0
      etapas_acel, costo_acel = [], 0
      dur_final = float("inf")
      factible = False
    evaluaciones.append({
        "origen_auditoria": nombre,
        "factible": factible,
        "costo_auditoria": costo_aud,
        "seleccion_auditoria": sel_aud,
        "presupuesto_mochila": b_sobrante,
        "etapas_aceleradas": etapas_acel,
        "costo_aceleracion_usado": costo_acel,
        "reduccion_tiempo": red,
        "duracion_final": dur_final if factible else None,
    })

  elegida = min(
      evaluaciones,
      key=lambda ev: (
          ev["duracion_final"] if ev["duracion_final"] is not None else float("inf"),
          ev["costo_auditoria"],
      ),
  )
  return {
      "opcion_1": evaluaciones[0],
      "opcion_2": evaluaciones[1],
      "elegida": elegida,
  }


def aplicar_regla_3_partir_en_dos(
    etapas: List[Dict[str, Any]],
    B_total: int,
    duracion_base: int,
    costo_auditoria: int,
    sel_auditoria: List[str],
) -> Dict[str, Any]:
  """Se hace una repartición inspirada en busqueda bianria, se parte en dos mitades
  y se acelera con el presupuesto restante
  """
  n = len(etapas)
  mitad = n // 2
  etapas_m1 = etapas[:mitad]
  etapas_m2 = etapas[mitad:]
  b_sobrante = B_total - costo_auditoria

  def evaluar_mitad(nombre: str, sub_etapas: List[Dict[str, Any]]) -> Dict[str, Any]:
    if b_sobrante < 0 or not sub_etapas:
      return {
          "mitad": nombre,
          "rango_etapas": (
              f"{sub_etapas[0]['id']}..{sub_etapas[-1]['id']}"
              if sub_etapas
              else ""
          ),
          "cantidad_etapas": len(sub_etapas),
          "presupuesto_mochila": b_sobrante,
          "etapas_aceleradas": [],
          "costo_aceleracion_usado": 0,
          "reduccion_tiempo": 0,
          "duracion_final": duracion_base if b_sobrante >= 0 else None,
      }
    dp_m = mochila_aceleracion_dp(sub_etapas, b_sobrante)
    red_m = dp_m[len(sub_etapas)][b_sobrante]
    acel_m, costo_m = reconstruir_etapas_aceleradas(
        sub_etapas, dp_m, b_sobrante
    )
    return {
        "mitad": nombre,
        "rango_etapas": f"{sub_etapas[0]['id']}..{sub_etapas[-1]['id']}",
        "cantidad_etapas": len(sub_etapas),
        "presupuesto_mochila": b_sobrante,
        "etapas_aceleradas": acel_m,
        "costo_aceleracion_usado": costo_m,
        "reduccion_tiempo": red_m,
        "duracion_final": duracion_base - red_m,
    }

  res_m1 = evaluar_mitad("primera_mitad", etapas_m1)
  res_m2 = evaluar_mitad("segunda_mitad", etapas_m2)

  elegida = min(
      (res_m1, res_m2),
      key=lambda ev: (
          ev["duracion_final"] if ev["duracion_final"] is not None else float("inf"),
          ev["costo_aceleracion_usado"],
      ),
  )
  return {
      "costo_auditoria": costo_auditoria,
      "seleccion_auditoria": sel_auditoria,
      "presupuesto_mochila": b_sobrante,
      "mitad_1": res_m1,
      "mitad_2": res_m2,
      "elegida": elegida,
  }


def mochila_aceleracion_dp(
    etapas: List[Dict[str, Any]], presupuesto_max: int
) -> List[List[int]]:
  """Construye la tabla DP[n][0..presupuesto_max] de Mochila 0/1.

  La última fila DP[n][b] contiene la máxima reducción de tiempo para todo b
  en [0, presupuesto_max].
  """
  n = len(etapas)
  dp = [[0] * (presupuesto_max + 1) for _ in range(n + 1)]

  for i in range(1, n + 1):
    costo_w = etapas[i - 1]["costo_aceleracion"]
    reduccion_v = etapas[i - 1]["reduccion_tiempo_si_acelera"]

    for b in range(presupuesto_max + 1):
      dp[i][b] = dp[i - 1][b]
      if costo_w <= b:
        candidato_val = dp[i - 1][b - costo_w] + reduccion_v
        if candidato_val > dp[i][b]:
          dp[i][b] = candidato_val

  return dp


def reconstruir_etapas_aceleradas(
    etapas: List[Dict[str, Any]], dp: List[List[int]], presupuesto: int
) -> Tuple[List[str], int]:
  """Reconstruye en O(n) las etapas aceleradas y el costo usado para un presupuesto b."""
  if presupuesto <= 0:
    return [], 0
  n = len(etapas)
  b = min(presupuesto, len(dp[0]) - 1)
  elegidas: List[str] = []
  costo_usado = 0
  for i in range(n, 0, -1):
    if dp[i][b] != dp[i - 1][b]:
      etapa = etapas[i - 1]
      elegidas.append(etapa["id"])
      c = etapa["costo_aceleracion"]
      costo_usado += c
      b -= c
  elegidas.reverse()
  return elegidas, costo_usado


def analizar_problema_conjunto(
    ruta_json: str, max_etapas_exacto: int = 25, regla: str = "todas"
) -> Dict[str, Any]:
  with open(ruta_json, "r", encoding="utf-8") as f:
    datos = json.load(f)

  B_total = datos["parametros"]["presupuesto_conjunto_aceleracion_y_auditoria"]
  universo = {r["id"] for r in datos["categorias_riesgo"]}
  etapas = datos["etapas"]
  n = len(etapas)
  duracion_base = sum(e["duracion_normal"] for e in etapas)

  candidatos: List[Dict[str, Any]] = []
  for etapa in etapas:
    variaciones = etapa.get("variaciones_auditoria") or []
    if variaciones:
      for var in variaciones:
        candidatos.append({
            "id": f"{etapa['id']}_{var['id']}",
            "costo": var["costo"],
            "riesgos": set(var["riesgos_cubiertos"]),
        })
    elif "costo_auditoria" in etapa:
      candidatos.append({
          "id": f"{etapa['id']}_completa",
          "costo": etapa["costo_auditoria"],
          "riesgos": set(
              etapa.get("riesgos_cubiertos_auditoria_completa", [])
          ),
      })

  verificar_factibilidad(candidatos, universo)

  # 1. Resolver cobertura voraz (siempre) y exacta a* (si n <= max_etapas_exacto)
  a_voraz, sol_voraz = cobertura_ponderada_voraz(candidatos, universo)

  ejecutar_exacto = max_etapas_exacto == 0 or n <= max_etapas_exacto
  nota_exacto = ""
  a_exacto = None
  sol_exacta = None
  if ejecutar_exacto:
    a_exacto, sol_exacta = cobertura_ponderada_exacta(
        candidatos, universo, cota_inicial=(a_voraz, sol_voraz)
    )
    if a_exacto > B_total:
      raise ValueError(
          f"Instancia infactible bajo el presupuesto conjunto B={B_total}: "
          f"el costo mínimo de auditoría (a*={a_exacto}) supera el presupuesto."
      )
  else:
    nota_exacto = (
        f"Omitido: para más de {max_etapas_exacto} etapas puede tardar"
        " bastante tiempo en comprobar"
    )

  # 2. Calcular cota teórica de peor caso H(d) * a*
  d = max(len(c["riesgos"]) for c in candidatos)
  H_d = sum(1.0 / k for k in range(1, d + 1))

  # 3. Una única ejecución de DP hasta B_total consulta todos los escenarios
  tabla_dp = mochila_aceleracion_dp(etapas, B_total)
  ultima_fila = tabla_dp[n]

  b_voraz = B_total - a_voraz
  red_voraz = ultima_fila[b_voraz] if b_voraz >= 0 else 0
  etapas_voraz, costo_acel_voraz = (
      reconstruir_etapas_aceleradas(etapas, tabla_dp, b_voraz)
      if b_voraz >= 0
      else ([], 0)
  )

  if a_exacto is not None:
    costo_peor_caso = H_d * a_exacto
    b_exacto = B_total - a_exacto
    b_peor_caso = max(0, int(B_total - costo_peor_caso))
    red_exacta = ultima_fila[b_exacto]
    red_peor_caso = ultima_fila[b_peor_caso]
    etapas_exactas, costo_acel_exacto = reconstruir_etapas_aceleradas(
        etapas, tabla_dp, b_exacto
    )

    resultado: Dict[str, Any] = {
        "B_conjunto": B_total,
        "duracion_base": duracion_base,
        "exacto": {
            "costo_auditoria": a_exacto,
            "seleccion": sol_exacta,
            "presupuesto_mochila": b_exacto,
            "etapas_aceleradas": etapas_exactas,
            "costo_aceleracion_usado": costo_acel_exacto,
            "reduccion_tiempo": red_exacta,
            "duracion_final": duracion_base - red_exacta,
        },
        "voraz": {
            "costo_auditoria": a_voraz,
            "seleccion": sol_voraz,
            "presupuesto_mochila": b_voraz,
            "etapas_aceleradas": etapas_voraz,
            "costo_aceleracion_usado": costo_acel_voraz,
            "reduccion_tiempo": red_voraz,
            "duracion_final": duracion_base - red_voraz if b_voraz >= 0 else None,
        },
        "peor_caso_teorico": {
            "H_d": round(H_d, 4),
            "costo_maximo_auditoria": round(costo_peor_caso, 2),
            "presupuesto_mochila_minimo": b_peor_caso,
            "reduccion_tiempo_minima": red_peor_caso,
        },
        "perdida_experimental": red_exacta - red_voraz,
        "perdida_teorica_maxima": red_exacta - red_peor_caso,
    }
  else:
    resultado = {
        "B_conjunto": B_total,
        "duracion_base": duracion_base,
        "exacto": {
            "omitido": True,
            "mensaje": nota_exacto,
        },
        "voraz": {
            "costo_auditoria": a_voraz,
            "seleccion": sol_voraz,
            "presupuesto_mochila": b_voraz,
            "etapas_aceleradas": etapas_voraz,
            "costo_aceleracion_usado": costo_acel_voraz,
            "reduccion_tiempo": red_voraz,
            "duracion_final": duracion_base - red_voraz if b_voraz >= 0 else None,
        },
        "peor_caso_teorico": {
            "H_d": round(H_d, 4),
            "mensaje": "Requiere a* (exacto omitido)",
        },
        "perdida_experimental": None,
        "perdida_teorica_maxima": None,
    }

  # 4. Reglas para la partición de B
  if regla in ("1", "todas"):
    t_r1 = time.perf_counter()
    res_r1 = aplicar_regla_1_busqueda_local(
        etapas,
        candidatos,
        universo,
        B_total,
        duracion_base,
        sol_voraz,
        etapas_voraz,
        tabla_dp,
    )
    res_r1["tiempo_ms"] = round((time.perf_counter() - t_r1) * 1000.0, 4)
    resultado["regla_1_busqueda_local"] = res_r1

  if regla in ("2", "todas"):
    t_r2 = time.perf_counter()
    if a_exacto is not None and sol_exacta is not None:
      op2 = ("auditoria_exacta", a_exacto, sol_exacta)
    else:
      a_alt, sol_alt = cobertura_ponderada_voraz_por_cobertura(
          candidatos, universo
      )
      op2 = ("auditoria_voraz_cobertura", a_alt, sol_alt)
    res_r2 = aplicar_regla_2_dos_costos_auditoria(
        etapas,
        B_total,
        duracion_base,
        tabla_dp,
        ("auditoria_voraz_chvatal", a_voraz, sol_voraz),
        op2,
    )
    res_r2["tiempo_ms"] = round((time.perf_counter() - t_r2) * 1000.0, 4)
    resultado["regla_2_dos_costos_auditoria"] = res_r2

  if regla in ("3", "todas"):
    t_r3 = time.perf_counter()
    res_r3 = aplicar_regla_3_partir_en_dos(
        etapas, B_total, duracion_base, a_voraz, sol_voraz
    )
    res_r3["tiempo_ms"] = round((time.perf_counter() - t_r3) * 1000.0, 4)
    resultado["regla_3_partir_en_dos"] = res_r3

  return resultado


def guardar_csv(res: Dict[str, Any], ruta_csv: Path) -> None:
  """Persiste los escenarios (exacto, voraz, peor caso) en un CSV."""
  ex, vz, pc = res["exacto"], res["voraz"], res["peor_caso_teorico"]
  columnas = [
      "escenario",
      "presupuesto_conjunto_B",
      "costo_auditoria",
      "seleccion_auditoria",
      "presupuesto_mochila",
      "etapas_aceleradas",
      "costo_aceleracion_usado",
      "reduccion_tiempo",
      "perdida_vs_exacto",
      "H_d",
      "observacion",
  ]
  if ex.get("omitido"):
    fila_exacto = {
        "escenario": "exacto",
        "costo_auditoria": "",
        "seleccion_auditoria": "",
        "presupuesto_mochila": "",
        "etapas_aceleradas": "",
        "costo_aceleracion_usado": "",
        "reduccion_tiempo": "",
        "perdida_vs_exacto": "",
        "H_d": "",
        "observacion": ex["mensaje"],
    }
    fila_voraz = {
        "escenario": "voraz",
        "costo_auditoria": vz["costo_auditoria"],
        "seleccion_auditoria": ";".join(vz["seleccion"]),
        "presupuesto_mochila": vz["presupuesto_mochila"],
        "etapas_aceleradas": ";".join(vz.get("etapas_aceleradas", [])),
        "costo_aceleracion_usado": vz.get("costo_aceleracion_usado", ""),
        "reduccion_tiempo": vz["reduccion_tiempo"],
        "perdida_vs_exacto": "",
        "H_d": "",
        "observacion": "",
    }
    fila_pc = {
        "escenario": "peor_caso_teorico",
        "costo_auditoria": "",
        "seleccion_auditoria": "",
        "presupuesto_mochila": "",
        "etapas_aceleradas": "",
        "costo_aceleracion_usado": "",
        "reduccion_tiempo": "",
        "perdida_vs_exacto": "",
        "H_d": pc["H_d"],
        "observacion": pc["mensaje"],
    }
  else:
    fila_exacto = {
        "escenario": "exacto",
        "costo_auditoria": ex["costo_auditoria"],
        "seleccion_auditoria": ";".join(ex["seleccion"]),
        "presupuesto_mochila": ex["presupuesto_mochila"],
        "etapas_aceleradas": ";".join(ex.get("etapas_aceleradas", [])),
        "costo_aceleracion_usado": ex.get("costo_aceleracion_usado", ""),
        "reduccion_tiempo": ex["reduccion_tiempo"],
        "perdida_vs_exacto": 0,
        "H_d": "",
        "observacion": "",
    }
    fila_voraz = {
        "escenario": "voraz",
        "costo_auditoria": vz["costo_auditoria"],
        "seleccion_auditoria": ";".join(vz["seleccion"]),
        "presupuesto_mochila": vz["presupuesto_mochila"],
        "etapas_aceleradas": ";".join(vz.get("etapas_aceleradas", [])),
        "costo_aceleracion_usado": vz.get("costo_aceleracion_usado", ""),
        "reduccion_tiempo": vz["reduccion_tiempo"],
        "perdida_vs_exacto": res["perdida_experimental"],
        "H_d": "",
        "observacion": "",
    }
    fila_pc = {
        "escenario": "peor_caso_teorico",
        "costo_auditoria": pc["costo_maximo_auditoria"],
        "seleccion_auditoria": "",
        "presupuesto_mochila": pc["presupuesto_mochila_minimo"],
        "etapas_aceleradas": "",
        "costo_aceleracion_usado": "",
        "reduccion_tiempo": pc["reduccion_tiempo_minima"],
        "perdida_vs_exacto": res["perdida_teorica_maxima"],
        "H_d": pc["H_d"],
        "observacion": "",
    }

  filas = [fila_exacto, fila_voraz, fila_pc]
  with open(ruta_csv, mode="w", newline="", encoding="utf-8") as archivo:
    writer = csv.DictWriter(archivo, fieldnames=columnas)
    writer.writeheader()
    for fila in filas:
      fila["presupuesto_conjunto_B"] = res["B_conjunto"]
      writer.writerow(fila)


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
      description="Cobertura ponderada + aceleración de etapas (Mochila 0/1)"
      " con presupuesto conjunto."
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
      " Results/ResultsPy/WeightedSetCoverAceleracion/.",
  )
  parser.add_argument(
      "--max-exacto",
      type=int,
      default=25,
      help="Máximo de etapas n permitidas para el solver exacto (0 para sin"
      " límite). Por defecto: 25.",
  )
  parser.add_argument(
    # Se pueden ejecutar las reglas individualemnte en consola o todas 
      "--regla",
      choices=["base", "1", "2", "3", "todas"],
      default="todas",
      help="Regla a evaluar sobre la partición de B: base, 1, 2, 3 o todas."
      " Por defecto: todas.",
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
    res = analizar_problema_conjunto(
        str(ruta_json), args.max_exacto, args.regla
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
    with open(ruta_json, "r", encoding="utf-8") as f:
      n = len(json.load(f)["etapas"])
    ruta_csv = (
        CARPETA_RESULTADOS
        / f"resultados_wsc_aceleracion_N{n}_{fecha}.csv"
    )
  guardar_csv(res, ruta_csv)

  print(json.dumps(res, indent=2, ensure_ascii=False))
  print(f"\n• Tiempo de ejecución total : {tiempo * 1000:.3f} ms")
  print(f"• Persistencia en CSV      : {ruta_csv}")


if __name__ == "__main__":
  main()