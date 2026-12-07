"""
metrics_utils.py — Utilitários estatísticos comuns aos experimentos (Wood Capital)

Padroniza:
- Carregamento do snapshot local (research/data/) com auto_adjust=True.
- Cálculo de momentum com skip-month (L meses de formação até t-1, pulando t,
  prevendo t+1).
- Normalização cross-sectional (Z-score winsorizado em ±3σ).
- Cálculo de IC (Rank IC de Spearman como padrão + Pearson opcional).
- Estatísticas de inferência: IC médio, IC std, ICIR (mensal e anualizado),
  estatística t clássica, t Newey-West (HAC, lag=3), p-valor bilateral e hit rate.
"""

import os
import numpy as np
import pandas as pd
from scipy import stats
import statsmodels.api as sm

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")


def carregar_precos_mensais(min_fill_ratio=0.70):
    path = os.path.join(DATA_DIR, "ibov_monthly_adj.csv")
    if not os.path.exists(path):
        raise FileNotFoundError(
            f"Snapshot não encontrado em {path}. Execute 'python research/fetch_data.py' primeiro."
        )
    precos = pd.read_csv(path, index_col=0, parse_dates=True)
    if min_fill_ratio is not None:
        thresh = int(len(precos) * min_fill_ratio)
        precos = precos.dropna(thresh=thresh, axis=1)
    return precos


def carregar_diarios_kbw_ibov():
    path = os.path.join(DATA_DIR, "kbw_ibov_daily.csv")
    if not os.path.exists(path):
        raise FileNotFoundError(
            f"Snapshot não encontrado em {path}. Execute 'python research/fetch_data.py' primeiro."
        )
    return pd.read_csv(path, index_col=0, parse_dates=True)


def calcular_log_retornos(precos):
    return np.log(precos / precos.shift(1))


def momentum_skip1(ret, janela):
    """Soma de L retornos logarítmicos encerrando em t-1 (pula mês t ao prever t+1)."""
    return ret.shift(1).rolling(janela).sum()


def zscore_cross_sectional(df, clip_z=3.0):
    """Padronização cross-sectional por data com winsorização em ±clip_z."""
    mean = df.mean(axis=1)
    std = df.std(axis=1)
    z = df.sub(mean, axis=0).div(std.replace(0, np.nan), axis=0)
    if clip_z is not None:
        z = z.clip(lower=-clip_z, upper=clip_z)
    return z


def calcular_ic_serie(sinal, retorno_futuro, method="spearman", min_assets=10):
    """Calcula a série temporal de IC cross-sectional (Spearman ou Pearson)."""
    ics, datas, n_ativos = [], [], []
    datas_comuns = sinal.index.intersection(retorno_futuro.index)
    for dt in datas_comuns:
        s = sinal.loc[dt].dropna()
        r = retorno_futuro.loc[dt].dropna()
        comum = s.index.intersection(r.index)
        if len(comum) >= min_assets:
            sv = s.loc[comum]
            rv = r.loc[comum]
            if sv.nunique() < 2 or rv.nunique() < 2:
                continue
            ic = sv.corr(rv, method=method)
            if pd.notna(ic):
                ics.append(float(ic))
                datas.append(dt)
                n_ativos.append(int(len(comum)))
    return pd.Series(ics, index=datas, dtype=float), pd.Series(n_ativos, index=datas, dtype=int)


def resumo_estatistico_ic(ic_serie, nome="", nw_lags=3):
    """Estatísticas completas de inferência para uma série mensal de ICs."""
    s = ic_serie.dropna()
    n = len(s)
    if n < 3:
        return {
            "nome": nome,
            "n_meses": int(n),
            "ic_medio": None,
            "ic_std": None,
            "icir": None,
            "icir_anual": None,
            "ic_positivo_pct": None,
            "ic_acumulado": None,
            "t_stat": None,
            "p_valor": None,
            "t_nw": None,
            "p_nw": None,
        }
    mean = float(s.mean())
    std = float(s.std(ddof=1))
    icir = mean / std if std > 0 else 0.0
    t_stat = mean / (std / np.sqrt(n)) if std > 0 else 0.0
    p_val = float(2 * (1 - stats.t.cdf(abs(t_stat), df=n - 1)))

    # Newey-West HAC t-stat (regressão em constante)
    try:
        ols = sm.OLS(s.values, np.ones((n, 1))).fit(
            cov_type="HAC", cov_kwds={"maxlags": min(nw_lags, n - 2)}
        )
        t_nw = float(ols.tvalues[0])
        p_nw = float(ols.pvalues[0])
    except Exception:
        t_nw, p_nw = t_stat, p_val

    return {
        "nome": nome,
        "n_meses": int(n),
        "ic_medio": round(mean, 4),
        "ic_std": round(std, 4),
        "icir": round(icir, 4),
        "icir_anual": round(icir * np.sqrt(12), 4),
        "ic_positivo_pct": round(float((s > 0).mean() * 100), 1),
        "ic_acumulado": round(float(s.sum()), 3),
        "t_stat": round(t_stat, 2),
        "p_valor": round(p_val, 4),
        "t_nw": round(t_nw, 2),
        "p_nw": round(p_nw, 4),
    }
