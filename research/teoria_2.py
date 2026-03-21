import pandas as pd
import numpy as np
import yfinance as yf
import matplotlib.pyplot as plt

# Tickers IBOV
tickers_ibov = [
    "ALOS3.SA", "ABEV3.SA", "ASAI3.SA", "AZZA3.SA",
    "B3SA3.SA", "BBSE3.SA", "BBDC3.SA", "BBDC4.SA", "BRAP4.SA",
    "BBAS3.SA", "BRKM5.SA", "BPAC11.SA", "CMIG4.SA",
    "CSAN3.SA", "CPFE3.SA", "CMIN3.SA", "CYRE3.SA",
    "DXCO3.SA", "ENEV3.SA", "ENGI11.SA", "EQTL3.SA",
    "EZTC3.SA", "FLRY3.SA", "GGBR4.SA", "GOAU4.SA",
    "HAPV3.SA", "HYPE3.SA", "IGTI11.SA", "IRBR3.SA",
    "ITSA4.SA", "ITUB4.SA", "KLBN11.SA", "RENT3.SA",
    "LREN3.SA", "MGLU3.SA", "BEEF3.SA",
    "MRVE3.SA", "MULT3.SA", "PETR3.SA", "PETR4.SA",
    "PRIO3.SA", "RADL3.SA", "RDOR3.SA", "RAIL3.SA",
    "SBSP3.SA", "CSNA3.SA", "SLCE3.SA", "SMTO3.SA",
    "SUZB3.SA", "TAEE11.SA", "VIVT3.SA", "TIMS3.SA",
    "TOTS3.SA", "UGPA3.SA", "USIM5.SA", "VALE3.SA",
    "VBBR3.SA", "WEGE3.SA"
]

# Baixando dados mensais
print("Baixando dados...")
precos = yf.download(tickers_ibov, start="2010-01-01", end="2026-03-01", interval="1mo")["Close"]
precos = precos.dropna(thresh=int(len(precos) * 0.7), axis=1)
print("Ativos com dados suficientes: " + str(precos.shape[1]))

# Retornos mensais em log
ret = np.log(precos / precos.shift(1))

# Momentum por janela
def momentum(ret, janela):
    return ret.shift(1).rolling(janela).sum()

mom_3  = momentum(ret, 3)
mom_6  = momentum(ret, 6)
mom_12 = momentum(ret, 12)
mom_24 = momentum(ret, 24)

# Retorno futuro de 1 mes
ret_futuro = ret.shift(-1)

# IC por janela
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

print("Calculando ICs...")
ic_3  = calcular_ic(mom_3,  ret_futuro)
ic_6  = calcular_ic(mom_6,  ret_futuro)
ic_12 = calcular_ic(mom_12, ret_futuro)
ic_24 = calcular_ic(mom_24, ret_futuro)

# Resumo
print("\nIC medio por janela:")
print("Momentum  3m: " + str(round(ic_3.mean(), 4))  + " | IC>0: " + str(round((ic_3>0).mean()*100, 1))  + "%")
print("Momentum  6m: " + str(round(ic_6.mean(), 4))  + " | IC>0: " + str(round((ic_6>0).mean()*100, 1))  + "%")
print("Momentum 12m: " + str(round(ic_12.mean(), 4)) + " | IC>0: " + str(round((ic_12>0).mean()*100, 1)) + "%")
print("Momentum 24m: " + str(round(ic_24.mean(), 4)) + " | IC>0: " + str(round((ic_24>0).mean()*100, 1)) + "%")

# Plot IC acumulado
fig, axes = plt.subplots(4, 1, figsize=(14, 12), sharex=True)
janelas = [("3m", ic_3), ("6m", ic_6), ("12m", ic_12), ("24m", ic_24)]

for ax, (nome, ic) in zip(axes, janelas):
    ax.plot(ic.index, ic.cumsum(), linewidth=1.5)
    ax.axhline(0, color="black", linewidth=0.8)
    ax.set_title("IC Acumulado - Momentum " + nome)
    ax.set_ylabel("IC Acumulado")

plt.suptitle("Momentum Multi-Horizonte - Brasil IBOV", y=1.01)
plt.tight_layout()
plt.show()