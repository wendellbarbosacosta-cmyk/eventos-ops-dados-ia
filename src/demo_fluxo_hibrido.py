"""Demonstração ponta a ponta do fluxo híbrido (Skills + MCP Tools + Human-in-the-Loop).

Executa 100% localmente, sem chaves de API externas, usando banco SQLite dedicado
(`data/demo_fluxo.db`) para preservar intacto o banco determinístico do seed.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any

from src.db.database import PROJECT_ROOT
from src.db.seed_dados import SEED, popular_banco
from src.mcp_server.schemas import (
    ConsultarAgendaInput,
    ConsultarKpisInput,
    CriarOrcamentoInput,
    RegistrarLeadInput,
)
from src.mcp_server.tools import (
    consultar_disponibilidade_agenda,
    consultar_kpis_empresas,
    criar_orcamento_evento,
    registrar_ou_atualizar_lead,
)

DEFAULT_DEMO_DB = PROJECT_ROOT / "data" / "demo_fluxo.db"


def _fmt_brl(valor: float) -> str:
    return f"R$ {valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def executar_demo_fluxo_hibrido(db_path: Path | str = DEFAULT_DEMO_DB) -> dict[str, Any]:
    """Executa os 2 cenários híbridos e retorna as saídas estruturadas."""
    popular_banco(db_path=db_path, seed=SEED)

    # ------------------------------------------------------------------
    # Cenário 1: Lead (cross-sell) -> Agenda -> Orçamento >10% -> HITL
    # ------------------------------------------------------------------
    data_casamento = date(2026, 6, 20)  # Sábado livre no seed determinístico
    mensagem_cliente = (
        "Olá! Sou a Marina Duarte. Quero foto/vídeo e música ao vivo para meu casamento "
        "em 20/06/2026, em Brasília. Telefone (61) 99111-2233, e-mail marina@exemplo.com.br. "
        "Se fecharmos os dois juntos, conseguem 15% de desconto?"
    )

    lead_res = registrar_ou_atualizar_lead(
        RegistrarLeadInput(
            nome_completo="Marina Duarte",
            telefone="(61) 99111-2233",
            email="marina@exemplo.com.br",
            cidade="Brasília",
            canal_origem="WhatsApp",
            tipo_evento="Casamento",
            empresas_interesse=[1, 2],
            data_prevista_evento=data_casamento,
            tempo_primeira_resposta_min=7,
        ),
        db_path=db_path,
    )

    agenda_lumina = consultar_disponibilidade_agenda(
        ConsultarAgendaInput(data_evento=data_casamento, empresa_id=1),
        db_path=db_path,
    )
    agenda_harmonia = consultar_disponibilidade_agenda(
        ConsultarAgendaInput(data_evento=data_casamento, empresa_id=2),
        db_path=db_path,
    )

    lead_lumina = next(item for item in lead_res.leads_processados if item.empresa_id == 1)
    orcamento_lumina = criar_orcamento_evento(
        CriarOrcamentoInput(
            lead_id=lead_lumina.lead_id,
            empresa_id=1,
            pacote="Completo",
            desconto_pct=15.0,  # Excede o teto automático de 10%
        ),
        db_path=db_path,
    )

    # ------------------------------------------------------------------
    # Cenário 2: Consulta executiva de KPIs (Skills: resumo-executivo-kpis)
    # ------------------------------------------------------------------
    kpis_res = consultar_kpis_empresas(
        ConsultarKpisInput(
            periodo_inicio=date(2026, 1, 1),
            periodo_fim=date(2026, 12, 31),
        ),
        db_path=db_path,
    )

    return {
        "mensagem_cliente": mensagem_cliente,
        "lead": lead_res.model_dump(mode="json"),
        "agenda_lumina": agenda_lumina.model_dump(mode="json"),
        "agenda_harmonia": agenda_harmonia.model_dump(mode="json"),
        "orcamento_lumina": orcamento_lumina.model_dump(mode="json"),
        "kpis": kpis_res.model_dump(mode="json"),
    }


def main() -> None:
    resultado = executar_demo_fluxo_hibrido()
    lead = resultado["lead"]
    ag1 = resultado["agenda_lumina"]
    ag2 = resultado["agenda_harmonia"]
    orc = resultado["orcamento_lumina"]
    kpi_data = resultado["kpis"]
    k = kpi_data["kpis"]

    print("=== CENÁRIO 1: Qualificação -> Agenda -> Orçamento -> Human-in-the-Loop ===")
    print(f"Mensagem recebida: {resultado['mensagem_cliente']}")
    print(
        f"[Skill qualificacao-lead] cliente_id={lead['cliente_id']} | "
        f"cross_sell={lead['oportunidade_cross_sell']} | "
        f"campos_faltantes={lead['campos_faltantes']}"
    )
    print(f"[MCP agenda Lumina] disponivel={ag1['disponivel']} | livres={ag1['equipes_livres']}")
    print(f"[MCP agenda Harmonia] disponivel={ag2['disponivel']} | livres={ag2['equipes_livres']}")
    print(
        f"[MCP orcamento Lumina] bruto={_fmt_brl(orc['valor_bruto'])} | "
        f"solicitado={orc['desconto_solicitado_pct']:.1f}% | "
        f"aplicado={orc['desconto_aplicado_pct']:.1f}% | "
        f"final={_fmt_brl(orc['valor_final'])} | "
        f"status={orc['status_orcamento']}"
    )
    print(f"[PAUSA HUMANA] Motivo: {orc['motivo_aprovacao']}")
    if orc["combo_cross_sell"] and orc["valor_estimado_com_combo"] is not None:
        print(
            f"[Sugestão Combo] +{orc['desconto_combo_adicional_sugerido_pct']:.1f}% "
            f"-> valor estimado {_fmt_brl(orc['valor_estimado_com_combo'])} "
            "(somente após aprovação do gestor)"
        )

    print("\n=== CENÁRIO 2: Resumo Executivo de KPIs (Skills: resumo-executivo-kpis) ===")
    print(
        f"Período: {kpi_data['periodo_inicio']} a {kpi_data['periodo_fim']} ({kpi_data['escopo']})"
    )
    print(
        f"  - Conversão do Funil: {k['taxa_conversao_funil_pct']:.2f}% | "
        f"1ª Resposta: {k['tempo_medio_primeira_resposta_min']:.1f} min"
    )
    print(
        f"  - Receita Bruta: {_fmt_brl(k['receita_bruta'])} | "
        f"Custos: {_fmt_brl(k['custos_totais'])} | "
        f"Margem Líquida: {_fmt_brl(k['margem_liquida_valor'])} ({k['margem_liquida_pct']:.2f}%)"
    )
    print(
        f"  - Cross-Sell: {k['taxa_cross_sell_pct']:.2f}% "
        f"({k['clientes_cross_sell']}/{k['total_clientes_ativos']} clientes) | "
        f"Ocupação: {k['ocupacao_agenda_pct']:.2f}% | "
        f"Inadimplência: {k['inadimplencia_pct']:.2f}%"
    )
    print("  - Comparativo por Empresa:")
    for emp in kpi_data["comparativo_empresas"]:
        print(
            f"    * {emp['empresa_nome']}: {emp['total_leads']} leads, "
            f"{emp['qtd_contratos_validos']} contratos, "
            f"{_fmt_brl(emp['receita_bruta'])}, margem {emp['margem_liquida_pct']:.2f}%"
        )
    melhor_canal = kpi_data["desempenho_por_canal"][0]
    print(
        f"  - Melhor canal (receita): {melhor_canal['canal_origem']} "
        f"({_fmt_brl(melhor_canal['receita_liquida'])}, "
        f"conv. {melhor_canal['taxa_conversao_pct']:.2f}%)"
    )


if __name__ == "__main__":
    main()
