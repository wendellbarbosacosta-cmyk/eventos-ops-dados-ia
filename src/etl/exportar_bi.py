"""Exportador ETL das 4 views analíticas (CSV + Excel) e cálculo exato dos 8 KPIs."""

from __future__ import annotations

import calendar
import sqlite3
from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from src.db.database import DEFAULT_DB_PATH, PROJECT_ROOT, conectar
from src.db.seed_dados import ANO_BASE, DATA_REFERENCIA

DEFAULT_BI_DIR = PROJECT_ROOT / "data" / "bi"


def _contar_dias_fim_de_semana_por_mes(ano: int) -> dict[str, int]:
    """Conta sábados e domingos de cada mês (formato YYYY-MM)."""
    cal = calendar.Calendar()
    contagem: dict[str, int] = {}
    for mes in range(1, 13):
        qtd = sum(
            1
            for dt in cal.itermonthdates(ano, mes)
            if dt.year == ano and dt.month == mes and dt.weekday() in (5, 6)
        )
        contagem[f"{ano}-{mes:02d}"] = qtd
    return contagem


def calcular_kpis_consolidados(
    conn: sqlite3.Connection,
    data_referencia: date = DATA_REFERENCIA,
) -> dict[str, Any]:
    """Calcula de forma determinística os 8 KPIs definidos em docs/F1_MODELO_DADOS.md."""
    ref_iso = data_referencia.isoformat()

    # KPI 1: Taxa de conversão do funil (%)
    row_funil = conn.execute(
        """
        SELECT
            SUM(CASE WHEN status = 'Ganho' THEN 1 ELSE 0 END) AS ganhos,
            SUM(CASE WHEN status IN ('Qualificado', 'Orcado', 'Ganho', 'Perdido')
                THEN 1 ELSE 0 END) AS base
        FROM leads
        """
    ).fetchone()
    ganhos = int(row_funil["ganhos"] or 0)
    base_funil = int(row_funil["base"] or 0)
    taxa_conversao_funil_pct = round((ganhos / base_funil * 100.0) if base_funil else 0.0, 2)

    # KPI 2: Receita Bruta vs. Margem Líquida (R$ e %)
    row_fin = conn.execute(
        """
        SELECT
            COALESCE(
                SUM(CASE WHEN tipo = 'Receita' AND status_pagamento != 'Cancelado'
                    THEN valor ELSE 0 END),
                0.0
            ) AS receita_bruta,
            COALESCE(
                SUM(CASE WHEN tipo = 'Custo' AND status_pagamento != 'Cancelado'
                    THEN valor ELSE 0 END),
                0.0
            ) AS custos_totais
        FROM movimentacoes_financeiras
        """
    ).fetchone()
    receita_bruta = round(float(row_fin["receita_bruta"]), 2)
    custos_totais = round(float(row_fin["custos_totais"]), 2)
    margem_liquida_valor = round(receita_bruta - custos_totais, 2)
    margem_liquida_pct = round(
        (margem_liquida_valor / receita_bruta * 100.0) if receita_bruta else 0.0, 2
    )

    # KPI 3: Ticket médio por contrato válido (R$)
    row_ticket = conn.execute(
        """
        SELECT
            COUNT(*) AS qtd_contratos,
            COALESCE(AVG(valor_liquido), 0.0) AS ticket_medio
        FROM eventos_contratos
        WHERE status_contrato != 'Cancelado'
        """
    ).fetchone()
    ticket_medio_contrato = round(float(row_ticket["ticket_medio"]), 2)

    # KPI 4: Taxa de Cross-Sell Foto + Música (%)
    row_cross = conn.execute(
        """
        SELECT
            COUNT(*) AS total_clientes,
            SUM(CASE WHEN qtd_empresas = 2 THEN 1 ELSE 0 END) AS clientes_combo
        FROM (
            SELECT cliente_id, COUNT(DISTINCT empresa_id) AS qtd_empresas
            FROM eventos_contratos
            WHERE status_contrato != 'Cancelado'
            GROUP BY cliente_id
        )
        """
    ).fetchone()
    total_clientes_ativos = int(row_cross["total_clientes"] or 0)
    clientes_combo = int(row_cross["clientes_combo"] or 0)
    taxa_cross_sell_pct = round(
        (clientes_combo / total_clientes_ativos * 100.0) if total_clientes_ativos else 0.0, 2
    )

    # KPI 5: Ocupação da agenda (%)
    fds_por_mes = _contar_dias_fim_de_semana_por_mes(ANO_BASE)
    total_dias_fds_ano = sum(fds_por_mes.values())
    capacidade_total = total_dias_fds_ano * 2 * 2  # 2 empresas × 2 equipes
    reservas_confirmadas = int(
        conn.execute(
            "SELECT COUNT(*) FROM agenda_equipe WHERE status_reserva = 'Confirmado'"
        ).fetchone()[0]
    )
    ocupacao_agenda_pct = round(
        (reservas_confirmadas / capacidade_total * 100.0) if capacidade_total else 0.0, 2
    )

    # KPI 6: Tempo médio de 1ª resposta (min)
    tempo_medio_resp = float(
        conn.execute(
            "SELECT COALESCE(AVG(tempo_primeira_resposta_min), 0.0) FROM leads"
        ).fetchone()[0]
    )
    tempo_medio_primeira_resposta_min = round(tempo_medio_resp, 1)

    # KPI 7: Inadimplência / Recebíveis em atraso (%)
    row_inad = conn.execute(
        """
        SELECT
            COALESCE(
                SUM(CASE WHEN status_pagamento = 'Atrasado' THEN valor ELSE 0 END),
                0.0
            ) AS atrasado,
            COALESCE(
                SUM(CASE WHEN data_vencimento <= ? AND status_pagamento != 'Cancelado'
                    THEN valor ELSE 0 END),
                0.0
            ) AS vencido_ate_hoje
        FROM movimentacoes_financeiras
        WHERE tipo = 'Receita'
        """,
        (ref_iso,),
    ).fetchone()
    atrasado = float(row_inad["atrasado"])
    vencido_ate_hoje = float(row_inad["vencido_ate_hoje"])
    inadimplencia_pct = round((atrasado / vencido_ate_hoje * 100.0) if vencido_ate_hoje else 0.0, 2)

    # KPI 8: Receita e conversão por canal de origem
    rows_canal = conn.execute(
        """
        SELECT
            l.canal_origem,
            COUNT(*) AS total_leads,
            SUM(CASE WHEN l.status = 'Ganho' THEN 1 ELSE 0 END) AS leads_ganhos,
            SUM(CASE WHEN l.status IN ('Qualificado', 'Orcado', 'Ganho', 'Perdido')
                THEN 1 ELSE 0 END) AS leads_base_conversao,
            COALESCE(
                SUM(CASE WHEN ec.status_contrato != 'Cancelado'
                    THEN ec.valor_liquido ELSE 0 END),
                0.0
            ) AS receita_liquida
        FROM leads l
        LEFT JOIN eventos_contratos ec ON ec.lead_id = l.id
        GROUP BY l.canal_origem
        ORDER BY receita_liquida DESC
        """
    ).fetchall()
    desempenho_por_canal = [
        {
            "canal_origem": row["canal_origem"],
            "total_leads": int(row["total_leads"]),
            "leads_ganhos": int(row["leads_ganhos"]),
            "taxa_conversao_pct": round(
                (row["leads_ganhos"] / row["leads_base_conversao"] * 100.0)
                if row["leads_base_conversao"]
                else 0.0,
                2,
            ),
            "receita_liquida": round(float(row["receita_liquida"]), 2),
        }
        for row in rows_canal
    ]

    return {
        "taxa_conversao_funil_pct": taxa_conversao_funil_pct,
        "receita_bruta": receita_bruta,
        "custos_totais": custos_totais,
        "margem_liquida_valor": margem_liquida_valor,
        "margem_liquida_pct": margem_liquida_pct,
        "ticket_medio_contrato": ticket_medio_contrato,
        "qtd_contratos_validos": int(row_ticket["qtd_contratos"]),
        "taxa_cross_sell_pct": taxa_cross_sell_pct,
        "clientes_cross_sell": clientes_combo,
        "total_clientes_ativos": total_clientes_ativos,
        "ocupacao_agenda_pct": ocupacao_agenda_pct,
        "reservas_confirmadas": reservas_confirmadas,
        "capacidade_total_agenda": capacidade_total,
        "tempo_medio_primeira_resposta_min": tempo_medio_primeira_resposta_min,
        "inadimplencia_pct": inadimplencia_pct,
        "recebiveis_atrasados": round(atrasado, 2),
        "recebiveis_vencidos_ate_ref": round(vencido_ate_hoje, 2),
        "desempenho_por_canal": desempenho_por_canal,
    }


def _construir_dataframes(conn: sqlite3.Connection) -> dict[str, pd.DataFrame]:
    """Constrói as 4 views analíticas achatadas prontas para Power BI / Looker / Excel."""
    df_funil = pd.read_sql_query(
        """
        SELECT
            substr(l.criado_em, 1, 7) AS ano_mes,
            e.nome AS empresa,
            l.canal_origem,
            COUNT(*) AS total_leads,
            SUM(CASE WHEN l.status = 'Novo' THEN 1 ELSE 0 END) AS leads_novos,
            SUM(CASE WHEN l.status = 'Qualificado' THEN 1 ELSE 0 END) AS leads_qualificados,
            SUM(CASE WHEN l.status = 'Orcado' THEN 1 ELSE 0 END) AS leads_orcados,
            SUM(CASE WHEN l.status = 'Ganho' THEN 1 ELSE 0 END) AS leads_ganhos,
            SUM(CASE WHEN l.status = 'Perdido' THEN 1 ELSE 0 END) AS leads_perdidos,
            ROUND(AVG(l.tempo_primeira_resposta_min), 1) AS tempo_medio_resposta_min
        FROM leads l
        JOIN empresas e ON e.id = l.empresa_id
        GROUP BY ano_mes, e.nome, l.canal_origem
        ORDER BY ano_mes, e.nome, l.canal_origem
        """,
        conn,
    )
    base_conv = (
        df_funil["leads_qualificados"]
        + df_funil["leads_orcados"]
        + df_funil["leads_ganhos"]
        + df_funil["leads_perdidos"]
    )
    df_funil["taxa_conversao_pct"] = (
        (df_funil["leads_ganhos"] / base_conv.where(base_conv > 0, pd.NA) * 100.0)
        .fillna(0.0)
        .round(2)
    )

    df_contratos = pd.read_sql_query(
        """
        SELECT
            ec.id AS contrato_id,
            substr(ec.data_evento, 1, 7) AS ano_mes_evento,
            ec.data_evento,
            substr(ec.fechado_em, 1, 10) AS data_fechamento,
            e.nome AS empresa,
            c.id AS cliente_id,
            c.nome_completo AS cliente,
            c.cidade,
            l.canal_origem,
            l.tipo_evento,
            ec.pacote,
            ec.valor_bruto,
            ec.desconto_pct,
            ec.valor_liquido,
            ec.custo_direto_estimado,
            ROUND(ec.valor_liquido - ec.custo_direto_estimado, 2) AS margem_estimada_valor,
            ROUND(
                (ec.valor_liquido - ec.custo_direto_estimado) / ec.valor_liquido * 100.0,
                2
            ) AS margem_estimada_pct,
            ec.status_contrato,
            CASE WHEN ec.eh_cross_sell = 1 THEN 'Sim' ELSE 'Nao' END AS cross_sell
        FROM eventos_contratos ec
        JOIN empresas e ON e.id = ec.empresa_id
        JOIN clientes c ON c.id = ec.cliente_id
        JOIN leads l ON l.id = ec.lead_id
        ORDER BY ec.data_evento, ec.id
        """,
        conn,
    )

    # View de ocupação de agenda (capacidade exata de sábados e domingos por mês/empresa/equipe)
    fds_por_mes = _contar_dias_fim_de_semana_por_mes(ANO_BASE)
    df_reservas = pd.read_sql_query(
        """
        SELECT
            substr(data_reservada, 1, 7) AS ano_mes,
            empresa_id,
            nome_equipe,
            SUM(CASE WHEN status_reserva = 'Confirmado' THEN 1 ELSE 0 END) AS reservas_confirmadas,
            SUM(CASE WHEN status_reserva = 'Bloqueado' THEN 1 ELSE 0 END) AS reservas_bloqueadas,
            SUM(CASE WHEN status_reserva = 'Liberado' THEN 1 ELSE 0 END) AS reservas_liberadas
        FROM agenda_equipe
        GROUP BY ano_mes, empresa_id, nome_equipe
        """,
        conn,
    )
    mapa_reservas = {
        (row["ano_mes"], int(row["empresa_id"]), row["nome_equipe"]): (
            int(row["reservas_confirmadas"]),
            int(row["reservas_bloqueadas"]),
            int(row["reservas_liberadas"]),
        )
        for _, row in df_reservas.iterrows()
    }
    empresas_rows = conn.execute("SELECT id, nome FROM empresas ORDER BY id").fetchall()
    linhas_agenda = []
    for ano_mes, qtd_fds in sorted(fds_por_mes.items()):
        for emp in empresas_rows:
            for equipe in ("Equipe A", "Equipe B"):
                conf, bloq, lib = mapa_reservas.get((ano_mes, int(emp["id"]), equipe), (0, 0, 0))
                taxa = round((conf / qtd_fds * 100.0) if qtd_fds else 0.0, 2)
                linhas_agenda.append(
                    {
                        "ano_mes": ano_mes,
                        "empresa": emp["nome"],
                        "nome_equipe": equipe,
                        "capacidade_fds_mes": qtd_fds,
                        "reservas_confirmadas": conf,
                        "reservas_bloqueadas": bloq,
                        "reservas_liberadas": lib,
                        "vagas_livres": qtd_fds - conf,
                        "taxa_ocupacao_pct": taxa,
                    }
                )
    df_agenda = pd.DataFrame(linhas_agenda)

    df_financeiro = pd.read_sql_query(
        """
        SELECT
            substr(mf.data_vencimento, 1, 7) AS ano_mes,
            e.nome AS empresa,
            ROUND(SUM(CASE WHEN mf.tipo = 'Receita' AND mf.status_pagamento != 'Cancelado'
                THEN mf.valor ELSE 0 END), 2) AS receita_total,
            ROUND(SUM(CASE WHEN mf.tipo = 'Receita' AND mf.status_pagamento = 'Pago'
                THEN mf.valor ELSE 0 END), 2) AS receita_paga,
            ROUND(SUM(CASE WHEN mf.tipo = 'Receita' AND mf.status_pagamento = 'Previsto'
                THEN mf.valor ELSE 0 END), 2) AS receita_prevista,
            ROUND(SUM(CASE WHEN mf.tipo = 'Receita' AND mf.status_pagamento = 'Atrasado'
                THEN mf.valor ELSE 0 END), 2) AS receita_atrasada,
            ROUND(SUM(CASE WHEN mf.tipo = 'Custo' AND mf.status_pagamento != 'Cancelado'
                THEN mf.valor ELSE 0 END), 2) AS custo_total,
            ROUND(SUM(CASE WHEN mf.tipo = 'Custo' AND mf.status_pagamento = 'Pago'
                THEN mf.valor ELSE 0 END), 2) AS custo_pago,
            ROUND(SUM(CASE WHEN mf.status_pagamento = 'Cancelado'
                THEN mf.valor ELSE 0 END), 2) AS valor_cancelado
        FROM movimentacoes_financeiras mf
        JOIN eventos_contratos ec ON ec.id = mf.evento_id
        JOIN empresas e ON e.id = ec.empresa_id
        GROUP BY ano_mes, e.nome
        ORDER BY ano_mes, e.nome
        """,
        conn,
    )
    df_financeiro["margem_liquida_valor"] = (
        df_financeiro["receita_total"] - df_financeiro["custo_total"]
    ).round(2)
    df_financeiro["margem_liquida_pct"] = (
        (
            df_financeiro["margem_liquida_valor"]
            / df_financeiro["receita_total"].where(df_financeiro["receita_total"] > 0, pd.NA)
            * 100.0
        )
        .fillna(0.0)
        .round(2)
    )
    vencido_mes = df_financeiro["receita_paga"] + df_financeiro["receita_atrasada"]
    df_financeiro["inadimplencia_pct"] = (
        (df_financeiro["receita_atrasada"] / vencido_mes.where(vencido_mes > 0, pd.NA) * 100.0)
        .fillna(0.0)
        .round(2)
    )

    return {
        "vw_funil_comercial": df_funil,
        "vw_contratos_cross_sell": df_contratos,
        "vw_ocupacao_agenda": df_agenda,
        "vw_fluxo_financeiro": df_financeiro,
    }


def _formatar_aba_excel(ws: Any) -> None:
    """Aplica formatação executiva limpa em uma aba do openpyxl."""
    fill_header = PatternFill(start_color="1B365D", end_color="1B365D", fill_type="solid")
    font_header = Font(color="FFFFFF", bold=True, size=10)
    align_header = Alignment(horizontal="center", vertical="center", wrap_text=True)

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    ws.row_dimensions[1].height = 24

    headers = [str(cell.value or "") for cell in ws[1]]
    for col_idx, cell in enumerate(ws[1], start=1):
        cell.fill = fill_header
        cell.font = font_header
        cell.alignment = align_header
        header_lower = headers[col_idx - 1].lower()

        # Formatação numérica por convenção de nome da coluna
        num_fmt = None
        if any(
            k in header_lower
            for k in (
                "valor",
                "receita",
                "custo",
                "ticket",
                "margem_estimada_valor",
                "margem_liquida_valor",
            )
        ):
            num_fmt = "R$ #,##0.00"
        elif header_lower.endswith("_pct"):
            num_fmt = '0.00"%"'

        if num_fmt:
            for row_idx in range(2, ws.max_row + 1):
                c = ws.cell(row=row_idx, column=col_idx)
                if isinstance(c.value, (int, float)):
                    c.number_format = num_fmt

        # Largura automática limitada para boa leitura
        max_len = len(headers[col_idx - 1])
        for row_idx in range(2, min(ws.max_row + 1, 200)):
            val = ws.cell(row=row_idx, column=col_idx).value
            if val is not None:
                max_len = max(max_len, len(str(val)))
        ws.column_dimensions[get_column_letter(col_idx)].width = min(max(max_len + 3, 12), 34)


def _montar_df_resumo_kpis(kpis: dict[str, Any]) -> pd.DataFrame:
    linhas = [
        {
            "KPI": "1. Taxa de Conversão do Funil (%)",
            "Valor": kpis["taxa_conversao_funil_pct"],
            "Unidade": "%",
        },
        {
            "KPI": "2a. Receita Bruta (Não Cancelada)",
            "Valor": kpis["receita_bruta"],
            "Unidade": "R$",
        },
        {
            "KPI": "2b. Custos Totais (Não Cancelados)",
            "Valor": kpis["custos_totais"],
            "Unidade": "R$",
        },
        {"KPI": "2c. Margem Líquida (R$)", "Valor": kpis["margem_liquida_valor"], "Unidade": "R$"},
        {"KPI": "2d. Margem Líquida (%)", "Valor": kpis["margem_liquida_pct"], "Unidade": "%"},
        {
            "KPI": "3. Ticket Médio por Contrato Válido",
            "Valor": kpis["ticket_medio_contrato"],
            "Unidade": "R$",
        },
        {
            "KPI": "4. Taxa de Cross-Sell Foto + Música (%)",
            "Valor": kpis["taxa_cross_sell_pct"],
            "Unidade": "%",
        },
        {"KPI": "5. Ocupação da Agenda (%)", "Valor": kpis["ocupacao_agenda_pct"], "Unidade": "%"},
        {
            "KPI": "6. Tempo Médio de 1ª Resposta (min)",
            "Valor": kpis["tempo_medio_primeira_resposta_min"],
            "Unidade": "min",
        },
        {
            "KPI": "7. Inadimplência sobre Vencidos (%)",
            "Valor": kpis["inadimplencia_pct"],
            "Unidade": "%",
        },
    ]
    for canal in kpis["desempenho_por_canal"]:
        linhas.append(
            {
                "KPI": f"8. Canal {canal['canal_origem']} — Receita Líquida",
                "Valor": canal["receita_liquida"],
                "Unidade": f"R$ (conv. {canal['taxa_conversao_pct']:.2f}%)",
            }
        )
    return pd.DataFrame(linhas)


def exportar_views_bi(
    db_path: Path | str = DEFAULT_DB_PATH,
    output_dir: Path | str = DEFAULT_BI_DIR,
) -> dict[str, Path]:
    """Exporta as 4 views em CSV (utf-8-sig) e 1 workbook Excel formatado."""
    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    with conectar(db_path) as conn:
        kpis = calcular_kpis_consolidados(conn)
        views = _construir_dataframes(conn)

    arquivos: dict[str, Path] = {}
    for nome_view, df in views.items():
        csv_path = out_path / f"{nome_view}.csv"
        df.to_csv(csv_path, index=False, encoding="utf-8-sig")
        arquivos[nome_view] = csv_path

    xlsx_path = out_path / "eventos_ops_bi.xlsx"
    df_resumo = _montar_df_resumo_kpis(kpis)
    abas = [
        ("Resumo_KPIs", df_resumo),
        ("Funil_Comercial", views["vw_funil_comercial"]),
        ("Contratos_CrossSell", views["vw_contratos_cross_sell"]),
        ("Ocupacao_Agenda", views["vw_ocupacao_agenda"]),
        ("Fluxo_Financeiro", views["vw_fluxo_financeiro"]),
    ]
    with pd.ExcelWriter(xlsx_path, engine="openpyxl") as writer:
        for nome_aba, df in abas:
            df.to_excel(writer, sheet_name=nome_aba, index=False)
            _formatar_aba_excel(writer.sheets[nome_aba])

    arquivos["eventos_ops_bi_xlsx"] = xlsx_path
    return arquivos


def main() -> None:
    arquivos = exportar_views_bi()
    with conectar(DEFAULT_DB_PATH) as conn:
        kpis = calcular_kpis_consolidados(conn)

    print(f"Arquivos BI exportados em: {DEFAULT_BI_DIR}")
    for chave, caminho in arquivos.items():
        print(f"  - {chave}: {caminho.name}")

    print("\nResumo dos 8 KPIs Consolidados (2026):")
    print(f"  1. Taxa de Conversão do Funil: {kpis['taxa_conversao_funil_pct']:.2f}%")
    print(
        f"  2. Receita Bruta: R$ {kpis['receita_bruta']:,.2f} | "
        f"Custos: R$ {kpis['custos_totais']:,.2f} | "
        f"Margem Líquida: R$ {kpis['margem_liquida_valor']:,.2f} "
        f"({kpis['margem_liquida_pct']:.2f}%)"
    )
    print(
        f"  3. Ticket Médio: R$ {kpis['ticket_medio_contrato']:,.2f} "
        f"({kpis['qtd_contratos_validos']} contratos válidos)"
    )
    print(
        f"  4. Cross-Sell Foto + Música: {kpis['taxa_cross_sell_pct']:.2f}% "
        f"({kpis['clientes_cross_sell']}/{kpis['total_clientes_ativos']} clientes)"
    )
    print(
        f"  5. Ocupação da Agenda: {kpis['ocupacao_agenda_pct']:.2f}% "
        f"({kpis['reservas_confirmadas']}/{kpis['capacidade_total_agenda']} slots FDS)"
    )
    print(f"  6. Tempo Médio 1ª Resposta: {kpis['tempo_medio_primeira_resposta_min']:.1f} min")
    print(
        f"  7. Inadimplência sobre Vencidos: {kpis['inadimplencia_pct']:.2f}% "
        f"(R$ {kpis['recebiveis_atrasados']:,.2f} / R$ {kpis['recebiveis_vencidos_ate_ref']:,.2f})"
    )
    print("  8. Desempenho por Canal:")
    for c in kpis["desempenho_por_canal"]:
        print(
            f"     - {c['canal_origem']}: {c['total_leads']} leads, "
            f"{c['leads_ganhos']} ganhos ({c['taxa_conversao_pct']:.2f}%), "
            f"R$ {c['receita_liquida']:,.2f}"
        )


if __name__ == "__main__":
    main()
