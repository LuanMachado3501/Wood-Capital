"""
cumaru_export.py — Wood Capital
================================
Gera cumaru_data.json com todos os dados necessários para o dashboard HTML.

Correções aplicadas após auditoria:
- Eliminado vazamento temporal (look-ahead): a seleção inicial (Momentum 12-1
  e volatilidade) agora usa ESTRITAMENTE dados anteriores à abertura em
  AVALIACAO_START ('2026-03-01'), sem depender de date.today() nem de retornos
  posteriores à abertura.
- Curva de patrimônio calculada exatamente pelas cotas adquiridas na abertura
  (evitando distorção de pesos fixos diários implícitos em dot(pesos_series)).
- Limitado stop_loss estrutural ao piso físico de -95% (antes PCAR3 dava -125.8%).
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
AVALIACAO_START  = "2026-03-01"           # Abertura do Cumaru
AVALIACAO_END    = "2026-12-07"           # ← último fechamento disponível (dez/2026)

# Janela de seleção estritamente ANTERIOR à abertura (sem look-ahead!)
ref_abertura     = pd.Timestamp(AVALIACAO_START)
JANELA_START     = (ref_abertura - timedelta(days=400)).strftime("%Y-%m-%d")
JANELA_END       = AVALIACAO_START

# =============================================================================
# UNIVERSO IBOV POR SETOR
# =============================================================================

IBOV_UNIVERSE = {
    "Petróleo e Gás":    ["PETR4.SA", "PETR3.SA", "PRIO3.SA", "RECV3.SA", "ENEV3.SA"],
    "Mineração":         ["VALE3.SA", "CMIN3.SA", "CSNA3.SA"],
    "Siderurgia":        ["GGBR4.SA", "USIM5.SA", "GOAU4.SA"],
    "Energia Elétrica":  ["EGIE3.SA", "NEOE3.SA", "CPFE3.SA", "ENGI11.SA", "EQTL3.SA", "CMIG4.SA"],
    "Bancos":            ["ITUB4.SA", "BBDC4.SA", "BBAS3.SA", "SANB11.SA", "BPAC11.SA"],
    "Fintechs":          ["ROXO34.SA", "INBR32.SA"],
    "Seguros":           ["BBSE3.SA", "IRBR3.SA", "PSSA3.SA"],
    "Varejo":            ["MGLU3.SA", "AZZA3.SA", "LREN3.SA"],
    "Alimentos":         ["ABEV3.SA", "BEEF3.SA", "BRFS3.SA", "JBSS3.SA"],
    "Saúde":             ["RDOR3.SA", "HAPV3.SA", "HYPE3.SA", "FLRY3.SA", "RADL3.SA"],
    "Telecom":           ["VIVT3.SA", "TIMS3.SA"],
    "Tecnologia":        ["TOTS3.SA", "LWSA3.SA", "CASH3.SA"],
    "Construção Civil":  ["CYRE3.SA", "MRVE3.SA", "EVEN3.SA", "DIRR3.SA", "EZTC3.SA"],
    "Logística":         ["RAIL3.SA", "ECOR3.SA", "AZUL4.SA"],
    "Agro/Insumos":      ["KEPL3.SA", "SLCE3.SA", "RANI3.SA", "AGRO3.SA"],
    "Papel e Celulose":  ["SUZB3.SA", "KLBN11.SA"],
    "Utilidades":        ["SBSP3.SA", "CSMG3.SA", "SAPR11.SA"],
    "Indústria":         ["WEGE3.SA", "ROMI3.SA"],
    "Distribuição":      ["GMAT3.SA", "ASAI3.SA", "PCAR3.SA"],
    "Shoppings":         ["MULT3.SA", "IGTI11.SA"],
}

ALL_TICKERS = sorted({t for tickers in IBOV_UNIVERSE.values() for t in tickers})

LOG = [
    {
        "data": "Mar 2026",
        "tipo": "Abertura",
        "descricao": "Montagem da carteira Cumaru — Momentum 12-1 puro, universo IBOV",
        "motivo": "Top 2 por setor com momentum 12-1 positivo na abertura (sem vazamento temporal). Pesos Inverse Volatility. Capital inicial R$ 100.000.",
        "resultado": "—",
    },
    {
        "data": "Dez 2026",
        "tipo": "Revisão",
        "descricao": "Atualização acumulada (Mar–Dez 2026) — acompanhamento sem rebalanceamento intermediário",
        "motivo": "Marcação a mercado da carteira original aberta em março de 2026 até o último fechamento disponível.",
        "resultado": "Atualiz.",
    },
]

CARTA_MENSAL = {
    "titulo": "Mar–Dez 2026 — Acompanhamento acumulado do Cumaru",
    "data": "Dez 2026",
    "corpo": [
        "O Cumaru abriu em março de 2026 com {n_ativos} ativos distribuídos em {n_setores} setores da B3, selecionados exclusivamente por momentum 12-1 positivo medido antes da abertura e ponderados por Inverse Volatility.",
        "Mantendo a carteira original aberta em março (sem rebalanceamentos manuais intermediários), o fundo acumulou {retorno} até dezembro de 2026 contra {ibov} do IBOVESPA (alpha de {alpha}).",
        "A correção metodológica eliminou o vazamento de dados futuros que existia na janela de seleção original e limitou o stop estrutural ao piso físico de -95%."
    ],
}

# =============================================================================
# COLETA E SELEÇÃO NA ABERTURA (SEM LOOK-AHEAD)
# =============================================================================

print("Baixando dados do Cumaru (seleção pré-Mar/2026 + avaliação até Dez/2026)...")

data_janela = yf.download(
    ALL_TICKERS,
    start=JANELA_START,
    end=JANELA_END,
    auto_adjust=True,
    progress=False,
)["Close"]

data_janela = data_janela.dropna(axis=1, thresh=200)
data_janela.ffill(inplace=True)
tickers_disponiveis = list(data_janela.columns)

idx      = data_janela.index
data_12m = ref_abertura - timedelta(days=365)
data_1m  = ref_abertura - timedelta(days=30)

def idx_mais_proximo(datas_index, data_alvo):
    return int(np.abs(datas_index - data_alvo).argmin())

i_12m = idx_mais_proximo(idx, data_12m)
i_1m  = idx_mais_proximo(idx, data_1m)

momentum_scores = {}
for t in tickers_disponiveis:
    p_12m = data_janela[t].iloc[i_12m]
    p_1m  = data_janela[t].iloc[i_1m]
    if pd.isna(p_12m) or pd.isna(p_1m) or p_12m <= 0:
        momentum_scores[t] = np.nan
    else:
        momentum_scores[t] = float((p_1m / p_12m) - 1.0)

# Seleção top 2 por setor com momentum positivo na abertura
ativos_selecionados = []
for setor, tickers in IBOV_UNIVERSE.items():
    candidatos = []
    for t in tickers:
        if t not in tickers_disponiveis:
            continue
        score = momentum_scores.get(t, np.nan)
        if not pd.isna(score) and score > 0:
            candidatos.append((t, score))
    candidatos.sort(key=lambda x: x[1], reverse=True)
    ativos_selecionados.extend([t for t, _ in candidatos[:2]])

# Pesos Inverse Volatility (sobre janela pré-abertura)
retornos = data_janela[ativos_selecionados].pct_change().dropna()
vol      = retornos.std()
vol      = vol[vol > 0].dropna()
ativos_validos = [t for t in ativos_selecionados if t in vol.index]

# =============================================================================
# PERFORMANCE (Mar/2026 -> Dez/2026)
# =============================================================================

data_aval = yf.download(
    ativos_validos,
    start=AVALIACAO_START,
    end=AVALIACAO_END,
    auto_adjust=True,
    progress=False,
)["Close"]
data_aval = data_aval.dropna(axis=1, how="all")
data_aval.ffill(inplace=True)
data_aval.bfill(inplace=True)

# Garante apenas tickers com cotação válida na avaliação
ativos_validos = [t for t in ativos_validos if t in data_aval.columns and float(data_aval[t].iloc[0]) > 0]
inv_vol = 1.0 / vol[ativos_validos]
pesos   = inv_vol / inv_vol.sum()

ibov = yf.download("^BVSP", start=AVALIACAO_START, end=AVALIACAO_END, auto_adjust=True, progress=False)["Close"]
if isinstance(ibov, pd.DataFrame):
    ibov = ibov.squeeze()
ibov = ibov.ffill().bfill()

datas_comuns = data_aval.index.intersection(ibov.index)
data_aval = data_aval.loc[datas_comuns]
ibov = ibov.loc[datas_comuns]

precos_ini = data_aval.iloc[0]
precos_fim = data_aval.iloc[-1]
stop_loss  = np.maximum(-2.0 * vol[ativos_validos] * np.sqrt(252), -0.95)

patrimonio = 0.0
ativos_out = []
valor_diario_por_ativo = pd.DataFrame(index=data_aval.index, columns=ativos_validos, dtype=float)

for t in ativos_validos:
    ticker_clean  = t.replace(".SA", "")
    peso          = float(pesos[t])
    valor_alocado = CAPITAL_INICIAL * peso
    preco_entrada = float(precos_ini[t])
    cotas         = valor_alocado / preco_entrada
    s_preco       = data_aval[t]
    s_ret_cum     = (s_preco / preco_entrada) - 1.0
    s_valor       = valor_alocado * (1.0 + s_ret_cum)

    # Execução diária do stop-loss estrutural (-2x vol anual, piso -95%)
    hits = s_ret_cum[s_ret_cum <= float(stop_loss[t])]
    if len(hits) > 0:
        dt_stop       = hits.index[0]
        preco_atual   = float(s_preco.loc[dt_stop])
        retorno       = float(s_ret_cum.loc[dt_stop])
        valor_atual   = valor_alocado * (1.0 + retorno)
        s_valor.loc[dt_stop:] = valor_atual
        stop_atingido = True
        data_stop     = str(dt_stop.date())
    else:
        preco_atual   = float(precos_fim[t])
        retorno       = (preco_atual / preco_entrada) - 1.0
        valor_atual   = valor_alocado * (1.0 + retorno)
        stop_atingido = False
        data_stop     = None

    valor_diario_por_ativo[t] = s_valor
    patrimonio   += valor_atual
    vol_anual     = float(vol[t] * np.sqrt(252))
    score         = momentum_scores.get(t, np.nan)
    setor_ativo   = next((s for s, ts in IBOV_UNIVERSE.items() if t in ts), "N/A")

    ativos_out.append({
        "ticker":        ticker_clean,
        "setor":         setor_ativo,
        "peso":          round(peso * 100, 2),
        "score_mom":     round(float(score) * 100, 2) if not pd.isna(score) else None,
        "preco_entrada": round(preco_entrada, 2),
        "preco_atual":   round(preco_atual, 2),
        "cotas":         round(cotas, 4),
        "valor_alocado": round(valor_alocado, 2),
        "valor_atual":   round(valor_atual, 2),
        "vol_anual":     round(vol_anual * 100, 2),
        "stop_pct":      round(float(stop_loss[t]) * 100, 2),
        "retorno":       round(retorno * 100, 2),
        "stop_atingido": stop_atingido,
        "data_stop":     data_stop,
    })

# Curva exata buy-and-hold com execução diária de stop-loss
valor_diario = valor_diario_por_ativo.sum(axis=1)
curva_c = (valor_diario / CAPITAL_INICIAL) * 100.0
curva_i = (ibov / float(ibov.iloc[0])) * 100.0
retorno_carteira_diario = curva_c.pct_change().dropna()

peak_c = curva_c.cummax()
peak_i = curva_i.cummax()
dd_c   = (curva_c - peak_c) / peak_c * 100.0
dd_i   = (curva_i - peak_i) / peak_i * 100.0

datas_mensais  = curva_c.resample("ME").last()
labels_grafico = ["Início"] + [d.strftime("%b/%y") for d in datas_mensais.index]
curva_c_graf   = [100.0] + [round(float(v), 2) for v in datas_mensais.values]
curva_i_graf   = [100.0] + [round(float(v), 2) for v in curva_i.resample("ME").last().values]
dd_c_graf      = [0.0]   + [round(float(v), 2) for v in dd_c.resample("ME").last().values]
dd_i_graf      = [0.0]   + [round(float(v), 2) for v in dd_i.resample("ME").last().values]

retorno_total  = (patrimonio / CAPITAL_INICIAL) - 1.0
retorno_ibov_t = float(ibov.iloc[-1] / ibov.iloc[0]) - 1.0
alpha          = retorno_total - retorno_ibov_t
dd_max         = float(dd_c.min())
vol_carteira   = float(retorno_carteira_diario.std() * np.sqrt(252) * 100.0)
data_ini_real  = str(data_aval.index[0].date())
data_fim_real  = str(data_aval.index[-1].date())

setor_ret  = {}
setor_peso = {}
for a in ativos_out:
    s = a["setor"]
    setor_ret[s]  = setor_ret.get(s, 0.0)  + a["retorno"] * (a["peso"] / 100.0)
    setor_peso[s] = setor_peso.get(s, 0.0) + a["peso"]

setores_dados = sorted(
    [{"setor": k, "retorno": round(setor_ret[k], 2), "peso": round(setor_peso[k], 2)} for k in setor_ret],
    key=lambda x: x["peso"],
    reverse=True,
)

n_ativos  = len(ativos_validos)
n_setores = len(set(a["setor"] for a in ativos_out))

def interpola(txt):
    return (
        txt.replace("{alpha}",     f"{'+' if alpha * 100 >= 0 else ''}{alpha * 100:.2f}%")
           .replace("{ibov}",      f"{'+' if retorno_ibov_t * 100 >= 0 else ''}{retorno_ibov_t * 100:.2f}%")
           .replace("{retorno}",   f"{'+' if retorno_total * 100 >= 0 else ''}{retorno_total * 100:.2f}%")
           .replace("{n_ativos}",  str(n_ativos))
           .replace("{n_setores}", str(n_setores))
    )

carta_final = {
    "titulo": CARTA_MENSAL["titulo"],
    "data":   CARTA_MENSAL["data"],
    "corpo":  [interpola(p) for p in CARTA_MENSAL["corpo"]],
}

output = {
    "meta": {
        "fundo":              "Cumaru",
        "estrategia":         "Momentum 12-1 Puro · Top 2 por Setor IBOV · Inverse Volatility",
        "capital_inicial":    CAPITAL_INICIAL,
        "patrimonio_atual":   round(patrimonio, 2),
        "retorno_acumulado":  round(retorno_total * 100, 2),
        "retorno_ibov":       round(retorno_ibov_t * 100, 2),
        "alpha":              round(alpha * 100, 2),
        "drawdown_max":       round(dd_max, 2),
        "volatilidade_anual": round(vol_carteira, 2),
        "periodo_inicio":     data_ini_real,
        "periodo_fim":        data_fim_real,
        "n_ativos":           n_ativos,
        "n_setores":          n_setores,
        "benchmark":          "IBOV",
        "proxima_rebal":      (pd.Timestamp(data_fim_real) + timedelta(days=30)).strftime("%d/%m/%Y"),
    },
    "curva": {
        "labels":      labels_grafico,
        "carteira":    curva_c_graf,
        "ibov":        curva_i_graf,
        "dd_carteira": dd_c_graf,
        "dd_ibov":     dd_i_graf,
    },
    "ativos":       ativos_out,
    "setores":      setores_dados,
    "log":          LOG,
    "carta_mensal": carta_final,
}

with open("cumaru_data.json", "w", encoding="utf-8") as f:
    json.dump(output, f, ensure_ascii=False, indent=2)

print(f"\n✓ cumaru_data.json exportado ({data_ini_real} -> {data_fim_real}).")
print(f"  Patrimônio: R$ {patrimonio:,.2f} | Retorno: {retorno_total*100:+.2f}% | IBOV: {retorno_ibov_t*100:+.2f}% | Alpha: {alpha*100:+.2f}%")
print(f"  Ativos: {n_ativos} | Setores: {n_setores} | Vol Anual: {vol_carteira:.2f}% | DD Máx: {dd_max:.2f}%")
