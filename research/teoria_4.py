import pandas as pd
import numpy as np
import yfinance as yf
import matplotlib.pyplot as plt
from setores import setores
from itertools import product

# Tickers
tickers_ibov = list(setores.keys())

# Baixando dados
print("Baixando dados...")
precos = yf.download(tickers_ibov, start="2010-01-01", end="2026-03-01", interval="1mo")["Close"]
precos = precos.dropna(thresh=int(len(precos) * 0.7), axis=1)
tickers_ok = [t for t in precos.columns if t in setores]
precos = precos[tickers_ok]

# Retornos mensais
ret = np.log(precos / precos.shift(1))

# Momentum normalizado
def momentum(ret, janela):
    return ret.shift(1).rolling(janela).sum()

def normalizar(mom):
    return mom.sub(mom.mean(axis=1), axis=0).div(mom.std(axis=1), axis=0)

mom_3n  = normalizar(momentum(ret, 3))
mom_6n  = normalizar(momentum(ret, 6))
mom_12n = normalizar(momentum(ret, 12))
mom_24n = normalizar(momentum(ret, 24))

ret_futuro = ret.shift(-1)

# IC
def calcular_ic(sinal, retorno):
    ics = []
    datas = []
    for data in sinal.index:
        s = sinal.loc[data].dropna()
        r = retorno.loc[data].dropna()
        comum = s.index.intersection(r.index)
        if len(comum) >= 10:
            ic = s[comum].corr(r[comum])
            ics.append(ic)
            datas.append(data)
    return pd.Series(ics, index=datas)

# Grid search de pesos — variando de 0 a 1 em steps de 0.25
# w3 + w6 + w12 + w24 = 1
print("Testando combinacoes de pesos...")
pesos_opcoes = [0.0, 0.1, 0.2, 0.3, 0.4, 0.5]
resultados = []

for w3, w6, w12, w24 in product(pesos_opcoes, repeat=4):
    if abs(w3 + w6 + w12 + w24 - 1.0) > 0.01:
        continue
    if w3 > 0.2:  # limitando peso do 3m que sabemos ser ruido
        continue

    mom_comp = w3*mom_3n + w6*mom_6n + w12*mom_12n + w24*mom_24n
    ic = calcular_ic(mom_comp, ret_futuro)
    resultados.append({
        "w3": w3, "w6": w6, "w12": w12, "w24": w24,
        "IC_medio": ic.mean(),
        "IC_std": ic.std(),
        "IC_sharpe": ic.mean() / ic.std() if ic.std() > 0 else 0
    })

df_pesos = pd.DataFrame(resultados)

# Top 10 por IC medio
print("\nTop 10 por IC medio:")
print(df_pesos.nlargest(10, "IC_medio")[["w3","w6","w12","w24","IC_medio","IC_sharpe"]].to_string())

# Top 10 por IC sharpe (estabilidade)
print("\nTop 10 por IC Sharpe (estabilidade):")
print(df_pesos.nlargest(10, "IC_sharpe")[["w3","w6","w12","w24","IC_medio","IC_sharpe"]].to_string())

# Plot — melhor por IC medio vs melhor por sharpe vs pesos iguais
melhor_ic = df_pesos.nlargest(1, "IC_medio").iloc[0]
melhor_sharpe = df_pesos.nlargest(1, "IC_sharpe").iloc[0]

comp_ic = melhor_ic["w3"]*mom_3n + melhor_ic["w6"]*mom_6n + melhor_ic["w12"]*mom_12n + melhor_ic["w24"]*mom_24n
comp_sharpe = melhor_sharpe["w3"]*mom_3n + melhor_sharpe["w6"]*mom_6n + melhor_sharpe["w12"]*mom_12n + melhor_sharpe["w24"]*mom_24n
comp_igual = (mom_3n + mom_6n + mom_12n + mom_24n) / 4

ic_melhor_ic = calcular_ic(comp_ic, ret_futuro)
ic_melhor_sharpe = calcular_ic(comp_sharpe, ret_futuro)
ic_igual = calcular_ic(comp_igual, ret_futuro)
ic_12 = calcular_ic(mom_12n, ret_futuro)

plt.figure(figsize=(14, 6))
plt.plot(ic_12.index, ic_12.cumsum(), label="12m puro", linewidth=1.5, alpha=0.7)
plt.plot(ic_igual.index, ic_igual.cumsum(), label="Composto pesos iguais", linewidth=1.5, alpha=0.7)
plt.plot(ic_melhor_ic.index, ic_melhor_ic.cumsum(), label="Melhor IC medio", linewidth=2, color="green")
plt.plot(ic_melhor_sharpe.index, ic_melhor_sharpe.cumsum(), label="Melhor IC Sharpe", linewidth=2, color="black", linestyle="--")
plt.axhline(0, color="gray", linewidth=0.8)
plt.title("Comparacao de Compostos — Pesos Otimizados vs Pesos Iguais vs 12m Puro")
plt.xlabel("Data")
plt.ylabel("IC Acumulado")
plt.legend()
plt.tight_layout()
plt.show()