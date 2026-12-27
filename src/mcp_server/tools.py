"""Implementação determinística das 4 MCP tools sobre o SQLite do EventosOps."""

from __future__ import annotations

import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path

from src.db.database import (
    DEFAULT_DB_PATH,
    calcular_valor_liquido,
    conectar,
    normalizar_email,
    normalizar_telefone,
)
from src.db.seed_dados import DATA_REFERENCIA, EQUIPES, TABELA_PRECOS
from src.mcp_server.schemas import (
    ConflitoAgenda,
    ConsultarAgendaInput,
    ConsultarAgendaOutput,
    ConsultarKpisInput,
    ConsultarKpisOutput,
    CriarOrcamentoInput,
    CriarOrcamentoOutput,
    DesempenhoCanal,
    EmpresaId,
    KpiEmpresaResumo,
    KpisResumo,
    LeadProcessado,
    RegistrarLeadInput,
    RegistrarLeadOutput,
)

TETO_DESCONTO_AUTOMATICO_PCT = 10.0
BONUS_CROSS_SELL_MAX_PCT = 8.0
CIDADE_PADRAO_AUSENTE = "A confirmar"
DATA_A_DEFINIR = "A_DEFINIR"


def _contar_dias_fim_de_semana_periodo(inicio: date, fim: date) -> int:
    """Conta sábados e domingos inclusivos no intervalo [inicio, fim]."""
    total = 0
    atual = inicio
    while atual <= fim:
        if atual.weekday() in (5, 6):
            total += 1
        atual += timedelta(days=1)
    return total


def _buscar_nome_empresa(conn: sqlite3.Connection, empresa_id: int) -> str:
    row = conn.execute("SELECT nome FROM empresas WHERE id = ?", (empresa_id,)).fetchone()
    if row is None:
        raise ValueError(f"Empresa com id={empresa_id} não encontrada.")
    return str(row["nome"])


def consultar_disponibilidade_agenda(
    payload: ConsultarAgendaInput,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> ConsultarAgendaOutput:
    """Consulta somente leitura de conflitos e equipes livres em uma data."""
    data_iso = payload.data_evento.isoformat()
    with conectar(db_path) as conn:
        empresa_nome = _buscar_nome_empresa(conn, payload.empresa_id)
        rows = conn.execute(
            """
            SELECT
                ae.evento_id,
                ae.nome_equipe,
                ae.status_reserva,
                c.nome_completo AS cliente_nome
            FROM agenda_equipe ae
            JOIN eventos_contratos ec ON ec.id = ae.evento_id
            JOIN clientes c ON c.id = ec.cliente_id
            WHERE ae.empresa_id = ?
              AND ae.data_reservada = ?
              AND ae.status_reserva IN ('Confirmado', 'Bloqueado')
            ORDER BY ae.nome_equipe
            """,
            (payload.empresa_id, data_iso),
        ).fetchall()

    conflitos = [
        ConflitoAgenda(
            evento_id=int(r["evento_id"]),
            nome_equipe=str(r["nome_equipe"]),
            status_reserva=str(r["status_reserva"]),
            cliente_nome=str(r["cliente_nome"]),
        )
        for r in rows
    ]
    ocupadas_set = {c.nome_equipe for c in conflitos}
    equipes_ocupadas = [eq for eq in EQUIPES if eq in ocupadas_set]
    equipes_livres = [eq for eq in EQUIPES if eq not in ocupadas_set]
    disponivel = len(equipes_livres) > 0

    if disponivel and not equipes_ocupadas:
        obs = f"Data totalmente livre na {empresa_nome} ({', '.join(equipes_livres)})."
    elif disponivel:
        obs = (
            f"Disponibilidade parcial na {empresa_nome}: "
            f"livre {', '.join(equipes_livres)}; ocupada {', '.join(equipes_ocupadas)}."
        )
    else:
        obs = (
            f"Choque de agenda na {empresa_nome}: todas as equipes ocupadas em {data_iso}. "
            "Sugira outra data ao cliente."
        )

    return ConsultarAgendaOutput(
        empresa_id=payload.empresa_id,
        empresa_nome=empresa_nome,
        data_evento=data_iso,
        disponivel=disponivel,
        equipes_livres=equipes_livres,
        equipes_ocupadas=equipes_ocupadas,
        conflitos=conflitos,
        observacao=obs,
    )


def registrar_ou_atualizar_lead(
    payload: RegistrarLeadInput,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> RegistrarLeadOutput:
    """Deduplica cliente por telefone normalizado e cria ou atualiza lead(s)."""
    tel_norm = normalizar_telefone(payload.telefone)
    email_norm = normalizar_email(payload.email)
    agora_iso = datetime.now().replace(microsecond=0).isoformat()

    cidade_limpa = payload.cidade.strip()
    campos_faltantes: list[str] = []
    if payload.data_prevista_evento is None:
        campos_faltantes.append("data_prevista_evento")
    if not cidade_limpa:
        campos_faltantes.append("cidade")

    status_lead = "Novo" if campos_faltantes else "Qualificado"
    data_prevista_str = (
        payload.data_prevista_evento.isoformat()
        if payload.data_prevista_evento is not None
        else DATA_A_DEFINIR
    )
    empresas_unicas: list[EmpresaId] = list(dict.fromkeys(payload.empresas_interesse))

    leads_processados: list[LeadProcessado] = []
    with conectar(db_path) as conn:
        row_cli = conn.execute(
            "SELECT id, cidade FROM clientes WHERE telefone_normalizado = ?",
            (tel_norm,),
        ).fetchone()
        if row_cli is not None:
            cliente_id = int(row_cli["id"])
            cliente_ja_existente = True
            if cidade_limpa and str(row_cli["cidade"]) == CIDADE_PADRAO_AUSENTE:
                conn.execute(
                    "UPDATE clientes SET cidade = ? WHERE id = ?",
                    (cidade_limpa, cliente_id),
                )
        else:
            cliente_ja_existente = False
            cur_cli = conn.execute(
                """
                INSERT INTO clientes (
                    nome_completo, telefone_normalizado, email_normalizado, cidade, criado_em
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    payload.nome_completo.strip(),
                    tel_norm,
                    email_norm,
                    cidade_limpa or CIDADE_PADRAO_AUSENTE,
                    agora_iso,
                ),
            )
            cliente_id = int(cur_cli.lastrowid)

        for emp_id in empresas_unicas:
            empresa_nome = _buscar_nome_empresa(conn, emp_id)
            row_lead = conn.execute(
                """
                SELECT id FROM leads
                WHERE cliente_id = ?
                  AND empresa_id = ?
                  AND status NOT IN ('Ganho', 'Perdido')
                ORDER BY id DESC
                LIMIT 1
                """,
                (cliente_id, emp_id),
            ).fetchone()

            if row_lead is not None:
                lead_id = int(row_lead["id"])
                conn.execute(
                    """
                    UPDATE leads
                    SET canal_origem = ?,
                        tipo_evento = ?,
                        data_prevista_evento = ?,
                        status = ?,
                        tempo_primeira_resposta_min = ?
                    WHERE id = ?
                    """,
                    (
                        payload.canal_origem,
                        payload.tipo_evento,
                        data_prevista_str,
                        status_lead,
                        payload.tempo_primeira_resposta_min,
                        lead_id,
                    ),
                )
                acao = "atualizado"
            else:
                cur_lead = conn.execute(
                    """
                    INSERT INTO leads (
                        cliente_id, empresa_id, canal_origem, tipo_evento,
                        data_prevista_evento, status, motivo_perda,
                        tempo_primeira_resposta_min, criado_em
                    )
                    VALUES (?, ?, ?, ?, ?, ?, NULL, ?, ?)
                    """,
                    (
                        cliente_id,
                        emp_id,
                        payload.canal_origem,
                        payload.tipo_evento,
                        data_prevista_str,
                        status_lead,
                        payload.tempo_primeira_resposta_min,
                        agora_iso,
                    ),
                )
                lead_id = int(cur_lead.lastrowid)
                acao = "criado"

            leads_processados.append(
                LeadProcessado(
                    lead_id=lead_id,
                    empresa_id=emp_id,
                    empresa_nome=empresa_nome,
                    acao=acao,
                    status=status_lead,
                )
            )

        # Verifica se há interesse ou contrato nas 2 empresas (oportunidade de cross-sell)
        qtd_empresas_leads = int(
            conn.execute(
                "SELECT COUNT(DISTINCT empresa_id) FROM leads WHERE cliente_id = ?",
                (cliente_id,),
            ).fetchone()[0]
        )
        qtd_empresas_contratos = int(
            conn.execute(
                """
                SELECT COUNT(DISTINCT empresa_id) FROM eventos_contratos
                WHERE cliente_id = ? AND status_contrato != 'Cancelado'
                """,
                (cliente_id,),
            ).fetchone()[0]
        )
        oportunidade_cross_sell = (
            len(empresas_unicas) == 2 or qtd_empresas_leads >= 2 or qtd_empresas_contratos >= 1
        )
        conn.commit()

    return RegistrarLeadOutput(
        cliente_id=cliente_id,
        cliente_ja_existente=cliente_ja_existente,
        telefone_normalizado=tel_norm,
        oportunidade_cross_sell=oportunidade_cross_sell,
        campos_faltantes=campos_faltantes,
        leads_processados=leads_processados,
    )


def criar_orcamento_evento(
    payload: CriarOrcamentoInput,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> CriarOrcamentoOutput:
    """Simula orçamento determinístico sem gravar contrato nem alterar agenda."""
    with conectar(db_path) as conn:
        row_lead = conn.execute(
            """
            SELECT id, cliente_id, empresa_id, data_prevista_evento, status
            FROM leads
            WHERE id = ?
            """,
            (payload.lead_id,),
        ).fetchone()
        if row_lead is None:
            raise ValueError(f"Lead com id={payload.lead_id} não encontrado.")

        empresa_nome = _buscar_nome_empresa(conn, payload.empresa_id)
        cliente_id = int(row_lead["cliente_id"])
        data_prev_raw = str(row_lead["data_prevista_evento"])
        outra_empresa = 2 if payload.empresa_id == 1 else 1

        # Detecta cross-sell real por lead ou contrato válido na outra empresa
        data_valida_iso: str | None = None
        try:
            data_obj = date.fromisoformat(data_prev_raw)
            data_valida_iso = data_obj.isoformat()
        except ValueError:
            data_obj = None

        if data_valida_iso is not None:
            tem_outra_contrato = conn.execute(
                """
                SELECT 1 FROM eventos_contratos
                WHERE cliente_id = ? AND empresa_id = ?
                  AND data_evento = ? AND status_contrato != 'Cancelado'
                LIMIT 1
                """,
                (cliente_id, outra_empresa, data_valida_iso),
            ).fetchone()
            tem_outra_lead = conn.execute(
                """
                SELECT 1 FROM leads
                WHERE cliente_id = ? AND empresa_id = ?
                  AND status != 'Perdido'
                  AND (data_prevista_evento = ? OR data_prevista_evento = ?)
                LIMIT 1
                """,
                (cliente_id, outra_empresa, data_valida_iso, DATA_A_DEFINIR),
            ).fetchone()
        else:
            tem_outra_contrato = conn.execute(
                """
                SELECT 1 FROM eventos_contratos
                WHERE cliente_id = ? AND empresa_id = ? AND status_contrato != 'Cancelado'
                LIMIT 1
                """,
                (cliente_id, outra_empresa),
            ).fetchone()
            tem_outra_lead = conn.execute(
                """
                SELECT 1 FROM leads
                WHERE cliente_id = ? AND empresa_id = ? AND status != 'Perdido'
                LIMIT 1
                """,
                (cliente_id, outra_empresa),
            ).fetchone()

        combo_cross_sell = bool(tem_outra_contrato or tem_outra_lead)

    # Checa disponibilidade real se houver data válida
    if data_obj is not None:
        disp = consultar_disponibilidade_agenda(
            ConsultarAgendaInput(data_evento=data_obj, empresa_id=payload.empresa_id),
            db_path=db_path,
        )
        agenda_disponivel = disp.disponivel
        equipes_livres = disp.equipes_livres
    else:
        agenda_disponivel = False
        equipes_livres = []

    valor_bruto, custo_direto = TABELA_PRECOS[payload.empresa_id][payload.pacote]
    motivos: list[str] = []

    if payload.desconto_pct > TETO_DESCONTO_AUTOMATICO_PCT:
        desconto_aplicado = TETO_DESCONTO_AUTOMATICO_PCT
        motivos.append(
            f"Desconto solicitado ({payload.desconto_pct:.1f}%) excede o teto "
            f"automático de {TETO_DESCONTO_AUTOMATICO_PCT:.1f}%."
        )
    else:
        desconto_aplicado = payload.desconto_pct

    if data_obj is None:
        motivos.append("Data prevista do evento ainda não confirmada.")
    elif not agenda_disponivel:
        motivos.append(f"Choque de agenda na {empresa_nome} para {data_valida_iso}.")

    requer_aprovacao = len(motivos) > 0
    status_orcamento = (
        "aguardando_aprovacao_humana" if requer_aprovacao else "aprovado_automaticamente"
    )

    valor_final = calcular_valor_liquido(valor_bruto, desconto_aplicado)
    margem_valor = round(valor_final - custo_direto, 2)
    margem_pct = round((margem_valor / valor_final * 100.0) if valor_final else 0.0, 2)

    if combo_cross_sell:
        bonus_combo = BONUS_CROSS_SELL_MAX_PCT
        desconto_combo_total = min(desconto_aplicado + bonus_combo, 18.0)
        valor_com_combo: float | None = calcular_valor_liquido(valor_bruto, desconto_combo_total)
    else:
        bonus_combo = 0.0
        valor_com_combo = None

    return CriarOrcamentoOutput(
        lead_id=payload.lead_id,
        empresa_id=payload.empresa_id,
        empresa_nome=empresa_nome,
        pacote=payload.pacote,
        data_evento=data_valida_iso,
        agenda_disponivel=agenda_disponivel,
        equipes_livres=equipes_livres,
        valor_bruto=valor_bruto,
        desconto_solicitado_pct=payload.desconto_pct,
        desconto_aplicado_pct=desconto_aplicado,
        valor_final=valor_final,
        custo_direto_estimado=custo_direto,
        margem_estimada_valor=margem_valor,
        margem_estimada_pct=margem_pct,
        combo_cross_sell=combo_cross_sell,
        desconto_combo_adicional_sugerido_pct=bonus_combo,
        valor_estimado_com_combo=valor_com_combo,
        requer_aprovacao=requer_aprovacao,
        status_orcamento=status_orcamento,
        motivo_aprovacao=" ".join(motivos) if motivos else None,
    )


def _calcular_bloco_kpis(
    conn: sqlite3.Connection,
    inicio_iso: str,
    fim_iso: str,
    empresa_id: EmpresaId | None,
    ref_iso: str,
) -> tuple[KpisResumo, list[DesempenhoCanal]]:
    """Calcula os 8 KPIs exatos em um período e empresa opcional (SELECT puro)."""
    filtro_emp_lead = "AND l.empresa_id = ?" if empresa_id is not None else ""
    filtro_emp_ec = "AND ec.empresa_id = ?" if empresa_id is not None else ""
    params_emp = (empresa_id,) if empresa_id is not None else ()

    # KPI 1: Taxa de conversão do funil (%)
    row_funil = conn.execute(
        f"""
        SELECT
            SUM(CASE WHEN l.status = 'Ganho' THEN 1 ELSE 0 END) AS ganhos,
            SUM(CASE WHEN l.status IN ('Qualificado', 'Orcado', 'Ganho', 'Perdido')
                THEN 1 ELSE 0 END) AS base
        FROM leads l
        WHERE substr(l.criado_em, 1, 10) BETWEEN ? AND ?
          {filtro_emp_lead}
        """,
        (inicio_iso, fim_iso, *params_emp),
    ).fetchone()
    ganhos = int(row_funil["ganhos"] or 0)
    base_funil = int(row_funil["base"] or 0)
    taxa_conv = round((ganhos / base_funil * 100.0) if base_funil else 0.0, 2)

    # KPI 2: Receita Bruta vs. Custos e Margem Líquida
    row_fin = conn.execute(
        f"""
        SELECT
            COALESCE(
                SUM(CASE WHEN mf.tipo = 'Receita' AND mf.status_pagamento != 'Cancelado'
                    THEN mf.valor ELSE 0 END),
                0.0
            ) AS receita_bruta,
            COALESCE(
                SUM(CASE WHEN mf.tipo = 'Custo' AND mf.status_pagamento != 'Cancelado'
                    THEN mf.valor ELSE 0 END),
                0.0
            ) AS custos_totais
        FROM movimentacoes_financeiras mf
        JOIN eventos_contratos ec ON ec.id = mf.evento_id
        WHERE mf.data_vencimento BETWEEN ? AND ?
          {filtro_emp_ec}
        """,
        (inicio_iso, fim_iso, *params_emp),
    ).fetchone()
    receita_bruta = round(float(row_fin["receita_bruta"]), 2)
    custos_totais = round(float(row_fin["custos_totais"]), 2)
    margem_val = round(receita_bruta - custos_totais, 2)
    margem_pct = round((margem_val / receita_bruta * 100.0) if receita_bruta else 0.0, 2)

    # KPI 3: Ticket médio por contrato válido
    row_ticket = conn.execute(
        f"""
        SELECT
            COUNT(*) AS qtd_contratos,
            COALESCE(AVG(ec.valor_liquido), 0.0) AS ticket_medio
        FROM eventos_contratos ec
        WHERE ec.status_contrato != 'Cancelado'
          AND ec.data_evento BETWEEN ? AND ?
          {filtro_emp_ec}
        """,
        (inicio_iso, fim_iso, *params_emp),
    ).fetchone()
    qtd_contratos = int(row_ticket["qtd_contratos"] or 0)
    ticket_medio = round(float(row_ticket["ticket_medio"]), 2)

    # KPI 4: Cross-sell Foto + Música (%)
    row_cross = conn.execute(
        f"""
        SELECT
            COUNT(*) AS total_clientes,
            SUM(CASE WHEN qtd_empresas = 2 THEN 1 ELSE 0 END) AS clientes_combo
        FROM (
            SELECT ec.cliente_id, COUNT(DISTINCT ec.empresa_id) AS qtd_empresas
            FROM eventos_contratos ec
            WHERE ec.status_contrato != 'Cancelado'
              AND ec.data_evento BETWEEN ? AND ?
              {filtro_emp_ec}
            GROUP BY ec.cliente_id
        )
        """,
        (inicio_iso, fim_iso, *params_emp),
    ).fetchone()
    total_clientes = int(row_cross["total_clientes"] or 0)
    clientes_combo = int(row_cross["clientes_combo"] or 0)
    taxa_cross = round((clientes_combo / total_clientes * 100.0) if total_clientes else 0.0, 2)

    # KPI 5: Ocupação da agenda (%)
    inicio_dt = date.fromisoformat(inicio_iso)
    fim_dt = date.fromisoformat(fim_iso)
    dias_fds = _contar_dias_fim_de_semana_periodo(inicio_dt, fim_dt)
    qtd_empresas_escopo = 1 if empresa_id is not None else 2
    capacidade_total = dias_fds * qtd_empresas_escopo * len(EQUIPES)
    filtro_emp_ag = "AND empresa_id = ?" if empresa_id is not None else ""
    reservas_conf = int(
        conn.execute(
            f"""
            SELECT COUNT(*) FROM agenda_equipe
            WHERE status_reserva = 'Confirmado'
              AND data_reservada BETWEEN ? AND ?
              {filtro_emp_ag}
            """,
            (inicio_iso, fim_iso, *params_emp),
        ).fetchone()[0]
    )
    ocupacao_pct = round((reservas_conf / capacidade_total * 100.0) if capacidade_total else 0.0, 2)

    # KPI 6: Tempo médio de 1ª resposta (min)
    tempo_resp = float(
        conn.execute(
            f"""
            SELECT COALESCE(AVG(l.tempo_primeira_resposta_min), 0.0)
            FROM leads l
            WHERE substr(l.criado_em, 1, 10) BETWEEN ? AND ?
              {filtro_emp_lead}
            """,
            (inicio_iso, fim_iso, *params_emp),
        ).fetchone()[0]
    )

    # KPI 7: Inadimplência sobre vencidos até a data de referência
    limite_venc = min(fim_iso, ref_iso)
    row_inad = conn.execute(
        f"""
        SELECT
            COALESCE(
                SUM(CASE WHEN mf.status_pagamento = 'Atrasado' THEN mf.valor ELSE 0 END),
                0.0
            ) AS atrasado,
            COALESCE(
                SUM(CASE WHEN mf.data_vencimento <= ? AND mf.status_pagamento != 'Cancelado'
                    THEN mf.valor ELSE 0 END),
                0.0
            ) AS vencido_ate_ref
        FROM movimentacoes_financeiras mf
        JOIN eventos_contratos ec ON ec.id = mf.evento_id
        WHERE mf.tipo = 'Receita'
          AND mf.data_vencimento BETWEEN ? AND ?
          {filtro_emp_ec}
        """,
        (limite_venc, inicio_iso, fim_iso, *params_emp),
    ).fetchone()
    atrasado = round(float(row_inad["atrasado"]), 2)
    vencido_ate_ref = round(float(row_inad["vencido_ate_ref"]), 2)
    inad_pct = round((atrasado / vencido_ate_ref * 100.0) if vencido_ate_ref else 0.0, 2)

    # KPI 8: Desempenho por canal
    rows_canal = conn.execute(
        f"""
        SELECT
            l.canal_origem,
            COUNT(*) AS total_leads,
            SUM(CASE WHEN l.status = 'Ganho' THEN 1 ELSE 0 END) AS leads_ganhos,
            SUM(CASE WHEN l.status IN ('Qualificado', 'Orcado', 'Ganho', 'Perdido')
                THEN 1 ELSE 0 END) AS leads_base,
            COALESCE(
                SUM(CASE WHEN ec.status_contrato != 'Cancelado'
                    THEN ec.valor_liquido ELSE 0 END),
                0.0
            ) AS receita_liquida
        FROM leads l
        LEFT JOIN eventos_contratos ec ON ec.lead_id = l.id
        WHERE substr(l.criado_em, 1, 10) BETWEEN ? AND ?
          {filtro_emp_lead}
        GROUP BY l.canal_origem
        ORDER BY receita_liquida DESC
        """,
        (inicio_iso, fim_iso, *params_emp),
    ).fetchall()
    canais = [
        DesempenhoCanal(
            canal_origem=str(r["canal_origem"]),
            total_leads=int(r["total_leads"]),
            leads_ganhos=int(r["leads_ganhos"]),
            taxa_conversao_pct=round(
                (r["leads_ganhos"] / r["leads_base"] * 100.0) if r["leads_base"] else 0.0, 2
            ),
            receita_liquida=round(float(r["receita_liquida"]), 2),
        )
        for r in rows_canal
    ]

    resumo = KpisResumo(
        taxa_conversao_funil_pct=taxa_conv,
        receita_bruta=receita_bruta,
        custos_totais=custos_totais,
        margem_liquida_valor=margem_val,
        margem_liquida_pct=margem_pct,
        ticket_medio_contrato=ticket_medio,
        qtd_contratos_validos=qtd_contratos,
        taxa_cross_sell_pct=taxa_cross,
        clientes_cross_sell=clientes_combo,
        total_clientes_ativos=total_clientes,
        ocupacao_agenda_pct=ocupacao_pct,
        reservas_confirmadas=reservas_conf,
        capacidade_total_agenda=capacidade_total,
        tempo_medio_primeira_resposta_min=round(tempo_resp, 1),
        inadimplencia_pct=inad_pct,
        recebiveis_atrasados=atrasado,
        recebiveis_vencidos_ate_ref=vencido_ate_ref,
    )
    return resumo, canais


def consultar_kpis_empresas(
    payload: ConsultarKpisInput | None = None,
    db_path: Path | str = DEFAULT_DB_PATH,
    data_referencia: date = DATA_REFERENCIA,
) -> ConsultarKpisOutput:
    """Consulta somente leitura dos 8 KPIs com comparativo entre as 2 empresas."""
    req = payload or ConsultarKpisInput()
    inicio_iso = (req.periodo_inicio or date(2026, 1, 1)).isoformat()
    fim_iso = (req.periodo_fim or date(2026, 12, 31)).isoformat()
    ref_iso = data_referencia.isoformat()

    with conectar(db_path) as conn:
        if req.empresa_id is not None:
            escopo = _buscar_nome_empresa(conn, req.empresa_id)
        else:
            escopo = "Consolidado"

        resumo, canais = _calcular_bloco_kpis(
            conn=conn,
            inicio_iso=inicio_iso,
            fim_iso=fim_iso,
            empresa_id=req.empresa_id,
            ref_iso=ref_iso,
        )

        comparativo: list[KpiEmpresaResumo] = []
        empresas_ids: tuple[EmpresaId, ...] = (
            (req.empresa_id,) if req.empresa_id is not None else (1, 2)
        )
        for emp_id in empresas_ids:
            nome = _buscar_nome_empresa(conn, emp_id)
            total_leads_emp = int(
                conn.execute(
                    """
                    SELECT COUNT(*) FROM leads
                    WHERE empresa_id = ? AND substr(criado_em, 1, 10) BETWEEN ? AND ?
                    """,
                    (emp_id, inicio_iso, fim_iso),
                ).fetchone()[0]
            )
            k_emp, _ = _calcular_bloco_kpis(
                conn=conn,
                inicio_iso=inicio_iso,
                fim_iso=fim_iso,
                empresa_id=emp_id,
                ref_iso=ref_iso,
            )
            comparativo.append(
                KpiEmpresaResumo(
                    empresa_id=emp_id,
                    empresa_nome=nome,
                    total_leads=total_leads_emp,
                    qtd_contratos_validos=k_emp.qtd_contratos_validos,
                    receita_bruta=k_emp.receita_bruta,
                    custos_totais=k_emp.custos_totais,
                    margem_liquida_pct=k_emp.margem_liquida_pct,
                    ticket_medio_contrato=k_emp.ticket_medio_contrato,
                )
            )

    return ConsultarKpisOutput(
        periodo_inicio=inicio_iso,
        periodo_fim=fim_iso,
        escopo=escopo,
        kpis=resumo,
        comparativo_empresas=comparativo,
        desempenho_por_canal=canais,
    )
