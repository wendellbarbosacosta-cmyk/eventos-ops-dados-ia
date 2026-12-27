# Skill: `qualificacao-lead`

> **Camada:** Orquestração Híbrida (`LLM + Skill Markdown`)  
> **MCP Tools autorizadas:** `registrar_ou_atualizar_lead`, `consultar_disponibilidade_agenda`

---

## 1. Objetivo
Interpretar mensagens livres de clientes (WhatsApp, Instagram, formulário ou e-mail) para **Estúdio Lumina (Foto/Vídeo)** e **Harmonia Viva (Música ao Vivo)**, extraindo um briefing estruturado e verificando a disponibilidade real antes de qualquer resposta comercial.

## 2. Entradas esperadas
- Mensagem bruta enviada pelo cliente.
- Canal de origem (`Instagram`, `Indicacao`, `Google` ou `WhatsApp`).
- Tempo decorrido até a primeira resposta (em minutos), quando disponível.

## 3. Passos obrigatórios
1. **Extrair somente fatos explícitos** da mensagem:
   - `nome_completo`
   - `telefone` e `email`
   - `cidade` (deixar vazio se não informado)
   - `tipo_evento` (`Casamento` ou `Debutante`)
   - `empresas_interesse` (`1` = Estúdio Lumina, `2` = Harmonia Viva)
   - `data_prevista_evento` (formato `YYYY-MM-DD`; deixar `None` se ausente)
2. **Chamar `registrar_ou_atualizar_lead`** com os dados extraídos para deduplicar por `telefone_normalizado` e persistir o lead.
3. **Se `data_prevista_evento` estiver preenchida**, chamar `consultar_disponibilidade_agenda` para cada empresa de interesse.
4. **Se `campos_faltantes` não estiver vazio**, listar claramente quais dados faltam para a equipe solicitar ao cliente antes de gerar orçamento fechado.

## 4. Formato de saída esperado
- Resumo estruturado do briefing (`cliente_id`, `lead_id`, `status`, `oportunidade_cross_sell`).
- Lista de `campos_faltantes` (ou "Briefing completo").
- Status real da agenda por empresa (se houver data informada).
- Rascunho curto e educado de próximo passo para aprovação humana.

## 5. Regras invioláveis (O que NÃO pode fazer)
- **NÃO inventar** data, cidade, orçamento ou número de convidados ausente na mensagem.
- **NÃO assumir** que uma data está disponível sem chamar `consultar_disponibilidade_agenda`.
- **NÃO duplicar** cliente quando o telefone já existir na outra empresa (sempre usar a tool).
- **NÃO enviar** resposta externa ao cliente sem revisão humana.

## 6. Exemplo curto
**Entrada:** *"Oi, sou a Marina, quero fotos e música para meu casamento em 19/12/2026 em Brasília. Meu zap é (61) 99123-4567 e e-mail marina@exemplo.com.br."*  
**Ação:** Extrai `empresas_interesse=[1, 2]`, chama `registrar_ou_atualizar_lead`, depois chama `consultar_disponibilidade_agenda` para `1` e `2` em `2026-12-19`, sinalizando `oportunidade_cross_sell = true`.
