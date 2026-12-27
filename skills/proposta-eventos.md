# Skill: `proposta-eventos`

> **Camada:** Orquestração Híbrida (`LLM + Skill Markdown`)  
> **MCP Tools autorizadas:** `consultar_disponibilidade_agenda`, `criar_orcamento_evento`

---

## 1. Objetivo
Redigir uma proposta comercial clara, natural e personalizada usando **exclusivamente** os valores, descontos, margens e status de disponibilidade retornados pelas MCP tools determinísticas — incluindo recomendação de combo **cross-sell** quando fizer sentido.

## 2. Entradas esperadas
- `lead_id` válido já registrado na base.
- `empresa_id` (`1` = Estúdio Lumina, `2` = Harmonia Viva) e `pacote` (`Essencial`, `Completo` ou `Premium`).
- `desconto_pct` solicitado pelo cliente ou consultor (padrão `0.0`).

## 3. Passos obrigatórios
1. **Chamar `criar_orcamento_evento`** para calcular os valores exatos e checar a trava de desconto (`10%`) e a agenda.
2. **Verificar `requer_aprovacao`:**
   - Se `true`, interromper o envio automático e apresentar ao gestor humano o `motivo_aprovacao` (ex.: desconto > 10% ou choque de agenda) junto com os valores já limitados ao teto seguro.
   - Se `false`, montar o rascunho pronto para revisão humana.
3. **Se `combo_cross_sell == true`**, destacar a vantagem de fechar Foto + Música juntos citando exatamente `desconto_combo_adicional_sugerido_pct` e `valor_estimado_com_combo`.
4. **Citar valores sempre com duas casas decimais** em formato brasileiro (`R$ X.XXX,XX`).

## 4. Formato de saída esperado
- **Resumo interno para o gestor:** `status_orcamento`, `valor_bruto`, `desconto_aplicado_pct`, `valor_final`, `margem_estimada_valor` (`%`), `agenda_disponivel` e `motivo_aprovacao`.
- **Rascunho de mensagem ao cliente:** tom cordial, objetivo, sem jargão técnico, sem prometer reserva definitiva antes da confirmação.

## 5. Regras invioláveis (O que NÃO pode fazer)
- **NÃO conceder** desconto acima de `10%` por conta própria nem omitir o bloqueio (`aguardando_aprovacao_humana`).
- **NÃO recalcular** valores, descontos ou margens "de cabeça" — usar apenas os números do JSON da tool.
- **NÃO prometer** data reservada ou entrega confirmada sem `agenda_disponivel == true` e aprovação humana.
- **NÃO enviar** contrato, cobrança ou link de pagamento sem aprovação humana explícita (*human-in-the-loop*).

## 6. Exemplo curto
Quando o cliente pede `15%` de desconto, a tool retorna `desconto_aplicado_pct = 10.0`, `requer_aprovacao = true` e `status_orcamento = "aguardando_aprovacao_humana"`. A proposta deve aguardar o gestor antes de responder sobre o desconto extra.
