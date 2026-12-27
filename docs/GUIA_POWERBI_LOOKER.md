# Guia de Conexão — Power BI Desktop & Looker Studio

Este guia mostra como conectar as **4 views analíticas prontas** de `data/bi/` no **Power BI Desktop** e no **Looker Studio** sem retrabalho de limpeza — além de trazer as **medidas DAX** e a **tabela de auditoria** para garantir 100% de reconciliação com o SQLite e o painel HTML.

---

## 1. Arquivos de Entrada (`data/bi/`)

| Arquivo | Grão | Colunas-chave |
| :--- | :--- | :--- |
| `vw_funil_comercial.csv` | Mês × Empresa × Canal | `ano_mes`, `empresa`, `canal_origem`, `total_leads`, `leads_ganhos`, `tempo_medio_resposta_min` |
| `vw_contratos_cross_sell.csv` | 1 linha por contrato | `contrato_id`, `ano_mes_evento`, `empresa`, `cliente_id`, `canal_origem`, `valor_liquido`, `cross_sell` |
| `vw_ocupacao_agenda.csv` | Mês × Empresa × Equipe | `ano_mes`, `empresa`, `nome_equipe`, `capacidade_fds_mes`, `reservas_confirmadas`, `taxa_ocupacao_pct` |
| `vw_fluxo_financeiro.csv` | Mês × Empresa | `ano_mes`, `empresa`, `receita_total`, `receita_paga`, `receita_atrasada`, `custo_total` |
| `eventos_ops_bi.xlsx` *(local)* | 5 abas formatadas | Regenerado via `python -m src.etl.exportar_bi` |

> **Codificação:** todos os CSVs estão em `UTF-8 com BOM (utf-8-sig)` para manter acentuação correta em Excel PT-BR, Power BI e Looker Studio.

---

## 2. Modelo Estrela Sugerido

Crie 3 dimensões leves no Power BI ou Looker Studio para cruzar os filtros entre todas as abas:

- **`dCalendario`** (ou chave `ano_mes` no formato `YYYY-MM`) ligada a `vw_funil_comercial[ano_mes]`, `vw_contratos_cross_sell[ano_mes_evento]`, `vw_ocupacao_agenda[ano_mes]` e `vw_fluxo_financeiro[ano_mes]`.
- **`dEmpresa`** (`Estúdio Lumina`, `Harmonia Viva`) ligada à coluna `empresa` das 4 tabelas.
- **`dCanal`** (`Indicacao`, `Instagram`, `Google`, `WhatsApp`) ligada a `vw_funil_comercial[canal_origem]` e `vw_contratos_cross_sell[canal_origem]`.

---

## 3. Passo a Passo — Power BI Desktop

1. Abra o **Power BI Desktop** → **Obter Dados** → **Texto/CSV**.
2. Importe os 4 CSVs de `data/bi/` (confirme **Origem do arquivo: 65001: Unicode (UTF-8)** e **Delimitador: Vírgula**).
3. No **Power Query**, valide os tipos:
   - Colunas `*_total`, `receita_*`, `custo_*`, `valor_*` → **Número decimal fixo (R$)**.
   - Colunas `*_pct` → **Número decimal**.
4. Crie as medidas DAX abaixo em uma tabela dedicada `_Medidas`:

```dax
1_Conversao_Funil_Pct =
DIVIDE(
    SUM(vw_funil_comercial[leads_ganhos]),
    SUM(vw_funil_comercial[leads_qualificados])
        + SUM(vw_funil_comercial[leads_orcados])
        + SUM(vw_funil_comercial[leads_ganhos])
        + SUM(vw_funil_comercial[leads_perdidos]),
    0
) * 100

2a_Receita_Bruta = SUM(vw_fluxo_financeiro[receita_total])

2b_Custos_Totais = SUM(vw_fluxo_financeiro[custo_total])

2c_Margem_Liquida_Valor = [2a_Receita_Bruta] - [2b_Custos_Totais]

2d_Margem_Liquida_Pct =
DIVIDE([2c_Margem_Liquida_Valor], [2a_Receita_Bruta], 0) * 100

3_Ticket_Medio =
CALCULATE(
    AVERAGE(vw_contratos_cross_sell[valor_liquido]),
    vw_contratos_cross_sell[status_contrato] <> "Cancelado"
)

4_Cross_Sell_Pct =
VAR ClientesAtivos =
    CALCULATETABLE(
        VALUES(vw_contratos_cross_sell[cliente_id]),
        vw_contratos_cross_sell[status_contrato] <> "Cancelado"
    )
VAR ClientesCombo =
    FILTER(
        ClientesAtivos,
        CALCULATE(
            DISTINCTCOUNT(vw_contratos_cross_sell[empresa]),
            vw_contratos_cross_sell[status_contrato] <> "Cancelado"
        ) = 2
    )
RETURN
    DIVIDE(COUNTROWS(ClientesCombo), COUNTROWS(ClientesAtivos), 0) * 100

5_Ocupacao_Agenda_Pct =
DIVIDE(
    SUM(vw_ocupacao_agenda[reservas_confirmadas]),
    SUM(vw_ocupacao_agenda[capacidade_fds_mes]),
    0
) * 100

6_Tempo_Medio_Resposta_Min =
DIVIDE(
    SUMX(
        vw_funil_comercial,
        vw_funil_comercial[tempo_medio_resposta_min] * vw_funil_comercial[total_leads]
    ),
    SUM(vw_funil_comercial[total_leads]),
    0
)

7_Inadimplencia_Pct =
DIVIDE(
    SUM(vw_fluxo_financeiro[receita_atrasada]),
    SUM(vw_fluxo_financeiro[receita_paga]) + SUM(vw_fluxo_financeiro[receita_atrasada]),
    0
) * 100
```

---

## 4. Passo a Passo — Looker Studio

1. Acesse **Looker Studio** → **Criar** → **Relatório**.
2. Adicione os dados via **Upload de arquivo** (os 4 CSVs de `data/bi/`) ou importe para uma planilha do **Google Sheets** (1 aba por view) e conecte o conector nativo.
3. Crie os campos calculados principais no Looker Studio:
   - **Margem Líquida (%)**: `(SUM(receita_total) - SUM(custo_total)) / SUM(receita_total)` (formato Percentual).
   - **Ocupação (%)**: `SUM(reservas_confirmadas) / SUM(capacidade_fds_mes)` (formato Percentual).
   - **Inadimplência (%)**: `SUM(receita_atrasada) / (SUM(receita_paga) + SUM(receita_atrasada))` (formato Percentual).
4. Adicione controles suspensos de **Mês (`ano_mes`)**, **Empresa (`empresa`)** e **Canal (`canal_origem`)** no topo.

---

## 5. Tabela de Auditoria (Números Esperados — 2026, `seed=42`)

Use esta tabela para conferir se as medidas criadas no Power BI ou Looker Studio reconciliam 100% com o SQLite e o painel HTML (`outputs/painel_eventos_executivo.html`):

| # | KPI | Valor Esperado |
| :--- | :--- | :--- |
| **1** | Taxa de Conversão do Funil | **44,72%** |
| **2a** | Receita Bruta (não cancelada) | **R$ 802.907,37** |
| **2b** | Custos Totais (não cancelados) | **R$ 492.773,50** |
| **2c** | Margem Líquida (R$ / %) | **R$ 310.133,87 (38,63%)** |
| **3** | Ticket Médio (120 contratos válidos) | **R$ 6.690,89** |
| **4** | Cross-Sell Foto + Música | **30,43%** (28/92 clientes) |
| **5** | Ocupação da Agenda (fins de semana) | **28,61%** (119/416 slots) |
| **6** | Tempo Médio de 1ª Resposta | **60,1 min** |
| **7** | Inadimplência sobre Vencidos | **9,13%** (R$ 70.594,58) |
| **8** | Melhor Canal por Receita Líquida | **Indicação — R$ 315.712,31 (68,83% conv.)** |
