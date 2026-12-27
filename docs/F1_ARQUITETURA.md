# F1.1 — Arquitetura Híbrida (Dados + IA com Skills & MCP)

> **Status:** Concluída (especificação aprovada para revisão antes de qualquer linha de código).  
> **Abordagem:** Spec-Driven Development — nenhuma implementação começa antes da validação da arquitetura, do modelo de dados e dos contratos.

---

## 1. Contexto do Case (Fictício / Portfólio)

Este projeto simula a centralização de dados e inteligência operacional de **duas empresas de eventos complementares** que compartilham clientes, equipe comercial e gestão:

| Empresa | Segmento | Principais Pacotes |
| :--- | :--- | :--- |
| **Estúdio Lumina** | Fotografia e filmagem para casamentos e debutantes | Ensaio, Cobertura Essencial, Cobertura Completa + Filme |
| **Harmonia Viva** | Música ao vivo para cerimônias de casamento | Duo Instrumental, Trio Clássico, Formação Completa |

### Problema de negócio real
Pequenas empresas de eventos normalmente operam com **planilhas soltas, mensagens perdidas no WhatsApp e agendas separadas**. Isso gera:
- Leads sem retorno ou duplicados entre as duas frentes.
- Risco de **conflito de data/equipe** em fins de semana disputados.
- Perda de oportunidades de **cross-sell** (quem fecha fotografia geralmente precisa de música ao vivo).
- Falta de visibilidade sobre **margem líquida real, recebíveis e canais que trazem vendas**.

### Recorte intencional do projeto (Zero "AI Slop")
Em vez de tentar construir um ERP gigante com dezenas de telas e agentes desnecessários, o foco é **Dados & IA aplicada a negócios** em 3 camadas enxutas:
1. **Camada de Dados Única** (SQLite + exportação automática para Excel/CSV/Sheets).
2. **Camada Híbrida** (motor determinístico em Python/SQL + assistente IA com **Skills** e **MCP tools** tipadas).
3. **Camada Analítica** (painel central de indicadores pronto para **Power BI** / **Looker Studio**).

---

## 2. Matriz "Determinístico vs. IA" (Princípio: *Pare de chamar tudo de Agente*)

Regra de arquitetura: **tudo que tem fórmula exata, regra fixa ou impacto financeiro roda em código determinístico testável — nunca no "chute" de um LLM.** A IA entra apenas onde há linguagem natural ou síntese executiva.

| Tarefa | Motor | Por quê? |
| :--- | :--- | :--- |
| Deduplicação de leads (telefone/e-mail normalizado) | **Determinístico (Python/SQL)** | Regra exata, auditável e instantânea |
| Verificação de disponibilidade / choque de agenda | **Determinístico (SQL)** | Erro aqui causa prejuízo grave em evento |
| Cálculo de orçamento base, teto de desconto e margem | **Determinístico (Python/Pydantic)** | Garante matemática exata e política comercial |
| Transições válidas de status do funil | **Determinístico (Máquina de estados)** | Impede pular etapas obrigatórias (ex.: confirmar sem sinal) |
| Cálculo dos 8 KPIs do painel central | **Determinístico (SQL/Pandas)** | Números 100% reprodutíveis e auditáveis |
| Interpretação de mensagem livre do cliente | **IA (LLM + Skill)** | Texto humano informal e incompleto |
| Extração estruturada de briefing (data, tipo, local) | **IA (LLM + Schema Pydantic)** | Converte texto livre em JSON validado |
| Redação de resposta/proposta personalizada | **IA (LLM + Skill comercial)** | Tom natural seguindo regras da empresa |
| Resumo executivo semanal dos KPIs | **IA (LLM + Skill analítica)** | Traduz números já calculados em leitura rápida |

---

## 3. Diagrama de Arquitetura em 3 Camadas

```mermaid
flowchart LR
    subgraph CANAIS["Canais de Entrada (Simulados)"]
        W["Mensagem de Lead (WhatsApp / Formulário)"]
        P["Solicitação de Gestor (Consulta Executiva)"]
    end

    subgraph ORQ["Camada 2: Orquestração Híbrida"]
        IA["Assistente IA (LLM)"]
        SK["Skills em Markdown (Regras e Tom)"]
        MCP["Servidor MCP (4 Tools Determinísticas)"]
        HITL["Aprovação Humana (Human-in-the-Loop)"]
        IA --- SK
        IA --> MCP
        MCP --> HITL
    end

    subgraph DADOS["Camada 1: Base Única"]
        DB[("Banco Relacional (SQLite / PostgreSQL)")]
        EXP["Exportador ETL (CSV / Excel / Sheets)"]
        DB --> EXP
    end

    subgraph BI["Camada 3: Analytics"]
        DASH["Painel Central (Power BI / Looker Studio)"]
        REP["Resumo Executivo Semanal"]
    end

    W --> IA
    P --> IA
    MCP <--> DB
    EXP --> DASH
    EXP --> REP
```

---

## 4. Fluxo Ponta a Ponta — Qualificação & Orçamento

```mermaid
sequenceDiagram
    actor C as Cliente (Lead)
    participant IA as Assistente IA + Skills
    participant MCP as MCP Server (Python/Pydantic)
    participant DB as SQLite (Base Única)
    actor H as Gestor Humano

    C->>IA: Mensagem livre ("Casamento em 15/11/2026, foto e música")
    IA->>IA: Extrai campos estruturados (Skill: qualificacao-lead.md)
    IA->>MCP: registrar_ou_atualizar_lead(dados_validados)
    MCP->>DB: Deduplica e grava lead + origem + empresas
    DB-->>MCP: lead_id e status = "Qualificado"
    MCP-->>IA: Confirmação estruturada

    IA->>MCP: consultar_disponibilidade_agenda(data, empresas)
    MCP->>DB: Checa conflito em AGENDA_EQUIPE
    DB-->>MCP: Disponível (Estúdio Lumina e Harmonia Viva)
    MCP-->>IA: Resultado determinístico

    IA->>MCP: criar_orcamento_evento(lead_id, pacotes, desconto_solicitado)
    MCP->>MCP: Calcula valor e trava desconto acima do teto (10%)
    MCP-->>IA: Rascunho de orçamento + alerta de cross-sell

    IA->>H: Apresenta rascunho para aprovação (Human-in-the-Loop)
    Note over H: Nenhum contrato ou cobrança é enviado sem aprovação humana
```

---

## 5. Contratos de Skills & MCP Tools

### 5.1 Skills (Regras e Comportamento em Markdown)

| Skill | Responsabilidade | O que NÃO pode fazer |
| :--- | :--- | :--- |
| `qualificacao-lead.md` | Extrair tipo de evento, data, cidade, empresa(s) de interesse, faixa de convidados e canal de origem; listar campos faltantes | Inventar data/valor ausente ou assumir disponibilidade sem tool |
| `proposta-eventos.md` | Redigir resposta natural e clara usando **exclusivamente** os valores retornados pela tool determinística, oferecendo cross-sell quando pertinente | Conceder desconto fora do teto ou prometer entrega sem checar agenda |
| `resumo-executivo-kpis.md` | Explicar tendências, gargalos e recomendações a partir dos números calculados pela tool de KPIs | Recalcular médias/percentuais por conta própria |

### 5.2 MCP Tools Determinísticas (Validadas com Pydantic)

| Tool MCP | Entrada principal | Saída estruturada | Regra de segurança / negócio |
| :--- | :--- | :--- | :--- |
| `consultar_disponibilidade_agenda` | `data_evento`, `empresa_id` | `disponivel`, `equipes_livres`, `conflitos` | Consulta somente leitura (`SELECT`) |
| `registrar_ou_atualizar_lead` | `nome`, `telefone`, `email`, `canal`, `empresas_interesse`, `data_prevista`, `tipo_evento` | `lead_id`, `acao` (`criado`/`atualizado`), `status` | Normaliza telefone/e-mail e evita duplicata |
| `criar_orcamento_evento` | `lead_id`, `empresa_id`, `pacote`, `desconto_pct` | `valor_bruto`, `desconto_aplicado`, `valor_final`, `combo_cross_sell`, `requer_aprovacao` | Trava `desconto_pct > 10%` (marca `requer_aprovacao=true`) |
| `consultar_kpis_empresas` | `periodo_inicio`, `periodo_fim`, `empresa_id` (opcional) | JSON com os 8 KPIs exatos + comparativo entre empresas | Consulta somente leitura; zero mutação |

### Regras de Human-in-the-Loop
- **Autônomo:** interpretar mensagem, registrar/deduplicar lead, consultar agenda, simular orçamento e consultar KPIs.
- **Aprovação humana obrigatória:** aprovar desconto acima de 10%, confirmar reserva/contrato na agenda, disparar mensagem externa ao cliente e registrar baixa financeira definitiva.

---

## 6. Stack Enxuta & Justificativa

| Camada | Tecnologia | Motivo da escolha |
| :--- | :--- | :--- |
| **Banco de Dados** | `SQLite` (schema compatível com `PostgreSQL`) | Zero custo e zero infraestrutura para portfólio; fácil migração para produção |
| **ETL & Dados** | `Python 3.11+` + `Pandas` | Padronizado com o portfólio atual de Data Analytics |
| **Contratos & Validação** | `Pydantic v2` | Garante entradas/saídas rígidas entre IA e código |
| **Protocolo de Tools** | `MCP Python SDK` | Padrão aberto de mercado para integrar Claude/agentes a dados reais |
| **Qualidade** | `Pytest` + GitHub Actions | Evita regressões em regras financeiras e de agenda |
| **BI & Entrega Final** | `CSV` / `Excel (.xlsx)` + HTML interativo + guia **Power BI / Looker Studio** | Conecta direto com os serviços de BI oferecidos em freelas |
