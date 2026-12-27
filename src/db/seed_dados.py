"""Gerador sintético determinístico (12 meses de 2026) para o case EventosOps.

Case fictício de estudo e portfólio:
- Estúdio Lumina (Foto/Vídeo)
- Harmonia Viva (Música ao Vivo)
"""

from __future__ import annotations

import calendar
import random
from datetime import date, timedelta
from pathlib import Path

from src.db.database import (
    DEFAULT_DB_PATH,
    calcular_valor_liquido,
    conectar,
    inicializar_banco,
    normalizar_email,
    normalizar_telefone,
)

SEED = 42
ANO_BASE = 2026
DATA_REFERENCIA = date(2026, 12, 20)

EMPRESAS = (
    (1, "Estúdio Lumina", "Foto/Vídeo", 42.0, 2),
    (2, "Harmonia Viva", "Música ao Vivo", 38.0, 2),
)

EQUIPES = ("Equipe A", "Equipe B")
CANAIS = ("Instagram", "Indicacao", "Google", "WhatsApp")
PESOS_CANAIS = (0.38, 0.20, 0.22, 0.20)

MOTIVOS_PERDA = (
    "Preco acima do orcamento",
    "Fechou com concorrente",
    "Sem retorno apos orcamento",
    "Mudanca de data do evento",
    "Priorizou outro fornecedor",
)

CIDADES = (
    "Brasília",
    "Águas Claras",
    "Taguatinga",
    "Goiânia",
    "Uberlândia",
    "Belo Horizonte",
    "São Paulo",
    "Campinas",
    "Curitiba",
    "Ribeirão Preto",
)

PRIMEIROS_NOMES = (
    "Ana",
    "Beatriz",
    "Camila",
    "Carolina",
    "Daniela",
    "Eduarda",
    "Fernanda",
    "Gabriela",
    "Helena",
    "Isabela",
    "Juliana",
    "Larissa",
    "Letícia",
    "Luana",
    "Mariana",
    "Natália",
    "Patrícia",
    "Rafaela",
    "Sabrina",
    "Tatiana",
    "André",
    "Bruno",
    "Caio",
    "Diego",
    "Eduardo",
    "Felipe",
    "Gabriel",
    "Henrique",
    "Igor",
    "João",
    "Lucas",
    "Marcelo",
    "Mateus",
    "Pedro",
    "Rafael",
    "Ricardo",
    "Rodrigo",
    "Thiago",
    "Vinícius",
    "Vitor",
)

SOBRENOMES = (
    "Almeida",
    "Barbosa",
    "Barros",
    "Cardoso",
    "Carvalho",
    "Castro",
    "Costa",
    "Dias",
    "Duarte",
    "Ferreira",
    "Freitas",
    "Gomes",
    "Lima",
    "Martins",
    "Melo",
    "Mendes",
    "Monteiro",
    "Moraes",
    "Moreira",
    "Nogueira",
    "Oliveira",
    "Pereira",
    "Pinto",
    "Ramos",
    "Ribeiro",
    "Rocha",
    "Santana",
    "Santos",
    "Silva",
    "Souza",
    "Teixeira",
    "Vieira",
)

# Sazonalidade mensal de casamentos e debutantes (picos em Mai, Set, Out e Nov)
VOLUME_LEADS_PRIMARIOS_POR_MES = {
    1: 14,
    2: 14,
    3: 20,
    4: 22,
    5: 30,
    6: 22,
    7: 14,
    8: 22,
    9: 30,
    10: 32,
    11: 30,
    12: 20,
}  # Soma = 270 leads primários + ~30 leads de cross-sell ≈ 300 leads

TABELA_PRECOS = {
    1: {  # Estúdio Lumina (Foto/Vídeo)
        "Essencial": (5200.0, 2900.0),
        "Completo": (7900.0, 4400.0),
        "Premium": (11800.0, 6500.0),
    },
    2: {  # Harmonia Viva (Música ao Vivo)
        "Essencial": (4200.0, 2500.0),
        "Completo": (6800.0, 4100.0),
        "Premium": (9900.0, 5900.0),
    },
}

CHANCE_CONVERSAO_CANAL = {
    "Indicacao": 0.48,
    "WhatsApp": 0.34,
    "Google": 0.30,
    "Instagram": 0.25,
}


def _dias_fim_de_semana_ano(ano: int) -> list[date]:
    cal = calendar.Calendar()
    dias: list[date] = []
    for mes in range(1, 13):
        for dt in cal.itermonthdates(ano, mes):
            if dt.year == ano and dt.month == mes and dt.weekday() in (5, 6):
                dias.append(dt)
    return sorted(dias)


def _limpar_acentos_ascii(texto: str) -> str:
    mapa = str.maketrans(
        "áàâãäéèêëíìîïóòôõöúùûüçÁÀÂÃÄÉÈÊËÍÌÎÏÓÒÔÕÖÚÙÛÜÇ ",
        "aaaaaeeeeiiiiooooouuuucAAAAAEEEEIIIIOOOOOUUUUC.",
    )
    return texto.translate(mapa).lower()


def _escolher_data_evento_livre(
    rng: random.Random,
    fds_disponiveis: list[date],
    data_minima: date,
    empresa_id: int,
    ocupacao: set[tuple[int, str, str]],
) -> tuple[date, str] | None:
    """Encontra um sábado/domingo >= data_minima com equipe livre em 2026."""
    candidatos = [d for d in fds_disponiveis if d >= data_minima]
    if not candidatos:
        return None

    # Prioriza datas com viés de sazonalidade (picos em Mai/Set/Out/Nov)
    pesos = [
        2.2 if d.month in (5, 9, 10, 11) else (0.7 if d.month in (1, 2, 7) else 1.1)
        for d in candidatos
    ]
    ordem_tentativa: list[date] = []
    usados: set[date] = set()
    for _ in range(min(30, len(candidatos))):
        escolhido = rng.choices(candidatos, weights=pesos, k=1)[0]
        if escolhido not in usados:
            ordem_tentativa.append(escolhido)
            usados.add(escolhido)
    for d in candidatos:
        if d not in usados:
            ordem_tentativa.append(d)

    for dt in ordem_tentativa:
        dt_str = dt.isoformat()
        for equipe in EQUIPES:
            if (empresa_id, equipe, dt_str) not in ocupacao:
                return dt, equipe
    return None


def _tempo_resposta_por_canal(rng: random.Random, canal: str, converteu: bool) -> int:
    base = {
        "Indicacao": (8, 45),
        "WhatsApp": (10, 60),
        "Google": (18, 95),
        "Instagram": (25, 140),
    }[canal]
    min_t, max_t = base
    if converteu:
        return rng.randint(max(4, min_t - 4), max(min_t + 10, int(max_t * 0.55)))
    return rng.randint(min_t + 5, max_t + 35)


def _gerar_movimentacoes(
    rng: random.Random,
    evento_id: int,
    empresa_id: int,
    valor_liquido: float,
    custo_direto: float,
    data_evento: date,
    fechado_em: date,
    status_contrato: str,
) -> list[tuple]:
    """Gera lançamentos de receita e custo coerentes com as regras do schema."""
    movs: list[tuple] = []
    sinal_val = round(valor_liquido * 0.30, 2)
    parcela_val = round(valor_liquido - sinal_val, 2)
    venc_sinal = min(fechado_em + timedelta(days=3), data_evento)
    venc_parcela = max(venc_sinal, data_evento - timedelta(days=10))

    if status_contrato == "Cancelado":
        movs.append(
            (evento_id, "Receita", "Sinal", sinal_val, venc_sinal.isoformat(), None, "Cancelado")
        )
        custo_ads = round(max(120.0, custo_direto * 0.08), 2)
        movs.append(
            (evento_id, "Custo", "Ads", custo_ads, venc_sinal.isoformat(), None, "Cancelado")
        )
        return movs

    # Receitas (Sinal + Parcela)
    for categoria, valor, venc in (
        ("Sinal", sinal_val, venc_sinal),
        ("Parcela", parcela_val, venc_parcela),
    ):
        if venc <= DATA_REFERENCIA:
            chance_atraso = 0.05 if categoria == "Sinal" else 0.13
            if rng.random() < chance_atraso:
                status_pgto = "Atrasado"
                dt_pgto = None
            else:
                status_pgto = "Pago"
                dt_pgto = min(DATA_REFERENCIA, venc + timedelta(days=rng.randint(0, 3))).isoformat()
        else:
            status_pgto = "Previsto"
            dt_pgto = None
        movs.append(
            (evento_id, "Receita", categoria, valor, venc.isoformat(), dt_pgto, status_pgto)
        )

    # Custos diretos e variáveis
    cat_extra = "Edicao" if empresa_id == 1 else "Ads"
    cache_val = round(custo_direto * 0.55, 2)
    transporte_val = round(custo_direto * 0.15, 2)
    extra_val = round(custo_direto - cache_val - transporte_val, 2)

    itens_custo = (
        ("Cache", cache_val, data_evento + timedelta(days=2)),
        ("Transporte", transporte_val, data_evento),
        (cat_extra, extra_val, max(fechado_em, data_evento - timedelta(days=5))),
    )
    for categoria, valor, venc in itens_custo:
        if valor <= 0:
            continue
        if venc <= DATA_REFERENCIA:
            if rng.random() < 0.04:
                status_pgto = "Atrasado"
                dt_pgto = None
            else:
                status_pgto = "Pago"
                dt_pgto = min(DATA_REFERENCIA, venc + timedelta(days=rng.randint(0, 2))).isoformat()
        else:
            status_pgto = "Previsto"
            dt_pgto = None
        movs.append((evento_id, "Custo", categoria, valor, venc.isoformat(), dt_pgto, status_pgto))

    return movs


def popular_banco(db_path: Path | str = DEFAULT_DB_PATH, seed: int = SEED) -> dict[str, int]:
    """Recria o banco e popula 12 meses de dados sintéticos determinísticos."""
    rng = random.Random(seed)
    caminho = inicializar_banco(db_path, recriar=True)
    fds_2026 = _dias_fim_de_semana_ano(ANO_BASE)

    ocupacao_confirmada: set[tuple[int, str, str]] = set()
    telefones_usados: set[str] = set()
    contratos_cross_sell_ids: list[int] = []

    with conectar(caminho) as conn:
        conn.executemany(
            """
            INSERT INTO empresas (id, nome, segmento, margem_alvo_pct, capacidade_eventos_dia)
            VALUES (?, ?, ?, ?, ?)
            """,
            EMPRESAS,
        )

        def criar_cliente(criado_em_str: str) -> int:
            nome = (
                f"{rng.choice(PRIMEIROS_NOMES)} {rng.choice(SOBRENOMES)} {rng.choice(SOBRENOMES)}"
            )
            ddd = rng.choice(("61", "62", "31", "11", "19", "41", "34"))
            while True:
                numero = f"{ddd}9{rng.randint(7000, 9999)}{rng.randint(1000, 9999)}"
                tel_norm = normalizar_telefone(numero)
                if tel_norm not in telefones_usados:
                    telefones_usados.add(tel_norm)
                    break
            base_email = _limpar_acentos_ascii(nome).replace("..", ".")
            email_norm = normalizar_email(f"{base_email}{rng.randint(10, 99)}@exemplo.com.br")
            cidade = rng.choice(CIDADES)
            cur = conn.execute(
                """
                INSERT INTO clientes (
                    nome_completo, telefone_normalizado, email_normalizado, cidade, criado_em
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (nome, tel_norm, email_norm, cidade, criado_em_str),
            )
            return int(cur.lastrowid)

        def criar_contrato_e_vinculos(
            lead_id: int,
            cliente_id: int,
            empresa_id: int,
            data_evento: date,
            equipe: str,
            criado_dt: date,
            eh_cross_sell: bool,
        ) -> tuple[int, str]:
            pacote = rng.choices(
                ("Essencial", "Completo", "Premium"), weights=(0.30, 0.45, 0.25), k=1
            )[0]
            valor_base, custo_base = TABELA_PRECOS[empresa_id][pacote]
            fator_var = rng.uniform(0.95, 1.07)
            valor_bruto = round(valor_base * fator_var, 2)
            custo_direto = round(custo_base * rng.uniform(0.94, 1.06), 2)

            if eh_cross_sell:
                desconto_pct = round(rng.uniform(5.0, 14.0), 1)
            else:
                desconto_pct = round(rng.choice((0.0, 0.0, 3.0, 5.0, 7.5, 10.0)), 1)

            valor_liquido = calcular_valor_liquido(valor_bruto, desconto_pct)
            fechado_dt = min(data_evento, criado_dt + timedelta(days=rng.randint(2, 12)))
            fechado_em_str = (
                f"{fechado_dt.isoformat()}T{rng.randint(9, 19):02d}:{rng.randint(0, 59):02d}:00"
            )

            if rng.random() < 0.06:
                status_contrato = "Cancelado"
                status_reserva = "Liberado"
            elif data_evento <= DATA_REFERENCIA:
                status_contrato = "Realizado"
                status_reserva = "Confirmado"
            elif data_evento <= DATA_REFERENCIA + timedelta(days=10) and rng.random() < 0.25:
                status_contrato = "Pendente"
                status_reserva = "Bloqueado"
            else:
                status_contrato = "Confirmado"
                status_reserva = "Confirmado"

            cur = conn.execute(
                """
                INSERT INTO eventos_contratos (
                    lead_id, cliente_id, empresa_id, pacote, data_evento,
                    valor_bruto, desconto_pct, valor_liquido, custo_direto_estimado,
                    status_contrato, eh_cross_sell, fechado_em
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    lead_id,
                    cliente_id,
                    empresa_id,
                    pacote,
                    data_evento.isoformat(),
                    valor_bruto,
                    desconto_pct,
                    valor_liquido,
                    custo_direto,
                    status_contrato,
                    1 if eh_cross_sell and status_contrato != "Cancelado" else 0,
                    fechado_em_str,
                ),
            )
            evento_id = int(cur.lastrowid)

            conn.execute(
                """
                INSERT INTO agenda_equipe (
                    empresa_id, evento_id, nome_equipe, data_reservada, status_reserva
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (empresa_id, evento_id, equipe, data_evento.isoformat(), status_reserva),
            )
            if status_reserva == "Confirmado":
                ocupacao_confirmada.add((empresa_id, equipe, data_evento.isoformat()))

            movs = _gerar_movimentacoes(
                rng=rng,
                evento_id=evento_id,
                empresa_id=empresa_id,
                valor_liquido=valor_liquido,
                custo_direto=custo_direto,
                data_evento=data_evento,
                fechado_em=fechado_dt,
                status_contrato=status_contrato,
            )
            conn.executemany(
                """
                INSERT INTO movimentacoes_financeiras (
                    evento_id, tipo, categoria, valor,
                    data_vencimento, data_pagamento, status_pagamento
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                movs,
            )
            return evento_id, status_contrato

        # Gera leads primários mês a mês ao longo de 2026
        for mes, qtd_leads in VOLUME_LEADS_PRIMARIOS_POR_MES.items():
            ultimo_dia_mes = calendar.monthrange(ANO_BASE, mes)[1]
            dia_max = min(ultimo_dia_mes, 18) if mes == 12 else ultimo_dia_mes

            for _ in range(qtd_leads):
                dia_lead = rng.randint(1, dia_max)
                criado_dt = date(ANO_BASE, mes, dia_lead)
                criado_em_str = (
                    f"{criado_dt.isoformat()}T{rng.randint(8, 20):02d}:{rng.randint(0, 59):02d}:00"
                )
                cliente_id = criar_cliente(criado_em_str)
                empresa_id = rng.choices((1, 2), weights=(0.54, 0.46), k=1)[0]
                canal = rng.choices(CANAIS, weights=PESOS_CANAIS, k=1)[0]
                tipo_evento = rng.choices(("Casamento", "Debutante"), weights=(0.76, 0.24), k=1)[0]

                converteu = rng.random() < CHANCE_CONVERSAO_CANAL[canal]
                tempo_resp = _tempo_resposta_por_canal(rng, canal, converteu)

                alocacao = None
                if converteu:
                    alocacao = _escolher_data_evento_livre(
                        rng=rng,
                        fds_disponiveis=fds_2026,
                        data_minima=criado_dt + timedelta(days=5),
                        empresa_id=empresa_id,
                        ocupacao=ocupacao_confirmada,
                    )
                    if alocacao is None:
                        alocacao = _escolher_data_evento_livre(
                            rng=rng,
                            fds_disponiveis=fds_2026,
                            data_minima=criado_dt,
                            empresa_id=empresa_id,
                            ocupacao=ocupacao_confirmada,
                        )

                if converteu and alocacao is not None:
                    data_evento, equipe = alocacao
                    status_lead = "Ganho"
                    motivo_perda = None
                else:
                    # Data prevista para leads não ganhos (fim de semana futuro quando disponível)
                    futuros = [d for d in fds_2026 if d >= criado_dt]
                    data_evento = rng.choice(futuros) if futuros else date(ANO_BASE, 12, 27)
                    if converteu and alocacao is None:
                        status_lead = "Perdido"
                        motivo_perda = "Data indisponivel"
                    else:
                        status_lead = rng.choices(
                            ("Novo", "Qualificado", "Orcado", "Perdido"),
                            weights=(0.10, 0.16, 0.22, 0.52),
                            k=1,
                        )[0]
                        motivo_perda = (
                            rng.choice(MOTIVOS_PERDA) if status_lead == "Perdido" else None
                        )

                cur_lead = conn.execute(
                    """
                    INSERT INTO leads (
                        cliente_id, empresa_id, canal_origem, tipo_evento,
                        data_prevista_evento, status, motivo_perda,
                        tempo_primeira_resposta_min, criado_em
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        cliente_id,
                        empresa_id,
                        canal,
                        tipo_evento,
                        data_evento.isoformat(),
                        status_lead,
                        motivo_perda,
                        tempo_resp,
                        criado_em_str,
                    ),
                )
                lead_id = int(cur_lead.lastrowid)

                if status_lead == "Ganho":
                    quer_cross_sell = rng.random() < 0.30
                    outra_empresa = 2 if empresa_id == 1 else 1
                    equipe_cross = None
                    if quer_cross_sell:
                        for eq in EQUIPES:
                            if (
                                outra_empresa,
                                eq,
                                data_evento.isoformat(),
                            ) not in ocupacao_confirmada:
                                equipe_cross = eq
                                break

                    eh_combo = equipe_cross is not None
                    ev1_id, st1 = criar_contrato_e_vinculos(
                        lead_id=lead_id,
                        cliente_id=cliente_id,
                        empresa_id=empresa_id,
                        data_evento=data_evento,
                        equipe=equipe,
                        criado_dt=criado_dt,
                        eh_cross_sell=eh_combo,
                    )

                    if eh_combo and equipe_cross is not None and st1 != "Cancelado":
                        criado_cross_dt = min(
                            data_evento, criado_dt + timedelta(days=rng.randint(0, 3))
                        )
                        criado_cross_str = (
                            f"{criado_cross_dt.isoformat()}T"
                            f"{rng.randint(9, 19):02d}:{rng.randint(0, 59):02d}:00"
                        )
                        cur_lead2 = conn.execute(
                            """
                            INSERT INTO leads (
                                cliente_id, empresa_id, canal_origem, tipo_evento,
                                data_prevista_evento, status, motivo_perda,
                                tempo_primeira_resposta_min, criado_em
                            ) VALUES (?, ?, ?, ?, ?, 'Ganho', NULL, ?, ?)
                            """,
                            (
                                cliente_id,
                                outra_empresa,
                                "Indicacao",
                                tipo_evento,
                                data_evento.isoformat(),
                                rng.randint(5, 22),
                                criado_cross_str,
                            ),
                        )
                        lead2_id = int(cur_lead2.lastrowid)
                        ev2_id, st2 = criar_contrato_e_vinculos(
                            lead_id=lead2_id,
                            cliente_id=cliente_id,
                            empresa_id=outra_empresa,
                            data_evento=data_evento,
                            equipe=equipe_cross,
                            criado_dt=criado_cross_dt,
                            eh_cross_sell=True,
                        )
                        if st2 == "Cancelado":
                            conn.execute(
                                "UPDATE eventos_contratos SET eh_cross_sell = 0 WHERE id = ?",
                                (ev1_id,),
                            )
                        else:
                            contratos_cross_sell_ids.extend((ev1_id, ev2_id))
                    elif eh_combo and st1 == "Cancelado":
                        conn.execute(
                            "UPDATE eventos_contratos SET eh_cross_sell = 0 WHERE id = ?",
                            (ev1_id,),
                        )

        conn.commit()

        tabelas = (
            "empresas",
            "clientes",
            "leads",
            "eventos_contratos",
            "agenda_equipe",
            "movimentacoes_financeiras",
        )
        contagens = {
            tabela: int(conn.execute(f"SELECT COUNT(*) FROM {tabela}").fetchone()[0])
            for tabela in tabelas
        }
        contagens["contratos_cross_sell"] = len(contratos_cross_sell_ids)
        return contagens


def main() -> None:
    contagens = popular_banco()
    print(f"Banco SQLite recriado com sucesso em: {DEFAULT_DB_PATH}")
    print(f"Seed determinística: {SEED} | Referência: {DATA_REFERENCIA.isoformat()}")
    for chave, valor in contagens.items():
        print(f"  - {chave}: {valor}")


if __name__ == "__main__":
    main()
