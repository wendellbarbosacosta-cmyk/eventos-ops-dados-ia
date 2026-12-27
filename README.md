# EventosOps — Central de Dados & IA (Skills + MCP + BI)

> **Projeto autoral de estudo e portfólio** por **Wendell Barbosa Costa** (`Tecnólogo em Ciência de Dados e IA — Instituto Infnet`).  
> **Status atual:** **Fase 1 concluída (`F1 — Arquitetura, Modelo de Dados & Roadmap`)** — aguardando revisão antes da implementação da Fase 2.

---

## Objetivo do Projeto

Demonstrar, de forma enxuta e auditável, como estruturar uma operação integrada de **duas empresas de eventos complementares** (**Estúdio Lumina — Fotografia & Filmagem** e **Harmonia Viva — Música ao Vivo**) usando uma arquitetura **híbrida de Dados + IA**:

- **Código determinístico (Python/SQL/Pydantic)** para tudo que exige exatidão: deduplicação de clientes, checagem de conflito de agenda, regras de desconto, cálculo de margem e KPIs.
- **IA com Skills & MCP Tools** apenas onde há linguagem natural: interpretar mensagens de leads, extrair briefings estruturados e redigir propostas/resumos executivos com aprovação humana (*human-in-the-loop*).
- **Painel central de indicadores** pronto para **Power BI**, **Looker Studio** e **Excel**, unificando funil comercial, cross-sell entre as duas empresas, ocupação de agenda e financeiro.

---

## Metodologia de Engenharia (Spec-Driven Development)

Todo o projeto é construído em **fases e subfases hierárquicas** (`F1 → F1.1, F1.2, F1.3 → F2 → ...`) com diagramas **Mermaid** versionados em texto antes de escrever código — mantendo escopo controlado, zero *AI Slop* e testes automatizados em cada entrega.

## Documentação da Fase 1 (`F1`)

- **[`docs/F1_ARQUITETURA.md`](docs/F1_ARQUITETURA.md)** — Contexto do case, matriz *Determinístico vs. IA*, arquitetura em 3 camadas, fluxo de qualificação, contratos de **Skills & MCP Tools** e stack enxuta.
- **[`docs/F1_MODELO_DADOS.md`](docs/F1_MODELO_DADOS.md)** — Diagrama `erDiagram` (6 tabelas), regras de integridade, catálogo exato dos **8 KPIs** e views prontas para BI.
- **[`docs/F1_ROADMAP_FASES.md`](docs/F1_ROADMAP_FASES.md)** — Grafo de dependências (`F1`–`F5`), subfases atômicas, arquivos previstos e critérios objetivos de pronto.

---

## Próximo Passo

Após a revisão da **Fase 1**, seguimos para a **Fase 2 (`F2 — Camada de Dados & Seed Realista`)**: schema SQLite, gerador sintético de 12 meses com sazonalidade/cross-sell, testes `pytest` e exportação das views prontas para Power BI / Looker Studio / Excel.
