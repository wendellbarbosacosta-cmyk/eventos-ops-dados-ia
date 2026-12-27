"""Testes automatizados da Fase 4 (Painel HTML Plotly e gráficos PNG 300 DPI)."""

from __future__ import annotations

from pathlib import Path

from PIL import Image

from src.bi.gerar_painel import (
    _fmt_brl,
    _fmt_num,
    _fmt_pct,
    gerar_graficos_portfolio,
    gerar_painel_html,
)
from src.db.database import conectar
from src.db.seed_dados import SEED, popular_banco
from src.etl.exportar_bi import calcular_kpis_consolidados


def test_gerar_painel_html_contem_oito_kpis_exatos(tmp_path: Path) -> None:
    db = tmp_path / "painel.db"
    popular_banco(db, seed=SEED)
    out_html = tmp_path / "painel_eventos_executivo.html"

    caminho = gerar_painel_html(db_path=db, output_html=out_html)
    assert caminho.exists()
    assert caminho.stat().st_size > 10_000

    conteudo = caminho.read_text(encoding="utf-8")
    with conectar(db) as conn:
        k = calcular_kpis_consolidados(conn)

    assert _fmt_pct(k["taxa_conversao_funil_pct"]) in conteudo
    assert _fmt_brl(k["receita_bruta"]) in conteudo
    assert _fmt_pct(k["margem_liquida_pct"]) in conteudo
    assert _fmt_brl(k["ticket_medio_contrato"]) in conteudo
    assert _fmt_pct(k["taxa_cross_sell_pct"]) in conteudo
    assert _fmt_pct(k["ocupacao_agenda_pct"]) in conteudo
    assert f"{_fmt_num(k['tempo_medio_primeira_resposta_min'], 1)} min" in conteudo
    assert _fmt_pct(k["inadimplencia_pct"]) in conteudo
    assert "Estúdio Lumina" in conteudo
    assert "Harmonia Viva" in conteudo


def test_gerar_graficos_portfolio_300_dpi(tmp_path: Path) -> None:
    db = tmp_path / "graficos.db"
    popular_banco(db, seed=SEED)
    out_dir = tmp_path / "graficos"

    arquivos = gerar_graficos_portfolio(db_path=db, output_dir=out_dir)
    assert set(arquivos.keys()) == {
        "receita_margem_mensal",
        "desempenho_canais_conversao",
        "ocupacao_agenda_heatmap",
        "comparativo_empresas_cross_sell",
    }

    for caminho in arquivos.values():
        assert caminho.exists()
        assert caminho.stat().st_size > 50_000
        with Image.open(caminho) as img:
            largura, altura = img.size
            assert largura >= 2000, f"{caminho.name}: largura baixa ({largura})"
            assert altura >= 1000, f"{caminho.name}: altura baixa ({altura})"
            dpi = img.info.get("dpi", (0, 0))
            assert dpi[0] >= 299, f"{caminho.name}: DPI abaixo de 300 ({dpi})"


def test_capa_portfolio_dimensoes_exatas() -> None:
    capa_path = Path(__file__).resolve().parents[1] / "outputs" / "capa_eventos_ops_1280x769.png"
    assert capa_path.exists(), f"Capa ausente: {capa_path}"
    assert capa_path.stat().st_size > 50_000
    with Image.open(capa_path) as img:
        assert img.size == (1280, 769), f"Dimensão inesperada da capa: {img.size}"
