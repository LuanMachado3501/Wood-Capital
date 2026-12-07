"""
teoria_2.py — Experimento 2A: Momentum Multi-Horizonte Agregado (Wood Capital)

Correções aplicadas após auditoria:
1. Usa o mesmo universo limpo de setores.py e snapshot ajustado por proventos
   (auto_adjust=True) com filtro >= 70% de preenchimento.
2. Alinha TODAS as janelas (3m, 6m, 12m, 24m) exatamente sobre as mesmas datas
   comuns (pós-warmup de 24m) para eliminar viés de comprimento diferente no
   IC acumulado.
3. Calcula Rank IC (Spearman, robusto a outliers na B3) como métrica principal
   e Pearson IC como referência secundária, ambos com t-stat clássico, Newey-West
   (HAC) e p-valor.
4. Salva gráfico research/exp2a_horizons.png e retorna dicionário para JSON.
"""

import os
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
    calcular_ic_serie,
    resumo_estatistico_ic,
)


def run():
    precos = carregar_precos_mensais(min_fill_ratio=0.70)
    tickers_ok = [t for t in precos.columns if t in setores]
    precos = precos[tickers_ok]
    ret = calcular_log_retornos(precos)
    ret_futuro = ret.shift(-1)

    janelas = [3, 6, 12, 24]
    sinais = {L: momentum_skip1(ret, L) for L in janelas}

    # Alinhamento estrito: apenas datas onde TODAS as janelas (inclusive 24m) existem
    datas_comuns = sinais[24].dropna(how="all").index.intersection(ret_futuro.dropna(how="all").index)

    series_spearman = {}
    series_pearson = {}
    tabela = []

    for L in janelas:
        ic_sp, n_sp = calcular_ic_serie(sinais[L].loc[datas_comuns], ret_futuro.loc[datas_comuns], method="spearman", min_assets=10)
        ic_pe, _ = calcular_ic_serie(sinais[L].loc[datas_comuns], ret_futuro.loc[datas_comuns], method="pearson", min_assets=10)
        series_spearman[L] = ic_sp
        series_pearson[L] = ic_pe

        stat_sp = resumo_estatistico_ic(ic_sp, nome=f"{L}m")
        stat_pe = resumo_estatistico_ic(ic_pe, nome=f"{L}m")
        stat_sp["pearson_ic_medio"] = stat_pe["ic_medio"]
        stat_sp["pearson_icir"] = stat_pe["icir"]
        stat_sp["media_ativos_mes"] = round(float(n_sp.mean()), 1) if len(n_sp) else 0
        tabela.append(stat_sp)

    # Gráfico IC Acumulado (alinhado no mesmo período!)
    fig, axes = plt.subplots(2, 1, figsize=(12, 7.2), gridspec_kw={"height_ratios": [2.2, 1]})
    cores = {3: "#6B7280", 6: "#3B82F6", 12: "#2D6A4F", 24: "#C49A2A"}
    for L in janelas:
        s = series_spearman[L]
        lw = 2.4 if L == 12 else 1.5
        axes[0].plot(s.index, s.cumsum(), label=f"Momentum {L}m (IC médio={s.mean():+.4f})", lw=lw, color=cores[L])
    axes[0].axhline(0, color="#0D1B2A", lw=0.8, alpha=0.6)
    axes[0].set_title(
        f"Exp 2A — Rank IC Acumulado (Spearman) por Horizonte — Mesma Amostra ({datas_comuns[0].date()} a {datas_comuns[-1].date()})",
        fontsize=11,
        fontweight="bold",
        color="#0D1B2A",
    )
    axes[0].set_ylabel("Soma Cumulativa de Rank IC (adimensional)")
    axes[0].legend(fontsize=9)
    axes[0].grid(alpha=0.25)

    # Painel inferior: barra comparativa de ICIR e t-stat
    xs = range(len(janelas))
    icirs = [row["icir"] for row in tabela]
    tstats = [row["t_nw"] for row in tabela]
    bars = axes[1].bar(xs, icirs, color=[cores[L] for L in janelas], width=0.5, alpha=0.85)
    axes[1].axhline(0, color="#0D1B2A", lw=0.8)
    axes[1].set_xticks(xs)
    axes[1].set_xticklabels([f"{L}m" for L in janelas])
    axes[1].set_ylabel("ICIR Mensal (Rank IC)")
    axes[1].set_title("Consistência por Janela (ICIR mensal e t-stat Newey-West)", fontsize=10, fontweight="bold", color="#0D1B2A")
    axes[1].grid(axis="y", alpha=0.25)
    for b, icir, tnw in zip(bars, icirs, tstats):
        y_pos = icir + 0.012 if icir >= 0 else icir - 0.028
        axes[1].text(b.get_x() + b.get_width() / 2, y_pos, f"ICIR {icir:.3f}\n(t={tnw:+.2f})", ha="center", fontsize=8.5, fontweight="bold")

    plt.tight_layout()
    out_img = os.path.join(BASE_DIR, "exp2a_horizons.png")
    plt.savefig(out_img, dpi=150, bbox_inches="tight")
    plt.close()

    res = {
        "n_ativos_validos": int(len(tickers_ok)),
        "periodo_inicio": str(datas_comuns[0].date()),
        "periodo_fim": str(datas_comuns[-1].date()),
        "n_meses_comuns": int(len(series_spearman[12])),
        "metrica_principal": "Rank IC (Spearman)",
        "janelas": tabela,
        "imagem": "research/exp2a_horizons.png",
    }

    print("\n=== EXP 2A: MOMENTUM MULTI-HORIZONTE AGREGADO (ALINHADO) ===")
    print(pd.DataFrame(tabela)[["nome", "n_meses", "ic_medio", "icir", "t_nw", "p_nw", "ic_positivo_pct", "ic_acumulado", "pearson_ic_medio"]].to_string(index=False))
    return res


if __name__ == "__main__":
    run()
