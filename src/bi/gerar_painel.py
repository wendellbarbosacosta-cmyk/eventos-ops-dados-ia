"""Gera o Painel Executivo HTML (Plotly) e 4 gráficos executivos PNG (300 DPI).

Consome diretamente o banco SQLite usando as mesmas funções determinísticas
de `src.etl.exportar_bi` e `src.mcp_server.tools` para reconciliação 100%.
"""

from __future__ import annotations

import html
from datetime import date
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from src.db.database import DEFAULT_DB_PATH, PROJECT_ROOT, conectar
from src.etl.exportar_bi import _contar_dias_fim_de_semana_por_mes, calcular_kpis_consolidados
from src.mcp_server.schemas import ConsultarKpisInput
from src.mcp_server.tools import consultar_kpis_empresas

DEFAULT_OUTPUTS_DIR = PROJECT_ROOT / "outputs"
DEFAULT_HTML_PATH = DEFAULT_OUTPUTS_DIR / "painel_eventos_executivo.html"
DEFAULT_CHARTS_DIR = DEFAULT_OUTPUTS_DIR / "graficos"

# Paleta executiva unificada
COR_BG = "#F8FAFC"
COR_CARD = "#FFFFFF"
COR_BORDA = "#E2E8F0"
COR_TEXTO = "#0F172A"
COR_MUTED = "#475569"
COR_LUMINA = "#2563EB"  # Estúdio Lumina (Foto/Vídeo)
COR_HARMONIA = "#0D9488"  # Harmonia Viva (Música ao Vivo)
COR_MARGEM = "#D97706"  # Destaque / Margem
COR_ALERTA = "#E11D48"  # Alerta / Inadimplência / Custos
COR_PREVISTO = "#64748B"  # A vencer / Neutro

MESES_ABREV = {
    "01": "Jan",
    "02": "Fev",
    "03": "Mar",
    "04": "Abr",
    "05": "Mai",
    "06": "Jun",
    "07": "Jul",
    "08": "Ago",
    "09": "Set",
    "10": "Out",
    "11": "Nov",
    "12": "Dez",
}
MESES_PICO = {"05", "09", "10", "11"}


def _fmt_brl(valor: float) -> str:
    return f"R$ {valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _fmt_pct(valor: float, casas: int = 2) -> str:
    return f"{valor:.{casas}f}%".replace(".", ",")


def _fmt_num(valor: float, casas: int = 1) -> str:
    return f"{valor:.{casas}f}".replace(".", ",")


def _fmt_canal(canal: str) -> str:
    return "Indicação" if canal == "Indicacao" else canal


def _label_mes(ano_mes: str) -> str:
    return MESES_ABREV.get(ano_mes.split("-")[-1], ano_mes)


def _carregar_dados_painel(db_path: Path | str) -> dict[str, Any]:
    """Carrega KPIs consolidados, comparativo e séries analíticas do SQLite."""
    with conectar(db_path) as conn:
        kpis = calcular_kpis_consolidados(conn)

        df_mensal = pd.read_sql_query(
            """
            SELECT
                substr(data_vencimento, 1, 7) AS ano_mes,
                ROUND(SUM(CASE WHEN tipo = 'Receita' AND status_pagamento != 'Cancelado'
                    THEN valor ELSE 0 END), 2) AS receita_bruta,
                ROUND(SUM(CASE WHEN tipo = 'Custo' AND status_pagamento != 'Cancelado'
                    THEN valor ELSE 0 END), 2) AS custos_totais
            FROM movimentacoes_financeiras
            GROUP BY ano_mes
            ORDER BY ano_mes
            """,
            conn,
        )

        df_status_rec = pd.read_sql_query(
            """
            SELECT
                status_pagamento,
                ROUND(SUM(valor), 2) AS total
            FROM movimentacoes_financeiras
            WHERE tipo = 'Receita' AND status_pagamento != 'Cancelado'
            GROUP BY status_pagamento
            ORDER BY total DESC
            """,
            conn,
        )

        df_resposta = pd.read_sql_query(
            """
            SELECT
                CASE
                    WHEN tempo_primeira_resposta_min <= 20 THEN '≤ 20 min'
                    WHEN tempo_primeira_resposta_min <= 45 THEN '21–45 min'
                    WHEN tempo_primeira_resposta_min <= 90 THEN '46–90 min'
                    ELSE '> 90 min'
                END AS faixa_resposta,
                CASE
                    WHEN tempo_primeira_resposta_min <= 20 THEN 1
                    WHEN tempo_primeira_resposta_min <= 45 THEN 2
                    WHEN tempo_primeira_resposta_min <= 90 THEN 3
                    ELSE 4
                END AS ordem,
                COUNT(*) AS total_leads,
                SUM(CASE WHEN status = 'Ganho' THEN 1 ELSE 0 END) AS ganhos,
                SUM(CASE WHEN status IN ('Qualificado', 'Orcado', 'Ganho', 'Perdido')
                    THEN 1 ELSE 0 END) AS base_conv
            FROM leads
            GROUP BY faixa_resposta, ordem
            ORDER BY ordem
            """,
            conn,
        )

        df_reservas = pd.read_sql_query(
            """
            SELECT
                substr(data_reservada, 1, 7) AS ano_mes,
                empresa_id,
                nome_equipe,
                SUM(CASE WHEN status_reserva = 'Confirmado' THEN 1 ELSE 0 END) AS confirmadas
            FROM agenda_equipe
            GROUP BY ano_mes, empresa_id, nome_equipe
            """,
            conn,
        )

    mcp_res = consultar_kpis_empresas(
        ConsultarKpisInput(periodo_inicio=date(2026, 1, 1), periodo_fim=date(2026, 12, 31)),
        db_path=db_path,
    )

    df_mensal["margem_valor"] = (df_mensal["receita_bruta"] - df_mensal["custos_totais"]).round(2)
    df_mensal["margem_pct"] = (
        df_mensal["margem_valor"]
        / df_mensal["receita_bruta"].where(df_mensal["receita_bruta"] > 0, pd.NA)
        * 100.0
    ).fillna(0.0)
    df_mensal["mes_label"] = df_mensal["ano_mes"].map(_label_mes)

    df_resposta["taxa_conversao_pct"] = (
        df_resposta["ganhos"]
        / df_resposta["base_conv"].where(df_resposta["base_conv"] > 0, pd.NA)
        * 100.0
    ).fillna(0.0)

    # Matriz de ocupação (%) por equipe × mês (4 linhas × 12 meses)
    fds_por_mes = _contar_dias_fim_de_semana_por_mes(2026)
    meses_ordenados = sorted(fds_por_mes.keys())
    equipes_labels = [
        (1, "Equipe A", "Lumina — Eq. A"),
        (1, "Equipe B", "Lumina — Eq. B"),
        (2, "Equipe A", "Harmonia — Eq. A"),
        (2, "Equipe B", "Harmonia — Eq. B"),
    ]
    mapa_res = {
        (str(r["ano_mes"]), int(r["empresa_id"]), str(r["nome_equipe"])): int(r["confirmadas"])
        for _, r in df_reservas.iterrows()
    }
    matriz_ocup = np.zeros((len(equipes_labels), len(meses_ordenados)))
    for i, (emp_id, eq, _) in enumerate(equipes_labels):
        for j, mes in enumerate(meses_ordenados):
            cap = fds_por_mes[mes]
            matriz_ocup[i, j] = round(
                (mapa_res.get((mes, emp_id, eq), 0) / cap * 100.0) if cap else 0.0, 1
            )

    return {
        "kpis": kpis,
        "comparativo": [e.model_dump() for e in mcp_res.comparativo_empresas],
        "df_mensal": df_mensal,
        "df_status_rec": df_status_rec,
        "df_resposta": df_resposta,
        "meses_ordenados": meses_ordenados,
        "meses_labels": [_label_mes(m) for m in meses_ordenados],
        "equipes_nomes": [lbl for _, _, lbl in equipes_labels],
        "matriz_ocupacao": matriz_ocup,
    }


def _layout_base(titulo: str, altura: int = 380) -> dict[str, Any]:
    return {
        "title": {
            "text": f"<b>{titulo}</b>",
            "font": {"size": 15, "color": COR_TEXTO},
            "x": 0.02,
            "xanchor": "left",
        },
        "height": altura,
        "paper_bgcolor": COR_CARD,
        "plot_bgcolor": COR_CARD,
        "font": {"family": "Segoe UI, Inter, Arial, sans-serif", "color": COR_TEXTO, "size": 12},
        "margin": {"l": 56, "r": 36, "t": 82, "b": 48},
        "hovermode": "x unified",
        "legend": {
            "orientation": "h",
            "yanchor": "bottom",
            "y": 1.03,
            "xanchor": "right",
            "x": 1.0,
            "bgcolor": "rgba(255,255,255,0)",
        },
    }


def _gerar_figuras_plotly(dados: dict[str, Any]) -> list[str]:
    """Constrói os 6 gráficos interativos Plotly como fragmentos HTML."""
    df_m = dados["df_mensal"]
    kpis = dados["kpis"]
    comp = dados["comparativo"]
    df_resp = dados["df_resposta"]
    df_rec = dados["df_status_rec"]

    # 1. Evolução Mensal: Receita Bruta vs Custos e Margem Líquida
    fig1 = make_subplots(specs=[[{"secondary_y": True}]])
    fig1.add_trace(
        go.Bar(
            x=df_m["mes_label"],
            y=df_m["receita_bruta"],
            name="Receita Bruta",
            marker_color=COR_LUMINA,
            hovertemplate="R$ %{y:,.2f}<extra>Receita</extra>",
        ),
        secondary_y=False,
    )
    fig1.add_trace(
        go.Bar(
            x=df_m["mes_label"],
            y=df_m["custos_totais"],
            name="Custos Totais",
            marker_color="#94A3B8",
            hovertemplate="R$ %{y:,.2f}<extra>Custos</extra>",
        ),
        secondary_y=False,
    )
    fig1.add_trace(
        go.Scatter(
            x=df_m["mes_label"],
            y=df_m["margem_valor"],
            name="Margem Líquida (R$)",
            mode="lines+markers",
            line={"color": COR_MARGEM, "width": 2.5},
            marker={"size": 7},
            hovertemplate="R$ %{y:,.2f}<extra>Margem</extra>",
        ),
        secondary_y=True,
    )
    fig1.update_layout(**_layout_base("1. Receita Bruta, Custos e Margem Líquida Mensal"))
    fig1.update_layout(barmode="group")
    fig1.update_yaxes(title_text="R$ (Receita/Custos)", gridcolor="#E2E8F0", secondary_y=False)
    fig1.update_yaxes(title_text="Margem (R$)", showgrid=False, secondary_y=True)

    # 2. Comparativo por Empresa (Lumina vs Harmonia Viva)
    nomes_emp = [e["empresa_nome"] for e in comp]
    fig2 = go.Figure()
    fig2.add_trace(
        go.Bar(
            x=nomes_emp,
            y=[e["receita_bruta"] for e in comp],
            name="Receita Bruta",
            marker_color=[COR_LUMINA, COR_HARMONIA],
            text=[_fmt_brl(e["receita_bruta"]) for e in comp],
            textposition="outside",
        )
    )
    fig2.add_trace(
        go.Bar(
            x=nomes_emp,
            y=[e["custos_totais"] for e in comp],
            name="Custos Totais",
            marker_color="#94A3B8",
            text=[_fmt_brl(e["custos_totais"]) for e in comp],
            textposition="outside",
        )
    )
    fig2.update_layout(**_layout_base("2. Comparativo por Empresa (Receita vs. Custos)"))
    fig2.update_layout(barmode="group", hovermode="closest")
    fig2.update_yaxes(
        title_text="R$",
        gridcolor="#E2E8F0",
        range=[0, max(e["receita_bruta"] for e in comp) * 1.22],
    )

    # 3. Desempenho por Canal (Receita Líquida + Conversão %)
    canais = kpis["desempenho_por_canal"]
    nomes_canais = [_fmt_canal(str(c["canal_origem"])) for c in canais]
    fig3 = make_subplots(specs=[[{"secondary_y": True}]])
    fig3.add_trace(
        go.Bar(
            x=nomes_canais,
            y=[c["receita_liquida"] for c in canais],
            name="Receita Líquida (R$)",
            marker_color=COR_LUMINA,
            text=[f"R$ {c['receita_liquida'] / 1000.0:.1f}k".replace(".", ",") for c in canais],
            textposition="inside",
            insidetextanchor="start",
            textfont={"color": "white", "size": 11},
        ),
        secondary_y=False,
    )
    fig3.add_trace(
        go.Scatter(
            x=nomes_canais,
            y=[c["taxa_conversao_pct"] for c in canais],
            name="Conversão (%)",
            mode="lines+markers+text",
            line={"color": COR_MARGEM, "width": 2.5},
            marker={"size": 9},
            text=[_fmt_pct(c["taxa_conversao_pct"], 1) for c in canais],
            textposition="top center",
        ),
        secondary_y=True,
    )
    fig3.update_layout(**_layout_base("3. Receita Líquida e Conversão por Canal"))
    fig3.update_yaxes(
        title_text="Receita Líquida (R$)",
        gridcolor="#E2E8F0",
        range=[0, max(c["receita_liquida"] for c in canais) * 1.24],
        secondary_y=False,
    )
    fig3.update_yaxes(
        title_text="Conversão (%)",
        showgrid=False,
        range=[0, 108],
        secondary_y=True,
    )

    # 4. Heatmap de Ocupação da Agenda (%)
    z_mat = dados["matriz_ocupacao"]
    text_mat = [[f"{val:.0f}%" for val in linha] for linha in z_mat]
    fig4 = go.Figure(
        data=go.Heatmap(
            z=z_mat,
            x=dados["meses_labels"],
            y=dados["equipes_nomes"],
            colorscale=[[0.0, "#EFF6FF"], [0.5, "#60A5FA"], [1.0, "#1E3A8A"]],
            zmin=0,
            zmax=100,
            text=text_mat,
            texttemplate="%{text}",
            textfont={"size": 11},
            colorbar={"title": "Ocup. %"},
            hovertemplate="%{y} | %{x}: %{z:.1f}%<extra></extra>",
        )
    )
    fig4.update_layout(**_layout_base("4. Ocupação da Agenda por Equipe e Mês (%)"))
    fig4.update_layout(hovermode="closest", margin={"l": 120, "r": 24, "t": 68, "b": 44})

    # 5. Tempo de 1ª Resposta vs. Taxa de Conversão
    fig5 = make_subplots(specs=[[{"secondary_y": True}]])
    fig5.add_trace(
        go.Bar(
            x=df_resp["faixa_resposta"],
            y=df_resp["total_leads"],
            name="Total de Leads",
            marker_color="#CBD5E1",
        ),
        secondary_y=False,
    )
    fig5.add_trace(
        go.Scatter(
            x=df_resp["faixa_resposta"],
            y=df_resp["taxa_conversao_pct"].round(1),
            name="Conversão (%)",
            mode="lines+markers+text",
            line={"color": COR_HARMONIA, "width": 3},
            marker={"size": 9},
            text=[_fmt_pct(float(v), 1) for v in df_resp["taxa_conversao_pct"]],
            textposition="top center",
        ),
        secondary_y=True,
    )
    fig5.update_layout(**_layout_base("5. Tempo de 1ª Resposta vs. Conversão"))
    fig5.update_yaxes(title_text="Leads", gridcolor="#E2E8F0", secondary_y=False)
    fig5.update_yaxes(title_text="Conversão (%)", showgrid=False, range=[-8, 118], secondary_y=True)

    # 6. Saúde Financeira & Composição Cross-Sell (Donuts lado a lado)
    mapa_cor_rec = {"Pago": COR_HARMONIA, "Atrasado": COR_ALERTA, "Previsto": COR_PREVISTO}
    qtd_combo = kpis["clientes_cross_sell"]
    qtd_unico = max(0, kpis["total_clientes_ativos"] - qtd_combo)
    fig6 = make_subplots(
        rows=1,
        cols=2,
        specs=[[{"type": "domain"}, {"type": "domain"}]],
        subplot_titles=("Recebíveis (R$)", "Clientes Cross-Sell"),
    )
    fig6.add_trace(
        go.Pie(
            labels=df_rec["status_pagamento"],
            values=df_rec["total"],
            hole=0.58,
            marker={
                "colors": [mapa_cor_rec.get(str(s), "#94A3B8") for s in df_rec["status_pagamento"]]
            },
            textinfo="percent+label",
            name="Recebíveis",
        ),
        row=1,
        col=1,
    )
    fig6.add_trace(
        go.Pie(
            labels=["Foto + Música", "Empresa única"],
            values=[qtd_combo, qtd_unico],
            hole=0.58,
            marker={"colors": [COR_LUMINA, "#CBD5E1"]},
            textinfo="percent+label",
            name="Cross-Sell",
        ),
        row=1,
        col=2,
    )
    fig6.update_layout(**_layout_base("6. Saúde Financeira & Taxa de Cross-Sell"))
    fig6.update_layout(
        hovermode="closest", showlegend=False, margin={"l": 24, "r": 24, "t": 84, "b": 34}
    )

    figs = [fig1, fig2, fig3, fig4, fig5, fig6]
    return [
        fig.to_html(
            full_html=False,
            include_plotlyjs="cdn" if idx == 0 else False,
            config={"displayModeBar": False, "responsive": True},
        )
        for idx, fig in enumerate(figs)
    ]


def gerar_painel_html(
    db_path: Path | str = DEFAULT_DB_PATH,
    output_html: Path | str = DEFAULT_HTML_PATH,
) -> Path:
    """Gera o dashboard HTML interativo consolidado com os 8 KPIs e 6 gráficos Plotly."""
    dados = _carregar_dados_painel(db_path)
    k = dados["kpis"]
    comp = dados["comparativo"]
    melhor_canal = k["desempenho_por_canal"][0]
    fragmentos = _gerar_figuras_plotly(dados)

    cards = [
        (
            "1. Conversão do Funil",
            _fmt_pct(k["taxa_conversao_funil_pct"]),
            "Leads ganhos sobre qualificados+",
            COR_LUMINA,
        ),
        (
            "2. Receita Bruta & Margem",
            _fmt_brl(k["receita_bruta"]),
            f"Margem líquida: {_fmt_brl(k['margem_liquida_valor'])} "
            f"({_fmt_pct(k['margem_liquida_pct'])})",
            COR_HARMONIA,
        ),
        (
            "3. Ticket Médio",
            _fmt_brl(k["ticket_medio_contrato"]),
            f"{k['qtd_contratos_validos']} contratos válidos em 2026",
            COR_LUMINA,
        ),
        (
            "4. Cross-Sell Foto + Música",
            _fmt_pct(k["taxa_cross_sell_pct"]),
            f"{k['clientes_cross_sell']} de {k['total_clientes_ativos']} clientes ativos",
            COR_MARGEM,
        ),
        (
            "5. Ocupação da Agenda",
            _fmt_pct(k["ocupacao_agenda_pct"]),
            f"{k['reservas_confirmadas']} de {k['capacidade_total_agenda']} slots FDS",
            COR_LUMINA,
        ),
        (
            "6. Tempo Médio 1ª Resposta",
            f"{_fmt_num(k['tempo_medio_primeira_resposta_min'], 1)} min",
            "Média geral de todos os canais",
            COR_HARMONIA,
        ),
        (
            "7. Inadimplência (Vencidos)",
            _fmt_pct(k["inadimplencia_pct"]),
            f"Atrasado: {_fmt_brl(k['recebiveis_atrasados'])}",
            COR_ALERTA,
        ),
        (
            "8. Melhor Canal (Receita)",
            _fmt_canal(str(melhor_canal["canal_origem"])),
            f"{_fmt_brl(melhor_canal['receita_liquida'])} · "
            f"conv. {_fmt_pct(melhor_canal['taxa_conversao_pct'])}",
            COR_MARGEM,
        ),
    ]

    cards_html = "\n".join(
        f"""
        <div class="kpi-card" style="border-top: 4px solid {cor};">
          <div class="kpi-label">{html.escape(label)}</div>
          <div class="kpi-value">{html.escape(valor)}</div>
          <div class="kpi-sub">{html.escape(sub)}</div>
        </div>"""
        for label, valor, sub, cor in cards
    )

    comp_rows_html = "\n".join(
        f"""
        <tr>
          <td><strong>{html.escape(e["empresa_nome"])}</strong></td>
          <td>{e["total_leads"]}</td>
          <td>{e["qtd_contratos_validos"]}</td>
          <td>{html.escape(_fmt_brl(e["receita_bruta"]))}</td>
          <td>{html.escape(_fmt_brl(e["custos_totais"]))}</td>
          <td>{html.escape(_fmt_pct(e["margem_liquida_pct"]))}</td>
          <td>{html.escape(_fmt_brl(e["ticket_medio_contrato"]))}</td>
        </tr>"""
        for e in comp
    )

    charts_html = "\n".join(f'<div class="chart-card">{frag}</div>' for frag in fragmentos)

    documento = f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>EventosOps — Painel Central de Indicadores (2026)</title>
  <style>
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      padding: 28px 32px 48px;
      background: {COR_BG};
      color: {COR_TEXTO};
      font-family: "Segoe UI", Inter, -apple-system, BlinkMacSystemFont, Arial, sans-serif;
    }}
    .container {{ max-width: 1380px; margin: 0 auto; }}
    header {{
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      flex-wrap: wrap;
      gap: 12px;
      margin-bottom: 24px;
      padding-bottom: 18px;
      border-bottom: 1px solid {COR_BORDA};
    }}
    h1 {{ margin: 0; font-size: 26px; letter-spacing: -0.02em; color: {COR_TEXTO}; }}
    .subtitle {{ margin: 6px 0 0; color: {COR_MUTED}; font-size: 14px; }}
    .badge {{
      background: #E0F2FE;
      color: #0369A1;
      border: 1px solid #BAE6FD;
      padding: 6px 12px;
      border-radius: 999px;
      font-size: 12px;
      font-weight: 600;
    }}
    .kpi-grid {{
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      gap: 14px;
      margin-bottom: 22px;
    }}
    .kpi-card {{
      background: {COR_CARD};
      border: 1px solid {COR_BORDA};
      border-radius: 10px;
      padding: 16px 18px;
      box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
    }}
    .kpi-label {{ font-size: 12px; font-weight: 600; color: {COR_MUTED}; margin-bottom: 6px; }}
    .kpi-value {{ font-size: 23px; font-weight: 700; color: {COR_TEXTO}; margin-bottom: 4px; }}
    .kpi-sub {{ font-size: 12px; color: {COR_MUTED}; }}
    .charts-grid {{
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 16px;
      margin-bottom: 22px;
    }}
    .chart-card {{
      background: {COR_CARD};
      border: 1px solid {COR_BORDA};
      border-radius: 10px;
      padding: 10px 10px 6px;
      box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
      overflow: hidden;
    }}
    .table-card {{
      background: {COR_CARD};
      border: 1px solid {COR_BORDA};
      border-radius: 10px;
      padding: 18px 20px;
      box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
    }}
    .table-card h2 {{ margin: 0 0 12px; font-size: 16px; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
    th, td {{ text-align: left; padding: 10px 12px; border-bottom: 1px solid {COR_BORDA}; }}
    th {{ background: #F1F5F9; color: {COR_MUTED}; font-weight: 600; }}
    footer {{ margin-top: 20px; text-align: center; color: {COR_MUTED}; font-size: 12px; }}
    @media (max-width: 1100px) {{
      .kpi-grid {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
      .charts-grid {{ grid-template-columns: 1fr; }}
    }}
  </style>
</head>
<body>
  <div class="container">
    <header>
      <div>
        <h1>EventosOps — Painel Central de Indicadores (2026)</h1>
        <p class="subtitle">Estúdio Lumina (Foto/Vídeo) &amp; Harmonia Viva (Música ao Vivo)</p>
      </div>
      <span class="badge">Projeto autoral de portfólio · Dados sintéticos (seed=42)</span>
    </header>

    <section class="kpi-grid">
      {cards_html}
    </section>

    <section class="charts-grid">
      {charts_html}
    </section>

    <section class="table-card">
      <h2>Resumo Comparativo por Empresa (Reconciliado com MCP Tool)</h2>
      <table>
        <thead>
          <tr>
            <th>Empresa</th>
            <th>Leads</th>
            <th>Contratos Válidos</th>
            <th>Receita Bruta</th>
            <th>Custos Totais</th>
            <th>Margem Líquida (%)</th>
            <th>Ticket Médio</th>
          </tr>
        </thead>
        <tbody>
          {comp_rows_html}
        </tbody>
      </table>
    </section>

    <footer>
      EventosOps · Wendell Barbosa Costa (Tecnólogo em Ciência de Dados e IA — Instituto Infnet)
    </footer>
  </div>
</body>
</html>
"""
    out_path = Path(output_html)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(documento, encoding="utf-8")
    return out_path


def _estilizar_eixos_limpos(ax: Any) -> None:
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color("#CBD5E1")
    ax.spines["bottom"].set_color("#CBD5E1")
    ax.tick_params(colors=COR_MUTED, labelsize=9.5)


def gerar_graficos_portfolio(
    db_path: Path | str = DEFAULT_DB_PATH,
    output_dir: Path | str = DEFAULT_CHARTS_DIR,
) -> dict[str, Path]:
    """Gera os 4 gráficos executivos em PNG 300 DPI prontos para portfólio."""
    dados = _carregar_dados_painel(db_path)
    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)
    plt.rcParams["font.family"] = "DejaVu Sans"

    arquivos: dict[str, Path] = {}

    # 1. Receita, Custos e Margem Líquida Mensal
    df_m = dados["df_mensal"]
    x = np.arange(len(df_m))
    largura = 0.38
    fig, ax1 = plt.subplots(figsize=(11.5, 5.4), facecolor="white")
    for idx, ano_mes in enumerate(df_m["ano_mes"]):
        if str(ano_mes).split("-")[-1] in MESES_PICO:
            ax1.axvspan(idx - 0.48, idx + 0.48, color="#FEF3C7", alpha=0.45, zorder=0)

    b1 = ax1.bar(
        x - largura / 2,
        df_m["receita_bruta"] / 1000.0,
        largura,
        color=COR_LUMINA,
        label="Receita Bruta (R$ mil)",
        zorder=3,
    )
    ax1.bar(
        x + largura / 2,
        df_m["custos_totais"] / 1000.0,
        largura,
        color="#94A3B8",
        label="Custos Totais (R$ mil)",
        zorder=3,
    )
    ax1.set_xticks(x)
    ax1.set_xticklabels(df_m["mes_label"])
    ax1.set_ylabel("Valores (R$ mil)", color=COR_TEXTO, fontsize=10)
    ax1.set_ylim(0, max(df_m["receita_bruta"] / 1000.0) * 1.24)
    ax1.grid(axis="y", color="#E2E8F0", linestyle="--", linewidth=0.7, zorder=1)
    _estilizar_eixos_limpos(ax1)

    for barra in b1:
        val = barra.get_height()
        if val >= 20:
            ax1.text(
                barra.get_x() + barra.get_width() / 2,
                val * 0.88 if val >= 80 else val + 2.0,
                f"{val:.0f}k",
                ha="center",
                va="center" if val >= 80 else "bottom",
                fontsize=7.5,
                fontweight="bold" if val >= 80 else "normal",
                color="white" if val >= 80 else COR_TEXTO,
                zorder=5,
            )

    ax2 = ax1.twinx()
    ax2.plot(
        x,
        df_m["margem_valor"] / 1000.0,
        color=COR_MARGEM,
        marker="o",
        linewidth=2.4,
        markersize=6,
        label="Margem Líquida (R$ mil)",
        zorder=4,
    )
    ax2.axhline(0, color="#94A3B8", linewidth=0.9, linestyle=":")
    ax2.set_ylabel("Margem Líquida (R$ mil)", color=COR_MARGEM, fontsize=10)
    ax2.spines["top"].set_visible(False)
    ax2.spines["left"].set_visible(False)
    ax2.spines["right"].set_color("#CBD5E1")
    ax2.tick_params(axis="y", colors=COR_MARGEM, labelsize=9)

    handles1, labels1 = ax1.get_legend_handles_labels()
    handles2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(
        handles1 + handles2,
        labels1 + labels2,
        loc="upper center",
        bbox_to_anchor=(0.5, 1.11),
        ncol=3,
        frameon=False,
        fontsize=9.5,
    )
    fig.suptitle(
        "EventosOps 2026 — Receita Bruta, Custos e Margem Líquida Mensal",
        fontsize=13.5,
        fontweight="bold",
        color=COR_TEXTO,
        y=1.01,
    )
    fig.text(
        0.5,
        -0.02,
        "Faixas âmbar destacam os meses de pico sazonal de eventos (Mai, Set, Out e Nov).",
        ha="center",
        fontsize=8.8,
        color=COR_MUTED,
    )
    p1 = out_path / "01_receita_margem_mensal.png"
    fig.savefig(p1, dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    arquivos["receita_margem_mensal"] = p1

    # 2. Desempenho por Canal (Receita Líquida + Taxa de Conversão %)
    canais = list(reversed(dados["kpis"]["desempenho_por_canal"]))
    nomes_c = [_fmt_canal(str(c["canal_origem"])) for c in canais]
    recs_c = [c["receita_liquida"] / 1000.0 for c in canais]
    convs_c = [c["taxa_conversao_pct"] for c in canais]

    fig, (ax_l, ax_r) = plt.subplots(1, 2, figsize=(11.5, 4.8), facecolor="white")
    barras_l = ax_l.barh(nomes_c, recs_c, color=COR_LUMINA, height=0.58, zorder=3)
    ax_l.set_title("Receita Líquida por Canal (R$ mil)", fontsize=11, fontweight="bold", pad=10)
    ax_l.set_xlim(0, max(recs_c) * 1.32)
    ax_l.grid(axis="x", color="#E2E8F0", linestyle="--", linewidth=0.7, zorder=0)
    _estilizar_eixos_limpos(ax_l)
    for b in barras_l:
        v = b.get_width()
        ax_l.text(
            v + 6,
            b.get_y() + b.get_height() / 2,
            f"R$ {v:.1f}k".replace(".", ","),
            va="center",
            fontsize=9,
            fontweight="bold",
            color=COR_TEXTO,
        )

    barras_r = ax_r.barh(nomes_c, convs_c, color=COR_HARMONIA, height=0.58, zorder=3)
    ax_r.set_title("Taxa de Conversão do Funil (%)", fontsize=11, fontweight="bold", pad=10)
    ax_r.set_xlim(0, 92)
    ax_r.grid(axis="x", color="#E2E8F0", linestyle="--", linewidth=0.7, zorder=0)
    _estilizar_eixos_limpos(ax_r)
    for b in barras_r:
        v = b.get_width()
        ax_r.text(
            v + 1.8,
            b.get_y() + b.get_height() / 2,
            _fmt_pct(v, 1),
            va="center",
            fontsize=9,
            fontweight="bold",
            color=COR_TEXTO,
        )

    fig.suptitle(
        "EventosOps 2026 — Desempenho Comercial por Canal de Origem",
        fontsize=13.5,
        fontweight="bold",
        color=COR_TEXTO,
        y=1.02,
    )
    plt.tight_layout(w_pad=3.2)
    p2 = out_path / "02_desempenho_canais_conversao.png"
    fig.savefig(p2, dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    arquivos["desempenho_canais_conversao"] = p2

    # 3. Heatmap de Ocupação da Agenda (%)
    mat = dados["matriz_ocupacao"]
    fig, ax = plt.subplots(figsize=(11.8, 4.4), facecolor="white")
    im = ax.imshow(mat, cmap="Blues", vmin=0, vmax=100, aspect="auto")
    ax.set_xticks(np.arange(len(dados["meses_labels"])))
    ax.set_xticklabels(dados["meses_labels"], fontsize=9.5, color=COR_TEXTO)
    ax.set_yticks(np.arange(len(dados["equipes_nomes"])))
    ax.set_yticklabels(dados["equipes_nomes"], fontsize=10, color=COR_TEXTO, fontweight="bold")
    for i in range(mat.shape[0]):
        for j in range(mat.shape[1]):
            val = mat[i, j]
            cor_txt = "white" if val >= 55 else COR_TEXTO
            ax.text(
                j,
                i,
                f"{val:.0f}%",
                ha="center",
                va="center",
                color=cor_txt,
                fontsize=8.8,
                fontweight="bold" if val >= 75 else "normal",
            )
    cbar = fig.colorbar(im, ax=ax, pad=0.02, fraction=0.03)
    cbar.set_label("Ocupação (%)", fontsize=9.5, color=COR_MUTED)
    ax.set_title(
        "EventosOps 2026 — Ocupação da Agenda de Fins de Semana (%)",
        fontsize=13.5,
        fontweight="bold",
        color=COR_TEXTO,
        pad=14,
    )
    for spine in ax.spines.values():
        spine.set_visible(False)
    p3 = out_path / "03_ocupacao_agenda_heatmap.png"
    fig.savefig(p3, dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    arquivos["ocupacao_agenda_heatmap"] = p3

    # 4. Comparativo Empresas + Donut Cross-Sell & Callout Inadimplência
    comp = dados["comparativo"]
    k = dados["kpis"]
    fig, (ax_e, ax_d) = plt.subplots(
        1, 2, figsize=(11.5, 4.9), facecolor="white", gridspec_kw={"width_ratios": [1.25, 1.0]}
    )

    x_e = np.arange(len(comp))
    w_e = 0.34
    rec_e = [e["receita_bruta"] / 1000.0 for e in comp]
    cus_e = [e["custos_totais"] / 1000.0 for e in comp]
    be1 = ax_e.bar(
        x_e - w_e / 2,
        rec_e,
        w_e,
        color=[COR_LUMINA, COR_HARMONIA],
        label="Receita Bruta",
        zorder=3,
    )
    be2 = ax_e.bar(
        x_e + w_e / 2,
        cus_e,
        w_e,
        color="#94A3B8",
        label="Custos Totais",
        zorder=3,
    )
    ax_e.set_xticks(x_e)
    ax_e.set_xticklabels(
        [f"{e['empresa_nome']}\n(margem {_fmt_pct(e['margem_liquida_pct'], 1)})" for e in comp],
        fontsize=9.5,
        fontweight="bold",
    )
    ax_e.set_ylabel("R$ mil", fontsize=10)
    ax_e.set_ylim(0, max(rec_e) * 1.28)
    ax_e.grid(axis="y", color="#E2E8F0", linestyle="--", linewidth=0.7, zorder=0)
    ax_e.legend(loc="upper center", frameon=False, ncol=2, fontsize=9)
    ax_e.set_title("Receita vs. Custos por Empresa", fontsize=11, fontweight="bold", pad=10)
    _estilizar_eixos_limpos(ax_e)
    for b in list(be1) + list(be2):
        v = b.get_height()
        ax_e.text(
            b.get_x() + b.get_width() / 2,
            v + 8,
            f"R$ {v:.0f}k",
            ha="center",
            fontsize=8.5,
            fontweight="bold",
            color=COR_TEXTO,
        )

    qtd_combo = k["clientes_cross_sell"]
    qtd_unico = max(0, k["total_clientes_ativos"] - qtd_combo)
    wedges, _ = ax_d.pie(
        [qtd_combo, qtd_unico],
        colors=[COR_LUMINA, "#E2E8F0"],
        startangle=90,
        wedgeprops={"width": 0.36, "edgecolor": "white", "linewidth": 2},
    )
    ax_d.text(
        0,
        0.06,
        _fmt_pct(k["taxa_cross_sell_pct"], 1),
        ha="center",
        va="center",
        fontsize=20,
        fontweight="bold",
        color=COR_TEXTO,
    )
    ax_d.text(
        0,
        -0.16,
        f"{qtd_combo}/{k['total_clientes_ativos']} clientes",
        ha="center",
        va="center",
        fontsize=9,
        color=COR_MUTED,
    )
    ax_d.legend(
        wedges,
        ["Foto + Música (Cross-Sell)", "Empresa única"],
        loc="lower center",
        bbox_to_anchor=(0.5, -0.13),
        frameon=False,
        fontsize=9,
    )
    ax_d.set_title("Taxa de Cross-Sell Foto + Música", fontsize=11, fontweight="bold", pad=10)

    fig.suptitle(
        "EventosOps 2026 — Comparativo de Empresas & Sinergia Cross-Sell",
        fontsize=13.5,
        fontweight="bold",
        color=COR_TEXTO,
        y=1.02,
    )
    fig.text(
        0.5,
        -0.03,
        f"Inadimplência consolidada sobre recebíveis vencidos: {_fmt_pct(k['inadimplencia_pct'])} "
        f"({_fmt_brl(k['recebiveis_atrasados'])})  |  Ticket médio geral: "
        f"{_fmt_brl(k['ticket_medio_contrato'])}",
        ha="center",
        fontsize=9,
        color=COR_ALERTA,
        fontweight="bold",
        parse_math=False,
    )
    plt.tight_layout(w_pad=2.5)
    p4 = out_path / "04_comparativo_empresas_cross_sell.png"
    fig.savefig(p4, dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    arquivos["comparativo_empresas_cross_sell"] = p4

    return arquivos


def main() -> None:
    html_path = gerar_painel_html()
    graficos = gerar_graficos_portfolio()
    print(f"Painel HTML gerado em: {html_path}")
    print(f"Gráficos 300 DPI gerados em: {DEFAULT_CHARTS_DIR}")
    for nome, caminho in graficos.items():
        print(f"  - {nome}: {caminho.name}")


if __name__ == "__main__":
    main()
