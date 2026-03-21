# Wood Capital

**Leitura. Estrutura. Precisão.**

Portfólio quantitativo educacional benchmarkado contra o IBOVESPA em horizonte de 7 anos.  
Capital simulado de R$100.000 por fundo. A análise é pública porque a verdade não tem dono.

🌐 **[Ver site ao vivo](https://luanmachado3501.github.io/Wood-Capital/)**

---

## Os Fundos

### Fundo I · Itaúba (Estrutural)
- **Metodologia:** Inverse Volatility Weighting + filtro Momentum 12-1
- **Universo:** 13 ativos · 5 pilares temáticos · **Benchmark:** IBOV
- **Início:** Janeiro 2026
- **Performance Jan-Fev 2026:** +8.48% vs IBOV +17.60%

### Fundo II · Cumaru (Momentum)
- **Metodologia:** Momentum 12-1 puro · top 2 ativos por setor · Inverse Volatility Weighting
- **Universo:** ~70 ativos IBOV · rebalanceamento mensal · **Benchmark:** IBOV
- **Início:** Março 2026

---

## Research Log — Experimentos 1–4

Série de experimentos quantitativos documentando a validação empírica do fator momentum no mercado brasileiro. Base teórica: Jegadeesh & Titman (1993), Carhart (1997), Asness, Moskowitz & Pedersen (2013).

**Universo:** 57 ativos IBOV com dados suficientes (filtro 70% de preenchimento)  
**Período:** 2010–2026 · **Frequência:** mensal · **Métrica principal:** Information Coefficient (IC)

---

### Experimento 1 — Correlação CCF KBW-IBOV
**Script:** `research/teoria_1.py`

**Hipótese:** O índice bancário americano KBW antecipa movimentos do IBOVESPA com delay de 1-5 dias.

**Resultado: Hipótese rejeitada.**

| Lag | Correlação | Interpretação |
|-----|-----------|---------------|
| D-1 (KBW antecipa IBOV) | ~0.08 | Fraco — delay não explorável |
| D0 (síncrono) | ~0.48 | Forte — mercados se movem juntos |
| D+1 pré-2018 | -0.022 | Reversão fraca histórica |
| D+1 pós-2018 | -0.108 | **Reversão 5x mais forte** |

**Finding secundário:** A reversão D+1 ficou 5x mais forte pós-2018. Hipótese explicativa: crescimento explosivo de ETFs globais com rebalanceamento automático + proliferação de algoritmos de arbitragem de sub-segundo + popularização do investidor PF na B3.

---

### Experimento 2 — IC de Momentum por Setor e Janela
**Script:** `research/teoria_2.py` + `research/teoria_3.py` + `research/setores.py`

**Hipótese:** A janela ótima de momentum varia por setor econômico.

**Resultado: Confirmada.**

| Setor | 3m | 6m | 12m | 24m | Janela Ótima |
|-------|----|----|-----|-----|--------------|
| Consumo | 0.04 | 0.06 | **0.09** | 0.07 | 12m |
| Utilities | 0.03 | 0.06 | 0.08 | **0.10** | 24m (monotonicamente crescente) |
| Petróleo/Energia | 0.05 | 0.07 | **0.09** | 0.08 | 12-24m |
| Financeiro | neg. | neg. | neg. | neg. | N/A — IC negativo em todas |
| Commodities | neg. | neg. | neg. | neg. | N/A — reversão à média |

**Conclusão:** IC negativo em Financeiro = dominado por surpresas de política monetária (Selic). IC negativo em Commodities = autocorrelação negativa de ciclos de oferta. Janela 3m é ruído em quase todos os setores.

---

### Experimento 3 — Otimização de Pesos do Composto (In-Sample)
**Script:** `research/teoria_4.py`

**Hipótese:** Um sinal composto ponderado de múltiplas janelas supera o sinal puro 12m.

**Resultado: Parcialmente confirmada — composto supera equal-weight, mas 12m puro vence.**

| Critério | w3 | w6 | w12 | w24 | IC Médio | IC Sharpe |
|----------|----|----|-----|-----|----------|-----------|
| Melhor IC médio | 0.0 | 0.2 | 0.5 | 0.3 | 0.0723 | 0.262 |
| Melhor IC Sharpe | 0.0 | 0.3 | 0.5 | 0.2 | 0.0715 | 0.263 |
| Equal-weight | 0.25 | 0.25 | 0.25 | 0.25 | 0.0493 | 0.192 |
| **12m puro (referência)** | 0.0 | 0.0 | 1.0 | 0.0 | **0.0611** | **0.231** |

**Nota:** w3 = 0.0 em todos os top 10 — descartado consistentemente pelo grid search, confirmando Exp 2. IC acumulado: 12m puro ~14x vs composto otimizado ~12x vs equal-weight ~10x.

---

### Experimento 4 — Walk-Forward OOS: Pesos Adaptativos
**Script:** `research/teoria_5.py` · **Gráfico:** `research/exp4_walkforward.png`

**Hipótese:** Re-otimização mensal de pesos (rolling 36m) supera pesos fixos out-of-sample.

**Resultado: Hipótese rejeitada — walk-forward é o PIOR dos quatro.**

| Estratégia | IC Médio | IC Std | IC Sharpe | IC Positivo % | N Meses |
|-----------|----------|--------|-----------|---------------|---------|
| Walk-forward OOS | 0.0568 | 0.2685 | 0.2114 | 58.6% | 133 |
| **12m puro OOS** | **0.0611** | 0.2640 | **0.2313** | **60.2%** | 133 |
| Equal-weight OOS | 0.0493 | 0.2560 | 0.1924 | 56.4% | 133 |
| Pesos Exp3 fixos OOS | 0.0606 | 0.2680 | 0.2263 | 60.2% | 133 |

![IC Acumulado OOS — Walk-forward vs Benchmarks](research/exp4_walkforward.png)

**Descoberta estrutural crítica:** Pesos fixos calibrados in-sample (Sharpe 0.2263) aproximam o 12m puro OOS (0.2313). A adaptação mensal persegue regime passado enquanto o mercado já virou — estimation error supera qualquer ganho de ajuste.

**Três regimes identificados na evolução de pesos:**
- 2015–2019: w12 e w24 alternando — sem tendência clara de escala temporal
- 2019–2022: w24 domina (~0.5 fixo por 3 anos) — COVID favoreceu momentum longo
- 2022–2026: w12 retorna a 0.5 e permanece — regime normal de médio prazo

---

## Síntese dos Experimentos

| Experimento | Hipótese | Resultado | Status |
|------------|----------|-----------|--------|
| Exp 1: CCF KBW-IBOV | KBW antecipa IBOV com delay | **Rejeitada** — mercados em D0 | Fechado |
| Exp 2: IC por Setor | Janela ótima varia por setor | **Confirmada** — Fin/Comm IC negativo | Fechado |
| Exp 3: Pesos IS | Composto supera 12m puro | **Parcial** — supera equal-weight, 12m vence | Fechado |
| Exp 4: Walk-forward | Adaptação melhora OOS | **Rejeitada** — pesos fixos superiores | Fechado |

**Conclusão unificada:** O fator momentum de 12 meses é o sinal mais eficaz, mais estável e mais difícil de superar no mercado brasileiro. Compostos de múltiplas janelas não agregam valor consistente. Complexidade adicional introduz estimation error que supera qualquer ganho teórico.

---

## Próximo — Experimento 5 (Planejado)

**Hipótese: Regime-Switching Explícito**

Em vez de re-otimizar pesos mensalmente, identificar explicitamente o regime de mercado (momentum lento 24m vs rápido 12m) usando variável de estado observável, e chavear entre dois conjuntos fixos de pesos pré-calibrados.

**Variáveis de regime candidatas:**
- Volatilidade realizada do IBOV (GARCH ou rolling std 21d) — alta vol → regime de reversão → menor peso em 12m
- Direção da Selic (alta/baixa/estável) — ciclo de alta → penaliza momentum financeiro

**Validação:** walk-forward idêntico ao Exp 4 para comparabilidade direta.

---

## Roadmap

### Concluído
- [x] Itaúba v1 — 13 ativos, 5 pilares, Inverse Volatility, Jan-Fev 2026
- [x] Cumaru v1 — top 2 por setor IBOV, momentum 12-1, março 2026
- [x] Exp 1 — CCF KBW-IBOV lead-lag (rejeitada)
- [x] Exp 2 — IC setorial por janela (confirmada)
- [x] Exp 3 — Otimização de pesos compostos in-sample
- [x] Exp 4 — Walk-forward OOS pesos adaptativos (rejeitada)

### Em andamento
- [ ] Exp 5 — Regime-switching explícito via variável de estado observável
- [ ] Cumaru v2 — seleção adaptativa multi-critério por setor (usando findings Exp 2)
- [ ] Log de operações automático + drawdown chart

### Planejado (pós-vestibular)
- [ ] Itaúba v3 — rebalanceamento automático com registro de operações
- [ ] ETL e plataforma de monitoramento de CRI pulverizado (tese de produto pós-master's)
- [ ] Retorno à REC Gestão para automatizar modelo de previsibilidade de dividendos do RECR11

---

## Stack Técnico

- **Python** — pandas, numpy, yfinance, matplotlib, scipy, statsmodels
- **Dados** — Yahoo Finance via yfinance · frequência mensal · 2010–2026
- **Deploy** — GitHub Pages

---

## Notas Técnicas

- Retornos: logarítmicos `log(P_t / P_t-1)`
- Filtro de liquidez: ativos com menos de 70% de preenchimento descartados
- Normalização cross-sectional: z-score por data antes de compor sinais
- IC: correlação de Pearson · mínimo 10 ativos por data para cálculo válido
- Walk-forward: janela de treino rolling 36 meses · critério IC Sharpe
- Universo final: 57 ativos após filtros (de 79 tentados)

---

*Wood Capital · Documento público · Marco 2026 · São Paulo, Brasil*  
*Portfólio hipotético e educacional. Não constitui recomendação de investimento.*
