import pandas as pd
import numpy as np
import yfinance as yf
import matplotlib.pyplot as plt
from itertools import product
from setores import setores

# ─────────────────────────────────────────
# DADOS
# ─────────────────────────────────────────
tickers_ibov = list(setores.keys())

print("Baixando dados...")
precos = yf.download(tickers_ibov, start="2010-01-01", end="2026-03-01", interval="1mo")["Close"]
precos = precos.dropna(thresh=int(len(precos) * 0.7), axis=1)
tickers_ok = [t for t in precos.columns if t in setores]
precos = precos[tickers_ok]
print(f"Ativos validos: {len(tickers_ok)}")

ret = np.log(precos / precos.shift(1))

# ─────────────────────────────────────────
# MOMENTUM NORMALIZADO
# ─────────────────────────────────────────
def momentum(ret, janela):
    return ret.shift(1).rolling(janela).sum()

def normalizar(mom):
    return mom.sub(mom.mean(axis=1), axis=0).div(mom.std(axis=1), axis=0)

mom = {
    3:  normalizar(momentum(ret, 3)),
    6:  normalizar(momentum(ret, 6)),
    12: normalizar(momentum(ret, 12)),
    24: normalizar(momentum(ret, 24)),
}

ret_futuro = ret.shift(-1)

# ─────────────────────────────────────────
# IC
# ─────────────────────────────────────────
def calcular_ic_serie(sinal, retorno):
    ics, datas = [], []
    for data in sinal.index:
        s = sinal.loc[data].dropna()
        r = retorno.loc[data].dropna()
        comum = s.index.intersection(r.index)
        if len(comum) >= 10:
            ics.append(s[comum].corr(r[comum]))
            datas.append(data)
    return pd.Series(ics, index=datas)

def ic_periodo(w3, w6, w12, w24, idx):
    comp = w3*mom[3].loc[idx] + w6*mom[6].loc[idx] + w12*mom[12].loc[idx] + w24*mom[24].loc[idx]
    return calcular_ic_serie(comp, ret_futuro.loc[idx])

# ─────────────────────────────────────────
# GRID DE PESOS
# ─────────────────────────────────────────
pesos_opcoes = [0.0, 0.1, 0.2, 0.3, 0.4, 0.5]
combos_validas = [
    (w3, w6, w12, w24)
    for w3, w6, w12, w24 in product(pesos_opcoes, repeat=4)
    if abs(w3 + w6 + w12 + w24 - 1.0) <= 0.01 and w3 <= 0.2
]
print(f"Combinacoes validas: {len(combos_validas)}")

# ─────────────────────────────────────────
# WALK-FORWARD
# ─────────────────────────────────────────
# Parametros
JANELA_TREINO = 36   # meses para otimizar pesos
JANELA_TESTE  = 1    # meses para aplicar (expanding ou rolling — aqui rolling)

# Periodo disponivel apos warmup do momentum (24m) + treino (36m)
todas_datas = ret_futuro.dropna(how="all").index
datas_validas = todas_datas[24 + JANELA_TREINO:]  # inicio possivel do teste

print(f"\nWalk-forward: {len(datas_validas)} meses de teste OOS")
print(f"Periodo OOS: {datas_validas[0].date()} → {datas_validas[-1].date()}")
print("Rodando walk-forward (pode demorar ~2-3min)...")

resultados_oos = []
pesos_historico = []

for i, data_teste in enumerate(datas_validas):
    # Janela de treino: 36 meses anteriores
    pos_atual = list(todas_datas).index(data_teste)
    idx_treino = todas_datas[pos_atual - JANELA_TREINO : pos_atual]

    # Otimiza pesos no treino (criterio: IC Sharpe)
    melhor_sharpe = -np.inf
    melhor_combo  = (0.0, 0.2, 0.5, 0.3)  # fallback = resultado Exp3

    for w3, w6, w12, w24 in combos_validas:
        ic_tr = ic_periodo(w3, w6, w12, w24, idx_treino)
        if len(ic_tr) < 10:
            continue
        sh = ic_tr.mean() / ic_tr.std()
        if sh > melhor_sharpe:
            melhor_sharpe = sh
            melhor_combo  = (w3, w6, w12, w24)

    # Aplica pesos no mes de teste
    w3, w6, w12, w24 = melhor_combo
    ic_oos = ic_periodo(w3, w6, w12, w24, [data_teste])

    if len(ic_oos) > 0:
        resultados_oos.append({"data": data_teste, "IC": ic_oos.iloc[0]})

    pesos_historico.append({
        "data": data_teste,
        "w3": w3, "w6": w6, "w12": w12, "w24": w24,
        "sharpe_treino": melhor_sharpe
    })

    if (i + 1) % 12 == 0:
        print(f"  {i+1}/{len(datas_validas)} meses processados...")

# ─────────────────────────────────────────
# BENCHMARKS NO MESMO PERIODO OOS
# ─────────────────────────────────────────
ic_oos_df    = pd.DataFrame(resultados_oos).set_index("data")
pesos_df     = pd.DataFrame(pesos_historico).set_index("data")
idx_oos      = ic_oos_df.index

ic_12_oos    = calcular_ic_serie(mom[12].loc[idx_oos], ret_futuro.loc[idx_oos])
ic_igual_oos = calcular_ic_serie(
    (mom[3].loc[idx_oos] + mom[6].loc[idx_oos] +
     mom[12].loc[idx_oos] + mom[24].loc[idx_oos]) / 4,
    ret_futuro.loc[idx_oos]
)
# Melhor combo in-sample fixo (Exp3) aplicado OOS
ic_insample_fixo = calcular_ic_serie(
    0.0*mom[3].loc[idx_oos] + 0.2*mom[6].loc[idx_oos] +
    0.5*mom[12].loc[idx_oos] + 0.3*mom[24].loc[idx_oos],
    ret_futuro.loc[idx_oos]
)

# ─────────────────────────────────────────
# METRICAS RESUMO
# ─────────────────────────────────────────
def resumo(ic_serie, nome):
    return {
        "Estrategia":    nome,
        "IC_medio":      round(ic_serie.mean(), 4),
        "IC_std":        round(ic_serie.std(), 4),
        "IC_sharpe":     round(ic_serie.mean() / ic_serie.std(), 4),
        "IC_positivo_%": round((ic_serie > 0).mean() * 100, 1),
        "N_meses":       len(ic_serie),
    }

metricas = pd.DataFrame([
    resumo(ic_oos_df["IC"],    "Walk-forward OOS"),
    resumo(ic_12_oos,          "12m puro OOS"),
    resumo(ic_igual_oos,       "Equal-weight OOS"),
    resumo(ic_insample_fixo,   "Pesos Exp3 fixos OOS"),
])
print("\n── Metricas OOS ──────────────────────────────────")
print(metricas.to_string(index=False))

# ─────────────────────────────────────────
# PLOTS
# ─────────────────────────────────────────
fig, axes = plt.subplots(3, 1, figsize=(14, 14))

# 1) IC acumulado OOS
ax = axes[0]
ax.plot(ic_12_oos.index,        ic_12_oos.cumsum(),        label="12m puro",            lw=1.8, alpha=0.7)
ax.plot(ic_igual_oos.index,     ic_igual_oos.cumsum(),     label="Equal-weight",        lw=1.8, alpha=0.7)
ax.plot(ic_insample_fixo.index, ic_insample_fixo.cumsum(), label="Pesos Exp3 fixos",    lw=1.8, color="orange")
ax.plot(ic_oos_df.index,        ic_oos_df["IC"].cumsum(),  label="Walk-forward OOS",    lw=2.2, color="green")
ax.axhline(0, color="gray", lw=0.8)
ax.set_title("Exp 4 — IC Acumulado OOS: Walk-forward vs Benchmarks")
ax.set_ylabel("IC Acumulado")
ax.legend()

# 2) IC rolling 12m — estabilidade
ax = axes[1]
roll = 12
ax.plot(ic_oos_df["IC"].rolling(roll).mean().index,
        ic_oos_df["IC"].rolling(roll).mean(),
        label="Walk-forward (rolling 12m)", lw=2, color="green")
ax.plot(ic_12_oos.rolling(roll).mean().index,
        ic_12_oos.rolling(roll).mean(),
        label="12m puro (rolling 12m)", lw=1.8, alpha=0.7)
ax.axhline(0, color="gray", lw=0.8)
ax.set_title("IC Rolling 12 Meses — Estabilidade do Sinal OOS")
ax.set_ylabel("IC medio (janela 12m)")
ax.legend()

# 3) Evolucao dos pesos ao longo do tempo
ax = axes[2]
for col, cor in zip(["w3","w6","w12","w24"], ["gray","steelblue","green","orange"]):
    ax.plot(pesos_df.index, pesos_df[col], label=col, lw=1.5, alpha=0.8, color=cor)
ax.set_title("Evolucao dos Pesos Otimizados (Walk-forward)")
ax.set_ylabel("Peso")
ax.set_ylim(-0.05, 0.7)
ax.legend()
ax.set_xlabel("Data")

plt.tight_layout()
plt.savefig("exp4_walkforward.png", dpi=150, bbox_inches="tight")
plt.show()
print("\nPlot salvo em exp4_walkforward.png")

# ─────────────────────────────────────────
# DISTRIBUICAO DOS PESOS MAIS ESCOLHIDOS
# ─────────────────────────────────────────
print("\n── Pesos mais frequentes (walk-forward) ──────────")
combos_count = pesos_df[["w3","w6","w12","w24"]].value_counts().head(10)
print(combos_count.to_string())