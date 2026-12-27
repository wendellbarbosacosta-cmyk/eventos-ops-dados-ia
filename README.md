# EventosOps — Central de Dados & IA (Skills + MCP + BI)

![EventosOps — Central de Dados & IA](outputs/capa_eventos_ops_1280x769.png)

[![CI — EventosOps](https://github.com/wendellbarbosacosta-cmyk/eventos-ops-dados-ia/actions/workflows/ci.yml/badge.svg)](https://github.com/wendellbarbosacosta-cmyk/eventos-ops-dados-ia/actions/workflows/ci.yml)
![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)
![License: MIT](https://img.shields.io/badge/License-MIT-14B8A6)

> **Case autoral de estudo e portfólio** por **Wendell Barbosa Costa** (`Tecnólogo em Ciência de Dados e Inteligência Artificial — Instituto Infnet`).  
> Todos os registros são **sintéticos e determinísticos** (`seed=42`, ano-base `2026`). Nenhuma chave de API externa é necessária para reproduzir os testes, a demonstração ou os painéis.

---

## Resumo Executivo

Pequenas empresas de eventos costumam operar com planilhas soltas, agendas separadas e mensagens perdidas no WhatsApp — gerando risco de *double-booking*, perda de vendas conjuntas e pouca visibilidade de margem real.

O **EventosOps** demonstra uma arquitetura enxuta e auditável para centralizar **duas operações complementares** (**Estúdio Lumina — Fotografia & Filmagem** e **Harmonia Viva — Música ao Vivo**), separando rigorosamente **regras exatas em código determinístico** de **tarefas em linguagem natural com IA**.

---

## Por que esta arquitetura funciona (Determinístico vs. IA)

- **Código determinístico (`SQLite` + `Python` + `Pydantic v2`):** deduplicação por telefone normalizado, bloqueio de choque de agenda via índice único parcial (`idx_agenda_sem_choque`), cálculo de margem, trava de desconto automático (`> 10%`) e os 8 KPIs.
- **IA com Skills & MCP (`FastMCP` + 3 Skills Markdown):** interpretação de mensagens, extração estruturada sem inventar campos ausentes e redação de propostas/resumos executivos com pausa obrigatória de aprovação humana (*human-in-the-loop*).
- **Camada Analítica pronta para BI:** 4 views CSV (`utf-8-sig`), workbook Excel formatado, dashboard HTML interativo (Plotly), 4 gráficos 300 DPI e guia com medidas **DAX** para **Power BI Desktop** e **Looker Studio**.

---

## Principais Resultados do Case (2026, `seed=42`)

| # | KPI | Resultado |
| :--- | :--- | :--- |
| **1** | Taxa de Conversão do Funil | **44,72%** |
| **2** | Receita Bruta / Custos / Margem Líquida | **R$ 802.907,37** / R$ 492.773,50 / **R$ 310.133,87 (38,63%)** |
| **3** | Ticket Médio (120 contratos válidos) | **R$ 6.690,89** |
| **4** | Cross-Sell Foto + Música | **30,43%** (28/92 clientes ativos) |
| **5** | Ocupação da Agenda (fins de semana) | **28,61%** (119/416 slots) |
| **6** | Tempo Médio de 1ª Resposta | **60,1 min** |
| **7** | Inadimplência sobre Vencidos | **9,13%** (R$ 70.594,58 / R$ 773.254,27) |
| **8** | Melhor Canal por Receita Líquida | **Indicação — R$ 315.712,31 (68,83% conv.)** |

- **Dashboard interativo:** [`outputs/painel_eventos_executivo.html`](outputs/painel_eventos_executivo.html)
- **Guia Power BI & Looker Studio (DAX + tabela de auditoria):** [`docs/GUIA_POWERBI_LOOKER.md`](docs/GUIA_POWERBI_LOOKER.md)

![Receita, Custos e Margem Mensal](outputs/graficos/01_receita_margem_mensal.png)

![Desempenho por Canal e Conversão](outputs/graficos/02_desempenho_canais_conversao.png)

![Ocupação da Agenda de Fins de Semana](outputs/graficos/03_ocupacao_agenda_heatmap.png)

![Comparativo de Empresas e Cross-Sell](outputs/graficos/04_comparativo_empresas_cross_sell.png)

---

## Estrutura do Repositório

```text
eventos-ops-dados-ia/
├── .github/workflows/ci.yml      # CI (Ruff + pipeline + Pytest)
├── data/bi/                      # 4 views CSV (utf-8-sig) prontas para BI
├── docs/                         # Specs F1 (Mermaid) + Guia Power BI/Looker
├── outputs/                      # Capa 1280x769, HTML Plotly e 4 PNGs 300 DPI
├── skills/                       # 3 Skills Markdown com regras invioláveis
├── src/
│   ├── db/                       # schema.sql, database.py e seed_dados.py
│   ├── etl/                      # exportar_bi.py (CSVs + Excel formatado)
│   ├── mcp_server/               # schemas.py (Pydantic), tools.py e server.py
│   ├── bi/                       # gerar_painel.py (Plotly + Matplotlib 300 DPI)
│   └── demo_fluxo_hibrido.py     # Demo local ponta a ponta (HITL)
├── tests/                        # 21 testes (schema, seed, evals MCP e painel)
├── pyproject.toml                # Configuração Pytest e Ruff
└── requirements.txt
```

## Mapa das 5 Fases Concluídas (`Spec-Driven Development`)

| Fase | Entrega | PR |
| :--- | :--- | :--- |
| **F1** | [`F1_ARQUITETURA.md`](docs/F1_ARQUITETURA.md), [`F1_MODELO_DADOS.md`](docs/F1_MODELO_DADOS.md) e [`F1_ROADMAP_FASES.md`](docs/F1_ROADMAP_FASES.md) | PR #1 |
| **F2** | Schema SQLite, seed determinístico (12 meses), exportador ETL (`data/bi/*.csv` + `.xlsx`) e `pytest` | PR #2 |
| **F3** | Contratos Pydantic, servidor `FastMCP` (4 tools), 3 Skills em [`skills/`](skills/), demo HITL e evals | PR #3 |
| **F4** | Painel Plotly HTML, guia Power BI/Looker (DAX), 4 gráficos 300 DPI e prova visual | PR #4 |
| **F5** | Capa `1280×769`, README executivo, workflow CI (GitHub Actions) e auditoria independente | PR #5 |

### As 4 Tools do Servidor MCP (`src/mcp_server/`)

| Tool MCP | Tipo | Responsabilidade |
| :--- | :--- | :--- |
| `consultar_disponibilidade_agenda` | Somente leitura | Lista equipes livres e conflitos confirmados/bloqueados |
| `registrar_ou_atualizar_lead` | Escrita deduplicada | Normaliza telefone/e-mail, reaproveita `cliente_id` e aponta campos faltantes |
| `criar_orcamento_evento` | Simulação pura | Calcula valores/margem, detecta cross-sell e trava descontos `> 10%` |
| `consultar_kpis_empresas` | Somente leitura | Retorna os 8 KPIs exatos + comparativo entre as duas empresas |

---

## Como Executar Localmente

> No Windows com alias da Microsoft Store ativo, use `py` no lugar de `python`.

```bash
# 1. Instalar dependências
pip install -r requirements.txt

# 2. Gerar banco SQLite determinístico (2026, seed=42)
python -m src.db.seed_dados

# 3. Exportar 4 CSVs + workbook Excel (5 abas formatadas em data/bi/)
python -m src.etl.exportar_bi

# 4. Rodar demonstração ponta a ponta (Skills + MCP + Human-in-the-Loop)
python -m src.demo_fluxo_hibrido

# 5. Regerar dashboard HTML interativo + 4 gráficos PNG (300 DPI)
python -m src.bi.gerar_painel

# 6. Iniciar servidor MCP (stdio)
python -m src.mcp_server.server

# 7. Validar lint e testes automatizados
ruff check src tests
pytest -v
```

---

## Licença & Autoria

Distribuído sob licença **MIT** ([`LICENSE`](LICENSE)).  
Desenvolvido por **Wendell Barbosa Costa** — Tecnólogo em Ciência de Dados e Inteligência Artificial (**Instituto Infnet**).
