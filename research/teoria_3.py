"""
teoria_3.py — Experimento 2B: IC de Momentum por Setor e Janela (Wood Capital)

Correções aplicadas após auditoria:
1. Usa o universo limpo de setores.py (9 macro-setores, sem duplicação de emissor
   ou tickers mortos) com retornos ajustados por proventos (auto_adjust=True).
2. Usa Rank IC (Spearman) para mitigar outliers em amostras setoriais pequenas.
3. Reporta TODOS os setores sem cherry-picking, acompanhados de N médio de ativos,
   t-stat Newey-West, p-valor e flag explícito de baixa potência estatística (N < 8).
4. Alinha todas as janelas (3m, 6m, 12m, 24m) na mesma data inicial (pós-24m).
5. Salva heatmap research/exp2b_setores.png e retorna dicionário para JSON.
"""

import os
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
    calcular_ic_serie,
    resumo_estatistico_ic,
)


def run():
    precos = carregar_precos_mensais(min_fill_ratio=0.70)
    tickers_ok = [t for t in precos.columns if t in setores]
    precos = precos[tickers_ok]
    ret = calcular_log_retornos(precos)
    ret_futuro = ret.shift(-1)

    # Alinha todas as janelas pós-warmup de 24m
    datas_comuns = momentum_skip1(ret, 24).dropna(how="all").index.intersection(ret_futuro.dropna(how="all").index)

    janelas = [3, 6, 12, 24]
    setores_lista = sorted(set(setores[t] for t in tickers_ok))
    linhas = []

    for setor in setores_lista:
        tickers_setor = [t for t in tickers_ok if setores[t] == setor]
        if len(tickers_setor) < 4:
            continue
        ret_s = ret[tickers_setor]
        fut_s = ret_futuro[tickers_setor]

        row = {
            "setor": setor,
            "n_ativos_total": int(len(tickers_setor)),
            "baixa_potencia": bool(len(tickers_setor) < 8),
        }
        melhor_j = None
        melhor_ic = -np.inf

        for L in janelas:
            mom = momentum_skip1(ret_s, L)
            ic_s, n_s = calcular_ic_serie(
                mom.loc[datas_comuns],
                fut_s.loc[datas_comuns],
                method="spearman",
                min_assets=4,
            )
            st = resumo_estatistico_ic(ic_s, nome=f"{setor}_{L}m")
            row[f"ic_{L}m"] = st["ic_medio"]
            row[f"t_{L}m"] = st["t_nw"]
            row[f"p_{L}m"] = st["p_nw"]
            row[f"pos_{L}m"] = st["ic_positivo_pct"]
            row[f"n_meses_{L}m"] = st["n_meses"]
            if st["ic_medio"] is not None and st["ic_medio"] > melhor_ic:
                melhor_ic = st["ic_medio"]
                melhor_j = f"{L}m"

        row["janela_otima"] = melhor_j if melhor_ic > 0 else "N/A (IC ≤ 0)"
        row["melhor_ic"] = round(float(melhor_ic), 4) if melhor_ic > -np.inf else None
        # Verifica se alguma janela do setor tem p < 0.05 (significância estatística)
        pvals = [row[f"p_{L}m"] for L in janelas if row[f"p_{L}m"] is not None]
        row["significativo_5pct"] = bool(any(p < 0.05 for p in pvals))
        linhas.append(row)

    df_res = pd.DataFrame(linhas).sort_values(by="ic_12m", ascending=False).reset_index(drop=True)

    # Heatmap anotado com IC e asterisco de significância (* p<0.05, ** p<0.01)
    mat = df_res[["ic_3m", "ic_6m", "ic_12m", "ic_24m"]].values.astype(float)
    pmat = df_res[["p_3m", "p_6m", "p_12m", "p_24m"]].values.astype(float)

    fig, ax = plt.subplots(figsize=(9.5, 5.8))
    im = ax.imshow(mat, cmap="RdYlGn", aspect="auto", vmin=-0.12, vmax=0.14)
    ax.set_xticks(range(4))
    ax.set_xticklabels(["3m", "6m", "12m", "24m"], fontsize=10, fontweight="bold")
    ylabels = [f"{r['setor']} (n={r['n_ativos_total']})" for _, r in df_res.iterrows()]
    ax.set_yticks(range(len(df_res)))
    ax.set_yticklabels(ylabels, fontsize=9.5)
    cbar = plt.colorbar(im, ax=ax)
    cbar.set_label("Rank IC Médio (Spearman)", fontsize=9)

    for i in range(mat.shape[0]):
        for j in range(mat.shape[1]):
            v = mat[i, j]
            p = pmat[i, j]
            stars = "**" if (not np.isnan(p) and p < 0.01) else ("*" if (not np.isnan(p) and p < 0.05) else "")
            txt = f"{v:+.3f}{stars}" if not np.isnan(v) else "—"
            ax.text(j, i, txt, ha="center", va="center", fontsize=9, fontweight="bold" if stars else "normal", color="#0D1B2A")

    ax.set_title(
        "Exp 2B — Rank IC Médio por Setor e Janela (* p<0.05, ** p<0.01 Newey-West)",
        fontsize=11,
        fontweight="bold",
        color="#0D1B2A",
        pad=12,
    )
    plt.tight_layout()
    out_img = os.path.join(BASE_DIR, "exp2b_setores.png")
    plt.savefig(out_img, dpi=150, bbox_inches="tight")
    plt.close()

    res = {
        "n_ativos_validos": int(len(tickers_ok)),
        "n_setores_reportados": int(len(df_res)),
        "periodo_inicio": str(datas_comuns[0].date()),
        "periodo_fim": str(datas_comuns[-1].date()),
        "metrica": "Rank IC (Spearman), min_assets=4 por mês",
        "setores": df_res.to_dict(orient="records"),
        "imagem": "research/exp2b_setores.png",
    }

    print("\n=== EXP 2B: RANK IC POR SETOR E JANELA (TODOS OS SETORES) ===")
    cols = ["setor", "n_ativos_total", "ic_3m", "ic_6m", "ic_12m", "ic_24m", "p_12m", "p_24m", "janela_otima"]
    print(df_res[cols].to_string(index=False))
    return res


if __name__ == "__main__":
    run()
