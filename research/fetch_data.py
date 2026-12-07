"""
fetch_data.py — Coleta centralizada e reprodutível de dados (Wood Capital)

Baixa séries ajustadas por proventos (auto_adjust=True, Total Return proxy)
do Yahoo Finance e salva snapshots locais em research/data/ para que todos os
experimentos (teoria_1..5) rodem de forma determinística e auditável.
"""

import json
import os
from datetime import datetime
import pandas as pd
import yfinance as yf
from setores import setores

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
os.makedirs(DATA_DIR, exist_ok=True)

START_DATE = "2010-01-01"
END_DATE = "2026-12-07"


def fetch_all():
    print(f"[1/2] Baixando séries diárias ^BKX e ^BVSP ({START_DATE} -> {END_DATE})...")
    daily = yf.download(
        ["^BKX", "^BVSP"],
        start=START_DATE,
        end=END_DATE,
        interval="1d",
        auto_adjust=True,
        progress=False,
    )["Close"]
    daily = daily.rename(columns={"^BKX": "KBW", "^BVSP": "IBOV"})
    daily.to_csv(os.path.join(DATA_DIR, "kbw_ibov_daily.csv"))
    print(f"    Salvo kbw_ibov_daily.csv ({len(daily)} dias).")

    tickers = sorted(setores.keys())
    print(f"[2/2] Baixando séries mensais ajustadas de {len(tickers)} ativos B3...")
    monthly_raw = yf.download(
        tickers,
        start=START_DATE,
        end=END_DATE,
        interval="1mo",
        auto_adjust=True,
        progress=False,
    )["Close"]

    # Remove mês corrente incompleto (ex: dezembro de 2026 com poucos pregões)
    if len(monthly_raw) > 0 and monthly_raw.index[-1].strftime("%Y-%m") == "2026-12":
        monthly_raw = monthly_raw.iloc[:-1]

    # Remove colunas totalmente vazias
    monthly_raw = monthly_raw.dropna(axis=1, how="all")
    monthly_raw.to_csv(os.path.join(DATA_DIR, "ibov_monthly_adj.csv"))

    # Também salva ^BVSP mensal para referência
    ibov_mo = yf.download(
        "^BVSP",
        start=START_DATE,
        end=END_DATE,
        interval="1mo",
        auto_adjust=True,
        progress=False,
    )["Close"]
    if isinstance(ibov_mo, pd.DataFrame):
        ibov_mo = ibov_mo.squeeze()
    if len(ibov_mo) > 0 and ibov_mo.index[-1].strftime("%Y-%m") == "2026-12":
        ibov_mo = ibov_mo.iloc[:-1]
    ibov_mo.to_csv(os.path.join(DATA_DIR, "ibov_index_monthly.csv"))

    meta = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "start_date": START_DATE,
        "end_date": END_DATE,
        "auto_adjust": True,
        "tickers_requested": len(tickers),
        "tickers_downloaded": int(monthly_raw.shape[1]),
        "monthly_start": str(monthly_raw.index[0].date()),
        "monthly_end": str(monthly_raw.index[-1].date()),
        "n_months_total": int(len(monthly_raw)),
        "daily_start": str(daily.dropna().index[0].date()),
        "daily_end": str(daily.dropna().index[-1].date()),
        "n_days_common": int(len(daily.dropna())),
    }
    with open(os.path.join(DATA_DIR, "metadata.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)

    print(f"    Salvo ibov_monthly_adj.csv ({monthly_raw.shape[1]} ativos x {len(monthly_raw)} meses).")
    print("    Metadados:", json.dumps(meta, ensure_ascii=False))


if __name__ == "__main__":
    fetch_all()
