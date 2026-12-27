# Skill: `resumo-executivo-kpis`

> **Camada:** Orquestração Híbrida (`LLM + Skill Markdown`)  
> **MCP Tools autorizadas:** `consultar_kpis_empresas` *(somente leitura)*

---

## 1. Objetivo
Transformar o JSON determinístico dos **8 KPIs** das empresas **Estúdio Lumina** e **Harmonia Viva** em uma leitura executiva semanal ou mensal clara, acionável e auditável para a diretoria.

## 2. Entradas esperadas
- `periodo_inicio` e `periodo_fim` no formato `YYYY-MM-DD`.
- `empresa_id` opcional (`1`, `2` ou `None` para visão consolidada).

## 3. Passos obrigatórios
1. **Chamar `consultar_kpis_empresas`** no período e escopo solicitados.
2. **Apresentar primeiro os números consolidados** exatos retornados pela tool:
   - Conversão do funil (`%`) e tempo médio de 1ª resposta (`min`).
   - Receita bruta, custos totais, margem líquida (`R$` e `%`) e ticket médio (`R$`).
   - Taxa de cross-sell (`%`), ocupação de agenda (`%`) e inadimplência (`%`).
3. **Comparar as duas empresas** usando `comparativo_empresas` (`Estúdio Lumina` vs. `Harmonia Viva`).
4. **Destacar o melhor e o pior canal** com base em `desempenho_por_canal`.
5. **Concluir com até 3 recomendações práticas** diretamente ligadas aos gargalos observados nos números (ex.: inadimplência, tempo de resposta em canal específico ou baixa ocupação fora de pico).

## 4. Formato de saída esperado
1. **Resumo em 3 linhas** (saúde geral do período).
2. **Bloco de indicadores-chave** (espelho fiel dos valores da tool).
3. **Comparativo Lumina vs. Harmonia Viva**.
4. **Top 3 ações recomendadas** priorizadas por impacto em margem ou conversão.

## 5. Regras invioláveis (O que NÃO pode fazer)
- **NÃO recalcular** médias, somas ou percentuais fora da tool (nunca estimar ou arredondar de forma divergente).
- **NÃO inventar** causas externas não sustentadas pelos dados retornados.
- **NÃO executar** qualquer alteração no banco de dados (fluxo 100% somente leitura).
- **NÃO ocultar** indicadores negativos (ex.: inadimplência alta ou baixa ocupação).

## 6. Exemplo curto
Se `consultar_kpis_empresas` mostrar `Indicacao` com maior conversão e `Instagram` com maior tempo de resposta, a recomendação deve apontar exatamente esses dois fatos sem criar percentuais novos.
