"""
teoria_1.py — Experimento 1: Correlação Cruzada (CCF) KBW -> IBOV (Wood Capital)

Correções aplicadas após auditoria:
1. Direção corrigida: em statsmodels, ccf(x, y)[k] = Corr(x_{t+k}, y_t).
   Agora calculamos explicitamente lags simétricos de D-5 até D+5:
   - Lag k < 0 (ex: D-1 = -1): Corr(KBW_{t-1}, IBOV_t) -> KBW ANTECIPA IBOV.
   - Lag k = 0 (D0):           Corr(KBW_t,     IBOV_t) -> Movimento síncrono.
   - Lag k > 0 (ex: D+1 = +1): Corr(KBW_{t+1}, IBOV_t) -> IBOV antecede / reversão KBW.
   E também reportamos a correlação de reversão do IBOV após choque do KBW.
2. Alinhamento de pregões comuns ANTES do cálculo de retornos para reduzir distorção
   de feriados assimétricos EUA/Brasil (e verificação com prewhitening AR(1)).
3. Testes formais: banda de Bartlett (±1.96/√n), teste z de Fisher para quebra
   estrutural pré vs pós-2018 e Causalidade de Granger (KBW -> IBOV).
4. Salva gráfico research/exp1_ccf.png e retorna dicionário estruturado para JSON.
"""

import os
import json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy import stats
from statsmodels.tsa.ar_model import AutoReg
from statsmodels.tsa.stattools import grangercausalitytests
from metrics_utils import carregar_diarios_kbw_ibov, BASE_DIR


def fisher_z_test(r1, n1, r2, n2):
    """Teste z de Fisher para diferença entre duas correlações independentes."""
    z1 = np.arctanh(np.clip(r1, -0.9999, 0.9999))
    z2 = np.arctanh(np.clip(r2, -0.9999, 0.9999))
    se = np.sqrt(1.0 / (n1 - 3) + 1.0 / (n2 - 3))
    z = (z2 - z1) / se
    p = 2 * (1 - stats.norm.cdf(abs(z)))
    return float(z), float(p)


def ar1_residuals(s):
    """Pré-branqueamento simples via resíduos de um AR(1)."""
    res = AutoReg(s.values, lags=1, old_names=False).fit().resid
    return pd.Series(res, index=s.index[1:])


def compute_symmetric_ccf(kbw_series, ibov_series, max_lag=5):
    """
    Convenção explícita e inequívoca:
    - lag < 0 (ex: -1): Corr(KBW_{t-|k|}, IBOV_t)  -> KBW antecipa IBOV (D-1, D-2...)
    - lag = 0:          Corr(KBW_t,       IBOV_t)  -> Síncrono (D0)
    - lag > 0 (ex: +1): Corr(KBW_{t+k},   IBOV_t)  -> IBOV antecipa KBW (D+1, D+2...)
    """
    out = {}
    for k in range(-max_lag, max_lag + 1):
        if k < 0:
            # KBW passado (t - |k|) vs IBOV atual (t)
            c = kbw_series.shift(-k).corr(ibov_series)
        elif k == 0:
            c = kbw_series.corr(ibov_series)
        else:
            # KBW futuro (t + k) vs IBOV atual (t)
            c = kbw_series.shift(-k).corr(ibov_series)
        out[k] = round(float(c), 4)
    return out


def run():
    daily = carregar_diarios_kbw_ibov().dropna()
    ret = np.log(daily / daily.shift(1)).dropna()

    df_pre = ret[ret.index < "2018-01-01"]
    df_post = ret[ret.index >= "2018-01-01"]

    max_lag = 5
    ccf_full = compute_symmetric_ccf(ret["KBW"], ret["IBOV"], max_lag=max_lag)
    ccf_pre = compute_symmetric_ccf(df_pre["KBW"], df_pre["IBOV"], max_lag=max_lag)
    ccf_post = compute_symmetric_ccf(df_post["KBW"], df_post["IBOV"], max_lag=max_lag)

    # Prewhitened (resíduos AR(1)) para robustez contra autocorrelação
    pw_pre_kbw, pw_pre_ibov = ar1_residuals(df_pre["KBW"]), ar1_residuals(df_pre["IBOV"])
    pw_post_kbw, pw_post_ibov = ar1_residuals(df_post["KBW"]), ar1_residuals(df_post["IBOV"])
    ccf_pre_pw = compute_symmetric_ccf(pw_pre_kbw, pw_pre_ibov, max_lag=max_lag)
    ccf_post_pw = compute_symmetric_ccf(pw_post_kbw, pw_post_ibov, max_lag=max_lag)

    # Bandas de Bartlett (95%)
    ci_pre = round(float(1.96 / np.sqrt(len(df_pre))), 4)
    ci_post = round(float(1.96 / np.sqrt(len(df_post))), 4)

    # Testes de Fisher pré vs pós-2018 para D-1, D0, D+1
    fisher = {}
    for lag, label in [(-1, "D-1"), (0, "D0"), (1, "D+1")]:
        z, p = fisher_z_test(ccf_pre[lag], len(df_pre), ccf_post[lag], len(df_post))
        fisher[label] = {"z": round(z, 2), "p_valor": round(p, 4)}

    # Causalidade de Granger: KBW causa-Granger IBOV? (testa lags 1..5)
    # Em statsmodels: grangercausalitytests(df[[y, x]]) testa se x causa y
    gc_full = grangercausalitytests(ret[["IBOV", "KBW"]], maxlag=5, verbose=False)
    gc_post = grangercausalitytests(df_post[["IBOV", "KBW"]], maxlag=5, verbose=False)
    granger_summary = {
        "full_p_lag1": round(float(gc_full[1][0]["ssr_ftest"][1]), 4),
        "full_p_lag5": round(float(gc_full[5][0]["ssr_ftest"][1]), 4),
        "post2018_p_lag1": round(float(gc_post[1][0]["ssr_ftest"][1]), 4),
        "post2018_p_lag5": round(float(gc_post[5][0]["ssr_ftest"][1]), 4),
    }

    # Plot limpo (D-5 até D+5, pré vs pós-2018)
    lags = list(range(-max_lag, max_lag + 1))
    lag_labels = [f"D{k:+d}" if k != 0 else "D0" for k in lags]

    fig, axes = plt.subplots(1, 2, figsize=(13, 4.6), sharey=True)
    for ax, title, ccf_d, ci, color in [
        (axes[0], f"2010–2017 (n={len(df_pre)})", ccf_pre, ci_pre, "#1A2E42"),
        (axes[1], f"2018–2026 (n={len(df_post)})", ccf_post, ci_post, "#8B6914"),
    ]:
        vals = [ccf_d[k] for k in lags]
        bars = ax.bar(lags, vals, color=color, alpha=0.82, width=0.62)
        bars[max_lag].set_color("#2D6A4F")  # Destaca D0
        ax.axhline(ci, color="#9B2226", linestyle="--", lw=1.1, label=f"Bartlett 95% (±{ci:.3f})")
        ax.axhline(-ci, color="#9B2226", linestyle="--", lw=1.1)
        ax.axhline(0, color="#0D1B2A", lw=0.8)
        ax.set_xticks(lags)
        ax.set_xticklabels(lag_labels, fontsize=8.5)
        ax.set_title(title, fontsize=11, fontweight="bold", color="#0D1B2A")
        ax.set_xlabel("Lag (D-k: KBW antecipa IBOV  |  D+k: IBOV antecipa KBW)", fontsize=8.5)
        ax.legend(fontsize=8.5, frameon=True)
        ax.grid(axis="y", alpha=0.25)
        for k, v in zip(lags, vals):
            if k in (-1, 0, 1):
                offset = 0.02 if v >= 0 else -0.045
                ax.text(k, v + offset, f"{v:+.3f}", ha="center", fontsize=8, fontweight="bold", color="#0D1B2A")

    axes[0].set_ylabel("Correlação Cruzada (CCF)", fontsize=9.5)
    fig.suptitle("Exp 1 — CCF Simétrica (D-5 a D+5): KBW (^BKX) ↔ IBOV (^BVSP)", fontsize=12.5, fontweight="bold", color="#0D1B2A")
    plt.tight_layout()
    out_img = os.path.join(BASE_DIR, "exp1_ccf.png")
    plt.savefig(out_img, dpi=150, bbox_inches="tight")
    plt.close()

    res = {
        "periodo_inicio": str(ret.index[0].date()),
        "periodo_fim": str(ret.index[-1].date()),
        "n_total": int(len(ret)),
        "n_pre": int(len(df_pre)),
        "n_post": int(len(df_post)),
        "ci_pre_95": ci_pre,
        "ci_post_95": ci_post,
        "ccf_full": {f"D{k:+d}" if k != 0 else "D0": v for k, v in ccf_full.items()},
        "ccf_pre": {f"D{k:+d}" if k != 0 else "D0": v for k, v in ccf_pre.items()},
        "ccf_post": {f"D{k:+d}" if k != 0 else "D0": v for k, v in ccf_post.items()},
        "ccf_pre_pw": {f"D{k:+d}" if k != 0 else "D0": v for k, v in ccf_pre_pw.items()},
        "ccf_post_pw": {f"D{k:+d}" if k != 0 else "D0": v for k, v in ccf_post_pw.items()},
        "fisher_pre_vs_post": fisher,
        "granger_kbw_to_ibov": granger_summary,
        "imagem": "research/exp1_ccf.png",
    }

    print("=== EXP 1: CCF SIMÉTRICA KBW <-> IBOV ===")
    print(f"Período: {res['periodo_inicio']} -> {res['periodo_fim']} (n={res['n_total']}; pré={res['n_pre']}, pós={res['n_post']})")
    print(f"Pré-2018  | D-1 (KBW->IBOV): {ccf_pre[-1]:+.4f} | D0: {ccf_pre[0]:+.4f} | D+1 (IBOV->KBW): {ccf_pre[1]:+.4f} | ±{ci_pre}")
    print(f"Pós-2018  | D-1 (KBW->IBOV): {ccf_post[-1]:+.4f} | D0: {ccf_post[0]:+.4f} | D+1 (IBOV->KBW): {ccf_post[1]:+.4f} | ±{ci_post}")
    print("Fisher pré vs pós:", json.dumps(fisher))
    print("Granger KBW -> IBOV:", json.dumps(granger_summary))
    return res


if __name__ == "__main__":
    run()
