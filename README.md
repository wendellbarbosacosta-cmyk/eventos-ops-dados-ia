# EventosOps — Central de Dados & IA (Skills + MCP + BI)

> **Projeto autoral de estudo e portfólio** por **Wendell Barbosa Costa** (`Tecnólogo em Ciência de Dados e IA — Instituto Infnet`).  
> **Status atual:** **Fase 1 concluída (`main`)** · **Fase 2 em revisão (`PR #2 — Camada de Dados, Seed & Exportador BI`)**.

---

## Objetivo do Projeto

Demonstrar, de forma enxuta e auditável, como estruturar uma operação integrada de **duas empresas de eventos complementares** (**Estúdio Lumina — Fotografia & Filmagem** e **Harmonia Viva — Música ao Vivo**) usando uma arquitetura **híbrida de Dados + IA**:

- **Código determinístico (Python/SQL/Pydantic)** para tudo que exige exatidão: deduplicação de clientes, checagem de conflito de agenda, regras de desconto, cálculo de margem e KPIs.
- **IA com Skills & MCP Tools** apenas onde há linguagem natural: interpretar mensagens de leads, extrair briefings estruturados e redigir propostas/resumos executivos com aprovação humana (*human-in-the-loop*).
- **Painel central de indicadores** pronto para **Power BI**, **Looker Studio** e **Excel**, unificando funil comercial, cross-sell entre as duas empresas, ocupação de agenda e financeiro.

---

## Metodologia de Engenharia (Spec-Driven Development)

Todo o projeto é construído em **fases e subfases hierárquicas** (`F1 → F1.1, F1.2, F1.3 → F2 → ...`) com diagramas **Mermaid** versionados em texto antes de escrever código — mantendo escopo controlado, zero *AI Slop* e testes automatizados em cada entrega.

## Status por Fase

| Fase | Entrega | Status |
| :--- | :--- | :--- |
| **F1** | Arquitetura híbrida, modelo relacional (6 tabelas + 8 KPIs) e roadmap | Concluída (`main`, PR #1) |
| **F2** | Schema SQLite com constraints, seed determinístico (12 meses), testes `pytest` e exportador BI | Em revisão (PR #2) |
| **F3** | Contratos Pydantic, 4 MCP tools determinísticas e 3 Skills Markdown | Próxima |
| **F4** | Dashboard executivo consolidado (Plotly HTML + guia Power BI / Looker Studio) | Planejada |
| **F5** | README executivo final, capa `1280×769` e CI/CD (GitHub Actions) | Planejada |

## Documentação da Fase 1 (`F1`)

- **[`docs/F1_ARQUITETURA.md`](docs/F1_ARQUITETURA.md)** — Contexto do case, matriz *Determinístico vs. IA*, arquitetura em 3 camadas, fluxo de qualificação, contratos de **Skills & MCP Tools** e stack enxuta.
- **[`docs/F1_MODELO_DADOS.md`](docs/F1_MODELO_DADOS.md)** — Diagrama `erDiagram` (6 tabelas), regras de integridade, catálogo exato dos **8 KPIs** e views prontas para BI.
- **[`docs/F1_ROADMAP_FASES.md`](docs/F1_ROADMAP_FASES.md)** — Grafo de dependências (`F1`–`F5`), subfases atômicas, arquivos previstos e critérios objetivos de pronto.

## Views Prontas para BI (`data/bi/`)

| Arquivo | Conteúdo |
| :--- | :--- |
| [`data/bi/vw_funil_comercial.csv`](data/bi/vw_funil_comercial.csv) | Leads, tempos de resposta e conversão por mês, empresa e canal |
| [`data/bi/vw_contratos_cross_sell.csv`](data/bi/vw_contratos_cross_sell.csv) | Receita líquida, descontos, margem estimada e flag de cross-sell |
| [`data/bi/vw_ocupacao_agenda.csv`](data/bi/vw_ocupacao_agenda.csv) | Capacidade de fins de semana vs. reservas confirmadas por equipe |
| [`data/bi/vw_fluxo_financeiro.csv`](data/bi/vw_fluxo_financeiro.csv) | Receitas, custos, inadimplência e margem líquida mensal |

> O workbook Excel formatado (`data/bi/eventos_ops_bi.xlsx`, 5 abas) e o banco SQLite (`data/eventos_ops.db`) são ignorados no Git e regenerados localmente com os comandos abaixo.

## Como Executar Localmente (Fase 2)

> No Windows com Microsoft Store alias ativo, substitua `python` por `py`.

```bash
# 1. Instalar dependências
pip install -r requirements.txt

# 2. Gerar banco SQLite determinístico (12 meses de 2026, seed=42)
python -m src.db.seed_dados

# 3. Exportar as 4 views CSV + workbook Excel formatado para data/bi/
python -m src.etl.exportar_bi

# 4. Rodar suíte de testes e lint
pytest -v
ruff check src tests
```
