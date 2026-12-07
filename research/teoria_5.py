"""
teoria_5.py — Experimento 4: Walk-Forward OOS (Pesos Adaptativos) (Wood Capital)

Correções aplicadas após auditoria:
1. Espaço de busca completo [0.0..1.0] em passos de 0.1 (286 combinações, SEM
   teto artificial em 0.5 e SEM restrição in-sample w3 <= 0.2), permitindo que
   o Walk-Forward escolha 12m puro (0, 0, 1, 0) se o treino assim indicar.
2. Fallback neutro (12m puro) em vez do combo in-sample do Exp 3.
3. Máscara cross-sectional estritamente alinhada em todas as datas (elimina
   disparidade por NaN propagation quando um peso é zero).
4. Rank IC (Spearman) + teste t pareado (Walk-Forward - 12m puro) para avaliar
   significância estatística da diferença OOS.
5. Benchmark 'Pesos Exp3' explicitamente rotulado como 'Ref. In-Sample (com
   vazamento)' para não confundir com OOS legítimo.
6. Resumo dos regimes de pesos calculado AUTOMATICAMENTE dos dados reais
   (impossível contradizer o gráfico!).
7. Salva PNG verdadeiro em research/exp4_walkforward.png e retorna JSON.
"""

import os
import numpy as np
import pandas as pd
from scipy import stats
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from setores import setores
from teoria_4 import gerar_simplex_grid
from metrics_utils import (
    BASE_DIR,
    carregar_precos_mensais,
    calcular_log_retornos,
    momentum_skip1,
    zscore_cross_sectional,
    calcular_ic_serie,
    resumo_estatistico_ic,
)


def run(pesos_exp3_is=None):
    precos = carregar_precos_mensais(min_fill_ratio=0.70)
    tickers_ok = [t for t in precos.columns if t in setores]
    precos = precos[tickers_ok]
    ret = calcular_log_retornos(precos)
    ret_futuro = ret.shift(-1)

    moms_raw = {L: momentum_skip1(ret, L) for L in [3, 6, 12, 24]}

    # Máscara comum estrita (mesmos ativos e datas para TODOS os sinais/benchmarks)
    valid_mask = ret_futuro.notna()
    for L in [3, 6, 12, 24]:
        valid_mask = valid_mask & moms_raw[L].notna()

    moms_z = {L: zscore_cross_sectional(moms_raw[L].where(valid_mask), clip_z=3.0) for L in [3, 6, 12, 24]}
    ret_fut_aligned = ret_futuro.where(valid_mask)

    datas_validas = valid_mask.sum(axis=1)
    datas_validas = datas_validas[datas_validas >= 10].index

    for L in [3, 6, 12, 24]:
        moms_z[L] = moms_z[L].loc[datas_validas]
    ret_fut_aligned = ret_fut_aligned.loc[datas_validas]

    # Pré-computa a matriz (n_datas x n_combos) de Rank ICs mensais (exato e 100x mais rápido!)
    combos = gerar_simplex_grid(step_tenths=1)
    print(f"\n=== EXP 4: WALK-FORWARD OOS (simplex completo: {len(combos)} combinações) ===")
    print(f"Pré-calculando matriz de Rank IC ({len(datas_validas)} meses x {len(combos)} combos)...")

    # Para cada data, pré-extrai vetores numpy de z-scores e retorno futuro
    n_datas = len(datas_validas)
    n_combos = len(combos)
    W = np.array(combos, dtype=float)  # (n_combos, 4)
    ic_matrix = np.full((n_datas, n_combos), np.nan, dtype=float)

    for idx_t, dt in enumerate(datas_validas):
        r_vec = ret_fut_aligned.loc[dt].dropna()
        comum = r_vec.index
        if len(comum) < 10:
            continue
        Z = np.column_stack([
            moms_z[3].loc[dt, comum].values,
            moms_z[6].loc[dt, comum].values,
            moms_z[12].loc[dt, comum].values,
            moms_z[24].loc[dt, comum].values,
        ])  # (n_assets, 4)
        # Sinais compostos para todas as 286 combinações de uma vez: (n_assets, n_combos)
        S = Z @ W.T
        # Rank IC (Spearman) = Pearson dos ranks!
        r_rank = stats.rankdata(r_vec.values)
        r_centered = r_rank - r_rank.mean()
        r_norm = np.linalg.norm(r_centered)
        if r_norm == 0:
            continue
        # Rank por coluna
        S_ranks = np.apply_along_axis(stats.rankdata, 0, S)
        S_centered = S_ranks - S_ranks.mean(axis=0, keepdims=True)
        S_norms = np.linalg.norm(S_centered, axis=0)
        valid_cols = S_norms > 0
        ic_matrix[idx_t, valid_cols] = (r_centered @ S_centered[:, valid_cols]) / (r_norm * S_norms[valid_cols])

    JANELA_TREINO = 36
    # Índice do 12m puro no simplex para fallback neutro
    idx_12m_puro = combos.index((0.0, 0.0, 1.0, 0.0))

    oos_ics = []
    oos_datas = []
    pesos_hist = []

    for pos in range(JANELA_TREINO, n_datas):
        train_slice = ic_matrix[pos - JANELA_TREINO : pos, :]  # (36, n_combos)
        means = np.nanmean(train_slice, axis=0)
        stds = np.nanstd(train_slice, axis=0, ddof=1)
        with np.errstate(divide="ignore", invalid="ignore"):
            icirs = np.where(stds > 0, means / stds, -np.inf)
        if np.all(~np.isfinite(icirs)):
            best_idx = idx_12m_puro
            best_icir_tr = np.nan
        else:
            best_idx = int(np.nanargmax(icirs))
            best_icir_tr = float(icirs[best_idx])

        ic_test = ic_matrix[pos, best_idx]
        if np.isfinite(ic_test):
            dt = datas_validas[pos]
            oos_datas.append(dt)
            oos_ics.append(float(ic_test))
            w3, w6, w12, w24 = combos[best_idx]
            pesos_hist.append({
                "data": dt,
                "w3": w3, "w6": w6, "w12": w12, "w24": w24,
                "icir_treino": round(best_icir_tr, 4) if np.isfinite(best_icir_tr) else None,
            })

    ic_wf = pd.Series(oos_ics, index=oos_datas)
    pesos_df = pd.DataFrame(pesos_hist).set_index("data")
    idx_oos = ic_wf.index

    # Benchmarks exatamente no mesmo período e amostra cross-sectional OOS
    ic_12_oos = pd.Series(ic_matrix[JANELA_TREINO:, idx_12m_puro], index=datas_validas[JANELA_TREINO:]).loc[idx_oos]

    comp_eq = 0.25 * (moms_z[3].loc[idx_oos] + moms_z[6].loc[idx_oos] + moms_z[12].loc[idx_oos] + moms_z[24].loc[idx_oos])
    ic_eq_oos, _ = calcular_ic_serie(comp_eq, ret_fut_aligned.loc[idx_oos], method="spearman", min_assets=10)

    # Referência In-Sample (explicitamente sinalizada como vazada/IS!)
    if pesos_exp3_is is None:
        # Melhor ICIR in-sample sobre toda a amostra alinhada
        all_means = np.nanmean(ic_matrix, axis=0)
        all_stds = np.nanstd(ic_matrix, axis=0, ddof=1)
        best_is_idx = int(np.nanargmax(np.where(all_stds > 0, all_means / all_stds, -np.inf)))
        pesos_exp3_is = combos[best_is_idx]
    w3_is, w6_is, w12_is, w24_is = pesos_exp3_is
    comp_is = w3_is * moms_z[3].loc[idx_oos] + w6_is * moms_z[6].loc[idx_oos] + w12_is * moms_z[12].loc[idx_oos] + w24_is * moms_z[24].loc[idx_oos]
    ic_is_ref, _ = calcular_ic_serie(comp_is, ret_fut_aligned.loc[idx_oos], method="spearman", min_assets=10)

    # Teste t pareado: Walk-forward minus 12m puro
    diff_wf_12 = (ic_wf - ic_12_oos).dropna()
    t_pair, p_pair = stats.ttest_1samp(diff_wf_12.values, 0.0)
    paired_test = {
        "diff_ic_medio": round(float(diff_wf_12.mean()), 4),
        "t_pareado": round(float(t_pair), 2),
        "p_pareado": round(float(p_pair), 4),
        "significativo_5pct": bool(p_pair < 0.05),
    }

    # Resumo automático dos pesos médios por subperíodo (100% fiel ao gráfico!)
    regimes_auto = []
    cortes = [
        ("2015–2018", "2015-01-01", "2018-12-31"),
        ("2019–2022", "2019-01-01", "2022-12-31"),
        ("2023–2026", "2023-01-01", "2026-12-31"),
    ]
    for label, d_ini, d_fim in cortes:
        sub = pesos_df.loc[(pesos_df.index >= d_ini) & (pesos_df.index <= d_fim)]
        if len(sub) == 0:
            continue
        medias = {k: round(float(sub[k].mean()), 2) for k in ["w3", "w6", "w12", "w24"]}
        dom = max(medias, key=medias.get)
        regimes_auto.append({
            "periodo": label,
            "n_meses": int(len(sub)),
            "pesos_medios": medias,
            "dominante": dom,
            "peso_dominante": medias[dom],
        })

    # Gráfico (3 painéis — PNG verdadeiro)
    fig, axes = plt.subplots(3, 1, figsize=(13, 12.5))

    ax = axes[0]
    ax.plot(ic_12_oos.index, ic_12_oos.cumsum(), label=f"12m puro OOS (soma={ic_12_oos.sum():.2f})", lw=2.2, color="#2D6A4F")
    ax.plot(ic_wf.index, ic_wf.cumsum(), label=f"Walk-forward OOS (soma={ic_wf.sum():.2f})", lw=2.2, color="#0D1B2A")
    ax.plot(ic_eq_oos.index, ic_eq_oos.cumsum(), label=f"Equal-weight OOS (soma={ic_eq_oos.sum():.2f})", lw=1.6, alpha=0.8, color="#6B7280")
    ax.plot(ic_is_ref.index, ic_is_ref.cumsum(), label=f"Pesos Exp3 ({w3_is}/{w6_is}/{w12_is}/{w24_is}) [Ref. IS c/ vazamento]", lw=1.6, linestyle="--", color="#C49A2A")
    ax.axhline(0, color="#0D1B2A", lw=0.8, alpha=0.5)
    ax.set_title(f"Exp 4 — Rank IC Acumulado OOS ({idx_oos[0].date()} a {idx_oos[-1].date()}, N={len(idx_oos)}m)", fontsize=11.5, fontweight="bold", color="#0D1B2A")
    ax.set_ylabel("Soma Cumulativa de Rank IC")
    ax.legend(fontsize=8.8)
    ax.grid(alpha=0.25)

    ax = axes[1]
    ax.plot(ic_wf.rolling(12).mean().index, ic_wf.rolling(12).mean(), label="Walk-forward (rolling 12m)", lw=2.0, color="#0D1B2A")
    ax.plot(ic_12_oos.rolling(12).mean().index, ic_12_oos.rolling(12).mean(), label="12m puro (rolling 12m)", lw=1.8, color="#2D6A4F", alpha=0.85)
    ax.axhline(0, color="#9B2226", lw=0.9, linestyle="--", alpha=0.7)
    ax.set_title("Rank IC Rolling 12 Meses — Estabilidade do Sinal OOS", fontsize=11, fontweight="bold", color="#0D1B2A")
    ax.set_ylabel("Rank IC Médio (12m)")
    ax.legend(fontsize=8.8)
    ax.grid(alpha=0.25)

    ax = axes[2]
    ax.stackplot(
        pesos_df.index,
        pesos_df["w3"], pesos_df["w6"], pesos_df["w12"], pesos_df["w24"],
        labels=["w3 (3m)", "w6 (6m)", "w12 (12m)", "w24 (24m)"],
        colors=["#9CA3AF", "#3B82F6", "#2D6A4F", "#C49A2A"],
        alpha=0.85,
    )
    ax.set_title("Evolução dos Pesos Selecionados no Walk-Forward (Simplex Completo 0–100%)", fontsize=11, fontweight="bold", color="#0D1B2A")
    ax.set_ylabel("Peso (soma = 1.0)")
    ax.set_ylim(0, 1.0)
    ax.set_xlabel("Data")
    ax.legend(loc="upper right", ncol=4, fontsize=8.8)
    ax.grid(axis="y", alpha=0.25)

    plt.tight_layout()
    out_img = os.path.join(BASE_DIR, "exp4_walkforward.png")
    plt.savefig(out_img, dpi=150, bbox_inches="tight", format="png")
    plt.close()

    estrategias = [
        resumo_estatistico_ic(ic_wf, "Walk-forward OOS"),
        resumo_estatistico_ic(ic_12_oos, "12m puro OOS"),
        resumo_estatistico_ic(ic_eq_oos, "Equal-weight OOS"),
        {**resumo_estatistico_ic(ic_is_ref, f"Pesos Exp3 ({w3_is}/{w6_is}/{w12_is}/{w24_is}) [Ref. IS]"), "is_ref_vazada": True},
    ]

    # Ranking automático (entre os 3 legítimos OOS e entre os 4)
    ranking_oos = sorted([e for e in estrategias if not e.get("is_ref_vazada")], key=lambda x: x["icir"], reverse=True)
    ranking_todos = sorted(estrategias, key=lambda x: x["icir"], reverse=True)

    top_combos = (
        pesos_df[["w3", "w6", "w12", "w24"]]
        .value_counts()
        .head(5)
        .reset_index()
        .rename(columns={"count": "meses"})
        .to_dict(orient="records")
    )

    res = {
        "n_combinacoes_grid": int(len(combos)),
        "janela_treino_meses": JANELA_TREINO,
        "n_meses_oos": int(len(idx_oos)),
        "periodo_inicio": str(idx_oos[0].date()),
        "periodo_fim": str(idx_oos[-1].date()),
        "estrategias": estrategias,
        "melhor_oos_legitimo": ranking_oos[0]["nome"],
        "pior_entre_todos": ranking_todos[-1]["nome"],
        "paired_test_wf_vs_12m": paired_test,
        "regimes_pesos": regimes_auto,
        "top_combos_escolhidos": top_combos,
        "pesos_exp3_ref": [w3_is, w6_is, w12_is, w24_is],
        "imagem": "research/exp4_walkforward.png",
    }

    print(pd.DataFrame(estrategias)[["nome", "n_meses", "ic_medio", "ic_std", "icir", "t_nw", "p_nw", "ic_positivo_pct", "ic_acumulado"]].to_string(index=False))
    print("Teste t pareado (WF - 12m puro):", paired_test)
    print("Regimes automáticos:", regimes_auto)
    return res


if __name__ == "__main__":
    run()
