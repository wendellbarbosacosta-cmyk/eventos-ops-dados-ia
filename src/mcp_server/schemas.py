"""Contratos Pydantic v2 para as 4 MCP tools determinísticas do EventosOps."""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, model_validator

EmpresaId = Literal[1, 2]
CanalOrigem = Literal["Instagram", "Indicacao", "Google", "WhatsApp"]
TipoEvento = Literal["Casamento", "Debutante"]
PacoteEvento = Literal["Essencial", "Completo", "Premium"]


class ConflitoAgenda(BaseModel):
    """Reserva que ocupa uma equipe em uma data específica."""

    evento_id: int
    nome_equipe: str
    status_reserva: str
    cliente_nome: str


class ConsultarAgendaInput(BaseModel):
    """Entrada para checagem determinística de disponibilidade."""

    data_evento: date
    empresa_id: EmpresaId


class ConsultarAgendaOutput(BaseModel):
    """Saída estruturada da checagem de agenda."""

    empresa_id: EmpresaId
    empresa_nome: str
    data_evento: str
    disponivel: bool
    equipes_livres: list[str]
    equipes_ocupadas: list[str]
    conflitos: list[ConflitoAgenda]
    observacao: str


class RegistrarLeadInput(BaseModel):
    """Entrada validada para deduplicação e registro de lead."""

    nome_completo: str = Field(min_length=2)
    telefone: str = Field(min_length=8)
    email: str = Field(min_length=5)
    cidade: str = ""
    canal_origem: CanalOrigem
    tipo_evento: TipoEvento
    empresas_interesse: list[EmpresaId] = Field(min_length=1)
    data_prevista_evento: date | None = None
    tempo_primeira_resposta_min: int = Field(default=10, ge=0)


class LeadProcessado(BaseModel):
    """Resultado do registro/atualização de um lead por empresa."""

    lead_id: int
    empresa_id: EmpresaId
    empresa_nome: str
    acao: Literal["criado", "atualizado"]
    status: str


class RegistrarLeadOutput(BaseModel):
    """Saída estruturada após deduplicar cliente e gravar lead(s)."""

    cliente_id: int
    cliente_ja_existente: bool
    telefone_normalizado: str
    oportunidade_cross_sell: bool
    campos_faltantes: list[str]
    leads_processados: list[LeadProcessado]


class CriarOrcamentoInput(BaseModel):
    """Entrada para simulação determinística de orçamento com trava de desconto."""

    lead_id: int = Field(gt=0)
    empresa_id: EmpresaId
    pacote: PacoteEvento
    desconto_pct: float = Field(default=0.0, ge=0.0, le=50.0)


class CriarOrcamentoOutput(BaseModel):
    """Saída determinística da simulação de orçamento (sem gravar contrato)."""

    lead_id: int
    empresa_id: EmpresaId
    empresa_nome: str
    pacote: PacoteEvento
    data_evento: str | None
    agenda_disponivel: bool
    equipes_livres: list[str]
    valor_bruto: float
    desconto_solicitado_pct: float
    desconto_aplicado_pct: float
    valor_final: float
    custo_direto_estimado: float
    margem_estimada_valor: float
    margem_estimada_pct: float
    combo_cross_sell: bool
    desconto_combo_adicional_sugerido_pct: float
    valor_estimado_com_combo: float | None
    requer_aprovacao: bool
    status_orcamento: Literal["aprovado_automaticamente", "aguardando_aprovacao_humana"]
    motivo_aprovacao: str | None


class ConsultarKpisInput(BaseModel):
    """Entrada para consulta somente leitura dos 8 KPIs."""

    periodo_inicio: date | None = None
    periodo_fim: date | None = None
    empresa_id: EmpresaId | None = None

    @model_validator(mode="after")
    def validar_periodo(self) -> ConsultarKpisInput:
        if self.periodo_inicio and self.periodo_fim and self.periodo_inicio > self.periodo_fim:
            raise ValueError("periodo_inicio não pode ser posterior a periodo_fim.")
        return self


class KpisResumo(BaseModel):
    """Os 8 KPIs consolidados no recorte solicitado."""

    taxa_conversao_funil_pct: float
    receita_bruta: float
    custos_totais: float
    margem_liquida_valor: float
    margem_liquida_pct: float
    ticket_medio_contrato: float
    qtd_contratos_validos: int
    taxa_cross_sell_pct: float
    clientes_cross_sell: int
    total_clientes_ativos: int
    ocupacao_agenda_pct: float
    reservas_confirmadas: int
    capacidade_total_agenda: int
    tempo_medio_primeira_resposta_min: float
    inadimplencia_pct: float
    recebiveis_atrasados: float
    recebiveis_vencidos_ate_ref: float


class KpiEmpresaResumo(BaseModel):
    """Comparativo sintético por empresa."""

    empresa_id: EmpresaId
    empresa_nome: str
    total_leads: int
    qtd_contratos_validos: int
    receita_bruta: float
    custos_totais: float
    margem_liquida_pct: float
    ticket_medio_contrato: float


class DesempenhoCanal(BaseModel):
    """KPI 8: desempenho comercial por canal de origem."""

    canal_origem: str
    total_leads: int
    leads_ganhos: int
    taxa_conversao_pct: float
    receita_liquida: float


class ConsultarKpisOutput(BaseModel):
    """Saída somente leitura com os 8 KPIs e comparativos."""

    periodo_inicio: str
    periodo_fim: str
    escopo: str
    kpis: KpisResumo
    comparativo_empresas: list[KpiEmpresaResumo]
    desempenho_por_canal: list[DesempenhoCanal]
