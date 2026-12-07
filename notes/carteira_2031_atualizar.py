"""
carteira_2031_atualizar.py — Carteira Hipotética 2031 (congelada em 11/11/2026)

Preenche automaticamente os 38 fechamentos de 11/11/2026 (USD/BRL PTAX 5,5606),
calcula ações inteiras, custo, caixa residual e acompanha a marcação a mercado
até o último pregão disponível (dez/2026) — em BRL e em USD, vs S&P 500, ACWI,
SOXX e SMH!

Salva:
- notes/carteira_2031_atualizada.csv
- notes/carteira_2031_resumo.json
"""

import json
import os
import warnings
import numpy as np
import pandas as pd
import yfinance as yf

warnings.filterwarnings("ignore")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

CAPITAL_INICIAL_BRL = 1_000_000.0
PTAX_ENTRADA = 5.5606
DATA_ENTRADA = "2026-11-11"
DATA_FIM = "2026-12-07"

POSICOES = [
    ("1. Chips e silício", "TSMC", "TSM", "TSM", "USD", "Direta", 0.06),
    ("1. Chips e silício", "ASML", "ASML", "ASML", "USD", "Direta", 0.045),
    ("1. Chips e silício", "Applied Materials", "AMAT", "AMAT", "USD", "Direta", 0.025),
    ("1. Chips e silício", "Lam Research", "LRCX", "LRCX", "USD", "Direta", 0.03),
    ("1. Chips e silício", "KLA", "KLAC", "KLAC", "USD", "Direta", 0.02),
    ("1. Chips e silício", "Entegris", "ENTG", "ENTG", "USD", "Direta", 0.015),
    ("1. Chips e silício", "ACM Research", "ACMR", "ACMR", "USD", "Direta", 0.005),
    ("1. Chips e silício", "Intel", "INTC", "INTC", "USD", "Hedge relativo", 0.02),
    ("2. Hardware e redes de IA", "NVIDIA", "NVDA", "NVDA", "USD", "Direta", 0.06),
    ("2. Hardware e redes de IA", "Broadcom", "AVGO", "AVGO", "USD", "Direta", 0.04),
    ("2. Hardware e redes de IA", "Micron", "MU", "MU", "USD", "Direta", 0.03),
    ("2. Hardware e redes de IA", "Vertiv", "VRT", "VRT", "USD", "Indireta", 0.02),
    ("2. Hardware e redes de IA", "Astera Labs", "ALAB", "ALAB", "USD", "Direta", 0.015),
    ("2. Hardware e redes de IA", "Celestica", "CLS", "CLS", "USD", "Indireta", 0.015),
    ("3. Dados, nuvem e distribuição", "Alphabet", "GOOGL", "GOOGL", "USD", "Indireta", 0.08),
    ("3. Dados, nuvem e distribuição", "Microsoft", "MSFT", "MSFT", "USD", "Indireta", 0.04),
    ("3. Dados, nuvem e distribuição", "Amazon", "AMZN", "AMZN", "USD", "Indireta", 0.03),
    ("3. Dados, nuvem e distribuição", "Oracle", "ORCL", "ORCL", "USD", "Indireta", 0.03),
    ("3. Dados, nuvem e distribuição", "Cloudflare", "NET", "NET", "USD", "Indireta", 0.01),
    ("3. Dados, nuvem e distribuição", "Pure Storage (Everpure)", "P (ex-PSTG)", "P", "USD", "Indireta", 0.01),
    ("4. Combustível e energia", "Exxon Mobil", "XOM", "XOM", "USD", "Hedge relativo", 0.03),
    ("4. Combustível e energia", "Cheniere Energy", "LNG", "LNG", "USD", "Hedge relativo", 0.03),
    ("4. Combustível e energia", "Petrobras", "PETR4", "PETR4.SA", "BRL", "Hedge relativo", 0.02),
    ("4. Combustível e energia", "Constellation Energy", "CEG", "CEG", "USD", "Indireta", 0.03),
    ("4. Combustível e energia", "Vistra", "VST", "VST", "USD", "Indireta", 0.02),
    ("4. Combustível e energia", "GE Vernova", "GEV", "GEV", "USD", "Indireta", 0.03),
    ("4. Combustível e energia", "Cameco", "CCJ", "CCJ", "USD", "Indireta", 0.02),
    ("4. Combustível e energia", "Eaton", "ETN", "ETN", "USD", "Indireta", 0.02),
    ("4. Combustível e energia", "Quanta Services", "PWR", "PWR", "USD", "Indireta", 0.015),
    ("4. Combustível e energia", "Oklo", "OKLO", "OKLO", "USD", "Indireta", 0.005),
    ("5. Comida e cadeia biológica", "Deere", "DE", "DE", "USD", "Hedge relativo", 0.04),
    ("5. Comida e cadeia biológica", "Nutrien", "NTR", "NTR", "USD", "Hedge relativo", 0.03),
    ("5. Comida e cadeia biológica", "Corteva", "CTVA", "CTVA", "USD", "Hedge relativo", 0.03),
    ("5. Comida e cadeia biológica", "Bunge", "BG", "BG", "USD", "Hedge relativo", 0.02),
    ("5. Comida e cadeia biológica", "SLC Agrícola", "SLCE3", "SLCE3.SA", "BRL", "Hedge relativo", 0.02),
    ("5. Comida e cadeia biológica", "Archer-Daniels-Midland", "ADM", "ADM", "USD", "Hedge relativo", 0.015),
    ("5. Comida e cadeia biológica", "Mosaic", "MOS", "MOS", "USD", "Hedge relativo", 0.015),
    ("5. Comida e cadeia biológica", "CF Industries", "CF", "CF", "USD", "Hedge relativo", 0.01),
]


def main():
    yf_tickers = [p[3] for p in POSICOES]
    bench_tickers = ["^GSPC", "ACWI", "SOXX", "SMH", "USDBRL=X"]

    print(f"Baixando cotações dos 38 ativos + benchmarks ({DATA_ENTRADA} -> {DATA_FIM})...")
    # Close não ajustado para preço exato de execução em 11/11/2026
    raw_unadj = yf.download(
        yf_tickers + bench_tickers,
        start="2026-11-09",
        end=DATA_FIM,
        auto_adjust=False,
        progress=False,
    )["Close"]

    # Close ajustado por proventos para Total Return (com dividendos)
    raw_adj = yf.download(
        yf_tickers + bench_tickers,
        start="2026-11-09",
        end=DATA_FIM,
        auto_adjust=True,
        progress=False,
    )["Close"]

    raw_unadj = raw_unadj.ffill()
    raw_adj = raw_adj.ffill()

    dt_ent = pd.Timestamp(DATA_ENTRADA)
    # Último pregão comum com dados de ações (exclui dia incompleto sem fechamento de bolsa)
    stock_cols = [c for c in yf_tickers if c in raw_unadj.columns]
    valid_stock_dates = raw_unadj[stock_cols].dropna(how="all").index
    dt_fim = valid_stock_dates[-1]

    fx_atual = float(raw_unadj.loc[dt_fim, "USDBRL=X"])
    fx_entrada_yf = float(raw_unadj.loc[dt_ent, "USDBRL=X"])

    linhas = []
    custo_total_brl = 0.0
    valor_atual_total_brl = 0.0
    valor_atual_tr_brl = 0.0

    for pilar, empresa, ticker_lbl, yf_t, moeda, taiwan, peso in POSICOES:
        p_ent_local = float(raw_unadj.loc[dt_ent, yf_t])
        p_atu_local = float(raw_unadj.loc[dt_fim, yf_t])
        # Total return em moeda local (inclui dividendos ex-date no período)
        tr_local = float(raw_adj.loc[dt_fim, yf_t] / raw_adj.loc[dt_ent, yf_t]) - 1.0
        pr_local = (p_atu_local / p_ent_local) - 1.0

        fx_ent = PTAX_ENTRADA if moeda == "USD" else 1.0
        fx_atu = fx_atual if moeda == "USD" else 1.0

        valor_alvo_brl = CAPITAL_INICIAL_BRL * peso
        p_ent_brl = p_ent_local * fx_ent
        p_atu_brl = p_atu_local * fx_atu
        acoes = int(np.floor(valor_alvo_brl / p_ent_brl))
        custo_brl = acoes * p_ent_brl
        valor_atu_brl = acoes * p_atu_brl
        valor_atu_tr = custo_brl * (1.0 + tr_local) * (fx_atu / fx_ent)

        ret_brl_tr = (valor_atu_tr / custo_brl) - 1.0 if custo_brl > 0 else 0.0

        custo_total_brl += custo_brl
        valor_atual_total_brl += valor_atu_brl
        valor_atual_tr_brl += valor_atu_tr

        linhas.append({
            "Pilar": pilar,
            "Empresa": empresa,
            "Ticker": ticker_lbl,
            "Moeda": moeda,
            "Exposicao_Taiwan": taiwan,
            "Peso_Alvo": peso,
            "Fechamento_11_11_2026": round(p_ent_local, 4),
            "Fechamento_Atual": round(p_atu_local, 4),
            "Valor_Alvo_BRL": round(valor_alvo_brl, 2),
            "Preco_Entrada_BRL": round(p_ent_brl, 2),
            "Acoes_Inteiras": acoes,
            "Custo_BRL": round(custo_brl, 2),
            "Valor_Atual_TR_BRL": round(valor_atu_tr, 2),
            "Retorno_Local_TR_pct": round(tr_local * 100, 2),
            "Retorno_BRL_TR_pct": round(ret_brl_tr * 100, 2),
        })

    caixa_residual = CAPITAL_INICIAL_BRL - custo_total_brl
    patrimonio_tr_brl = valor_atual_tr_brl + caixa_residual
    retorno_carteira_brl = (patrimonio_tr_brl / CAPITAL_INICIAL_BRL) - 1.0

    # Retorno equivalente em USD (convertendo patrimônio BRL pela PTAX entrada -> FX atual)
    cap_ini_usd = CAPITAL_INICIAL_BRL / PTAX_ENTRADA
    patrim_usd = patrimonio_tr_brl / fx_atual
    retorno_carteira_usd = (patrim_usd / cap_ini_usd) - 1.0

    df_out = pd.DataFrame(linhas)
    csv_path = os.path.join(BASE_DIR, "carteira_2031_atualizada.csv")
    df_out.to_csv(csv_path, index=False, encoding="utf-8-sig")

    # Resumo por pilar
    pilares_res = []
    for pilar, grp in df_out.groupby("Pilar", sort=True):
        custo_p = float(grp["Custo_BRL"].sum())
        val_p = float(grp["Valor_Atual_TR_BRL"].sum())
        ret_p_brl = (val_p / custo_p - 1.0) * 100.0
        # retorno ponderado em moeda local
        ret_p_loc = float((grp["Retorno_Local_TR_pct"] * grp["Custo_BRL"]).sum() / custo_p)
        pilares_res.append({
            "pilar": pilar,
            "peso_alvo_pct": round(float(grp["Peso_Alvo"].sum() * 100), 1),
            "custo_brl": round(custo_p, 2),
            "valor_atual_brl": round(val_p, 2),
            "retorno_local_pct": round(ret_p_loc, 2),
            "retorno_brl_pct": round(ret_p_brl, 2),
        })

    # Benchmarks (Total Return USD e convertido para BRL)
    bench_res = {}
    for b, label in [("^GSPC", "S&P 500"), ("ACWI", "MSCI ACWI (ETF)"), ("SOXX", "SOXX (Semis)"), ("SMH", "SMH (Semis)")]:
        tr_usd = float(raw_adj.loc[dt_fim, b] / raw_adj.loc[dt_ent, b]) - 1.0
        tr_brl = (1.0 + tr_usd) * (fx_atual / PTAX_ENTRADA) - 1.0
        bench_res[label] = {
            "nivel_entrada": round(float(raw_unadj.loc[dt_ent, b]), 2),
            "nivel_atual": round(float(raw_unadj.loc[dt_fim, b]), 2),
            "retorno_usd_pct": round(tr_usd * 100, 2),
            "retorno_brl_pct": round(tr_brl * 100, 2),
        }

    top5 = df_out.sort_values("Retorno_BRL_TR_pct", ascending=False).head(5)[["Ticker", "Empresa", "Retorno_Local_TR_pct", "Retorno_BRL_TR_pct"]].to_dict(orient="records")
    bot5 = df_out.sort_values("Retorno_BRL_TR_pct", ascending=True).head(5)[["Ticker", "Empresa", "Retorno_Local_TR_pct", "Retorno_BRL_TR_pct"]].to_dict(orient="records")

    resumo = {
        "data_entrada": DATA_ENTRADA,
        "data_atual": str(dt_fim.date()),
        "ptax_entrada": PTAX_ENTRADA,
        "usd_brl_atual": round(fx_atual, 4),
        "variacao_dolar_pct": round((fx_atual / PTAX_ENTRADA - 1.0) * 100, 2),
        "capital_inicial_brl": CAPITAL_INICIAL_BRL,
        "custo_alocado_brl": round(custo_total_brl, 2),
        "caixa_residual_brl": round(caixa_residual, 2),
        "patrimonio_atual_brl": round(patrimonio_tr_brl, 2),
        "retorno_carteira_brl_pct": round(retorno_carteira_brl * 100, 2),
        "retorno_carteira_usd_pct": round(retorno_carteira_usd * 100, 2),
        "pilares": pilares_res,
        "benchmarks": bench_res,
        "top5_altas": top5,
        "top5_quedas": bot5,
        "csv_gerado": "notes/carteira_2031_atualizada.csv",
    }

    json_path = os.path.join(BASE_DIR, "carteira_2031_resumo.json")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(resumo, f, ensure_ascii=False, indent=2)

    print(f"\n✓ Carteira 2031 atualizada ({DATA_ENTRADA} -> {dt_fim.date()})!")
    print(f"  USD/BRL: {PTAX_ENTRADA:.4f} -> {fx_atual:.4f} ({resumo['variacao_dolar_pct']:+.2f}%)")
    print(f"  Alocado: R$ {custo_total_brl:,.2f} | Caixa residual: R$ {caixa_residual:,.2f}")
    print(f"  Patrimônio Atual (TR): R$ {patrimonio_tr_brl:,.2f} ({resumo['retorno_carteira_brl_pct']:+.2f}% BRL | {resumo['retorno_carteira_usd_pct']:+.2f}% USD)")
    print("\nPilares:")
    print(pd.DataFrame(pilares_res).to_string(index=False))
    print("\nBenchmarks:")
    print(json.dumps(bench_res, indent=2, ensure_ascii=False))
    print("\nTop 5 Altas:", top5)
    print("Top 5 Quedas:", bot5)


if __name__ == "__main__":
    main()
