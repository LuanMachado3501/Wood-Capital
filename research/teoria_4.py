"""
teoria_4.py — Experimento 3: Otimização In-Sample de Pesos Compostos (Wood Capital)

Correções aplicadas após auditoria:
1. Elimina o bug de warmup/NaN: constrói máscara cross-sectional comum onde
   TODAS as 4 janelas (3m, 6m, 12m, 24m) e o retorno futuro estão disponíveis,
   garantindo que 12m puro, Equal-weight e compostos sejam comparados exatamente
   nos mesmos meses e exatamente nos mesmos ativos!
2. Amplia o grid de pesos para o simplex completo [0.0..1.0] em passos de 0.1
   (286 combinações no total), permitindo que 12m puro (0, 0, 1, 0) concorra
   diretamente no mesmo espaço de busca (sem teto artificial de 0.5).
3. Usa Z-scores winsorizados (±3σ) e Rank IC (Spearman) com t-stat Newey-West
   e p-valor (mantendo aviso explícito de que o experimento é IN-SAMPLE).
4. Corrige unidade do IC acumulado (soma adimensional de ICs, nunca "x").
5. Salva gráfico research/exp3_compostos.png e retorna dicionário para JSON.
"""

import os
from itertools import product
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from setores import setores
from metrics_utils import (
    BASE_DIR,
    carregar_precos_mensais,
    calcular_log_retornos,
    momentum_skip1,
    zscore_cross_sectional,
    calcular_ic_serie,
    resumo_estatistico_ic,
)


def gerar_simplex_grid(step_tenths=1):
    """Todas as tuplas (w3, w6, w12, w24) em múltiplos de 0.1 somando 1.0 (286 combos)."""
    combos = []
    for a in range(0, 11, step_tenths):
        for b in range(0, 11 - a, step_tenths):
            for c in range(0, 11 - a - b, step_tenths):
                d = 10 - a - b - c
                combos.append((a / 10.0, b / 10.0, c / 10.0, d / 10.0))
    return combos


def run():
    precos = carregar_precos_mensais(min_fill_ratio=0.70)
    tickers_ok = [t for t in precos.columns if t in setores]
    precos = precos[tickers_ok]
    ret = calcular_log_retornos(precos)
    ret_futuro = ret.shift(-1)

    moms_raw = {L: momentum_skip1(ret, L) for L in [3, 6, 12, 24]}

    # Máscara comum estrita: ativo/data só entra se tiver as 4 janelas + retorno futuro
    valid_mask = ret_futuro.notna()
    for L in [3, 6, 12, 24]:
        valid_mask = valid_mask & moms_raw[L].notna()

    # Normalização cross-sectional (Z-score winsorizado ±3σ) sobre a máscara comum
    moms_z = {L: zscore_cross_sectional(moms_raw[L].where(valid_mask), clip_z=3.0) for L in [3, 6, 12, 24]}
    ret_fut_aligned = ret_futuro.where(valid_mask)

    datas_validas = valid_mask.sum(axis=1)
    datas_validas = datas_validas[datas_validas >= 10].index

    for L in [3, 6, 12, 24]:
        moms_z[L] = moms_z[L].loc[datas_validas]
    ret_fut_aligned = ret_fut_aligned.loc[datas_validas]

    combos = gerar_simplex_grid(step_tenths=1)
    resultados = []

    for w3, w6, w12, w24 in combos:
        comp = w3 * moms_z[3] + w6 * moms_z[6] + w12 * moms_z[12] + w24 * moms_z[24]
        ic_s, _ = calcular_ic_serie(comp, ret_fut_aligned, method="spearman", min_assets=10)
        st = resumo_estatistico_ic(ic_s)
        resultados.append({
            "w3": w3,
            "w6": w6,
            "w12": w12,
            "w24": w24,
            "ic_medio": st["ic_medio"],
            "ic_std": st["ic_std"],
            "icir": st["icir"],
            "ic_positivo_pct": st["ic_positivo_pct"],
            "ic_acumulado": st["ic_acumulado"],
            "t_nw": st["t_nw"],
            "p_nw": st["p_nw"],
            "n_meses": st["n_meses"],
        })

    df_pesos = pd.DataFrame(resultados)
    melhor_ic = df_pesos.sort_values("ic_medio", ascending=False).iloc[0].to_dict()
    melhor_icir = df_pesos.sort_values("icir", ascending=False).iloc[0].to_dict()
    puro_12 = df_pesos[(df_pesos["w12"] == 1.0)].iloc[0].to_dict()

    # Equal-weight (0.25 cada) na EXATA mesma amostra
    comp_eq = 0.25 * (moms_z[3] + moms_z[6] + moms_z[12] + moms_z[24])
    ic_eq, _ = calcular_ic_serie(comp_eq, ret_fut_aligned, method="spearman", min_assets=10)
    st_eq = resumo_estatistico_ic(ic_eq)
    equal_weight = {
        "w3": 0.25, "w6": 0.25, "w12": 0.25, "w24": 0.25,
        "ic_medio": st_eq["ic_medio"],
        "ic_std": st_eq["ic_std"],
        "icir": st_eq["icir"],
        "ic_positivo_pct": st_eq["ic_positivo_pct"],
        "ic_acumulado": st_eq["ic_acumulado"],
        "t_nw": st_eq["t_nw"],
        "p_nw": st_eq["p_nw"],
        "n_meses": st_eq["n_meses"],
    }

    # Séries para plot (exatamente alinhadas!)
    def serie_combo(d):
        s = d["w3"] * moms_z[3] + d["w6"] * moms_z[6] + d["w12"] * moms_z[12] + d["w24"] * moms_z[24]
        return calcular_ic_serie(s, ret_fut_aligned, method="spearman", min_assets=10)[0]

    s_best_ic = serie_combo(melhor_ic)
    s_best_icir = serie_combo(melhor_icir)
    s_12 = serie_combo(puro_12)

    fig, ax = plt.subplots(figsize=(12, 5.0))
    ax.plot(s_best_ic.index, s_best_ic.cumsum(), label=f"Melhor IC IS ({melhor_ic['w3']}/{melhor_ic['w6']}/{melhor_ic['w12']}/{melhor_ic['w24']}) · soma={s_best_ic.sum():.2f}", lw=2.2, color="#2D6A4F")
    ax.plot(s_best_icir.index, s_best_icir.cumsum(), label=f"Melhor ICIR IS ({melhor_icir['w3']}/{melhor_icir['w6']}/{melhor_icir['w12']}/{melhor_icir['w24']}) · soma={s_best_icir.sum():.2f}", lw=1.8, linestyle="--", color="#0D1B2A")
    ax.plot(s_12.index, s_12.cumsum(), label=f"12m Puro (0/0/1/0) · soma={s_12.sum():.2f}", lw=2.0, color="#C49A2A")
    ax.plot(ic_eq.index, ic_eq.cumsum(), label=f"Equal-weight (0.25 cada) · soma={ic_eq.sum():.2f}", lw=1.6, alpha=0.8, color="#6B7280")
    ax.axhline(0, color="#0D1B2A", lw=0.8, alpha=0.6)
    ax.set_title(
        f"Exp 3 — Rank IC Acumulado In-Sample (Mesma Amostra: {datas_validas[0].date()} a {datas_validas[-1].date()}, N={len(s_12)}m)",
        fontsize=11,
        fontweight="bold",
        color="#0D1B2A",
    )
    ax.set_ylabel("Soma Cumulativa de Rank IC (adimensional)")
    ax.set_xlabel("Data")
    ax.legend(fontsize=8.8)
    ax.grid(alpha=0.25)
    plt.tight_layout()
    out_img = os.path.join(BASE_DIR, "exp3_compostos.png")
    plt.savefig(out_img, dpi=150, bbox_inches="tight")
    plt.close()

    top10_icir = df_pesos.sort_values("icir", ascending=False).head(10).to_dict(orient="records")
    w3_zero_top10 = int((df_pesos.sort_values("icir", ascending=False).head(10)["w3"] == 0.0).sum())

    res = {
        "n_combinacoes_grid": int(len(combos)),
        "n_meses_comuns": int(len(s_12)),
        "periodo_inicio": str(datas_validas[0].date()),
        "periodo_fim": str(datas_validas[-1].date()),
        "melhor_ic": melhor_ic,
        "melhor_icir": melhor_icir,
        "equal_weight": equal_weight,
        "puro_12m": puro_12,
        "w3_zero_em_top10_icir": w3_zero_top10,
        "top10_icir": top10_icir,
        "imagem": "research/exp3_compostos.png",
    }

    print("\n=== EXP 3: OTIMIZAÇÃO IN-SAMPLE (AMOSTRA ESTRITAMENTE ALINHADA) ===")
    comp_tbl = pd.DataFrame([
        {"Criterio": "Melhor IC médio (IS)", **melhor_ic},
        {"Criterio": "Melhor ICIR (IS)", **melhor_icir},
        {"Criterio": "12m puro (ref.)", **puro_12},
        {"Criterio": "Equal-weight (ref.)", **equal_weight},
    ])
    print(comp_tbl[["Criterio", "w3", "w6", "w12", "w24", "n_meses", "ic_medio", "icir", "t_nw", "ic_acumulado"]].to_string(index=False))
    return res


if __name__ == "__main__":
    run()
