"""
itauba_export.py — Wood Capital
================================
Gera itauba_data.json com todos os dados necessários para o dashboard HTML.
Execute mensalmente após o fechamento do período.

Correções aplicadas após auditoria:
- Eliminado vazamento temporal via date.today(): o filtro de momentum de entrada
  agora é ancorado em AVALIACAO_START (t-12m a t-1m antes da abertura), sem usar
  retornos futuros. O momentum mais recente (em AVALIACAO_END) é calculado à parte.
- Corrigida interpolação de {alpha}, {ibov} e {retorno} na CARTA_MENSAL.
- Limitado stop_loss estrutural ao piso físico de -95% (em vez de -2*vol < -100%).
- Atualizado AVALIACAO_END para 2026-12-07 (último fechamento disponível).
"""

import json
import warnings
from datetime import timedelta
import numpy as np
import pandas as pd
import yfinance as yf

warnings.filterwarnings("ignore")

# =============================================================================
# CONFIGURAÇÕES
# =============================================================================

CAPITAL_INICIAL  = 100_000
CALIBRACAO_START = "2025-01-01"
CALIBRACAO_END   = "2025-12-31"
AVALIACAO_START  = "2026-01-02"
AVALIACAO_END    = "2026-12-07"  # ← último fechamento disponível (dez/2026)

# Momentum 12-1 de ENTRADA (ancorado estritamente antes de AVALIACAO_START)
ref_entrada     = pd.Timestamp(AVALIACAO_START)
MOM_ENT_START   = (ref_entrada - timedelta(days=365)).strftime("%Y-%m-%d")
MOM_ENT_END     = (ref_entrada - timedelta(days=30)).strftime("%Y-%m-%d")

# Momentum 12-1 ATUAL (ancorado em AVALIACAO_END, apenas para monitoramento)
ref_atual       = pd.Timestamp(AVALIACAO_END)
MOM_ATU_START   = (ref_atual - timedelta(days=365)).strftime("%Y-%m-%d")
MOM_ATU_END     = (ref_atual - timedelta(days=30)).strftime("%Y-%m-%d")

TICKERS = [
    "BPAC11.SA", "ROXO34.SA", "INBR32.SA", "VALE3.SA",  "PETR4.SA",
    "ENEV3.SA",  "EQTL3.SA",  "EGIE3.SA",  "AZZA3.SA",  "KEPL3.SA",
    "TOTS3.SA",  "WEGE3.SA",  "GMAT3.SA",
]

PILARES = {
    "GMAT3":  "Varejo/Consumo",
    "WEGE3":  "Energia",
    "ENEV3":  "Energia",
    "EGIE3":  "Energia",
    "EQTL3":  "Energia",
    "VALE3":  "Commodities",
    "PETR4":  "Commodities",
    "KEPL3":  "Commodities",
    "BPAC11": "Financeiro/Digital",
    "TOTS3":  "Financeiro/Digital",
    "ROXO34": "Financeiro/Digital",
    "INBR32": "Financeiro/Digital",
    "AZZA3":  "Varejo/Consumo",
}

STATUS = {
    "GMAT3":  "Hold",
    "WEGE3":  "Hold",
    "ENEV3":  "Watch",
    "EGIE3":  "Watch",
    "EQTL3":  "Hold",
    "VALE3":  "Hold",
    "PETR4":  "Hold",
    "KEPL3":  "Watch",
    "BPAC11": "Hold",
    "TOTS3":  "Watch",
    "ROXO34": "Hold",
    "INBR32": "Watch",
    "AZZA3":  "Hold",
}

LOG = [
    {
        "data": "Jan 2026",
        "tipo": "Abertura",
        "descricao": "Montagem da carteira v1 — 13 ativos, 4 pilares",
        "motivo": "Inverse Volatility calibrado em 2025 + filtro Momentum 12-1 ancorado na abertura. Capital inicial R$ 100.000.",
        "resultado": "—",
    },
    {
        "data": "Fev 2026",
        "tipo": "Saída",
        "descricao": "NEOE3 → EQTL3",
        "motivo": "OPA da Neoenergia sem upside residual. Equatorial como substituta estrutural no pilar energia.",
        "resultado": "-0.4%",
    },
    {
        "data": "Dez 2026",
        "tipo": "Revisão",
        "descricao": "Atualização de marcação a mercado (Jan–Dez 2026)",
        "motivo": "Correção de vazamento temporal (date.today()) e fechamento anual acumulado vs IBOV.",
        "resultado": "Atualiz.",
    },
]

CARTA_MENSAL = {
    "titulo": "Jan–Dez 2026 — Marcação acumulada do portfólio estrutural",
    "data": "Dez 2026",
    "corpo": [
        "Atualização acumulada do Fundo Itaúba desde a abertura em janeiro de 2026 até o último pregão disponível de dezembro de 2026, sob regime buy-and-hold dos pesos calibrados na abertura (Inverse Volatility 2025 + filtro Momentum 12-1 ancorado em jan/2026, sem vazamento temporal).",
        "No período, o portfólio acumulou {retorno} contra {ibov} do IBOVESPA, resultando em alpha de {alpha} e drawdown máximo de {dd_max}.",
        "Os pesos e stops foram auditados: ativos com momentum 12-1 negativo na abertura receberam metade do peso base, e o stop estrutural de -2x volatilidade anualizada passou a respeitar o limite físico de -95%."
    ],
}

# =============================================================================
# COLETA E CÁLCULO
# =============================================================================

print("Baixando dados do Itaúba (2025 -> Dez/2026)...")

# Nota: INBR32 foi encerrado na B3 em out/2026 (migrado 1:1 para INBR34 / INTR).
# Para manter série contínua em BRL sem quebra em 2025–2026, usamos INTR * USDBRL=X.
TICKERS_B3 = [t for t in TICKERS if t != "INBR32.SA"]

def baixar_com_inter_brl(start, end):
    df_b3 = yf.download(TICKERS_B3, start=start, end=end, auto_adjust=True, progress=False)["Close"]
    intr_usd = yf.download("INTR", start=start, end=end, auto_adjust=True, progress=False)["Close"]
    fx = yf.download("USDBRL=X", start=start, end=end, auto_adjust=True, progress=False)["Close"]
    if isinstance(intr_usd, pd.DataFrame):
        intr_usd = intr_usd.squeeze()
    if isinstance(fx, pd.DataFrame):
        fx = fx.squeeze()
    inter_brl = (intr_usd * fx.reindex(intr_usd.index).ffill().bfill()).rename("INBR32.SA")
    df_all = df_b3.join(inter_brl, how="left")
    df_all.ffill(inplace=True)
    df_all.bfill(inplace=True)
    return df_all[TICKERS]

data_cal     = baixar_com_inter_brl(CALIBRACAO_START, CALIBRACAO_END)
data_aval    = baixar_com_inter_brl(AVALIACAO_START,  AVALIACAO_END)
data_mom_ent = baixar_com_inter_brl(MOM_ENT_START,    MOM_ENT_END)
data_mom_atu = baixar_com_inter_brl(MOM_ATU_START,    MOM_ATU_END)
ibov         = yf.download("^BVSP", start=AVALIACAO_START, end=AVALIACAO_END, auto_adjust=True, progress=False)["Close"]

if isinstance(ibov, pd.DataFrame):
    ibov = ibov.squeeze()

ibov = ibov.ffill().bfill()

# Alinha datas de avaliação entre carteira e IBOV
datas_comuns = data_aval.index.intersection(ibov.index)
data_aval = data_aval.loc[datas_comuns]
ibov = ibov.loc[datas_comuns]

# Volatilidade (calibrada em 2025) e pesos base
retornos_cal = data_cal.pct_change().dropna()
vol          = retornos_cal.std()
vol_anual    = vol * np.sqrt(252)
inv_vol      = 1 / vol
pesos_base   = inv_vol / inv_vol.sum()

def calc_mom_dict(df_m):
    out = {}
    for t in TICKERS:
        if t in df_m.columns:
            s = df_m[t].dropna()
            out[t] = float((s.iloc[-1] / s.iloc[0]) - 1) if len(s) >= 2 and s.iloc[0] > 0 else np.nan
        else:
            out[t] = np.nan
    return out

mom_entrada = calc_mom_dict(data_mom_ent)
mom_atual   = calc_mom_dict(data_mom_atu)

# Pesos ajustados usando APENAS o momentum conhecido na abertura (sem look-ahead!)
pesos_ajustados = {}
for t in TICKERS:
    sc = mom_entrada.get(t, np.nan)
    pesos_ajustados[t] = float(pesos_base[t]) if (pd.isna(sc) or sc >= 0) else float(pesos_base[t]) * 0.5

total_peso = sum(pesos_ajustados.values())
pesos_ajustados = {t: p / total_peso for t, p in pesos_ajustados.items()}

# Performance buy-and-hold com execução DIÁRIA de stop-loss estrutural (-2x vol anual, piso -95%)
precos_ini = data_aval.iloc[0]
precos_fim = data_aval.iloc[-1]
stop_loss  = np.maximum(-2.0 * vol_anual, -0.95)  # piso físico -95%

patrimonio = 0.0
ativos = []
valor_diario_por_ativo = pd.DataFrame(index=data_aval.index, columns=TICKERS, dtype=float)

for t in TICKERS:
    ticker_clean  = t.replace(".SA", "")
    peso          = pesos_ajustados[t]
    valor_alocado = CAPITAL_INICIAL * peso
    p_ini         = float(precos_ini[t])
    s_preco       = data_aval[t]
    s_ret_cum     = (s_preco / p_ini) - 1.0
    s_valor       = valor_alocado * (1.0 + s_ret_cum)

    # Verifica diariamente se o retorno acumulado desde a entrada cruzou o stop_loss
    hits = s_ret_cum[s_ret_cum <= float(stop_loss[t])]
    if len(hits) > 0:
        dt_stop       = hits.index[0]
        p_fim         = float(s_preco.loc[dt_stop])
        retorno       = float(s_ret_cum.loc[dt_stop])
        valor_final   = valor_alocado * (1.0 + retorno)
        s_valor.loc[dt_stop:] = valor_final  # posição vai para caixa após o stop
        stop_atingido = True
        data_stop     = str(dt_stop.date())
    else:
        p_fim         = float(precos_fim[t])
        retorno       = (p_fim / p_ini) - 1.0
        valor_final   = valor_alocado * (1.0 + retorno)
        stop_atingido = False
        data_stop     = None

    valor_diario_por_ativo[t] = s_valor
    patrimonio   += valor_final
    sc_atu        = mom_atual.get(t, np.nan)
    sc_ent        = mom_entrada.get(t, np.nan)

    ativos.append({
        "ticker":           ticker_clean,
        "pilar":            PILARES.get(ticker_clean, "—"),
        "status":           "Stop" if stop_atingido else STATUS.get(ticker_clean, "—"),
        "peso_base":        round(float(pesos_base[t]) * 100, 2),
        "peso_final":       round(float(peso) * 100, 2),
        "vol_anual":        round(float(vol_anual[t]) * 100, 2),
        "momentum_entrada": round(float(sc_ent) * 100, 2) if not pd.isna(sc_ent) else None,
        "momentum":         round(float(sc_atu) * 100, 2) if not pd.isna(sc_atu) else None,
        "mom_status":       "Positivo" if (not pd.isna(sc_atu) and sc_atu >= 0) else "Negativo",
        "preco_entrada":    round(p_ini, 2),
        "preco_atual":      round(p_fim, 2),
        "retorno":          round(float(retorno) * 100, 2),
        "valor_final":      round(float(valor_final), 2),
        "stop_pct":         round(float(stop_loss[t]) * 100, 2),
        "stop_atingido":    stop_atingido,
        "data_stop":        data_stop,
    })

# Curva exata buy-and-hold com stop-loss diário
valor_diario_carteira = valor_diario_por_ativo.sum(axis=1)
curva_carteira = (valor_diario_carteira / CAPITAL_INICIAL) * 100.0
curva_ibov     = (ibov / float(ibov.iloc[0])) * 100.0

retorno_carteira_diario = curva_carteira.pct_change().dropna()

# Drawdown
peak_c = curva_carteira.cummax()
peak_i = curva_ibov.cummax()
dd_c   = (curva_carteira - peak_c) / peak_c * 100.0
dd_i   = (curva_ibov - peak_i) / peak_i * 100.0

datas_mensais   = curva_carteira.resample("ME").last()
labels_grafico  = ["Início"] + [d.strftime("%b/%y") for d in datas_mensais.index]
curva_c_grafico = [100.0] + [round(float(v), 2) for v in datas_mensais.values]
curva_i_grafico = [100.0] + [round(float(v), 2) for v in curva_ibov.resample("ME").last().values]
dd_c_grafico    = [0.0]   + [round(float(v), 2) for v in dd_c.resample("ME").last().values]
dd_i_grafico    = [0.0]   + [round(float(v), 2) for v in dd_i.resample("ME").last().values]

retorno_total  = (patrimonio / CAPITAL_INICIAL) - 1.0
retorno_ibov_t = float(ibov.iloc[-1] / ibov.iloc[0]) - 1.0
alpha          = retorno_total - retorno_ibov_t
dd_max         = float(dd_c.min())
vol_carteira   = float(retorno_carteira_diario.std() * np.sqrt(252) * 100.0)
data_fim_real  = str(data_aval.index[-1].date())
data_ini_real  = str(data_aval.index[0].date())

# Contribuição ponderada por pilar
pilar_ret  = {}
pilar_peso = {}
for a in ativos:
    p = a["pilar"]
    pilar_ret[p]  = pilar_ret.get(p, 0.0)  + a["retorno"] * (a["peso_final"] / 100.0)
    pilar_peso[p] = pilar_peso.get(p, 0.0) + a["peso_final"]

pilares_dados = [
    {"pilar": k, "retorno": round(pilar_ret[k], 2), "peso": round(pilar_peso[k], 2)}
    for k in pilar_ret
]

def interpola(txt):
    return (
        txt.replace("{alpha}",   f"{'+' if alpha * 100 >= 0 else ''}{alpha * 100:.2f}%")
           .replace("{ibov}",    f"{'+' if retorno_ibov_t * 100 >= 0 else ''}{retorno_ibov_t * 100:.2f}%")
           .replace("{retorno}", f"{'+' if retorno_total * 100 >= 0 else ''}{retorno_total * 100:.2f}%")
           .replace("{dd_max}",  f"{dd_max:.2f}%")
    )

carta_final = {
    "titulo": CARTA_MENSAL["titulo"],
    "data":   CARTA_MENSAL["data"],
    "corpo":  [interpola(p) for p in CARTA_MENSAL["corpo"]],
}

output = {
    "meta": {
        "fundo": "Itaúba",
        "estrategia": "Inverse Volatility + Filtro Momentum 12-1 (Entrada)",
        "capital_inicial": CAPITAL_INICIAL,
        "patrimonio_atual": round(patrimonio, 2),
        "retorno_acumulado": round(retorno_total * 100, 2),
        "retorno_ibov": round(retorno_ibov_t * 100, 2),
        "alpha": round(alpha * 100, 2),
        "drawdown_max": round(dd_max, 2),
        "volatilidade_anual": round(vol_carteira, 2),
        "periodo_inicio": data_ini_real,
        "periodo_fim": data_fim_real,
        "n_ativos": len(TICKERS),
        "benchmark": "IBOV",
    },
    "curva": {
        "labels":      labels_grafico,
        "carteira":    curva_c_grafico,
        "ibov":        curva_i_grafico,
        "dd_carteira": dd_c_grafico,
        "dd_ibov":     dd_i_grafico,
    },
    "ativos": ativos,
    "pilares": pilares_dados,
    "log": LOG,
    "carta_mensal": carta_final,
}

with open("itauba_data.json", "w", encoding="utf-8") as f:
    json.dump(output, f, ensure_ascii=False, indent=2)

print(f"\n✓ itauba_data.json exportado ({data_ini_real} -> {data_fim_real}).")
print(f"  Patrimônio: R$ {patrimonio:,.2f} | Retorno: {retorno_total*100:+.2f}% | IBOV: {retorno_ibov_t*100:+.2f}% | Alpha: {alpha*100:+.2f}%")
print(f"  Vol Anual:  {vol_carteira:.2f}% | Drawdown Máx: {dd_max:.2f}%")
