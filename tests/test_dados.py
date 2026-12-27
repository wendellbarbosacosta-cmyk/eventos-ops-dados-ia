"""Suíte de testes automatizados da Fase 2 (schema, seed determinístico e exportação BI)."""

from __future__ import annotations

import math
import sqlite3
from pathlib import Path

import openpyxl
import pandas as pd
import pytest

from src.db.database import (
    calcular_valor_liquido,
    conectar,
    inicializar_banco,
    normalizar_email,
    normalizar_telefone,
)
from src.db.seed_dados import SEED, popular_banco
from src.etl.exportar_bi import calcular_kpis_consolidados, exportar_views_bi


def _inserir_base_minima(conn: sqlite3.Connection) -> tuple[int, int, int]:
    """Insere 1 empresa, 1 cliente, 1 lead e retorna os IDs."""
    cur_emp = conn.execute(
        """
        INSERT INTO empresas (nome, segmento, margem_alvo_pct, capacidade_eventos_dia)
        VALUES ('Estúdio Lumina', 'Foto/Vídeo', 42.0, 2)
        """
    )
    emp_id = int(cur_emp.lastrowid)
    cur_cli = conn.execute(
        """
        INSERT INTO clientes (
            nome_completo, telefone_normalizado, email_normalizado, cidade, criado_em
        )
        VALUES (
            'Ana Silva', '5561999990001', 'ana@exemplo.com.br',
            'Brasília', '2026-01-10T10:00:00'
        )
        """
    )
    cli_id = int(cur_cli.lastrowid)
    cur_lead = conn.execute(
        """
        INSERT INTO leads (
            cliente_id, empresa_id, canal_origem, tipo_evento,
            data_prevista_evento, status, motivo_perda, tempo_primeira_resposta_min, criado_em
        ) VALUES (
            ?, ?, 'Instagram', 'Casamento', '2026-05-16',
            'Ganho', NULL, 15, '2026-01-10T10:00:00'
        )
        """,
        (cli_id, emp_id),
    )
    return emp_id, cli_id, int(cur_lead.lastrowid)


# ---------------------------------------------------------------------------
# F2.1 — Testes de utilitários, schema e constraints
# ---------------------------------------------------------------------------


def test_normalizacao_telefone_e_email() -> None:
    assert normalizar_telefone("(61) 99688-5215") == "5561996885215"
    assert normalizar_telefone("+55 11 98888-7777") == "5511988887777"
    assert normalizar_email("  Cliente@Exemplo.COM.BR ") == "cliente@exemplo.com.br"
    with pytest.raises(ValueError):
        normalizar_telefone("12345")
    with pytest.raises(ValueError):
        normalizar_email("sem-arroba.com")


def test_calcular_valor_liquido() -> None:
    assert calcular_valor_liquido(10000.0, 10.0) == 9000.0
    assert calcular_valor_liquido(7900.0, 5.5) == 7465.5
    with pytest.raises(ValueError):
        calcular_valor_liquido(-100.0, 5.0)
    with pytest.raises(ValueError):
        calcular_valor_liquido(5000.0, 30.0)


def test_schema_cria_seis_tabelas(tmp_path: Path) -> None:
    db = inicializar_banco(tmp_path / "schema.db")
    with conectar(db) as conn:
        tabelas = {
            row["name"]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
        }
    assert tabelas == {
        "empresas",
        "clientes",
        "leads",
        "eventos_contratos",
        "agenda_equipe",
        "movimentacoes_financeiras",
    }


def test_rejeita_telefone_duplicado(tmp_path: Path) -> None:
    db = inicializar_banco(tmp_path / "dup_tel.db")
    with conectar(db) as conn:
        _inserir_base_minima(conn)
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                """
                INSERT INTO clientes (
                    nome_completo, telefone_normalizado, email_normalizado, cidade, criado_em
                )
                VALUES (
                    'Outro Nome', '5561999990001', 'outro@exemplo.com.br',
                    'Goiânia', '2026-01-11T10:00:00'
                )
                """
            )


def test_rejeita_choque_de_agenda_mas_permite_outra_equipe_ou_liberado(tmp_path: Path) -> None:
    db = inicializar_banco(tmp_path / "agenda.db")
    with conectar(db) as conn:
        emp_id, cli_id, lead_id = _inserir_base_minima(conn)
        cur_ev = conn.execute(
            """
            INSERT INTO eventos_contratos (
                lead_id, cliente_id, empresa_id, pacote, data_evento,
                valor_bruto, desconto_pct, valor_liquido, custo_direto_estimado,
                status_contrato, eh_cross_sell, fechado_em
            ) VALUES (
                ?, ?, ?, 'Completo', '2026-05-16', 8000.0, 5.0,
                7600.0, 4000.0, 'Confirmado', 0, '2026-01-12T10:00:00'
            )
            """,
            (lead_id, cli_id, emp_id),
        )
        ev_id = int(cur_ev.lastrowid)

        conn.execute(
            """
            INSERT INTO agenda_equipe (
                empresa_id, evento_id, nome_equipe, data_reservada, status_reserva
            )
            VALUES (?, ?, 'Equipe A', '2026-05-16', 'Confirmado')
            """,
            (emp_id, ev_id),
        )
        # Mesmo dia + mesma empresa + mesma equipe + Confirmado -> deve falhar
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                """
                INSERT INTO agenda_equipe (
                    empresa_id, evento_id, nome_equipe, data_reservada, status_reserva
                )
                VALUES (?, ?, 'Equipe A', '2026-05-16', 'Confirmado')
                """,
                (emp_id, ev_id),
            )
        # Outra equipe ou status Liberado -> permitido
        conn.execute(
            """
            INSERT INTO agenda_equipe (
                empresa_id, evento_id, nome_equipe, data_reservada, status_reserva
            )
            VALUES (?, ?, 'Equipe B', '2026-05-16', 'Confirmado')
            """,
            (emp_id, ev_id),
        )
        conn.execute(
            """
            INSERT INTO agenda_equipe (
                empresa_id, evento_id, nome_equipe, data_reservada, status_reserva
            )
            VALUES (?, ?, 'Equipe A', '2026-05-16', 'Liberado')
            """,
            (emp_id, ev_id),
        )


def test_rejeita_regras_financeiras_e_valor_liquido_invalido(tmp_path: Path) -> None:
    db = inicializar_banco(tmp_path / "checks.db")
    with conectar(db) as conn:
        emp_id, cli_id, lead_id = _inserir_base_minima(conn)

        # Valor líquido divergente da fórmula
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                """
                INSERT INTO eventos_contratos (
                    lead_id, cliente_id, empresa_id, pacote, data_evento,
                    valor_bruto, desconto_pct, valor_liquido, custo_direto_estimado,
                    status_contrato, eh_cross_sell, fechado_em
                ) VALUES (
                    ?, ?, ?, 'Completo', '2026-05-16', 8000.0, 10.0,
                    7900.0, 4000.0, 'Confirmado', 0, '2026-01-12T10:00:00'
                )
                """,
                (lead_id, cli_id, emp_id),
            )

        cur_ev = conn.execute(
            """
            INSERT INTO eventos_contratos (
                lead_id, cliente_id, empresa_id, pacote, data_evento,
                valor_bruto, desconto_pct, valor_liquido, custo_direto_estimado,
                status_contrato, eh_cross_sell, fechado_em
            ) VALUES (
                ?, ?, ?, 'Completo', '2026-05-16', 8000.0, 10.0,
                7200.0, 4000.0, 'Confirmado', 0, '2026-01-12T10:00:00'
            )
            """,
            (lead_id, cli_id, emp_id),
        )
        ev_id = int(cur_ev.lastrowid)

        # Pago sem data_pagamento -> falha
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                """
                INSERT INTO movimentacoes_financeiras (
                    evento_id, tipo, categoria, valor,
                    data_vencimento, data_pagamento, status_pagamento
                ) VALUES (?, 'Receita', 'Sinal', 2000.0, '2026-02-01', NULL, 'Pago')
                """,
                (ev_id,),
            )

        # Previsto com data_pagamento preenchida -> falha
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                """
                INSERT INTO movimentacoes_financeiras (
                    evento_id, tipo, categoria, valor,
                    data_vencimento, data_pagamento, status_pagamento
                ) VALUES (?, 'Receita', 'Parcela', 5200.0, '2026-05-01', '2026-04-30', 'Previsto')
                """,
                (ev_id,),
            )

        # FK inexistente -> falha
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                """
                INSERT INTO movimentacoes_financeiras (
                    evento_id, tipo, categoria, valor,
                    data_vencimento, data_pagamento, status_pagamento
                ) VALUES (9999, 'Receita', 'Sinal', 1000.0, '2026-02-01', NULL, 'Previsto')
                """
            )


# ---------------------------------------------------------------------------
# F2.2 — Testes de determinismo, integridade e realismo do seed
# ---------------------------------------------------------------------------


def test_seed_eh_deterministico(tmp_path: Path) -> None:
    db1 = tmp_path / "seed1.db"
    db2 = tmp_path / "seed2.db"
    c1 = popular_banco(db1, seed=SEED)
    c2 = popular_banco(db2, seed=SEED)
    assert c1 == c2

    with conectar(db1) as conn1, conectar(db2) as conn2:
        assert calcular_kpis_consolidados(conn1) == calcular_kpis_consolidados(conn2)


def test_seed_volumetria_integridade_e_sazonalidade(tmp_path: Path) -> None:
    db = tmp_path / "validacao.db"
    contagens = popular_banco(db, seed=SEED)

    assert contagens["empresas"] == 2
    assert 280 <= contagens["leads"] <= 330
    assert 95 <= contagens["eventos_contratos"] <= 140

    with conectar(db) as conn:
        meses_leads = {
            row[0] for row in conn.execute("SELECT DISTINCT substr(criado_em, 1, 7) FROM leads")
        }
        assert len(meses_leads) == 12

        # Zero datas de evento anteriores à criação do lead
        invalidos_data = conn.execute(
            """
            SELECT COUNT(*) FROM eventos_contratos ec
            JOIN leads l ON l.id = ec.lead_id
            WHERE ec.data_evento < substr(l.criado_em, 1, 10)
            """
        ).fetchone()[0]
        assert invalidos_data == 0

        # Sazonalidade: picos (05, 09, 10, 11) > baixa (01, 02, 07)
        media_pico = conn.execute(
            """
            SELECT AVG(qtd) FROM (
                SELECT substr(criado_em, 6, 2) AS mes, COUNT(*) AS qtd
                FROM leads
                WHERE substr(criado_em, 6, 2) IN ('05', '09', '10', '11')
                GROUP BY mes
            )
            """
        ).fetchone()[0]
        media_baixa = conn.execute(
            """
            SELECT AVG(qtd) FROM (
                SELECT substr(criado_em, 6, 2) AS mes, COUNT(*) AS qtd
                FROM leads
                WHERE substr(criado_em, 6, 2) IN ('01', '02', '07')
                GROUP BY mes
            )
            """
        ).fetchone()[0]
        assert media_pico > media_baixa

        kpis = calcular_kpis_consolidados(conn)
        for chave in (
            "taxa_conversao_funil_pct",
            "receita_bruta",
            "margem_liquida_pct",
            "ticket_medio_contrato",
            "taxa_cross_sell_pct",
            "ocupacao_agenda_pct",
            "tempo_medio_primeira_resposta_min",
            "inadimplencia_pct",
        ):
            assert not math.isnan(kpis[chave])

        assert 15.0 <= kpis["taxa_cross_sell_pct"] <= 45.0
        assert 2.0 <= kpis["inadimplencia_pct"] <= 20.0
        assert 0.0 < kpis["ocupacao_agenda_pct"] <= 100.0
        assert len(kpis["desempenho_por_canal"]) == 4


# ---------------------------------------------------------------------------
# F2.3 — Testes de exportação BI e reconciliação 100% com o SQLite
# ---------------------------------------------------------------------------


def test_exportacao_bi_reconcilia_com_sqlite(tmp_path: Path) -> None:
    db = tmp_path / "bi.db"
    out_dir = tmp_path / "bi_out"
    popular_banco(db, seed=SEED)
    arquivos = exportar_views_bi(db_path=db, output_dir=out_dir)

    esperados = {
        "vw_funil_comercial",
        "vw_contratos_cross_sell",
        "vw_ocupacao_agenda",
        "vw_fluxo_financeiro",
        "eventos_ops_bi_xlsx",
    }
    assert set(arquivos.keys()) == esperados
    for caminho in arquivos.values():
        assert caminho.exists()
        assert caminho.stat().st_size > 0

    df_funil = pd.read_csv(arquivos["vw_funil_comercial"])
    df_contratos = pd.read_csv(arquivos["vw_contratos_cross_sell"])
    df_agenda = pd.read_csv(arquivos["vw_ocupacao_agenda"])
    df_fin = pd.read_csv(arquivos["vw_fluxo_financeiro"])

    assert df_funil.isna().sum().sum() == 0
    assert df_contratos.isna().sum().sum() == 0
    assert df_agenda.isna().sum().sum() == 0
    assert df_fin.isna().sum().sum() == 0
    assert (df_agenda["taxa_ocupacao_pct"] <= 100.0).all()

    with conectar(db) as conn:
        total_leads_sql = conn.execute("SELECT COUNT(*) FROM leads").fetchone()[0]
        total_contratos_val_sql = round(
            float(
                conn.execute(
                    "SELECT SUM(valor_liquido) FROM eventos_contratos "
                    "WHERE status_contrato != 'Cancelado'"
                ).fetchone()[0]
            ),
            2,
        )
        kpis = calcular_kpis_consolidados(conn)

    assert int(df_funil["total_leads"].sum()) == int(total_leads_sql)
    total_contratos_csv = round(
        float(
            df_contratos.loc[df_contratos["status_contrato"] != "Cancelado", "valor_liquido"].sum()
        ),
        2,
    )
    assert total_contratos_csv == total_contratos_val_sql
    assert round(float(df_fin["receita_total"].sum()), 2) == kpis["receita_bruta"]
    assert round(float(df_fin["custo_total"].sum()), 2) == kpis["custos_totais"]

    wb = openpyxl.load_workbook(arquivos["eventos_ops_bi_xlsx"])
    assert wb.sheetnames == [
        "Resumo_KPIs",
        "Funil_Comercial",
        "Contratos_CrossSell",
        "Ocupacao_Agenda",
        "Fluxo_Financeiro",
    ]
    assert wb["Resumo_KPIs"].max_row >= 14
