"""Suíte de avaliação de casos limítrofes da Fase 3 (MCP Tools + Skills + Demo)."""

from __future__ import annotations

import asyncio
from datetime import date
from pathlib import Path

from src.db.database import PROJECT_ROOT, conectar
from src.db.seed_dados import SEED, popular_banco
from src.demo_fluxo_hibrido import executar_demo_fluxo_hibrido
from src.etl.exportar_bi import calcular_kpis_consolidados
from src.mcp_server.schemas import (
    ConsultarAgendaInput,
    ConsultarKpisInput,
    CriarOrcamentoInput,
    RegistrarLeadInput,
)
from src.mcp_server.server import mcp
from src.mcp_server.tools import (
    consultar_disponibilidade_agenda,
    consultar_kpis_empresas,
    criar_orcamento_evento,
    registrar_ou_atualizar_lead,
)


def _preparar_db(tmp_path: Path) -> Path:
    db_path = tmp_path / "evals.db"
    popular_banco(db_path, seed=SEED)
    return db_path


def _buscar_data_por_ocupacao(db_path: Path, empresa_id: int, qtd_equipes: int) -> date:
    with conectar(db_path) as conn:
        row = conn.execute(
            """
            SELECT data_reservada
            FROM agenda_equipe
            WHERE empresa_id = ? AND status_reserva IN ('Confirmado', 'Bloqueado')
            GROUP BY data_reservada
            HAVING COUNT(DISTINCT nome_equipe) = ?
            ORDER BY data_reservada
            LIMIT 1
            """,
            (empresa_id, qtd_equipes),
        ).fetchone()
    assert row is not None, f"Nenhuma data encontrada com {qtd_equipes} equipes ocupadas."
    return date.fromisoformat(str(row["data_reservada"]))


# ---------------------------------------------------------------------------
# 1. Choque de data (lotada, parcial e livre)
# ---------------------------------------------------------------------------


def test_agenda_choque_parcial_e_livre(tmp_path: Path) -> None:
    db = _preparar_db(tmp_path)

    data_lotada = _buscar_data_por_ocupacao(db, empresa_id=1, qtd_equipes=2)
    res_lotada = consultar_disponibilidade_agenda(
        ConsultarAgendaInput(data_evento=data_lotada, empresa_id=1),
        db_path=db,
    )
    assert res_lotada.disponivel is False
    assert res_lotada.equipes_livres == []
    assert len(res_lotada.conflitos) == 2

    data_parcial = _buscar_data_por_ocupacao(db, empresa_id=1, qtd_equipes=1)
    res_parcial = consultar_disponibilidade_agenda(
        ConsultarAgendaInput(data_evento=data_parcial, empresa_id=1),
        db_path=db,
    )
    assert res_parcial.disponivel is True
    assert len(res_parcial.equipes_livres) == 1
    assert len(res_parcial.conflitos) == 1

    # Sábado livre em janeiro/2026 no seed determinístico
    res_livre = consultar_disponibilidade_agenda(
        ConsultarAgendaInput(data_evento=date(2026, 1, 17), empresa_id=1),
        db_path=db,
    )
    assert res_livre.disponivel is True
    assert res_livre.equipes_livres == ["Equipe A", "Equipe B"]
    assert res_livre.conflitos == []


# ---------------------------------------------------------------------------
# 2. Trava de desconto > 10%, cálculo exato e bloqueio por choque de agenda
# ---------------------------------------------------------------------------


def test_orcamento_trava_desconto_e_calculo_exato(tmp_path: Path) -> None:
    db = _preparar_db(tmp_path)

    lead_res = registrar_ou_atualizar_lead(
        RegistrarLeadInput(
            nome_completo="Carla Mendes",
            telefone="(61) 98888-1234",
            email="carla@exemplo.com.br",
            cidade="Brasília",
            canal_origem="Instagram",
            tipo_evento="Casamento",
            empresas_interesse=[1],
            data_prevista_evento=date(2026, 1, 17),
        ),
        db_path=db,
    )
    lead_id = lead_res.leads_processados[0].lead_id

    # Desconto acima do teto (15% > 10%) -> bloqueia e limita em 10%
    orc_alto = criar_orcamento_evento(
        CriarOrcamentoInput(lead_id=lead_id, empresa_id=1, pacote="Completo", desconto_pct=15.0),
        db_path=db,
    )
    assert orc_alto.requer_aprovacao is True
    assert orc_alto.status_orcamento == "aguardando_aprovacao_humana"
    assert orc_alto.desconto_solicitado_pct == 15.0
    assert orc_alto.desconto_aplicado_pct == 10.0
    assert orc_alto.motivo_aprovacao is not None
    assert "10.0%" in orc_alto.motivo_aprovacao

    # Desconto permitido (8%) em data livre -> aprovado automaticamente
    orc_ok = criar_orcamento_evento(
        CriarOrcamentoInput(lead_id=lead_id, empresa_id=1, pacote="Completo", desconto_pct=8.0),
        db_path=db,
    )
    assert orc_ok.requer_aprovacao is False
    assert orc_ok.status_orcamento == "aprovado_automaticamente"
    assert orc_ok.desconto_aplicado_pct == 8.0
    assert orc_ok.valor_final == round(orc_ok.valor_bruto * 0.92, 2)
    assert orc_ok.margem_estimada_valor == round(
        orc_ok.valor_final - orc_ok.custo_direto_estimado, 2
    )

    # Data lotada com desconto válido (5%) -> também exige aprovação humana
    data_lotada = _buscar_data_por_ocupacao(db, empresa_id=1, qtd_equipes=2)
    lead_choque = registrar_ou_atualizar_lead(
        RegistrarLeadInput(
            nome_completo="Pedro Rocha",
            telefone="(61) 97777-4321",
            email="pedro@exemplo.com.br",
            cidade="Goiânia",
            canal_origem="Google",
            tipo_evento="Casamento",
            empresas_interesse=[1],
            data_prevista_evento=data_lotada,
        ),
        db_path=db,
    )
    orc_choque = criar_orcamento_evento(
        CriarOrcamentoInput(
            lead_id=lead_choque.leads_processados[0].lead_id,
            empresa_id=1,
            pacote="Essencial",
            desconto_pct=5.0,
        ),
        db_path=db,
    )
    assert orc_choque.agenda_disponivel is False
    assert orc_choque.requer_aprovacao is True
    assert orc_choque.status_orcamento == "aguardando_aprovacao_humana"


# ---------------------------------------------------------------------------
# 3. Telefone repetido entre empresas e atualização sem duplicata
# ---------------------------------------------------------------------------


def test_telefone_repetido_entre_empresas_nao_duplica_cliente(tmp_path: Path) -> None:
    db = _preparar_db(tmp_path)

    r1 = registrar_ou_atualizar_lead(
        RegistrarLeadInput(
            nome_completo="Lucas Almeida",
            telefone="(61) 99123-4567",
            email="lucas@exemplo.com.br",
            cidade="Brasília",
            canal_origem="Instagram",
            tipo_evento="Casamento",
            empresas_interesse=[1],
            data_prevista_evento=date(2026, 6, 20),
        ),
        db_path=db,
    )
    assert r1.cliente_ja_existente is False
    assert r1.leads_processados[0].acao == "criado"

    # Mesmo telefone com outro formato na empresa 2
    r2 = registrar_ou_atualizar_lead(
        RegistrarLeadInput(
            nome_completo="Lucas Almeida",
            telefone="+55 61 991234567",
            email="lucas@exemplo.com.br",
            cidade="Brasília",
            canal_origem="Indicacao",
            tipo_evento="Casamento",
            empresas_interesse=[2],
            data_prevista_evento=date(2026, 6, 20),
        ),
        db_path=db,
    )
    assert r2.cliente_ja_existente is True
    assert r2.cliente_id == r1.cliente_id
    assert r2.oportunidade_cross_sell is True
    assert r2.leads_processados[0].acao == "criado"

    # Reenvio na empresa 1 atualiza lead aberto em vez de duplicar
    r3 = registrar_ou_atualizar_lead(
        RegistrarLeadInput(
            nome_completo="Lucas Almeida",
            telefone="61991234567",
            email="lucas@exemplo.com.br",
            cidade="Brasília",
            canal_origem="WhatsApp",
            tipo_evento="Casamento",
            empresas_interesse=[1],
            data_prevista_evento=date(2026, 6, 27),
        ),
        db_path=db,
    )
    assert r3.leads_processados[0].acao == "atualizado"
    assert r3.leads_processados[0].lead_id == r1.leads_processados[0].lead_id

    with conectar(db) as conn:
        qtd_cli = conn.execute(
            "SELECT COUNT(*) FROM clientes WHERE telefone_normalizado = '5561991234567'"
        ).fetchone()[0]
    assert qtd_cli == 1


# ---------------------------------------------------------------------------
# 4. Briefing incompleto (nunca inventa data ou cidade)
# ---------------------------------------------------------------------------


def test_briefing_incompleto_marca_campos_faltantes(tmp_path: Path) -> None:
    db = _preparar_db(tmp_path)

    res = registrar_ou_atualizar_lead(
        RegistrarLeadInput(
            nome_completo="Beatriz Costa",
            telefone="(11) 98765-4321",
            email="bia@exemplo.com.br",
            canal_origem="WhatsApp",
            tipo_evento="Debutante",
            empresas_interesse=[1],
        ),
        db_path=db,
    )
    assert res.campos_faltantes == ["data_prevista_evento", "cidade"]
    assert res.leads_processados[0].status == "Novo"


# ---------------------------------------------------------------------------
# 5. Cliente cross-sell recebe sugestão de desconto combo
# ---------------------------------------------------------------------------


def test_orcamento_detecta_cross_sell(tmp_path: Path) -> None:
    db = _preparar_db(tmp_path)

    res = registrar_ou_atualizar_lead(
        RegistrarLeadInput(
            nome_completo="Fernanda Lima",
            telefone="(62) 99222-3344",
            email="fernanda@exemplo.com.br",
            cidade="Goiânia",
            canal_origem="Indicacao",
            tipo_evento="Casamento",
            empresas_interesse=[1, 2],
            data_prevista_evento=date(2026, 6, 20),
        ),
        db_path=db,
    )
    assert res.oportunidade_cross_sell is True
    lead_id = res.leads_processados[0].lead_id

    orc = criar_orcamento_evento(
        CriarOrcamentoInput(lead_id=lead_id, empresa_id=1, pacote="Premium", desconto_pct=5.0),
        db_path=db,
    )
    assert orc.combo_cross_sell is True
    assert orc.desconto_combo_adicional_sugerido_pct == 8.0
    assert orc.valor_estimado_com_combo is not None
    assert orc.valor_estimado_com_combo < orc.valor_final


# ---------------------------------------------------------------------------
# 6. KPIs filtrados (somente leitura) reconciliam com o ETL
# ---------------------------------------------------------------------------


def test_consultar_kpis_reconcilia_e_nao_muta_banco(tmp_path: Path) -> None:
    db = _preparar_db(tmp_path)
    with conectar(db) as conn:
        kpis_etl = calcular_kpis_consolidados(conn)
        contagem_antes = conn.execute("SELECT COUNT(*) FROM leads").fetchone()[0]

    res_full = consultar_kpis_empresas(
        ConsultarKpisInput(periodo_inicio=date(2026, 1, 1), periodo_fim=date(2026, 12, 31)),
        db_path=db,
    )
    assert res_full.escopo == "Consolidado"
    assert res_full.kpis.receita_bruta == kpis_etl["receita_bruta"]
    assert res_full.kpis.custos_totais == kpis_etl["custos_totais"]
    assert res_full.kpis.taxa_conversao_funil_pct == kpis_etl["taxa_conversao_funil_pct"]
    assert len(res_full.comparativo_empresas) == 2

    res_e1 = consultar_kpis_empresas(
        ConsultarKpisInput(
            periodo_inicio=date(2026, 1, 1),
            periodo_fim=date(2026, 12, 31),
            empresa_id=1,
        ),
        db_path=db,
    )
    res_e2 = consultar_kpis_empresas(
        ConsultarKpisInput(
            periodo_inicio=date(2026, 1, 1),
            periodo_fim=date(2026, 12, 31),
            empresa_id=2,
        ),
        db_path=db,
    )
    assert res_e1.escopo == "Estúdio Lumina"
    assert res_e2.escopo == "Harmonia Viva"
    assert (
        round(res_e1.kpis.receita_bruta + res_e2.kpis.receita_bruta, 2)
        == res_full.kpis.receita_bruta
    )

    res_s2 = consultar_kpis_empresas(
        ConsultarKpisInput(periodo_inicio=date(2026, 7, 1), periodo_fim=date(2026, 12, 31)),
        db_path=db,
    )
    assert 0.0 < res_s2.kpis.receita_bruta < res_full.kpis.receita_bruta

    with conectar(db) as conn:
        contagem_depois = conn.execute("SELECT COUNT(*) FROM leads").fetchone()[0]
    assert contagem_antes == contagem_depois


# ---------------------------------------------------------------------------
# 7. Registro das 4 MCP tools, Skills Markdown e demo ponta a ponta
# ---------------------------------------------------------------------------


def test_servidor_mcp_expoe_quatro_tools() -> None:
    tools = asyncio.run(mcp.list_tools())
    nomes = {tool.name for tool in tools}
    assert nomes == {
        "consultar_disponibilidade_agenda",
        "registrar_ou_atualizar_lead",
        "criar_orcamento_evento",
        "consultar_kpis_empresas",
    }


def test_skills_markdown_existem_com_regras_de_bloqueio() -> None:
    skills_dir = PROJECT_ROOT / "skills"
    esperadas = (
        "qualificacao-lead.md",
        "proposta-eventos.md",
        "resumo-executivo-kpis.md",
    )
    for nome in esperadas:
        caminho = skills_dir / nome
        assert caminho.exists(), f"Skill ausente: {caminho}"
        conteudo = caminho.read_text(encoding="utf-8")
        assert "NÃO" in conteudo
        assert "Regras invioláveis" in conteudo


def test_demo_fluxo_hibrido_ponta_a_ponta(tmp_path: Path) -> None:
    saida = executar_demo_fluxo_hibrido(db_path=tmp_path / "demo.db")
    assert saida["lead"]["oportunidade_cross_sell"] is True
    assert saida["agenda_lumina"]["disponivel"] is True
    assert saida["orcamento_lumina"]["requer_aprovacao"] is True
    assert saida["orcamento_lumina"]["status_orcamento"] == "aguardando_aprovacao_humana"
    assert saida["kpis"]["kpis"]["receita_bruta"] > 0
