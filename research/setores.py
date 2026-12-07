"""
setores.py — Universo limpo de ativos B3 e classificação setorial (Wood Capital)

Correções aplicadas após auditoria técnica:
- Removida duplicação de CYRE3.SA (antes aparecia em Consumo e Imobiliario).
- Removidos tickers incorporados/inválidos (BRML3.SA, SOMA3.SA, RDVT3.SA) e
  atualizado TRPL4.SA -> ISAE4.SA.
- Corrigida classificação de shoppings (MULT3.SA, ALOS3.SA -> Imobiliario;
  ALLD3.SA removido de Shoppings).
- Removidos pares colineares do mesmo emissor/holding (PETR3 vs PETR4,
  BBDC3 vs BBDC4, ITSA4 vs ITUB4, GOAU4 vs GGBR4, BRAP4 vs VALE3) para evitar
  dupla contagem no cálculo cross-sectional de IC.
- Agrupamento em 9 macro-setores (6 a 12 ativos cada) para evitar descarte
  silencioso (NaN) por amostras minúsculas.

Nota metodológica: como o Yahoo Finance não disponibiliza base histórica
point-in-time de componentes deslistados do IBOVESPA desde 2010, o universo
abaixo ainda carrega viés de sobrevivência (survivorship bias), explicitamente
documentado em research.html.
"""

setores = {
    # Financeiro (9)
    "ITUB4.SA": "Financeiro",
    "BBDC4.SA": "Financeiro",
    "BBAS3.SA": "Financeiro",
    "BPAC11.SA": "Financeiro",
    "BBSE3.SA": "Financeiro",
    "IRBR3.SA": "Financeiro",
    "SANB11.SA": "Financeiro",
    "B3SA3.SA": "Financeiro",
    "PSSA3.SA": "Financeiro",

    # Commodities — Mineração, Siderurgia, Química, Papel e Celulose (9)
    "VALE3.SA": "Commodities",
    "GGBR4.SA": "Commodities",
    "CSNA3.SA": "Commodities",
    "BRKM5.SA": "Commodities",
    "USIM5.SA": "Commodities",
    "CMIN3.SA": "Commodities",
    "SUZB3.SA": "Commodities",
    "KLBN11.SA": "Commodities",
    "RANI3.SA": "Commodities",

    # Petróleo e Distribuição de Combustíveis (6)
    "PETR4.SA": "Petroleo",
    "PRIO3.SA": "Petroleo",
    "RECV3.SA": "Petroleo",
    "VBBR3.SA": "Petroleo",
    "CSAN3.SA": "Petroleo",
    "UGPA3.SA": "Petroleo",

    # Utilities — Energia Elétrica e Saneamento (11)
    "EQTL3.SA": "Utilities",
    "ENEV3.SA": "Utilities",
    "ENGI11.SA": "Utilities",
    "TAEE11.SA": "Utilities",
    "CMIG4.SA": "Utilities",
    "CPFE3.SA": "Utilities",
    "SBSP3.SA": "Utilities",
    "EGIE3.SA": "Utilities",
    "ISAE4.SA": "Utilities",
    "CSMG3.SA": "Utilities",
    "SAPR11.SA": "Utilities",

    # Indústria, Bens de Capital e Logística (6)
    "WEGE3.SA": "Industria",
    "RAIL3.SA": "Industria",
    "RENT3.SA": "Industria",
    "DXCO3.SA": "Industria",
    "EMBR3.SA": "Industria",
    "ECOR3.SA": "Industria",

    # Consumo, Varejo, Alimentos e Agro (12)
    "ABEV3.SA": "Consumo",
    "AZZA3.SA": "Consumo",
    "LREN3.SA": "Consumo",
    "MGLU3.SA": "Consumo",
    "BEEF3.SA": "Consumo",
    "PCAR3.SA": "Consumo",
    "VIVA3.SA": "Consumo",
    "ASAI3.SA": "Consumo",
    "PETZ3.SA": "Consumo",
    "SLCE3.SA": "Consumo",
    "SMTO3.SA": "Consumo",
    "AGRO3.SA": "Consumo",

    # Saúde (7)
    "RADL3.SA": "Saude",
    "HYPE3.SA": "Saude",
    "HAPV3.SA": "Saude",
    "RDOR3.SA": "Saude",
    "FLRY3.SA": "Saude",
    "QUAL3.SA": "Saude",
    "DASA3.SA": "Saude",

    # Imobiliário e Shoppings (8)
    "MULT3.SA": "Imobiliario",
    "ALOS3.SA": "Imobiliario",
    "IGTI11.SA": "Imobiliario",
    "EZTC3.SA": "Imobiliario",
    "MRVE3.SA": "Imobiliario",
    "CYRE3.SA": "Imobiliario",
    "EVEN3.SA": "Imobiliario",
    "DIRR3.SA": "Imobiliario",

    # Tecnologia e Telecomunicações (7)
    "TOTS3.SA": "Tech_Telecom",
    "LWSA3.SA": "Tech_Telecom",
    "POSI3.SA": "Tech_Telecom",
    "INTB3.SA": "Tech_Telecom",
    "VIVT3.SA": "Tech_Telecom",
    "TIMS3.SA": "Tech_Telecom",
    "OIBR3.SA": "Tech_Telecom",
}
