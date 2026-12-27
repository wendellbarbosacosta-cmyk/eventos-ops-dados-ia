# EventosOps — Central de Dados & IA (Skills + MCP + BI)

> **Projeto autoral de estudo e portfólio** por **Wendell Barbosa Costa** (`Tecnólogo em Ciência de Dados e IA — Instituto Infnet`).  
> **Status atual:** **Fases 1 a 4 concluídas (`main`)** — próxima entrega: **Fase 5 (`F5 — Empacotamento Final, Capa 1280×769, CI/CD & Auditoria`)**.

---

## Objetivo do Projeto

Demonstrar, de forma enxuta e auditável, como estruturar uma operação integrada de **duas empresas de eventos complementares** (**Estúdio Lumina — Fotografia & Filmagem** e **Harmonia Viva — Música ao Vivo**) usando uma arquitetura **híbrida de Dados + IA**:

- **Código determinístico (Python/SQL/Pydantic)** para tudo que exige exatidão: deduplicação de clientes, checagem de conflito de agenda, regras de desconto, cálculo de margem e KPIs.
- **IA com Skills & MCP Tools** apenas onde há linguagem natural: interpretar mensagens de leads, extrair briefings estruturados e redigir propostas/resumos executivos com aprovação humana (*human-in-the-loop*).
- **Painel central de indicadores** pronto para **Power BI**, **Looker Studio**, **Excel** e **HTML interativo (Plotly)**, unificando funil comercial, cross-sell entre as duas empresas, ocupação de agenda e financeiro.

---

## Metodologia de Engenharia (Spec-Driven Development)

Todo o projeto é construído em **fases e subfases hierárquicas** (`F1 → F1.1, F1.2, F1.3 → F2 → ...`) com diagramas **Mermaid** versionados em texto antes de escrever código — mantendo escopo controlado, zero *AI Slop*, prova visual real e testes automatizados em cada entrega.

## Status por Fase

| Fase | Entrega | Status |
| :--- | :--- | :--- |
| **F1** | Arquitetura híbrida, modelo relacional (6 tabelas + 8 KPIs) e roadmap | Concluída (`main`, PR #1) |
| **F2** | Schema SQLite com constraints, seed determinístico (12 meses), testes `pytest` e exportador BI | Concluída (`main`, PR #2) |
| **F3** | Contratos Pydantic, servidor MCP (4 tools determinísticas), 3 Skills Markdown, demo *human-in-the-loop* e evals | Concluída (`main`, PR #3) |
| **F4** | Painel executivo Plotly HTML, guia Power BI / Looker Studio (DAX) e 4 gráficos PNG 300 DPI | Concluída (`main`, PR #4) |
| **F5** | README executivo final, capa `1280×769`, CI/CD (GitHub Actions) e auditoria independente | Próxima |

## Painel Central & Gráficos (`outputs/`)

- **[`outputs/painel_eventos_executivo.html`](outputs/painel_eventos_executivo.html)** — Dashboard interativo consolidado (8 KPI cards + 6 gráficos Plotly + tabela comparativa por empresa).
- **[`docs/GUIA_POWERBI_LOOKER.md`](docs/GUIA_POWERBI_LOOKER.md)** — Passo a passo de importação no **Power BI Desktop** (com medidas DAX) e **Looker Studio** + tabela de auditoria.

![Receita, Custos e Margem Mensal](outputs/graficos/01_receita_margem_mensal.png)

![Desempenho por Canal e Conversão](outputs/graficos/02_desempenho_canais_conversao.png)

![Ocupação da Agenda de Fins de Semana](outputs/graficos/03_ocupacao_agenda_heatmap.png)

![Comparativo de Empresas e Cross-Sell](outputs/graficos/04_comparativo_empresas_cross_sell.png)

## Documentação & Skills

- **[`docs/F1_ARQUITETURA.md`](docs/F1_ARQUITETURA.md)** — Matriz *Determinístico vs. IA*, arquitetura em 3 camadas e contratos de Skills/MCP.
- **[`docs/F1_MODELO_DADOS.md`](docs/F1_MODELO_DADOS.md)** — Diagrama `erDiagram` (6 tabelas), regras de integridade e os **8 KPIs**.
- **[`docs/F1_ROADMAP_FASES.md`](docs/F1_ROADMAP_FASES.md)** — Grafo de dependências (`F1`–`F5`) e critérios objetivos de pronto.
- **[`skills/qualificacao-lead.md`](skills/qualificacao-lead.md)** · **[`skills/proposta-eventos.md`](skills/proposta-eventos.md)** · **[`skills/resumo-executivo-kpis.md`](skills/resumo-executivo-kpis.md)** — Regras em Markdown e proibições explícitas da camada de IA.

## Servidor MCP (`src/mcp_server/`)

| Tool MCP | Tipo | Função |
| :--- | :--- | :--- |
| `consultar_disponibilidade_agenda` | Somente leitura | Checa equipes livres e conflitos em uma data |
| `registrar_ou_atualizar_lead` | Escrita deduplicada | Normaliza telefone/e-mail, reaproveita `cliente_id` e sinaliza campos faltantes |
| `criar_orcamento_evento` | Simulação pura | Calcula valores/margem, detecta cross-sell e trava descontos `> 10%` |
| `consultar_kpis_empresas` | Somente leitura | Retorna os 8 KPIs exatos com comparativo entre as 2 empresas |

## Views Prontas para BI (`data/bi/`)

| Arquivo | Conteúdo |
| :--- | :--- |
| [`data/bi/vw_funil_comercial.csv`](data/bi/vw_funil_comercial.csv) | Leads, tempos de resposta e conversão por mês, empresa e canal |
| [`data/bi/vw_contratos_cross_sell.csv`](data/bi/vw_contratos_cross_sell.csv) | Receita líquida, descontos, margem estimada e flag de cross-sell |
| [`data/bi/vw_ocupacao_agenda.csv`](data/bi/vw_ocupacao_agenda.csv) | Capacidade de fins de semana vs. reservas confirmadas por equipe |
| [`data/bi/vw_fluxo_financeiro.csv`](data/bi/vw_fluxo_financeiro.csv) | Receitas, custos, inadimplência e margem líquida mensal |

> O workbook Excel formatado (`data/bi/eventos_ops_bi.xlsx`, 5 abas) e os bancos SQLite (`data/*.db`) são ignorados no Git e regenerados localmente.

## Como Executar Localmente

> No Windows com Microsoft Store alias ativo, substitua `python` por `py`.

```bash
# 1. Instalar dependências
pip install -r requirements.txt

# 2. Gerar banco SQLite determinístico (12 meses de 2026, seed=42)
python -m src.db.seed_dados

# 3. Exportar as 4 views CSV + workbook Excel formatado para data/bi/
python -m src.etl.exportar_bi

# 4. Rodar demonstração ponta a ponta (Skills + MCP + Human-in-the-Loop)
python -m src.demo_fluxo_hibrido

# 5. Gerar dashboard HTML interativo (Plotly) + 4 gráficos PNG (300 DPI)
python -m src.bi.gerar_painel

# 6. Iniciar servidor MCP (stdio)
python -m src.mcp_server.server

# 7. Rodar toda a suíte de testes e lint
pytest -v
ruff check src tests
```
