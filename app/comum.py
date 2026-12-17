"""Peças compartilhadas pela API: idioma, sessões, senhas e limpeza de dados vencidos."""
from __future__ import annotations

import hashlib
import secrets
import time
from contextvars import ContextVar
from datetime import datetime, timedelta, timezone

from fastapi import Header, HTTPException

from app.db import conexao

# idioma da resposta (pt ou en), enviado pelo site no cabeçalho X-Lang
LINGUA: ContextVar[str] = ContextVar("lingua", default="pt")

DIAS_SESSAO = 30          # sessão de conta expira em 30 dias
HORAS_CONVIDADO = 24      # uso sem conta: dados apagados 24 horas depois do último acesso


def M(pt: str, en: str) -> str:
    return en if LINGUA.get() == "en" else pt


def agora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def ha(dias: float = 0, minutos: float = 0) -> str:
    return (datetime.now(timezone.utc) - timedelta(days=dias, minutes=minutos)).isoformat(timespec="seconds")


def hash_senha(senha: str, sal: str) -> str:
    return hashlib.pbkdf2_hmac("sha256", senha.encode(), bytes.fromhex(sal), 200_000).hex()


def criar_sessao(con, user_id: int) -> str:
    token = secrets.token_urlsafe(32)
    con.execute("INSERT INTO sessions VALUES (?, ?, ?)", (token, user_id, agora()))
    return token


_ultima_limpeza = 0.0


def apagar_usuario(con, uid: int):
    """Apaga a conta e tudo dela (também funciona em bancos sem ON DELETE CASCADE ativo)."""
    for tabela in ("sessions", "perfis", "vagas", "buscas", "uso_ia"):
        con.execute(f"DELETE FROM {tabela} WHERE user_id = ?", (uid,))
    con.execute("DELETE FROM oauth_estados WHERE convidado_id = ?", (uid,))
    con.execute("DELETE FROM users WHERE id = ?", (uid,))


def limpar_expirados(forcar: bool = False):
    """Apaga sessões vencidas, convidados sem uso há 24 horas e registros temporários. Roda no máximo a cada 15 minutos."""
    global _ultima_limpeza
    if not forcar and time.time() - _ultima_limpeza < 900:
        return
    _ultima_limpeza = time.time()
    with conexao() as con:
        con.execute("DELETE FROM sessions WHERE criado_em < ? AND user_id IN (SELECT id FROM users WHERE convidado = 0)", (ha(DIAS_SESSAO),))
        velhos = [r["id"] for r in con.execute(
            "SELECT id FROM users WHERE convidado = 1 AND COALESCE(ultimo_acesso, criado_em) < ?", (ha(minutos=HORAS_CONVIDADO * 60),))]
        for uid in velhos:
            apagar_usuario(con, uid)
        con.execute("DELETE FROM tentativas_login WHERE em < ?", (ha(1),))
        con.execute("DELETE FROM oauth_estados WHERE criado_em < ?", (ha(minutos=15),))


def usuario_atual(authorization: str = Header(default="")):
    limpar_expirados()
    token = authorization.removeprefix("Bearer ").strip()
    if not token:
        raise HTTPException(401, M("Faça login", "Please sign in"))
    with conexao() as con:
        u = con.execute("SELECT u.*, s.criado_em AS sessao_em FROM sessions s JOIN users u ON u.id = s.user_id WHERE s.token = ?",
                        (token,)).fetchone()
        if u and not u["convidado"] and u["sessao_em"] < ha(DIAS_SESSAO):
            con.execute("DELETE FROM sessions WHERE token = ?", (token,))
            u = None
        if u and (u["ultimo_acesso"] or "") < ha(minutos=10):
            con.execute("UPDATE users SET ultimo_acesso = ? WHERE id = ?", (agora(), u["id"]))
    if not u:
        raise HTTPException(401, M("Sua sessão expirou. Entre de novo.", "Your session expired. Please sign in again."))
    return u


def ip_do_pedido(request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return (fwd.split(",")[0].strip() if fwd else (request.client.host if request.client else "")) or "?"


def contar_tentativas(con, chave: str, minutos: int) -> int:
    r = con.execute("SELECT COUNT(*) AS n FROM tentativas_login WHERE chave = ? AND em >= ?", (chave, ha(minutos=minutos))).fetchone()
    return int(r["n"])


def registrar_tentativa(con, chave: str):
    con.execute("INSERT INTO tentativas_login VALUES (?, ?)", (chave, agora()))
