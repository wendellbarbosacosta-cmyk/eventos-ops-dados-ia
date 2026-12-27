# F1.2 — Modelo de Dados & Catálogo de KPIs

> **Status:** Concluída (especificação pronta para revisão antes da implementação da Fase 2).  
> **Objetivo:** Uma única base relacional limpa capaz de atender tanto as **MCP tools determinísticas** quanto o **Painel Central de Indicadores** das duas empresas.

---

## 1. Diagrama Entidade-Relacionamento (`erDiagram`)

```mermaid
erDiagram
    EMPRESAS ||--o{ LEADS : recebe
    CLIENTES ||--o{ LEADS : origina
    CLIENTES ||--o{ EVENTOS_CONTRATOS : contrata
    EMPRESAS ||--o{ EVENTOS_CONTRATOS : executa
    LEADS ||--o| EVENTOS_CONTRATOS : converte_em
    EMPRESAS ||--o{ AGENDA_EQUIPE : possui
    EVENTOS_CONTRATOS ||--o{ AGENDA_EQUIPE : reserva
    EVENTOS_CONTRATOS ||--o{ MOVIMENTACOES_FINANCEIRAS : gera

    EMPRESAS {
        int id PK
        string nome "Estúdio Lumina | Harmonia Viva"
        string segmento "Foto/Vídeo | Música ao Vivo"
        float margem_alvo_pct
        int capacidade_eventos_dia
    }

    CLIENTES {
        int id PK
        string nome_completo
        string telefone_normalizado UK
        string email_normalizado
        string cidade
        datetime criado_em
    }

    LEADS {
        int id PK
        int cliente_id FK
        int empresa_id FK
        string canal_origem "Instagram | Indicacao | Google | WhatsApp"
        string tipo_evento "Casamento | Debutante"
        date data_prevista_evento
        string status "Novo | Qualificado | Orcado | Ganho | Perdido"
        string motivo_perda
        int tempo_primeira_resposta_min
        datetime criado_em
    }

    EVENTOS_CONTRATOS {
        int id PK
        int lead_id FK
        int cliente_id FK
        int empresa_id FK
        string pacote "Essencial | Completo | Premium"
        date data_evento
        float valor_bruto
        float desconto_pct
        float valor_liquido
        float custo_direto_estimado
        string status_contrato "Pendente | Confirmado | Realizado | Cancelado"
        bool eh_cross_sell
        datetime fechado_em
    }

    AGENDA_EQUIPE {
        int id PK
        int empresa_id FK
        int evento_id FK
        string nome_equipe "Equipe A | Equipe B"
        date data_reservada
        string status_reserva "Bloqueado | Confirmado | Liberado"
    }

    MOVIMENTACOES_FINANCEIRAS {
        int id PK
        int evento_id FK
        string tipo "Receita | Custo"
        string categoria "Sinal | Parcela | Cache | Transporte | Edicao | Ads"
        float valor
        date data_vencimento
        date data_pagamento
        string status_pagamento "Previsto | Pago | Atrasado | Cancelado"
    }
```

---

## 2. Regras de Qualidade e Integridade Determinística

1. **Deduplicação de clientes:** `telefone_normalizado` (somente dígitos, com DDI/DDD) é chave única lógica. Se o cliente já existe na outra empresa (ex.: fechou no **Estúdio Lumina** e chamou a **Harmonia Viva**), o mesmo `cliente_id` é reaproveitado — isso permite medir **cross-sell real** sem duplicar cadastro.
2. **Prevenção de choque de agenda:** restrição de unicidade lógica para `(empresa_id, nome_equipe, data_reservada)` quando `status_reserva = 'Confirmado'`. Uma segunda reserva na mesma data exige outra equipe livre ou retorna conflito explícito.
3. **Política de desconto travada no código:**
   - `0% <= desconto_pct <= 10%`: permitido automaticamente na simulação de orçamento.
   - `desconto_pct > 10%`: bloqueado para aprovação automática (`requer_aprovacao = true`).
   - `combo cross-sell` (Foto + Música para o mesmo `cliente_id` e mesma `data_evento`): permite até `8%` de desconto adicional sinalizado no contrato.
4. **Integridade de datas:**
   - `data_evento` não pode ser anterior a `criado_em` do lead (exceto em carga histórica controlada).
   - `data_pagamento` quando preenchida exige `status_pagamento = 'Pago'`.
5. **Regras de cálculo financeiro:**
   - `valor_liquido = round(valor_bruto * (1 - desconto_pct / 100), 2)`.
   - `margem_liquida_evento = receitas_pagas_ou_previstas - custos_diretos_e_variaveis`.

---

## 3. Catálogo dos 8 KPIs do Painel Central

Todos os KPIs são calculados de forma determinística em SQL/Python (nunca pelo LLM) e suportam filtro por **período**, **empresa** (`Estúdio Lumina`, `Harmonia Viva` ou `Consolidado`) e **canal de origem**.

| # | KPI | Fórmula Exata | Pergunta de Negócio |
| :--- | :--- | :--- | :--- |
| **1** | **Taxa de Conversão do Funil (%)** | `(leads com status 'Ganho' / total de leads qualificados + orçados + ganhos + perdidos) × 100` | Quanto do interesse comercial vira contrato? |
| **2** | **Receita Bruta vs. Margem Líquida (R$ e %)** | `Receita = SUM(Receitas)`; `Margem % = ((Receita - Custos) / Receita) × 100` | Qual empresa gera mais lucro real (e não só faturamento)? |
| **3** | **Ticket Médio por Contrato (R$)** | `SUM(valor_liquido de contratos válidos) / COUNT(contratos válidos)` | Qual o valor médio vendido por pacote e empresa? |
| **4** | **Taxa de Cross-Sell Foto + Música (%)** | `(clientes distintos com contrato nas 2 empresas / total de clientes únicos) × 100` | Quantos clientes aproveitamos entre as duas operações? |
| **5** | **Ocupação da Agenda (%)** | `(datas/equipes confirmadas no mês / capacidade total de fins de semana × equipes) × 100` | Quais meses estão saturados e quais precisam de campanha? |
| **6** | **Tempo Médio de 1ª Resposta (min)** | `AVG(tempo_primeira_resposta_min)` | Responder rápido aumenta a taxa de fechamento? |
| **7** | **Inadimplência / Recebíveis em Atraso (%)** | `(SUM(receitas com status 'Atrasado') / SUM(receitas vencidas até hoje)) × 100` | Onde está o risco de fluxo de caixa? |
| **8** | **Receita e Conversão por Canal de Origem** | Agrupamento por `canal_origem` (`Instagram`, `Indicação`, `Google`, `WhatsApp`) | Qual canal traz os melhores contratos? |

---

## 4. Views Analíticas Exportadas (para Power BI / Looker Studio / Excel)

Na Fase 2 (`F2.3`), o pipeline exportará tabelas achatadas e prontas para plugar sem retrabalho em qualquer ferramenta de BI:
- `vw_funil_comercial.csv` (leads, tempos de resposta, conversão e perdas por mês/empresa/canal)
- `vw_contratos_cross_sell.csv` (receita, descontos, ticket médio, flag de cross-sell)
- `vw_ocupacao_agenda.csv` (capacidade vs. reservas confirmadas por mês e equipe)
- `vw_fluxo_financeiro.csv` (receitas, custos, inadimplência e margem líquida mensal)
