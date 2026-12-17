"""Banco de dados: SQLite no desenvolvimento, Postgres em produção.

Se a variável DATABASE_URL apontar para um Postgres (postgres:// ou postgresql://),
o app usa Postgres, que guarda os dados entre reinícios (Neon, Supabase, Render).
Senão, usa um arquivo SQLite local (JOBHUNTER_DB). O resto do app escreve SQL no
estilo SQLite, com "?", e esta camada traduz quando precisa.
"""
from __future__ import annotations

import os
import re
import sqlite3
from contextlib import contextmanager
from pathlib import Path

URL = os.environ.get("DATABASE_URL", "")
PG = URL.startswith(("postgres://", "postgresql://"))
DB_PATH = os.environ.get("JOBHUNTER_DB", str(Path(__file__).resolve().parent.parent / "jobhunter.db"))

ESQUEMA = """
CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  email TEXT UNIQUE NOT NULL,
  nome TEXT NOT NULL,
  senha_hash TEXT NOT NULL,
  sal TEXT NOT NULL,
  criado_em TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
  token TEXT PRIMARY KEY,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  criado_em TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS perfis (
  user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
  dados TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS vagas (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  dados TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'Nova',
  criado_em TEXT NOT NULL,
  atualizado_em TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_vagas_user ON vagas(user_id);
CREATE TABLE IF NOT EXISTS buscas (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  status TEXT NOT NULL,
  progresso TEXT NOT NULL,
  criado_em TEXT NOT NULL,
  atualizado_em TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_buscas_user ON buscas(user_id);
CREATE TABLE IF NOT EXISTS tentativas_login (
  chave TEXT NOT NULL,
  em TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_tentativas ON tentativas_login(chave);
CREATE TABLE IF NOT EXISTS oauth_estados (
  estado TEXT PRIMARY KEY,
  provedor TEXT NOT NULL,
  convidado_id INTEGER,
  criado_em TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS uso_ia (
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  dia TEXT NOT NULL,
  n INTEGER NOT NULL,
  PRIMARY KEY (user_id, dia)
);
"""

COM_ID = re.compile(r"^\s*INSERT INTO (users|vagas|buscas)\b", re.I)


class Cursor:
    def __init__(self, linhas, lastrowid=None):
        self._linhas, self.lastrowid = linhas, lastrowid

    def fetchone(self):
        return self._linhas[0] if self._linhas else None

    def fetchall(self):
        return self._linhas

    def __iter__(self):
        return iter(self._linhas)


class ConexaoPG:
    def __init__(self):
        import psycopg
        from psycopg.rows import dict_row

        # prepare_threshold=None: compatível com poolers (Neon, PgBouncer) que não aceitam prepared statements
        self.con = psycopg.connect(URL, row_factory=dict_row, prepare_threshold=None)

    def execute(self, sql: str, args=()):
        if sql.lstrip().upper().startswith("INSERT OR REPLACE INTO PERFIS"):
            sql = "INSERT INTO perfis VALUES (?, ?) ON CONFLICT (user_id) DO UPDATE SET dados = EXCLUDED.dados"
        com_id = bool(COM_ID.match(sql))
        if com_id:
            sql += " RETURNING id"
        cur = self.con.execute(sql.replace("?", "%s"), tuple(args))
        linhas = cur.fetchall() if cur.description else []
        return Cursor(linhas, linhas[0]["id"] if com_id and linhas else None)

    def executescript(self, script: str):
        script = script.replace("INTEGER PRIMARY KEY AUTOINCREMENT", "SERIAL PRIMARY KEY")
        for comando in [c.strip() for c in script.split(";") if c.strip()]:
            self.con.execute(comando)

    def commit(self):
        self.con.commit()

    def close(self):
        self.con.close()


class ConexaoSQLite:
    def __init__(self):
        self.con = sqlite3.connect(DB_PATH)
        self.con.row_factory = sqlite3.Row
        self.con.execute("PRAGMA foreign_keys = ON")

    def execute(self, sql: str, args=()):
        cur = self.con.execute(sql, tuple(args))
        return Cursor(cur.fetchall(), cur.lastrowid)

    def executescript(self, script: str):
        self.con.executescript(script)

    def commit(self):
        self.con.commit()

    def close(self):
        self.con.close()


@contextmanager
def conexao():
    con = ConexaoPG() if PG else ConexaoSQLite()
    try:
        yield con
        con.commit()
    finally:
        con.close()


# colunas acrescentadas depois da primeira versão (bancos antigos ganham na subida do app)
COLUNAS_NOVAS = [
    ("users", "convidado", "INTEGER NOT NULL DEFAULT 0"),
    ("users", "provedor", "TEXT NOT NULL DEFAULT 'email'"),
    ("users", "ultimo_acesso", "TEXT"),
]


def iniciar_banco():
    with conexao() as con:
        con.executescript(ESQUEMA)
        for tabela, coluna, tipo in COLUNAS_NOVAS:
            if PG:
                con.execute(f"ALTER TABLE {tabela} ADD COLUMN IF NOT EXISTS {coluna} {tipo}")
            else:
                existentes = {r["name"] for r in con.execute(f"PRAGMA table_info({tabela})")}
                if coluna not in existentes:
                    con.execute(f"ALTER TABLE {tabela} ADD COLUMN {coluna} {tipo}")
