import pandas as pd
import numpy as np
import yfinance as yf
import matplotlib.pyplot as plt
from statsmodels.tsa.stattools import ccf

# Baixando as séries
kbw = yf.download("^BKX", start="2010-01-01", end="2026-03-01")
ifnc = yf.download("^BVSP", start="2010-01-01", end="2026-03-01")

# Fechamento ajustado
kbw_close = kbw["Close"].squeeze()
ifnc_close = ifnc["Close"].squeeze()

# Retornos diários em log
kbw_ret = np.log(kbw_close / kbw_close.shift(1)).dropna()
ifnc_ret = np.log(ifnc_close / ifnc_close.shift(1)).dropna()

# Alinhando pela data
df = pd.DataFrame({
    "KBW": kbw_ret,
    "IFNC": ifnc_ret
}).dropna()

# Dividindo em dois períodos
df_pre  = df[df.index < "2018-01-01"]
df_post = df[df.index >= "2018-01-01"]

# CCF por período
lags = 20
ic_pre  = 1.96 / np.sqrt(len(df_pre))
ic_post = 1.96 / np.sqrt(len(df_post))

ccf_pre  = ccf(df_pre["KBW"],  df_pre["IFNC"],  nlags=lags, adjusted=False)
ccf_post = ccf(df_post["KBW"], df_post["IFNC"], nlags=lags, adjusted=False)

# Plot lado a lado
fig, axes = plt.subplots(1, 2, figsize=(16, 5))

axes[0].bar(range(len(ccf_pre)), ccf_pre, color="steelblue", alpha=0.7)
axes[0].axhline(ic_pre, color="red", linestyle="--", label="IC 95%")
axes[0].axhline(-ic_pre, color="red", linestyle="--")
axes[0].axhline(0, color="black", linewidth=0.8)
axes[0].set_title("2010 - 2017")
axes[0].set_xlabel("Lag (dias uteis)")
axes[0].set_ylabel("Correlacao")
axes[0].legend()

axes[1].bar(range(len(ccf_post)), ccf_post, color="darkorange", alpha=0.7)
axes[1].axhline(ic_post, color="red", linestyle="--", label="IC 95%")
axes[1].axhline(-ic_post, color="red", linestyle="--")
axes[1].axhline(0, color="black", linewidth=0.8)
axes[1].set_title("2018 - 2026")
axes[1].set_xlabel("Lag (dias uteis)")
axes[1].set_ylabel("Correlacao")
axes[1].legend()

plt.suptitle("CCF KBW para IBOV - Comparacao por periodo")
plt.tight_layout()
plt.show()

# Resumo
print("Periodo 2010-2017")
print("Observacoes: " + str(len(df_pre)))
print("Correlacao lag 0: " + str(round(ccf_pre[0], 4)))

print("")
print("Periodo 2018-2026")
print("Observacoes: " + str(len(df_post)))
print("Correlacao lag 0: " + str(round(ccf_post[0], 4)))