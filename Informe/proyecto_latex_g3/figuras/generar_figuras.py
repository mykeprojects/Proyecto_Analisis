"""Genera las seis figuras vectoriales (PDF) de validación experimental.

Todas las series reproducen exactamente los valores reportados en el informe
(y en Informe/datos/*.csv). Para cada serie se traza la curva teórica
t_teorico = c * f, donde c es la mediana de (t_medido / f).

Uso:
    python Informe/figuras/generar_figuras.py
"""

from pathlib import Path
from statistics import median
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.ticker import ScalarFormatter

OUT_DIR = Path(__file__).resolve().parent

# ============================================================================
# Datos exactos reportados en el informe
# ============================================================================
N = np.array([250, 500, 1000, 1500, 2000, 3000], dtype=float)

# Parte 1: Mochila 0/1 (DP)
B_P1 = np.array([1005, 1989, 4026, 6114, 8006, 12014], dtype=float)
NB_P1 = np.array(
    [251250, 994500, 4026000, 9171000, 16012000, 36042000], dtype=float
)
PY_P1 = np.array([36.16, 142.3, 596.7, 1474.3, 2617.1, 6161.2], dtype=float)
CPP_P1 = np.array([0.3282, 1.237, 6.462, 15.94, 27.84, 57.62], dtype=float)

# Parte 2: Voraz Set Cover (familia generada: 2 a 5 categorías por etapa)
PY_P2 = np.array([5.298, 19.02, 87.41, 172.8, 350.8, 774.3], dtype=float)
CPP_P2 = np.array([3.105, 15.55, 35.34, 90.83, 159.8, 378.0], dtype=float)

# Variante 1: Voraz ponderado (Chvátal, M = 2n candidatos)
PY_V1 = np.array([10.46, 45.35, 181.77, 418.65, 749.88, 1781.38], dtype=float)

# Variante 2: Híbrido (Voraz ponderado + DP conjunta)
VORAZ_V2 = np.array(
    [17.23, 72.11, 321.76, 656.82, 1195.86, 2794.81], dtype=float
)
DP_V2 = np.array([46.30, 222.36, 949.19, 2047.67, 3737.59, 8756.51], dtype=float)
TOTAL_V2 = np.array(
    [63.54, 290.43, 1270.95, 2703.31, 4933.44, 11586.27], dtype=float
)

# Variante 3a: Exacto vs B&B vs Heurísticas en DAGs sintéticos paralelo sin cruce
N_V3_SMALL = np.array([8, 10, 12, 14, 16, 18], dtype=float)
M_V3_SMALL = N_V3_SMALL + 1.0
EX_V3_SMALL = np.array([0.37, 1.42, 5.97, 25.31, 103.27, 416.69], dtype=float)
BB_V3_SMALL = np.array([0.41, 1.20, 2.28, 1.25, 9.12, 25.74], dtype=float)
GH_V3_SMALL = np.array([0.191, 0.373, 0.546, 0.672, 1.267, 1.505], dtype=float)
RC_V3_SMALL = np.array([0.058, 0.054, 0.075, 0.067, 0.094, 0.118], dtype=float)

# Variante 3b: Escalamiento heurística de ruta crítica (paralelo sin cruce, 3 ramas)
N_V3_SCALE = np.array([100, 250, 500, 1000, 1500, 2000], dtype=float)
M_V3_SCALE = N_V3_SCALE + 1.0
HEUR_V3_SCALE = np.array(
    [3.325, 19.150, 75.479, 263.277, 583.841, 1152.787], dtype=float
)


def configurar_estilo() -> None:
    plt.rcParams.update(
        {
            "font.family": "DejaVu Serif",
            "font.size": 10.5,
            "axes.labelsize": 10.8,
            "axes.titlesize": 11.0,
            "legend.fontsize": 8.4,
            "xtick.labelsize": 9.5,
            "ytick.labelsize": 9.5,
            "figure.figsize": (6.6, 4.1),
            "axes.grid": True,
            "grid.alpha": 0.35,
            "grid.linestyle": "-",
            "axes.axisbelow": True,
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
        }
    )


def constante_mediana(t_medido: np.ndarray, f_vals: np.ndarray) -> float:
    return float(median((t_medido / f_vals).tolist()))


def fmt_sci(val: float) -> str:
    exp = int(np.floor(np.log10(abs(val))))
    mant = val / (10.0**exp)
    return rf"{mant:.2f}\times 10^{{{exp}}}"


def figura_1_parte1() -> None:
    c_py = constante_mediana(PY_P1, NB_P1)
    c_cpp = constante_mediana(CPP_P1, NB_P1)
    print(f"Fig 1 (Parte 1, f=n*B): c_py = {c_py:.6e}, c_cpp = {c_cpp:.6e}")

    x_curva = np.geomspace(NB_P1.min(), NB_P1.max(), 200)

    fig, ax = plt.subplots()
    ax.loglog(
        NB_P1,
        PY_P1,
        marker="o",
        linestyle="none",
        markersize=6.5,
        color="#C45911",
        zorder=4,
        label="Python medido",
    )
    ax.loglog(
        x_curva,
        c_py * x_curva,
        linestyle="--",
        linewidth=1.8,
        color="#C45911",
        label=rf"Teórico Python: $c\cdot(nB)$ ($c={fmt_sci(c_py)}$)",
    )
    ax.loglog(
        NB_P1,
        CPP_P1,
        marker="s",
        linestyle="none",
        markersize=6.2,
        color="#1F4E79",
        zorder=4,
        label="C++ medido",
    )
    ax.loglog(
        x_curva,
        c_cpp * x_curva,
        linestyle="-.",
        linewidth=1.8,
        color="#1F4E79",
        label=rf"Teórico C++: $c\cdot(nB)$ ($c={fmt_sci(c_cpp)}$)",
    )

    ax.set_xlabel(r"Celdas de la tabla DP, $n \cdot B$")
    ax.set_ylabel("Tiempo mediano (ms)")
    ax.set_title(r"Parte 1 (Mochila 0/1 DP): contraste contra $T(n,B)=\Theta(nB)$")
    ax.grid(True, which="minor", alpha=0.15, linestyle=":")
    ax.legend(loc="upper left", frameon=True, framealpha=0.94)
    fig.tight_layout()
    fig.savefig(
        OUT_DIR / "parte1_mochila_dp.pdf",
        format="pdf",
        bbox_inches="tight",
        pad_inches=0.06,
    )
    plt.close(fig)


def figura_2_parte2() -> None:
    f_vals = N**2
    c_py = constante_mediana(PY_P2, f_vals)
    c_cpp = constante_mediana(CPP_P2, f_vals)
    print(f"Fig 2 (Parte 2, f=n^2): c_py = {c_py:.6e}, c_cpp = {c_cpp:.6e}")

    x_curva = np.geomspace(N.min(), N.max(), 200)

    fig, ax = plt.subplots()
    ax.loglog(
        N,
        PY_P2,
        marker="o",
        linestyle="none",
        markersize=6.5,
        color="#C45911",
        zorder=4,
        label="Python medido",
    )
    ax.loglog(
        x_curva,
        c_py * (x_curva**2),
        linestyle="--",
        linewidth=1.8,
        color="#C45911",
        label=rf"Teórico Python: $c\cdot n^2$ ($c={fmt_sci(c_py)}$)",
    )
    ax.loglog(
        N,
        CPP_P2,
        marker="s",
        linestyle="none",
        markersize=6.2,
        color="#1F4E79",
        zorder=4,
        label="C++ medido",
    )
    ax.loglog(
        x_curva,
        c_cpp * (x_curva**2),
        linestyle="-.",
        linewidth=1.8,
        color="#1F4E79",
        label=rf"Teórico C++: $c\cdot n^2$ ($c={fmt_sci(c_cpp)}$)",
    )

    ax.set_xticks([250, 500, 1000, 1500, 2000, 3000])
    ax.xaxis.set_major_formatter(ScalarFormatter())
    ax.xaxis.set_minor_formatter(plt.NullFormatter())
    ax.set_xlabel(r"Número de interacciones, $n$")
    ax.set_ylabel("Tiempo mediano (ms)")
    ax.set_title(
        r"Parte 2 (Set Cover voraz): contraste contra $\Theta(n^2)$ (familia generada)"
    )
    ax.grid(True, which="minor", alpha=0.15, linestyle=":")
    ax.legend(loc="upper left", frameon=True, framealpha=0.94)
    fig.tight_layout()
    fig.savefig(
        OUT_DIR / "parte2_setcover_voraz.pdf",
        format="pdf",
        bbox_inches="tight",
        pad_inches=0.06,
    )
    plt.close(fig)


def figura_3_variante1() -> None:
    f_vals = N**2
    c_py = constante_mediana(PY_V1, f_vals)
    print(f"Fig 3 (Variante 1, f=n^2): c_py = {c_py:.6e}")

    x_curva = np.linspace(N.min(), N.max(), 200)

    fig, ax = plt.subplots()
    ax.plot(
        N,
        PY_V1,
        marker="o",
        linestyle="-",
        linewidth=1.3,
        markersize=6.5,
        color="#C45911",
        zorder=4,
        label="Python medido (Chvátal)",
    )
    ax.plot(
        x_curva,
        c_py * (x_curva**2),
        linestyle="--",
        linewidth=2.0,
        color="#1F4E79",
        zorder=3,
        label=rf"Curva teórica: $c\cdot n^2$ ($c={fmt_sci(c_py)}$)",
    )

    ax.set_xlabel(r"Número de etapas, $n$ ($M = 2n$ candidatos)")
    ax.set_ylabel("Tiempo mediano (ms)")
    ax.set_title(
        r"Variante 1 (Set Cover ponderado): contraste contra $\Theta(n^2)$"
    )
    ax.legend(loc="upper left", frameon=True, framealpha=0.94)
    fig.tight_layout()
    fig.savefig(
        OUT_DIR / "variante1_setcover_ponderado.pdf",
        format="pdf",
        bbox_inches="tight",
        pad_inches=0.06,
    )
    plt.close(fig)


def figura_4_variante2() -> None:
    f_vals = N**2
    c_tot = constante_mediana(TOTAL_V2, f_vals)
    print(f"Fig 4 (Variante 2, f=n^2 Total): c_total = {c_tot:.6e}")

    x_curva = np.linspace(N.min(), N.max(), 200)

    fig, ax = plt.subplots()
    ax.plot(
        N,
        TOTAL_V2,
        marker="o",
        linestyle="-",
        linewidth=1.8,
        markersize=6.3,
        color="#1F4E79",
        zorder=4,
        label="Total híbrido medido (Voraz + DP)",
    )
    ax.plot(
        x_curva,
        c_tot * (x_curva**2),
        linestyle="--",
        linewidth=1.9,
        color="#222222",
        zorder=5,
        label=rf"Curva teórica Total: $c\cdot n^2$ ($c={fmt_sci(c_tot)}$)",
    )
    ax.plot(
        N,
        DP_V2,
        marker="s",
        linestyle="-.",
        linewidth=1.6,
        markersize=5.8,
        color="#C45911",
        zorder=3,
        label="DP conjunta medida (hasta B)",
    )
    ax.plot(
        N,
        VORAZ_V2,
        marker="^",
        linestyle=":",
        linewidth=1.8,
        markersize=6.2,
        color="#2E7D32",
        zorder=3,
        label="Voraz ponderado medido (Chvátal)",
    )

    ax.set_xlabel(r"Número de etapas, $n$")
    ax.set_ylabel("Tiempo mediano (ms)")
    ax.set_title(
        r"Variante 2 (presupuesto conjunto): desglose y contraste contra $\Theta(n^2)$"
    )
    ax.yaxis.set_major_formatter(ScalarFormatter())
    ax.legend(loc="upper left", frameon=True, framealpha=0.94)
    fig.tight_layout()
    fig.savefig(
        OUT_DIR / "variante2_hibrido.pdf",
        format="pdf",
        bbox_inches="tight",
        pad_inches=0.06,
    )
    plt.close(fig)


def figura_5_variante3_exacto_vs_heur() -> None:
    f_exp = (2.0**N_V3_SMALL) * (N_V3_SMALL + M_V3_SMALL)
    c_exp = constante_mediana(EX_V3_SMALL, f_exp)
    print(f"Fig 5 (Variante 3 exacto, f=2^n*(n+m)): c_exp = {c_exp:.6e}")

    x_curva = np.linspace(N_V3_SMALL.min(), N_V3_SMALL.max(), 200)
    y_curva = c_exp * (2.0**x_curva) * (2.0 * x_curva + 1.0)

    fig, ax = plt.subplots()
    ax.semilogy(
        N_V3_SMALL,
        EX_V3_SMALL,
        marker="o",
        linestyle="none",
        markersize=6.5,
        color="#B71C1C",
        zorder=5,
        label="Enumeración exacta medida",
    )
    ax.semilogy(
        x_curva,
        y_curva,
        linestyle="--",
        linewidth=1.8,
        color="#B71C1C",
        zorder=4,
        label=rf"Teórico exacto: $c\cdot 2^n(n+m)$ ($c={fmt_sci(c_exp)}$)",
    )
    ax.semilogy(
        N_V3_SMALL,
        BB_V3_SMALL,
        marker="s",
        linestyle="-",
        linewidth=1.6,
        markersize=6.0,
        color="#1F4E79",
        zorder=4,
        label="Branch & Bound exacto (poda topológica)",
    )
    ax.semilogy(
        N_V3_SMALL,
        GH_V3_SMALL,
        marker="^",
        linestyle="-.",
        linewidth=1.5,
        markersize=6.0,
        color="#C45911",
        zorder=3,
        label="Heurística ganancia / holgura",
    )
    ax.semilogy(
        N_V3_SMALL,
        RC_V3_SMALL,
        marker="D",
        linestyle=":",
        linewidth=1.8,
        markersize=5.6,
        color="#2E7D32",
        zorder=3,
        label="Heurística ruta crítica",
    )

    ax.set_xticks(N_V3_SMALL)
    ax.set_xlabel(r"Número de etapas, $n$ (DAG paralelo sin cruce, $m = n + 1$)")
    ax.set_ylabel("Tiempo de cómputo (ms, escala log)")
    ax.set_title(
        r"Variante 3 (instancias pequeñas): exacto $O(2^n(n+m))$ vs. B&B y heurísticas"
    )
    ax.grid(True, which="minor", alpha=0.15, linestyle=":")
    ax.legend(loc="upper left", frameon=True, framealpha=0.94)
    fig.tight_layout()
    fig.savefig(
        OUT_DIR / "variante3_exacto_vs_heuristica.pdf",
        format="pdf",
        bbox_inches="tight",
        pad_inches=0.06,
    )
    plt.close(fig)


def figura_6_variante3_escalamiento() -> None:
    f_vals = N_V3_SCALE * (N_V3_SCALE + M_V3_SCALE)
    c_heur = constante_mediana(HEUR_V3_SCALE, f_vals)
    print(f"Fig 6 (Variante 3 escalamiento, f=n*(n+m)): c_heur = {c_heur:.6e}")

    x_curva = np.linspace(N_V3_SCALE.min(), N_V3_SCALE.max(), 200)
    y_curva = c_heur * x_curva * (2.0 * x_curva + 1.0)

    fig, ax = plt.subplots()
    ax.plot(
        N_V3_SCALE,
        HEUR_V3_SCALE,
        marker="o",
        linestyle="-",
        linewidth=1.4,
        markersize=6.5,
        color="#2E7D32",
        zorder=4,
        label="Heurística ruta crítica medida (Python)",
    )
    ax.plot(
        x_curva,
        y_curva,
        linestyle="--",
        linewidth=2.0,
        color="#1F4E79",
        zorder=3,
        label=rf"Curva teórica: $c\cdot n(n+m)$ ($c={fmt_sci(c_heur)}$)",
    )

    ax.set_xlabel(r"Número de etapas, $n$ (DAG paralelo sin cruce, $m = n + 1$)")
    ax.set_ylabel("Tiempo mediano (ms)")
    ax.set_title(
        r"Variante 3 (heurística ruta crítica): contraste contra $O(n(n+m))$"
    )
    ax.legend(loc="upper left", frameon=True, framealpha=0.94)
    fig.tight_layout()
    fig.savefig(
        OUT_DIR / "variante3_escalamiento_heuristica.pdf",
        format="pdf",
        bbox_inches="tight",
        pad_inches=0.06,
    )
    plt.close(fig)


def main() -> None:
    configurar_estilo()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    figura_1_parte1()
    figura_2_parte2()
    figura_3_variante1()
    figura_4_variante2()
    figura_5_variante3_exacto_vs_heur()
    figura_6_variante3_escalamiento()
    print(f"Figuras vectoriales PDF guardadas en: {OUT_DIR}")


if __name__ == "__main__":
    main()
