import pandas as pd
import numpy as np
import yfinance as yf
import matplotlib.pyplot as plt
from setores import setores

# Tickers a partir do dicionario
tickers_ibov = list(setores.keys())

# Baixando dados mensais
print("Baixando dados...")
precos = yf.download(tickers_ibov, start="2010-01-01", end="2026-03-01", interval="1mo")["Close"]
precos = precos.dropna(thresh=int(len(precos) * 0.7), axis=1)

# Mantendo so tickers com setor mapeado e com dados
tickers_ok = [t for t in precos.columns if t in setores]
precos = precos[tickers_ok]
print("Ativos validos: " + str(len(tickers_ok)))

# Retornos mensais
ret = np.log(precos / precos.shift(1))

# Momentum
def momentum(ret, janela):
    return ret.shift(1).rolling(janela).sum()

# Retorno futuro
ret_futuro = ret.shift(-1)

# IC por janela
def calcular_ic(sinal, retorno):
    ics = []
    datas = []
    for data in sinal.index:
        s = sinal.loc[data].dropna()
        r = retorno.loc[data].dropna()
        comum = s.index.intersection(r.index)
        if len(comum) >= 5:
            ic = s[comum].corr(r[comum])
            ics.append(ic)
            datas.append(data)
    return pd.Series(ics, index=datas)

# IC por setor
resultados = []

for setor in sorted(set(setores.values())):
    tickers_setor = [t for t in tickers_ok if setores[t] == setor]
    if len(tickers_setor) < 2:
        continue

    ret_setor = ret[tickers_setor]
    fut_setor = ret_setor.shift(-1)

    for janela in [3, 6, 12, 24]:
        mom = momentum(ret_setor, janela)
        ic = calcular_ic(mom, fut_setor)
        resultados.append({
            "Setor": setor,
            "Janela": str(janela) + "m",
            "IC_medio": round(ic.mean(), 4),
            "IC_positivo": round((ic > 0).mean() * 100, 1)
        })

# Tabela resultado
df_res = pd.DataFrame(resultados)
pivot = df_res.pivot(index="Setor", columns="Janela", values="IC_medio")
pivot = pivot[["3m", "6m", "12m", "24m"]]
print("\nIC medio por setor e janela:")
print(pivot.to_string())

# Heatmap
fig, ax = plt.subplots(figsize=(10, 8))
im = ax.imshow(pivot.values, cmap="RdYlGn", aspect="auto", vmin=-0.1, vmax=0.15)
ax.set_xticks(range(4))
ax.set_xticklabels(["3m", "6m", "12m", "24m"])
ax.set_yticks(range(len(pivot.index)))
ax.set_yticklabels(pivot.index)
plt.colorbar(im, ax=ax, label="IC medio")
for i in range(len(pivot.index)):
    for j in range(4):
        val = pivot.values[i, j]
        ax.text(j, i, str(round(val, 3)), ha="center", va="center", fontsize=9)
ax.set_title("IC por Setor e Janela de Momentum")
plt.tight_layout()
plt.show()