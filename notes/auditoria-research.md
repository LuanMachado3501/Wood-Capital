# Caderno de Estudo & Auditoria Técnica — Wood Capital (`research.html`)

> **Propósito:** Guia pessoal de revisão técnica, matemática, econômica e de integridade de código dos experimentos publicados em `research.html` e dos scripts em `research/`.  
> **Escopo:** Auditoria estática (nenhum código de produção ou experimento foi alterado).  
> **Como usar:** Em cada bloco, marque seu nível atual em `[Status]` e anote suas dúvidas ou correções planejadas em `[Dúvidas/Alertas de Código]`.

---

## Mapa Rápido de Lastro (`research.html` ← Scripts)

| Seção em `research.html` | Script de Origem | Artefato Dinâmico? | Diagnóstico de Lastro |
|---|---|---|---|
| **Summary Bar** (`57 ativos`, `2010–2026`) | `research/teoria_3.py` / `teoria_5.py` | Não (hardcoded) | Sem snapshot de dados; `yf.download` ao vivo varia com a data. |
| **Exp 1 · CCF KBW → IBOV** (tabela `D-1`, `D0`, `D+1`) | `research/teoria_1.py` | Não (hardcoded) | **Lastro quebrado:** período divergente (`2000–2026` no HTML vs `2010–2026` no código), direção invertida no `ccf(KBW, IBOV)`, só calcula lags ≥ 0 e só imprime `lag 0`. |
| *(Órfão — fora do HTML)* | `research/teoria_2.py` | Nenhum | Calcula IC agregado (3m/6m/12m/24m) em 58 tickers manuais; citado no `README.md`, mas **ausente** em `research.html`. |
| **Exp 2 · IC por Setor** (tabela de 5 setores) | `research/teoria_3.py` + `research/setores.py` | Não (hardcoded) | **Parcial:** `setores.py` tem 14 setores (e `CYRE3.SA` duplicado); 7 setores têm <5 ativos e viram `NaN` silenciosamente; `Industria` e `Saude` foram omitidos sem justificativa; valores de Financeiro/Commodities ocultos como `"neg."`. |
| **Exp 3 · Pesos Compostos IS** (tabela + `~14x / ~12x / ~10x`) | `research/teoria_4.py` | Não (hardcoded) | **Mistura de períodos + bug de warmup:** linhas `Equal-weight` (`0.0493`) e `12m puro` (`0.0611`) foram copiadas do Exp 4 (OOS 133m), não do `teoria_4.py`; `12m puro` acumula ~12 meses a mais que o composto no `cumsum()` (daí a contradição `14x > 12x` com IC médio menor); unidade `"x"` é incorreta (é soma de correlações). |
| **Exp 4 · Walk-Forward OOS** (tabela + regimes + gráfico) | `research/teoria_5.py` → `research/exp4_walkforward.png` | Apenas a imagem (salva como JPEG com extensão `.png`) | Tabela fecha com o painel 1 do gráfico, **mas**: (1) texto diz *"pior dos quatro"* quando `Equal-weight` é pior; (2) texto dos *"Três Regimes"* **contradiz** o painel 3 do próprio gráfico (`w24` está em `0.0`, não `0.5`, em 2021–2023); (3) benchmark `Pesos Exp3 fixos OOS` tem vazamento in-sample; (4) grid limita pesos a `<= 0.5`, proibindo o WF de escolher `12m puro`. |
| **Exp 5 · Regime-Switching** (planejado) | *Ainda não implementado* | N/A | Apenas proposta conceitual no HTML (`research.html#next`). |

---

## Bloco 0 — Infraestrutura de Dados, Retornos e Universo (`setores.py` + pipeline `teoria_2..5.py`)

### [Tese]
- **Proposição operacional:** Uma amostra mensal de 2010–2026 dos componentes atuais do IBOVESPA filtrados por preenchimento ≥ 70% (`57 ativos`) representa de forma não viesada o universo investível brasileiro para testar sinais de momentum cross-sectional.
- **Critério de falseabilidade:** Se a inclusão de empresas deslistadas/saídas do IBOV (universo *point-in-time*) ou o ajuste consistente de dividendos alterar o sinal ou a significância do IC médio, a robustez do backtest é refutada.

### [Teoria Matemática]
- **Retorno Logarítmico (continuamente composto):**
  $$r_{i,t} = \ln\left(\frac{P_{i,t}}{P_{i,t-1}}\right)$$
  - *Propriedade usada no código:* aditividade temporal — a soma de log-retornos equivale ao log-retorno acumulado da janela:
    $$\text{Mom}_{i,t}(L) = \sum_{k=1}^{L} r_{i,t-k} = \ln\left(\frac{P_{i,t-1}}{P_{i,t-1-L}}\right)$$
- **Alinhamento temporal de sinal e alvo (Skip-Month):**
  - Código: `mom = ret.shift(1).rolling(L).sum()` e `ret_futuro = ret.shift(-1)`.
  - Na data $t$: o sinal usa retornos de $t-L$ até $t-1$, **pula o mês $t$** (*skip-month*), e tenta prever $r_{i,t+1}$.
  - *Observação de nomenclatura:* para `L = 12`, o código mede **12 meses de retorno** ($t-12 \dots t-1$) + 1 mês pulado ($t$) = janela **13-2** (enquanto o clássico "12-1" de Fama-French usa 11 meses de retorno, de $t-12$ a $t-2$ para prever $t$, ou $t-11$ a $t-1$ para prever $t+1$).
- **Conceitos formais para estudar e catalogar:**
  - *Log-returns vs Simple Returns* (aditividade no tempo vs aditividade em portfólio/cross-section)
  - *Survivorship Bias* (Viés de Sobrevivência) & *Look-Ahead Bias* em filtros de amostra
  - *Point-in-Time (PIT) Universe* e *Corporate Actions / Total Return Adjustment* (`Adj Close` vs `Close`)
  - *Short-Term Reversal & Skip-Month Convention* (Jegadeesh, 1990; Jegadeesh & Titman, 1993)

### [Teoria Econômica]
- **Por que pular o último mês (skip-month)?** Em horizonte de 1 mês, retornos de ações exibem **reversão de curto prazo** causada por fricções de microestrutura (*bid-ask bounce*, impacto de liquidez temporário, rebalanceamento de inventário de *market makers* e sobrerreação de fluxo). Pular o mês $t$ isola o fenômeno de **continuação de médio prazo (momentum)** do ruído de liquidez de curto prazo.
- **Por que dividendos importam tanto na B3?** A B3 tem alto *dividend yield* (Utilities, Bancos, Petrobras) e JCP. Sem ajuste de proventos (*Total Return*), cada data-ex gera uma queda artificial no preço que contamina tanto o sinal de momentum quanto o retorno futuro.

### [Status: Entendo / Só Intuição / Estudar]
- [ ] Entendo
- [ ] Só Intuição
- [ ] Estudar
- **Notas pessoais:** _(...)_

### [Dúvidas/Alertas de Código]
- **Viés de Sobrevivência grave:** `setores.py` e `teoria_2.py` usam a composição **atual (~2025/2026)** do IBOV projetada de volta a 2010 — empresas que faliram ou saíram do índice (ex.: OGX, AMER3, Eletropaulo, Cielo) estão ausentes.
- **Look-ahead no filtro de 70%:** `precos.dropna(thresh=int(len(precos) * 0.7), axis=1)` olha a série inteira (2010–2026) antes de qualquer teste OOS.
- **`auto_adjust` omitido:** `teoria_1..5.py` chamam `yf.download(...)["Close"]` sem explicitar `auto_adjust=True` (dependendo da versão do `yfinance`, pode baixar preço não ajustado por dividendos).
- **Bugs de cadastro em `research/setores.py`:**
  - `"CYRE3.SA"` aparece **duplicado** na linha 47 (`Consumo`) e na linha 80 (`Imobiliario`, sobrescrevendo a primeira).
  - Tickers obsoletos/incorporados/inconsistentes: `BRML3.SA` (incorporada pela Aliansce/Allos), `SOMA3.SA` (fundida com Arezzo → `AZZA3.SA`), `TRPL4.SA` (mudou para `ISAE4.SA`), `RDVT3.SA` (ticker inválido?), `ALLD3.SA` classificado como `Shoppings` (é varejo/distribuição de eletrônicos), `MULT3.SA` e `ALOS3.SA` em `Consumo` em vez de `Shoppings`.
  - **Dupla contagem / Colinearidade:** pares ON/PN ou holding/controlada no mesmo setor (`PETR3`+`PETR4`, `BBDC3`+`BBDC4`, `ITUB4`+`ITSA4`, `GGBR4`+`GOAU4`) inflam o $N$ cross-sectional artificialmente.

---

## Bloco 1 — Experimento 1: Correlação Cruzada (CCF) KBW → IBOV (`research/teoria_1.py`)

### [Tese]
- **Hipótese econômica testada:** O índice bancário americano KBW (`^BKX`, proxy do ciclo financeiro global) **antecipa** os retornos diários do IBOVESPA (`^BVSP`) com defasagem de 1 a 5 dias úteis (*lead-lag effect*).
- **Critério de falseabilidade:** A hipótese é **refutada** se a correlação contemporânea em $D0$ dominar claramente as correlações defasadas e se os lags onde KBW precede o IBOV não apresentarem correlação positiva estatisticamente significativa (e economicamente explorável após custos).

### [Teoria Matemática]
- **Função de Correlação Cruzada (Cross-Correlation Function — CCF):**
  $$\hat{\rho}_{xy}(k) = \frac{\hat{\gamma}_{xy}(k)}{\sqrt{\hat{\gamma}_{xx}(0)\,\hat{\gamma}_{yy}(0)}}, \quad \hat{\gamma}_{xy}(k) = \frac{1}{n}\sum_{t=1}^{n-k}(x_{t+k} - \bar{x})(y_t - \bar{y})$$
  *(Com `adjusted=False` em `statsmodels`, o denominador é $n$ — estimador viesado de menor variância — em vez de $n - k$.)*
- **Atenção crítica à convenção de sinal de `statsmodels.tsa.stattools.ccf(x, y)`:**
  - Para $k \ge 0$, `ccf(x, y)[k]` calcula $\text{Corr}(x_{t+k}, y_t)$, ou seja, **$y$ lidera $x$**!
- **Intervalo de Confiança usado no código (`teoria_1.py` linhas 31–32):**
  $$\text{IC}_{95\%} = \pm \frac{1.96}{\sqrt{n}}$$
  *(Aproximação assintótica de Bartlett sob $H_0$ de **dois processos ruído branco independentes** — i.e., sem autocorrelação, sem correlação contemporânea e sem heteroscedasticidade condicional.)*
- **Análise de Quebra Estrutural (Split Pré/Pós-2018):** estimação separada em duas subamostras (`< 2018-01-01` e `>= 2018-01-01`), sem teste formal de mudança estrutural (ex.: teste de Chow ou teste $z$ via transformação de Fisher para diferença entre duas correlações).
- **Conceitos formais para estudar e catalogar:**
  - *Cross-Correlation Function (CCF)* & *Lead-Lag Relationship*
  - *Bartlett's Formula* para variância assintótica de ACF/CCF
  - *Prewhitening* (pré-branqueamento via ARMA/GARCH antes da CCF — Box & Jenkins)
  - *Granger Causality* (teste formal de previsibilidade linear entre séries)
  - *Fisher's r-to-z Transformation* (para testar se $\rho_{\text{pós}} = \rho_{\text{pré}}$)
  - *Hipótese Nula ($H_0$) vs Hipótese Alternativa ($H_1$)*

### [Teoria Econômica]
- **Transmissão internacional de informação e eficiência informacional (EMH):** Como Nova York e São Paulo operam com grande sobreposição de horário de pregão, choques macroeconômicos globais e de fluxo de risco (*risk-on / risk-off*) são arbitrados intradiariamente via ADRs (EWZ, PBR, VALE, ITUB), futuros de índice e ETFs globais — eliminando defasagens diárias (*lead-lag* colapsa em $D0$).
- **Reversão em $D+1$ pós-2018 (hipótese de microestrutura):** Sobrerreação intradiária seguida de reversão no dia seguinte (*short-term reversal / price pressure*) pode decorrer de: (1) fluxos mecânicos de ETFs e fundos sistemáticos que pressionam liquidez no fechamento; (2) *nonsynchronous trading* (fechamentos ligeiramente defasados entre B3 e NYSE/NASDAQ, efeito de fuso/horário de verão); e (3) participação de fluxo de varejo (*noise traders*) gerando pressão temporária de preço.

### [Status: Entendo / Só Intuição / Estudar]
- [ ] Entendo
- [ ] Só Intuição
- [ ] Estudar
- **Notas pessoais:** _(...)_

### [Dúvidas/Alertas de Código]
- **BUG CRÍTICO — Direção invertida da CCF (`teoria_1.py` linhas 34–35):** O código chama `ccf(df["KBW"], df["IFNC"])`. Como `statsmodels` computa $\text{Corr}(x_{t+k}, y_t)$, o lag $k > 0$ está medindo **IBOV hoje ($t$) vs KBW no futuro ($t+k$)** — o oposto de "KBW antecipa IBOV"! Para testar KBW liderando IBOV, a ordem deveria ser `ccf(IBOV, KBW)`.
- **BUG CRÍTICO — Lags negativos ausentes:** `research.html` afirma testar *"lags D-5 até D+5"*, mas `ccf(..., nlags=20)` calcula apenas $k = 0, 1, \dots, 19$ (uma única direção).
- **Inconsistência de janela:** `research.html` diz `2000–2026`; `teoria_1.py` baixa `2010-01-01` a `2026-03-01`.
- **Números sem lastro no console:** `teoria_1.py` só imprime `lag 0` (`ccf[0]`). Os valores `D-1 (~0.08)` e `D+1 (-0.022 / -0.108)` da tabela HTML não são impressos pelo script.
- **Inversão conceitual de $H_0$ no texto (`research.html` linha 392):** O texto define *"Hipótese nula: correlação em D-1 a D-5 é maior do que em D0"*. Essa é a hipótese de pesquisa ($H_1$); a hipótese nula ($H_0$) é a ausência de antecipação ($\rho(k) = 0$ para $k \neq 0$).
- **Banda de confiança subestimada:** $\pm 1.96/\sqrt{n}$ ignora $\rho_0 \approx 0.48$ e o clustering de volatilidade (GARCH) de retornos diários — sem *prewhitening*, aumenta falsos positivos em lags como $D+1$.
- **Detalhe de código legado:** A coluna de `^BVSP` se chama `"IFNC"` no script (resquício de teste anterior com o índice financeiro).
- **Alinhamento de feriados (`dropna()`):** Remover feriados apenas dos EUA ou apenas do Brasil faz com que `shift(1)` (feito antes do `dropna` na linha 16–17) crie retornos de 2 dias em pregões pós-feriado, distorcendo levemente a CCF de curto prazo.

---

## Bloco 2 — Experimento 2: Momentum Multi-Horizonte (`teoria_2.py`) e IC Setorial (`teoria_3.py`)

### [Tese]
- **Hipótese (Exp 2A — `teoria_2.py`, não publicado no HTML):** O fator momentum apresenta poder preditivo cross-sectional positivo no universo amplo do IBOVESPA, com pico na janela de 12 meses.
- **Hipótese (Exp 2B — `teoria_3.py`, publicado no HTML):** A janela ótima de momentum varia sistematicamente conforme o ciclo operacional de cada setor econômico (Consumo: ciclos curtos 3–6m; Utilities/Commodities: ciclos longos 12–24m; Financeiro: fraco/nulo por dominância da política monetária).
- **Critério de falseabilidade:** A hipótese setorial é **refutada** se todos os setores atingirem pico na mesma janela ou se as diferenças de IC entre setores/janelas forem estatisticamente indistinguíveis de ruído amostral.

### [Teoria Matemática]
- **Information Coefficient (IC) Cross-Sectional (Pearson):**
  Para cada mês $t$, sobre o conjunto $S_t$ de ativos comuns com sinal e retorno futuro disponíveis ($|S_t| \ge 10$ em `teoria_2.py`; $|S_t| \ge 5$ em `teoria_3.py`):
  $$\text{IC}_t = \frac{\sum_{i \in S_t} (s_{i,t} - \bar{s}_t)(r_{i,t+1} - \bar{r}_{t+1})}{\sqrt{\sum_{i \in S_t}(s_{i,t} - \bar{s}_t)^2}\sqrt{\sum_{i \in S_t}(r_{i,t+1} - \bar{r}_{t+1})^2}}$$
- **Métricas agregadas ao longo de $T$ meses:**
  - **IC Médio:** $\overline{\text{IC}} = \frac{1}{T}\sum_{t=1}^{T} \text{IC}_t$
  - **Hit Rate do IC (`IC > 0 %`):** $\frac{1}{T}\sum_{t=1}^{T} \mathbb{1}(\text{IC}_t > 0)$
  - **IC Acumulado (em `teoria_2.py`):** $\sum_{\tau=1}^{t} \text{IC}_\tau$
- **Estatística que FALTA no código (mas é essencial para inferência):**
  $$t_{\text{IC}} = \frac{\overline{\text{IC}}}{\hat{\sigma}_{\text{IC}} / \sqrt{T}}$$
  *(ou com erro padrão robusto a autocorrelação — Newey-West — caso a série $\text{IC}_t$ tenha dependência serial).*
- **Conceitos formais para estudar e catalogar:**
  - *Cross-Sectional Information Coefficient (IC)* — Pearson IC vs *Rank IC* (Spearman)
  - *Fundamental Law of Active Management* (Grinold, 1989; Grinold & Kahn, 2000): $\text{IR} \approx \text{IC} \cdot \sqrt{\text{BR}}$
  - *Erro Padrão da Correlação Amostral em Pequenas Amostras* ($N = 5$ a $9$ ativos)
  - *Estatística $t$ de Série Temporal de ICs* e *Newey-West HAC Standard Errors*
  - *Industry Momentum vs Stock-Specific (Idiosyncratic) Momentum* (Moskowitz & Grinold, 1999; Grundy & Martin, 2001)

### [Teoria Econômica]
- **Origens do Momentum:**
  - *Comportamentais:* sub-reação inicial a notícias/resultados (*underreaction*, efeito disposição, ancoragem — Barberis, Shleifer & Vishny, 1998; Hong & Stein, 1999) seguida de difusão lenta de informação e sobrerreação tardia (*positive feedback trading*).
  - *Risco / Macro:* exposição variável no tempo a fatores macroeconômicos e risco de *momentum crashes* em reversões abruptas de mercado (Daniel & Moskowitz, 2016).
- **Heterogeneidade setorial:**
  - **Utilities / Infraestrutura:** receitas reguladas, contratos de longo prazo (PPA/RAP), revisões tarifárias periódicas e ciclos longos de capex → tendências de re-rating mais lentas e persistentes (janelas 12–24m).
  - **Financeiro (Bancos) no Brasil:** sensibilidade extrema à curva de juros (DI futuro / surpresas do Copom-Selic) e ciclos de inadimplência → mudanças de expectativa macro provocam reversões rápidas intra-setoriais ou forte correlação comum (fator único dominante, reduzindo dispersão de momentum intra-setor).
  - **Commodities:** preços ditados por choques globais de oferta/demanda (China, minério, petróleo) com forte componente de reversão à média cíclica; além disso, empresas altamente correlacionadas ao mesmo fator macro têm baixo sinal idiossincrático relativo entre si.

### [Status: Entendo / Só Intuição / Estudar]
- [ ] Entendo
- [ ] Só Intuição
- [ ] Estudar
- **Notas pessoais:** _(...)_

### [Dúvidas/Alertas de Código]
- **Script órfão (`teoria_2.py`):** O `README.md` cita `teoria_2.py` como parte do Exp 2, mas **nenhum resultado** do momentum agregado (`teoria_2.py`, com 58 tickers hardcoded diferentes dos 79 de `setores.py`) está publicado em `research.html`.
- **Amostra cross-sectional minúscula em `teoria_3.py`:** `calcular_ic` exige apenas `len(comum) >= 5` (linha 38). Correlação de Pearson com 5–9 ações tem ruído enorme (erro padrão de ~0.40–0.58 por mês) e é muito vulnerável a 1 único outlier (ex.: MGLU3 ou IRBR3).
- **Setores silenciosamente descartados ou omitidos:**
  - `teoria_3.py` tem 14 setores em `setores.py`, mas 7 têm ≤ 4 tickers (`Agro`, `Celulose`, `Imobiliario`, `Shoppings`, `Tecnologia`, `Telecom`, `Varejo`) e produzem série vazia (`NaN`) no `calcular_ic` (pois o filtro externo é `< 2`, mas o interno é `>= 5`).
  - `Industria` (6 tickers) e `Saude` (7 tickers) somem da tabela de `research.html` sem justificativa (viés de seleção de reporte / *cherry-picking* visual?).
  - `Financeiro` e `Commodities` mostram apenas `"neg."` sem números nem $t$-stat — não dá para saber se o IC é `-0.005` (ruído estatístico) ou `-0.10` (reversão real).
- **Pearson em vez de Spearman:** `s[comum].corr(r[comum])` usa Pearson; sem winsorização, retornos extremos distorcem o IC.
- **Colinearidade intra-setor:** Em `Petroleo` (`PETR3`+`PETR4`), `Financeiro` (`BBDC3`+`BBDC4`, `ITUB4`+`ITSA4`) e `Commodities` (`GGBR4`+`GOAU4`), pares quase idênticos distorcem a correlação intra-setorial em amostras de apenas 7–9 tickers.
- **Contradição na confirmação da hipótese:** O texto do Exp 2 previa *"Consumo (ciclos curtos): janela 3–6m"*, e o resultado deu `12m` — ou seja, a sub-hipótese específica de Consumo foi refutada, mas o bloco foi marcado como *"Hipótese Confirmada"* sem ressalva.

---

## Bloco 3 — Experimento 3: Normalização Cross-Sectional e Pesos Compostos In-Sample (`research/teoria_4.py`)

### [Tese]
- **Hipótese testada:** Combinar linearmente sinais normalizados de múltiplas janelas de momentum ($3\text{m}, 6\text{m}, 12\text{m}, 24\text{m}$) supera o sinal puro de 12 meses em poder preditivo médio ($\overline{\text{IC}}$) e/ou estabilidade ($\text{IC Sharpe}$).
- **Critério de falseabilidade:** Mesmo no teto teórico **in-sample** (cenário mais favorável possível ao composto), se os ganhos sobre o sinal 12m puro forem irrelevantes ou se o sinal composto perder em consistência/acumulado em amostra alinhada, a hipótese de combinação multi-janela é enfraquecida/refutada.

### [Teoria Matemática]
- **Padronização Cross-Sectional (Z-Score por data $t$):**
  $$z_{i,t}^{(L)} = \frac{\text{Mom}_{i,t}(L) - \mu_t^{(L)}}{\sigma_t^{(L)}}$$
  onde $\mu_t^{(L)}$ e $\sigma_t^{(L)}$ são a média e o desvio-padrão amostral (`ddof=1`) entre todos os ativos válidos na data $t$. Remove diferenças de escala (retornos de 24m têm variância muito maior que retornos de 3m).
- **Sinal Composto (Combinação Convexa de Z-Scores):**
  $$S_{i,t}(w) = w_3 z_{i,t}^{(3)} + w_6 z_{i,t}^{(6)} + w_{12} z_{i,t}^{(12)} + w_{24} z_{i,t}^{(24)}$$
  sujeito a:
  $$w_k \in \{0.0, 0.1, 0.2, 0.3, 0.4, 0.5\}, \quad \sum w_k = 1, \quad w_3 \le 0.2$$
  *(Espaço discreto de exatamente **73 combinações** válidas — otimização por Grid Search exaustivo in-sample).*
- **IC Sharpe (Information Ratio do IC — também chamado de `ICIR`):**
  $$\text{ICIR} = \frac{\overline{\text{IC}}}{\hat{\sigma}_{\text{IC}}}$$
  *(Atenção: não anualizado! Para anualizar com dados mensais, multiplica-se por $\sqrt{12}$. Note que $\text{ICIR} \cdot \sqrt{T} = t_{\text{IC}}$.)*
- **Conceitos formais para estudar e catalogar:**
  - *Cross-Sectional Standardization (Z-score)* & *Winsorization* (corte de outliers, ex.: $\pm 3\sigma$)
  - *IC Information Ratio (ICIR)*
  - *In-Sample Overfitting & Multiple Testing Bias* (testar 73 combinações no mesmo dataset infla o máximo observado)
  - *Deflated Sharpe Ratio* (Bailey & López de Prado, 2014) / *Bonferroni & Benjamini-Hochberg*
  - *Signal Blending / Multi-Horizon Factor Combination*

### [Teoria Econômica]
- **Por que combinar escalas temporais poderia ajudar?** Diferentes horizontes de momentum capturam dinâmicas distintas de difusão de informação (revisões de lucro trimestrais em 3–6m vs ciclos macro/setoriais de 12–24m). Em tese, se os erros de previsão de janelas diferentes não forem perfeitamente correlacionados, um composto reduz a variância do sinal (*diversificação de sinal*) e suaviza o *turnover* em pontos de inflexão.
- **Por que pode falhar na prática?** As janelas $3\text{m} \subset 6\text{m} \subset 12\text{m} \subset 24\text{m}$ são **fortemente sobrepostas (colineares)** — logo o ganho de diversificação é limitado, enquanto janelas muito curtas ($3\text{m}$) introduzem ruído de reversão e janelas longas ($24\text{m}$) introduzem atraso (*lag*) nas viradas de ciclo.

### [Status: Entendo / Só Intuição / Estudar]
- [ ] Entendo
- [ ] Só Intuição
- [ ] Estudar
- **Notas pessoais:** _(...)_

### [Dúvidas/Alertas de Código]
- **ERRO GRAVE DE CONSISTÊNCIA NA TABELA DE `research.html` (linhas 500–504):**
  - `teoria_4.py` **nunca imprime** os valores de `Equal-weight` e `12m puro` (eles nem existem no grid `pesos_opcoes = [0..0.5]`!).
  - Os valores colocados na tabela do Exp 3 para `Equal-weight` (`0.0493 / 0.192`) e `12m puro` (`0.0611 / 0.231`) são **exatamente os valores OOS de 133 meses do Exp 4 (2015–2026)**, misturados na mesma tabela com os valores In-Sample do composto (`0.0723 / 0.262`, ~169 meses 2012–2026)! **Janelas temporais incompatíveis na mesma tabela.**
- **BUG DE WARMUP / ALINHAMENTO NO GRÁFICO (`teoria_4.py` linhas 61 e 84–91):**
  - `comp_ic` soma `w3*mom_3n + w6*mom_6n + w12*mom_12n + w24*mom_24n`. Em pandas, `0.0 * NaN = NaN` e `mom_24n` só nasce após 25 meses (2012).
  - Já `ic_12` (linha 91) nasce após 13 meses (2011) — **acumulando 12 meses a mais no `cumsum()`** e mantendo ativos com histórico entre 12m e 24m que são descartados no composto!
  - Isso explica a **contradição matemática no texto**: como o composto pode ter IC médio *maior* (`0.0723 > 0.0611`) e IC acumulado *menor* (`~12x < ~14x`)? Só porque as séries têm **comprimentos $T$ diferentes**!
- **Erro de unidade no texto (`research.html` linha 507):** `~14x`, `~12x`, `~10x` — o gráfico plota `ic.cumsum()` (soma aditiva de correlações, adimensional), **não** múltiplo de capital (`14x` sugere 1.400% de retorno!).
- **Teto artificial de peso (`<= 0.5`):** O comentário da linha 49 diz *"variando de 0 a 1 em steps de 0.25"*, mas o código usa `[0.0, 0.1, 0.2, 0.3, 0.4, 0.5]` — impossibilitando o grid de testar pesos concentrados (>50% em 12m).
- **Vazamento do Exp 2 → Exp 3:** A restrição `w3 <= 0.2` foi imposta usando o aprendizado in-sample do Exp 2 sobre o mesmo período 2010–2026.

---

## Bloco 4 — Experimento 4: Walk-Forward OOS com Pesos Adaptativos (`research/teoria_5.py`)

### [Tese]
- **Hipótese testada:** Re-otimizar mensalmente os pesos das 4 janelas de momentum sobre uma janela móvel de 36 meses (maximizando $\text{IC Sharpe}$) captura mudanças de regime de mercado e supera pesos fixos em validação *Out-of-Sample* (OOS).
- **Critério de falseabilidade:** A hipótese é **refutada** se o Walk-Forward OOS apresentar $\overline{\text{IC}}$ ou $\text{ICIR}$ inferior (ou não estatisticamente superior) ao benchmark simples e livre de parâmetros `12m puro` no mesmo período OOS (`133 meses`).

### [Teoria Matemática]
- **Validação Walk-Forward Rolling (Janela Deslizante):**
  - Para cada mês de teste $t \in \mathcal{T}_{\text{OOS}}$ ($T = 133$ meses, pós-warmup de 24m + treino de 36m):
    1. Define janela de treino $\mathcal{W}_t = \{t-36, \dots, t-1\}$.
    2. Escolhe o vetor de pesos ótimo in-sample na janela:
       $$\hat{w}_t = \arg\max_{w \in \mathcal{G}_{73}} \frac{\overline{\text{IC}}_{\mathcal{W}_t}(w)}{\hat{\sigma}_{\text{IC},\mathcal{W}_t}(w)}$$
    3. Avalia fora da amostra no mês $t$: $\text{IC}_t^{\text{OOS}} = \text{IC}_t(\hat{w}_t)$.
- **Trade-off Viés–Variância (*Bias–Variance Trade-off*) e *Estimation Error*:**
  - Estimar 3 graus de liberdade de pesos ótimos (via argmax sobre 73 combinações) com apenas $n = 36$ meses de treino tem enorme variância amostral (como $\hat{\sigma}_{\text{IC}} \approx 0.26$, o erro padrão de $\overline{\text{IC}}$ em 36 meses é $0.26 / \sqrt{36} \approx 0.043$ — quase igual ao próprio sinal médio $\approx 0.06$!).
  - Assim, o otimizador ajusta ruído da janela passada (*overfitting*) em vez de detectar mudança genuína de regime.
- **Significância estatística implícita (calculada na auditoria sobre a tabela OOS, $N=133$):**
  - `12m puro OOS`: $\text{ICIR} = 0.2313 \implies t = 0.2313 \sqrt{133} \approx 2.67$ ($p < 0.01$ contra $H_0: \overline{\text{IC}} = 0$).
  - `Walk-forward OOS`: $\text{ICIR} = 0.2114 \implies t \approx 2.44$ ($p \approx 0.016$).
  - `Equal-weight OOS`: $\text{ICIR} = 0.1924 \implies t \approx 2.22$ ($p \approx 0.028$).
  - *Porém:* o script não testa se a diferença $\overline{\text{IC}}_{12m} - \overline{\text{IC}}_{WF} = 0.0043$ é estatisticamente diferente de zero!
- **Conceitos formais para estudar e catalogar:**
  - *Rolling vs Expanding Walk-Forward Validation*
  - *Purging & Embargoing* em séries temporais financeiras (López de Prado, *Advances in Financial Machine Learning*)
  - *Bias–Variance Trade-off* & *Parameter Estimation Error* (DeMiguel, Garlappi & Uppal, 2009 — o famoso paper *"1/N"*!)
  - *Teste Pareado para Diferença de ICs* e *Teste Jobson-Korkie / Memmel* (diferença de Sharpe Ratios)
  - *Regularização / Shrinkage de Pesos* (ex.: encolher pesos ótimos em direção a um prior fixo para conter turnover de parâmetros)

### [Teoria Econômica]
- **Regimes de mercado vs velocidade de detecção:** Regimes macroeconômicos (ciclos de Selic, choques como COVID-2020, crises políticas/fiscais como 2015–2016) realmente alteram a persistência das tendências. Contudo, uma janela *rolling* de 36 meses é **lenta demais para detectar a virada em tempo real** (efeito chicote / *whipsaw*: só dá peso ao novo regime depois que boa parte dele já passou) e **curta demais para estimar o IC Sharpe sem ruído**. Esse é o dilema clássico de *adaptive factor timing* (Asness, Chandra, Ilmanen & Israel, 2017 — *"Contrarian Factor Timing is Deceptively Difficult"*).

### [Status: Entendo / Só Intuição / Estudar]
- [ ] Entendo
- [ ] Só Intuição
- [ ] Estudar
- **Notas pessoais:** _(...)_

### [Dúvidas/Alertas de Código]
- **ERRO FACTUAL #1 — *"Walk-forward é o pior dos quatro"* (`research.html` linhas 544 e 601):** Falso segundo a própria tabela logo acima! `Equal-weight OOS` é pior em todas as métricas (`IC 0.0493`, `Sharpe 0.1924`, `IC+ 56.4%`) que o `Walk-forward OOS` (`0.0568`, `0.2114`, `58.6%`). O Walk-forward ficou em **3º de 4**.
- **ERRO FACTUAL #2 — Descrição dos *"Três Regimes"* contradiz o próprio gráfico (`research.html` linhas 549–563 vs `research/exp4_walkforward.png` painel 3):**
  - O HTML afirma: *"2019–2022: w24 domina (~0.5 fixo por quase 3 anos)"*.
  - No gráfico `exp4_walkforward.png` (painel 3), `w24` (laranja) cai a **`0.0`** de ~2021 até quase o fim de 2023! Quem domina em `0.5` durante 2018–2023 são **`w6` (azul)** e **`w12` (verde)** (e `w3` cinza sobe a `0.2` em 2021–2022). `w24` (laranja) só fica em `0.5` em **2015–2017** e em **2024.5–2026**.
- **VAZAMENTO DE AMOSTRA — Benchmark `Pesos Exp3 fixos OOS` NÃO é OOS (`teoria_5.py` linhas 134–139):** Os pesos `(0.0, 0.2, 0.5, 0.3)` foram escolhidos no Exp 3 usando o dataset inteiro (inclusive 2015–2026!). Usá-lo como benchmark "OOS" favorece artificialmente os pesos fixos (o único benchmark realmente livre de espionagem de pesos é `12m puro` e `Equal-weight`).
- **Restrição enviesada do espaço de busca (`teoria_5.py` linhas 61–66):** Como `pesos_opcoes` tem teto em `0.5`, o Walk-forward é **proibido por construção** de escolher `12m puro (0, 0, 1.0, 0)` — o que distorce a comparação contra `12m puro` e explica os pesos "batendo no teto" de `0.5` no gráfico 3. Além disso, `w3 <= 0.2` e o fallback `(0, 0.2, 0.5, 0.3)` carregam informação in-sample dos Exps 2 e 3.
- **Amostra cross-sectional desigual por `NaN` propagation:** Em `ic_periodo`, `w3*mom[3] + ... + w24*mom[24]` descarta qualquer ativo que não tenha 24m de histórico (mesmo quando `w24 = 0`), enquanto `ic_12_oos` (linha 128) inclui ativos que já têm 12m mas não 24m — os benchmarks não operam necessariamente sobre o mesmo conjunto exato de ações em todos os meses.
- **Formato do arquivo de imagem:** `research/exp4_walkforward.png` tem extensão `.png`, mas cabeçalho binário JPEG (`FF D8 FF E0`), diferente do PNG original em `Backtesting/exp4_walkforward.png` (mesmo conteúdo visual).

---

## Bloco 5 — Experimento 5 (Planejado) & Ponte Research → Produção (`itauba_export.py` / `cumaru_export.py`)

### [Tese]
- **Hipótese planejada (Exp 5 em `research.html#next`):** Substituir a re-otimização mensal contínua por um **Regime-Switching Explícito** baseado em uma variável de estado observável (Volatilidade Realizada/GARCH do IBOV ou direção da Selic), chaveando entre dois conjuntos fixos pré-calibrados de pesos, reduz *estimation error* e supera o `12m puro` OOS.
- **Critério de falseabilidade:** Se o modelo de regime-switching (calibrado estritamente OOS, inclusive o limiar/threshold de regime!) não superar o `12m puro` OOS após considerar custos de transação/turnover, o timing de fator não agrega valor líquido.

### [Teoria Matemática]
- **Candidata 1 — Volatilidade Realizada & GARCH(1,1):**
  - Volatilidade realizada rolling (21 dias úteis): $\hat{\sigma}_t = \sqrt{252} \cdot \text{std}(r_{t-20}, \dots, r_t)$.
  - Modelo $\text{GARCH}(1,1)$ (Bollerslev, 1986): $\sigma_t^2 = \omega + \alpha \epsilon_{t-1}^2 + \beta \sigma_{t-1}^2$.
  - *Nota crítica para o Exp 5:* limiares (ex.: "alta volatilidade = acima do percentil 75") **também devem ser estimados apenas na janela de treino** (expanding/rolling), sob pena de introduzir novo look-ahead bias!
- **Candidata 2 — Estado de Política Monetária (Selic):** variável discreta / tendência da taxa básica (ou melhor economicamente: **surpresa** na curva de juros DI futuro, pois movimentos antecipados já estão nos preços).
- **Ponte IC → Retorno de Portfólio (Produção — Itaúba & Cumaru):**
  - Pesos por *Inverse Volatility* (Risk Parity simplificado sem covariâncias):
    $$w_i = \frac{1 / \hat{\sigma}_i}{\sum_j (1 / \hat{\sigma}_j)}$$
  - Momentum 12-1 em produção (`cumaru_export.py` linha 133): retorno simples $(P_{t-1\text{m}} / P_{t-12\text{m}}) - 1$.
- **Conceitos formais para estudar e catalogar:**
  - *Markov Regime-Switching Models* (Hamilton, 1989) vs *Threshold Switching*
  - *Volatility-Managed Momentum* (Barroso & Santa-Clara, 2015; Moreira & Muir, 2017) — referência obrigatória para o Exp 5!
  - *Inverse Volatility Weighting* vs *Minimum Variance / Risk Parity*
  - *Long-Only Constraints & Transfer Coefficient (TC)* (Clarke, de Silva & Thorley, 2002): $\text{IR} \approx \text{TC} \cdot \text{IC} \cdot \sqrt{\text{BR}}$

### [Teoria Econômica]
- **Momentum Crashes (Daniel & Moskowitz, 2016):** O momentum sofre quebras catastróficas justamente após períodos de alta volatilidade e forte queda de mercado (*bear markets*), quando os perdedores (alto beta) saltam violentamente na retomada. Escalar exposição pela volatilidade (Barroso & Santa-Clara, 2015) costuma funcionar muito melhor do que trocar janelas (12m vs 24m)!
- **Lacuna Long-Short (IC) vs Long-Only (Fundos):** O IC mede a correlação em toda a distribuição (ganhadores e perdedores). Um portfólio *long-only* captura apenas metade do sinal (e perde o *short leg*, frequentemente a fonte mais forte de momentum em mercados emergentes) e sofre impacto real de custos de transação e slippage no rebalanceamento mensal.

### [Status: Entendo / Só Intuição / Estudar]
- [ ] Entendo
- [ ] Só Intuição
- [ ] Estudar
- **Notas pessoais:** _(...)_

### [Dúvidas/Alertas de Código]
- **Desconexão Research → Produção (`cumaru_export.py`):** O Exp 2 afirma que Financeiro e Commodities têm IC negativo em todas as janelas, mas o Cumaru v1 ainda aplica Momentum 12-1 positivo sobre Bancos, Fintechs, Seguros, Mineração e Siderurgia (reconhecido no roadmap para v2).
- **Vazamento temporal via `date.today()` nos exportadores:**
  - `itauba_export.py` (linhas 30–31) calcula `MOMENTUM_START/END` com base em `date.today()`, independente de `AVALIACAO_END = '2026-02-28'` — se reexecutado em data posterior, injeta momentum do futuro na avaliação passada!
  - `cumaru_export.py` (linha 36) usa `date.today() - 400 dias` para `JANELA_START`, o que quebra reprodutibilidade histórica se reexecutado depois.
- **Bugs pontuais detectados nos exportadores (para backlog futuro):**
  - `itauba_export.py`: não interpola `{alpha}` e `{ibov}` na `CARTA_MENSAL` (saem literais em `itauba_data.json` linha 294).
  - `cumaru_export.py` (linha 175) e `itauba_export.py` (linha 167): `stop_loss = -2 * vol_anual` gera stops impossíveis abaixo de `-100%` (ex.: `PCAR3` com `-125.8%` em `cumaru_data.json` e `AZZA3` com `-101.22%` em `itauba_data.json`).
  - `itauba_data.json` e `cumaru_data.json` não estão commitados no git (`??`), fazendo com que o GitHub Pages exiba `DEMO_DATA` em vez dos dados reais gerados.

---

## Trilha Recomendada de Estudo (Checklist de Conceitos Formais)

- [ ] **Séries Temporais & Econometria:** Retornos log vs simples, estacionariedade, ACF/CCF, fórmula de Bartlett, *prewhitening*, causalidade de Granger, modelos GARCH(1,1).
- [ ] **Estatística de Cross-Section & Fatores:** Pearson IC vs Rank IC (Spearman), ICIR, estatística $t$ e erros-padrão Newey-West, z-score cross-sectional e winsorização, Lei Fundamental da Gestão Ativa (Grinold & Kahn) e Transfer Coefficient (Clarke et al.).
- [ ] **Validação & Armadilhas Empíricas:** *Survivorship bias*, *look-ahead bias*, *data snooping / multiple testing* (Deflated Sharpe Ratio), *walk-forward* (rolling vs expanding), *purging & embargoing*, *bias–variance trade-off* em estimação de pesos (DeMiguel et al., 2009).
- [ ] **Finanças Empíricas (Momentum):** Jegadeesh & Titman (1993), Carhart (1997), Moskowitz & Grinold (1999), Asness, Moskowitz & Pedersen (2013), Barroso & Santa-Clara (2015), Daniel & Moskowitz (2016).
