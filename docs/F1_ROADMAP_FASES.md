# F1.3 — Roadmap Hierárquico & Grafo de Dependências

> **Metodologia:** Implementação em **Fases (`F1`–`F5`) e Subfases (`F1.1`, `F2.1`...)** com critérios objetivos de pronto. Cada subfase só começa quando suas dependências no grafo estão validadas e testadas — evitando código fora de controle (*AI Slop*).

---

## 1. Grafo de Dependências entre Fases e Subfases

```mermaid
flowchart TD
    F11["F1.1 Arquitetura & Matriz IA vs Determinístico"] --> F12["F1.2 Modelo de Dados & 8 KPIs"]
    F12 --> F13["F1.3 Roadmap & Grafo de Dependências"]

    F13 --> F21["F2.1 Schema SQLite & Regras de Integridade"]
    F21 --> F22["F2.2 Gerador de Dados Sintéticos (12 meses) + Pytest"]
    F22 --> F23["F2.3 Exportador ETL (CSV / Excel para BI)"]

    F21 --> F31["F3.1 Contratos Pydantic & 4 MCP Tools"]
    F22 --> F31
    F31 --> F32["F3.2 3 Skills Markdown & Fluxo Human-in-the-Loop"]
    F32 --> F33["F3.3 Testes de Avaliação (Casos Limítrofes)"]

    F23 --> F41["F4.1 Painel Executivo Unificado (HTML + Guia BI)"]
    F33 --> F41
    F41 --> F42["F4.2 Prints em Alta Resolução para Portfólio"]

    F42 --> F51["F5.1 README Executivo, Capa 1280x769 & CI/CD"]
```

---

## 2. Detalhamento das Fases e Critérios de Pronto

### Fase 1 — Arquitetura, Modelo de Dados & Roadmap *(Concluída — PR #1)*
| Subfase | Entrega | Arquivos | Critério objetivo de pronto |
| :--- | :--- | :--- | :--- |
| **F1.1** | Arquitetura em 3 camadas, matriz IA vs. determinístico e contratos Skills/MCP | `docs/F1_ARQUITETURA.md` | Diagramas Mermaid válidos e 100% das responsabilidades separadas |
| **F1.2** | Modelo relacional (6 tabelas), regras de integridade e 8 KPIs | `docs/F1_MODELO_DADOS.md` | Fórmulas exatas e views de BI definidas |
| **F1.3** | Grafo de dependências e plano de execução atômico | `docs/F1_ROADMAP_FASES.md` | Ordem, entregas e critérios de teste claros por subfase |

---

### Fase 2 — Camada de Dados & Seed Realista *(Concluída — PR #2)*
| Subfase | Entrega | Arquivos previstos | Critério objetivo de pronto |
| :--- | :--- | :--- | :--- |
| **F2.1** | Schema SQLite com PK/FK, constraints de unicidade e índices | `src/db/schema.sql`, `src/db/database.py` | Banco sobe limpo e rejeita telefone duplicado e choque de agenda |
| **F2.2** | Seed sintético determinístico (semente fixa, 12 meses, ~300 leads, ~110 contratos, cross-sell real, sazonalidade de casamentos e atrasos) | `src/db/seed_dados.py`, `tests/test_dados.py` | `pytest` valida integridade referencial, datas, margens e ausência de duplicatas |
| **F2.3** | Exportação automática das 4 views para `data/bi/` (`.csv` e `.xlsx` formatado) | `src/etl/exportar_bi.py` | 4 CSVs + 1 pasta Excel gerados sem nulos críticos e prontos para Power BI / Looker |

---

### Fase 3 — Skills & MCP Tools Determinísticas *(Concluída — PR #3)*
| Subfase | Entrega | Arquivos previstos | Critério objetivo de pronto |
| :--- | :--- | :--- | :--- |
| **F3.1** | Contratos `Pydantic` + servidor MCP expondo as 4 tools determinísticas | `src/mcp_server/schemas.py`, `src/mcp_server/tools.py`, `src/mcp_server/server.py` | Todas as 4 tools passam em testes unitários (`pytest`) com dados reais do seed |
| **F3.2** | 3 Skills em Markdown + script demonstrando fluxo híbrido com ponto de aprovação humana | `skills/qualificacao-lead.md`, `skills/proposta-eventos.md`, `skills/resumo-executivo-kpis.md`, `src/demo_fluxo_hibrido.py` | Simulação ponta a ponta registra lead, checa agenda, trava desconto e aguarda aprovação |
| **F3.3** | Suíte de avaliação de casos limítrofes | `tests/test_evals_tools.py` | Cobre: choque de data, desconto > 10%, telefone repetido entre empresas, briefing incompleto e cliente cross-sell |

---

### Fase 4 — Painel Central de Indicadores *(Concluída — PR #4)*
| Subfase | Entrega | Arquivos previstos | Critério objetivo de pronto |
| :--- | :--- | :--- | :--- |
| **F4.1** | Dashboard executivo consolidado das 2 empresas (HTML interativo via Plotly + guia passo a passo de conexão no Power BI e Looker Studio) | `src/bi/gerar_painel.py`, `outputs/painel_eventos_executivo.html`, `docs/GUIA_POWERBI_LOOKER.md` | Exibe os 8 KPIs batendo 100% com as queries SQL |
| **F4.2** | Exportação de gráficos executivos e prints limpos (300 DPI, zero links externos) | `outputs/graficos/*.png` | Imagens prontas para uso direto no portfólio (Workana / 99Freelas / GitHub) |

---

### Fase 5 — Empacotamento de Portfólio *(Concluída — PR #5)*
| Subfase | Entrega | Arquivos previstos | Critério objetivo de pronto |
| :--- | :--- | :--- | :--- |
| **F5.1** | README executivo atualizado, capa `1280×769`, workflow CI (GitHub Actions rodando `pytest` + `ruff`) e revisão final | `README.md`, `.github/workflows/ci.yml`, `outputs/capa_eventos_ops_1280x769.png` | CI verde, zero credenciais/chaves versionadas, narrativa clara para clientes e recrutadores |

---

## 3. Regra de Ouro Durante a Execução
1. **Nunca pular fase:** só iniciar `F(n+1)` depois de `pytest` verde e revisão rápida de `F(n)`.
2. **Nenhuma chave de API obrigatória para rodar os testes:** toda a camada de dados, tools MCP e painel funciona 100% localmente e determinística (sem custo de tokens).
3. **Portfólio honesto e seguro:** projeto 100% autoral com dados sintéticos, identificado claramente como **projeto de estudo e portfólio**.
