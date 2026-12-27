"""Servidor MCP oficial do EventosOps expondo exatamente 4 tools determinísticas."""

from __future__ import annotations

from datetime import date
from typing import Any

from mcp.server.fastmcp import FastMCP

from src.mcp_server import tools as deterministic_tools
from src.mcp_server.schemas import (
    CanalOrigem,
    ConsultarAgendaInput,
    ConsultarKpisInput,
    CriarOrcamentoInput,
    EmpresaId,
    PacoteEvento,
    RegistrarLeadInput,
    TipoEvento,
)

mcp = FastMCP("eventos-ops")


@mcp.tool()
def consultar_disponibilidade_agenda(data_evento: str, empresa_id: EmpresaId) -> dict[str, Any]:
    """Consulta somente leitura de equipes livres e conflitos para uma data (YYYY-MM-DD)."""
    payload = ConsultarAgendaInput(
        data_evento=date.fromisoformat(data_evento),
        empresa_id=empresa_id,
    )
    return deterministic_tools.consultar_disponibilidade_agenda(payload).model_dump(mode="json")


@mcp.tool()
def registrar_ou_atualizar_lead(
    nome_completo: str,
    telefone: str,
    email: str,
    canal_origem: CanalOrigem,
    tipo_evento: TipoEvento,
    empresas_interesse: list[EmpresaId],
    cidade: str = "",
    data_prevista_evento: str | None = None,
    tempo_primeira_resposta_min: int = 10,
) -> dict[str, Any]:
    """Deduplica cliente por telefone normalizado e cria ou atualiza lead(s) no SQLite."""
    data_prev = date.fromisoformat(data_prevista_evento) if data_prevista_evento else None
    payload = RegistrarLeadInput(
        nome_completo=nome_completo,
        telefone=telefone,
        email=email,
        cidade=cidade,
        canal_origem=canal_origem,
        tipo_evento=tipo_evento,
        empresas_interesse=empresas_interesse,
        data_prevista_evento=data_prev,
        tempo_primeira_resposta_min=tempo_primeira_resposta_min,
    )
    return deterministic_tools.registrar_ou_atualizar_lead(payload).model_dump(mode="json")


@mcp.tool()
def criar_orcamento_evento(
    lead_id: int,
    empresa_id: EmpresaId,
    pacote: PacoteEvento,
    desconto_pct: float = 0.0,
) -> dict[str, Any]:
    """Simula orçamento determinístico travando descontos > 10% para aprovação humana."""
    payload = CriarOrcamentoInput(
        lead_id=lead_id,
        empresa_id=empresa_id,
        pacote=pacote,
        desconto_pct=desconto_pct,
    )
    return deterministic_tools.criar_orcamento_evento(payload).model_dump(mode="json")


@mcp.tool()
def consultar_kpis_empresas(
    periodo_inicio: str | None = None,
    periodo_fim: str | None = None,
    empresa_id: EmpresaId | None = None,
) -> dict[str, Any]:
    """Consulta somente leitura dos 8 KPIs consolidados ou filtrados por período/empresa."""
    payload = ConsultarKpisInput(
        periodo_inicio=date.fromisoformat(periodo_inicio) if periodo_inicio else None,
        periodo_fim=date.fromisoformat(periodo_fim) if periodo_fim else None,
        empresa_id=empresa_id,
    )
    return deterministic_tools.consultar_kpis_empresas(payload).model_dump(mode="json")


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
