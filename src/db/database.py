"""Conexão SQLite, inicialização do schema e utilitários de normalização."""

from __future__ import annotations

import re
import sqlite3
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DB_PATH = PROJECT_ROOT / "data" / "eventos_ops.db"
SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"


def normalizar_telefone(telefone: str) -> str:
    """Normaliza telefone brasileiro para somente dígitos com DDI 55 (12 ou 13 dígitos)."""
    digitos = re.sub(r"\D", "", telefone)
    if len(digitos) in (10, 11):
        digitos = f"55{digitos}"
    if len(digitos) not in (12, 13):
        raise ValueError(
            f"Telefone inválido após normalização ({telefone!r} -> {digitos!r}); "
            "esperado 10 a 13 dígitos."
        )
    return digitos


def normalizar_email(email: str) -> str:
    """Remove espaços extras e converte e-mail para minúsculas."""
    limpo = email.strip().lower()
    if "@" not in limpo or limpo.startswith("@") or limpo.endswith("@"):
        raise ValueError(f"E-mail inválido: {email!r}")
    return limpo


def calcular_valor_liquido(valor_bruto: float, desconto_pct: float) -> float:
    """Calcula o valor líquido determinístico com duas casas decimais."""
    if valor_bruto <= 0:
        raise ValueError("valor_bruto deve ser maior que zero.")
    if not (0 <= desconto_pct <= 25):
        raise ValueError("desconto_pct deve estar entre 0 e 25.")
    return round(valor_bruto * (1.0 - desconto_pct / 100.0), 2)


def conectar(db_path: Path | str = DEFAULT_DB_PATH) -> sqlite3.Connection:
    """Abre conexão SQLite com chaves estrangeiras ativadas e row_factory nominal."""
    caminho = Path(db_path)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(caminho)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def inicializar_banco(db_path: Path | str = DEFAULT_DB_PATH, recriar: bool = False) -> Path:
    """Cria (ou recria) o banco SQLite executando src/db/schema.sql."""
    caminho = Path(db_path)
    if recriar and caminho.exists():
        caminho.unlink()

    schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
    with conectar(caminho) as conn:
        conn.executescript(schema_sql)
        conn.execute("PRAGMA foreign_keys = ON;")
    return caminho
