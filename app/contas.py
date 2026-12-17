"""Contas: e-mail e senha, uso sem conta (convidado), login com Google e LinkedIn, exportar e apagar dados.

Segurança:
- senha com PBKDF2 (200 mil iterações) e sal próprio;
- no máximo 5 tentativas de login erradas em 15 minutos por e-mail e por IP;
- sessão de conta expira em 30 dias; convidado sem acesso por 24 horas é apagado com tudo;
- login social por OAuth 2.0 / OpenID Connect, com "state" de uso único guardado no banco.
"""
from __future__ import annotations

import json
import os
import secrets
import urllib.parse
import urllib.request

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse
from pydantic import BaseModel, Field

from app.comum import (HORAS_CONVIDADO, M, agora, apagar_usuario, contar_tentativas, criar_sessao, ha, hash_senha,
                       ip_do_pedido, registrar_tentativa, usuario_atual)
from app.db import conexao

rota = APIRouter()

MAX_ERROS_LOGIN = 5
MAX_CONVIDADOS_POR_IP_HORA = 10


class Cadastro(BaseModel):
    email: str = Field(min_length=3, max_length=200)
    nome: str = Field(min_length=1, max_length=120)
    senha: str = Field(min_length=6, max_length=200)


class Login(BaseModel):
    email: str
    senha: str


class Confirmacao(BaseModel):
    confirmar: bool = False


def _validar_email(email: str) -> str:
    email = email.strip().lower()
    if "@" not in email or "." not in email.split("@")[-1] or email.endswith("@convidado.local"):
        raise HTTPException(422, M("Informe um e-mail válido", "Enter a valid email"))
    return email


def _novo_usuario(con, email: str, nome: str, senha_hash: str = "", sal: str = "", provedor: str = "email", convidado: int = 0) -> int:
    cur = con.execute("INSERT INTO users (email, nome, senha_hash, sal, criado_em, convidado, provedor, ultimo_acesso) "
                      "VALUES (?, ?, ?, ?, ?, ?, ?, ?)", (email, nome, senha_hash, sal, agora(), convidado, provedor, agora()))
    uid = cur.lastrowid
    con.execute("INSERT INTO perfis VALUES (?, ?)", (uid, json.dumps({"nome": "" if convidado else nome})))
    return uid


# ---------------------------------------------------------------- e-mail e senha

@rota.post("/api/auth/cadastro")
def cadastro(dados: Cadastro):
    email = _validar_email(dados.email)
    sal = secrets.token_hex(16)
    with conexao() as con:
        if con.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone():
            raise HTTPException(409, M("Este e-mail já tem conta. Entre com sua senha.", "This email already has an account. Sign in with your password."))
        uid = _novo_usuario(con, email, dados.nome.strip(), hash_senha(dados.senha, sal), sal)
        token = criar_sessao(con, uid)
    return {"token": token, "nome": dados.nome.strip(), "email": email}


@rota.post("/api/auth/login")
def login(dados: Login, request: Request):
    email = dados.email.strip().lower()
    ip = ip_do_pedido(request)
    with conexao() as con:
        if contar_tentativas(con, "login:" + email, 15) >= MAX_ERROS_LOGIN or contar_tentativas(con, "ip:" + ip, 15) >= MAX_ERROS_LOGIN * 4:
            raise HTTPException(429, M("Muitas tentativas erradas. Espere 15 minutos e tente de novo.",
                                       "Too many failed attempts. Wait 15 minutes and try again."))
        u = con.execute("SELECT * FROM users WHERE email = ? AND convidado = 0", (email,)).fetchone()
        if u and not u["senha_hash"]:
            nome = {"google": "Google", "linkedin": "LinkedIn"}.get(u["provedor"], u["provedor"])
            raise HTTPException(400, M(f"Esta conta entra com {nome}. Use o botão {nome}.", f"This account signs in with {nome}. Use the {nome} button."))
        ok = bool(u) and secrets.compare_digest(u["senha_hash"], hash_senha(dados.senha, u["sal"]))
        if not ok:
            registrar_tentativa(con, "login:" + email)
            registrar_tentativa(con, "ip:" + ip)
    if not ok:
        raise HTTPException(401, M("E-mail ou senha incorretos", "Wrong email or password"))
    with conexao() as con:
        token = criar_sessao(con, u["id"])
    return {"token": token, "nome": u["nome"], "email": u["email"]}


@rota.post("/api/auth/sair")
def sair(authorization: str = Header(default="")):
    with conexao() as con:
        con.execute("DELETE FROM sessions WHERE token = ?", (authorization.removeprefix("Bearer ").strip(),))
    return {"ok": True}


# ---------------------------------------------------------------- uso sem conta

@rota.post("/api/auth/convidado")
def convidado(request: Request):
    ip = ip_do_pedido(request)
    with conexao() as con:
        if contar_tentativas(con, "convidado:" + ip, 60) >= MAX_CONVIDADOS_POR_IP_HORA:
            raise HTTPException(429, M("Muitos acessos sem conta seguidos. Tente de novo em 1 hora ou crie uma conta.",
                                       "Too many guest sessions in a row. Try again in 1 hour or create an account."))
        registrar_tentativa(con, "convidado:" + ip)
        uid = _novo_usuario(con, f"convidado-{secrets.token_hex(8)}@convidado.local", M("Convidado", "Guest"),
                            provedor="convidado", convidado=1)
        token = criar_sessao(con, uid)
    return {"token": token, "convidado": True, "horas": HORAS_CONVIDADO}


@rota.post("/api/auth/converter")
def converter(dados: Cadastro, u=Depends(usuario_atual)):
    """Transforma o acesso sem conta numa conta com e-mail e senha, mantendo perfil e vagas."""
    if not u["convidado"]:
        raise HTTPException(400, M("Você já tem uma conta.", "You already have an account."))
    email = _validar_email(dados.email)
    sal = secrets.token_hex(16)
    with conexao() as con:
        if con.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone():
            raise HTTPException(409, M("Este e-mail já tem conta. Entre com Google, LinkedIn ou a sua senha.",
                                       "This email already has an account. Sign in with Google, LinkedIn or your password."))
        con.execute("UPDATE users SET email = ?, nome = ?, senha_hash = ?, sal = ?, convidado = 0, provedor = 'email' WHERE id = ?",
                    (email, dados.nome.strip(), hash_senha(dados.senha, sal), sal, u["id"]))
    return {"ok": True, "nome": dados.nome.strip(), "email": email}


# ---------------------------------------------------------------- login com Google e LinkedIn (OAuth 2.0 / OpenID Connect)

PROVEDORES = {
    "google": {"autorizar": "https://accounts.google.com/o/oauth2/v2/auth", "token": "https://oauth2.googleapis.com/token",
               "usuario": "https://openidconnect.googleapis.com/v1/userinfo", "escopo": "openid email profile",
               "id": "GOOGLE_CLIENT_ID", "segredo": "GOOGLE_CLIENT_SECRET"},
    "linkedin": {"autorizar": "https://www.linkedin.com/oauth/v2/authorization", "token": "https://www.linkedin.com/oauth/v2/accessToken",
                 "usuario": "https://api.linkedin.com/v2/userinfo", "escopo": "openid profile email",
                 "id": "LINKEDIN_CLIENT_ID", "segredo": "LINKEDIN_CLIENT_SECRET"},
}


def provedor_ativo(nome: str) -> bool:
    p = PROVEDORES.get(nome)
    return bool(p and os.environ.get(p["id"]) and os.environ.get(p["segredo"]))


@rota.get("/api/auth/provedores")
def provedores():
    return {nome: provedor_ativo(nome) for nome in PROVEDORES}


def url_base(request: Request) -> str:
    base = os.environ.get("JOBHUNTER_URL_BASE", "").rstrip("/")
    if base:
        return base
    proto = request.headers.get("x-forwarded-proto", request.url.scheme)
    return f"{proto}://{request.headers.get('host', request.url.netloc)}"


def _post_form(url: str, campos: dict) -> dict:
    req = urllib.request.Request(url, data=urllib.parse.urlencode(campos).encode(), method="POST",
                                 headers={"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode())


def _get_json(url: str, token: str) -> dict:
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode())


@rota.get("/api/auth/{nome}/inicio")
def oauth_inicio(nome: str, request: Request, sessao: str = ""):
    if not provedor_ativo(nome):
        return RedirectResponse("/app#erro=provedor", status_code=302)
    p = PROVEDORES[nome]
    estado = secrets.token_urlsafe(24)
    with conexao() as con:
        convidado_id = None
        if sessao:  # quem está usando sem conta leva perfil e vagas para a conta nova
            r = con.execute("SELECT u.id FROM sessions s JOIN users u ON u.id = s.user_id WHERE s.token = ? AND u.convidado = 1",
                            (sessao,)).fetchone()
            convidado_id = r["id"] if r else None
        con.execute("INSERT INTO oauth_estados VALUES (?, ?, ?, ?)", (estado, nome, convidado_id, agora()))
    q = {"response_type": "code", "client_id": os.environ[p["id"]], "redirect_uri": f"{url_base(request)}/api/auth/{nome}/retorno",
         "scope": p["escopo"], "state": estado}
    if nome == "google":
        q["prompt"] = "select_account"
    return RedirectResponse(p["autorizar"] + "?" + urllib.parse.urlencode(q), status_code=302)


def _unir_convidado(con, convidado_id: int, destino_id: int):
    """Leva vagas, buscas e (se a conta ainda não tiver currículo) o perfil do convidado para a conta."""
    con.execute("UPDATE vagas SET user_id = ? WHERE user_id = ?", (destino_id, convidado_id))
    con.execute("UPDATE buscas SET user_id = ? WHERE user_id = ?", (destino_id, convidado_id))
    destino = con.execute("SELECT dados FROM perfis WHERE user_id = ?", (destino_id,)).fetchone()
    origem = con.execute("SELECT dados FROM perfis WHERE user_id = ?", (convidado_id,)).fetchone()
    if origem and (not destino or not json.loads(destino["dados"]).get("curriculo_texto")):
        con.execute("INSERT OR REPLACE INTO perfis VALUES (?, ?)", (destino_id, origem["dados"]))
    apagar_usuario(con, convidado_id)


@rota.get("/api/auth/{nome}/retorno")
def oauth_retorno(nome: str, request: Request, code: str = "", state: str = "", error: str = ""):
    if error or not code or not state or nome not in PROVEDORES:
        return RedirectResponse("/app#erro=cancelado", status_code=302)
    with conexao() as con:
        est = con.execute("SELECT * FROM oauth_estados WHERE estado = ? AND provedor = ?", (state, nome)).fetchone()
        con.execute("DELETE FROM oauth_estados WHERE estado = ?", (state,))
    if not est or est["criado_em"] < ha(minutos=15):
        return RedirectResponse("/app#erro=expirado", status_code=302)
    p = PROVEDORES[nome]
    try:
        tok = _post_form(p["token"], {"grant_type": "authorization_code", "code": code, "client_id": os.environ[p["id"]],
                                      "client_secret": os.environ[p["segredo"]],
                                      "redirect_uri": f"{url_base(request)}/api/auth/{nome}/retorno"})
        info = _get_json(p["usuario"], tok["access_token"])
    except Exception:
        return RedirectResponse("/app#erro=provedor", status_code=302)
    email = str(info.get("email", "")).strip().lower()
    verificado = info.get("email_verified", True) in (True, "true", "True")
    if not email or not verificado:
        return RedirectResponse("/app#erro=email", status_code=302)
    nome_pessoa = str(info.get("name") or " ".join(x for x in [info.get("given_name"), info.get("family_name")] if x) or email.split("@")[0])[:120]
    with conexao() as con:
        existente = con.execute("SELECT * FROM users WHERE email = ? AND convidado = 0", (email,)).fetchone()
        conv = est["convidado_id"]
        if existente:
            uid = existente["id"]
            if conv:
                _unir_convidado(con, conv, uid)
        elif conv and con.execute("SELECT 1 FROM users WHERE id = ? AND convidado = 1", (conv,)).fetchone():
            con.execute("UPDATE users SET email = ?, nome = ?, convidado = 0, provedor = ? WHERE id = ?", (email, nome_pessoa, nome, conv))
            uid = conv
        else:
            uid = _novo_usuario(con, email, nome_pessoa, provedor=nome)
        token = criar_sessao(con, uid)
    return RedirectResponse(f"/app#sessao={token}", status_code=302)


# ---------------------------------------------------------------- meus dados

@rota.get("/api/conta/exportar")
def exportar_dados(u=Depends(usuario_atual)):
    with conexao() as con:
        perfil = con.execute("SELECT dados FROM perfis WHERE user_id = ?", (u["id"],)).fetchone()
        vagas = [{"status": r["status"], "criado_em": r["criado_em"], **json.loads(r["dados"])}
                 for r in con.execute("SELECT * FROM vagas WHERE user_id = ?", (u["id"],))]
        buscas = [{"criado_em": r["criado_em"], "status": r["status"]} for r in con.execute("SELECT * FROM buscas WHERE user_id = ?", (u["id"],))]
    dados = {"conta": {"nome": u["nome"], "email": "" if u["convidado"] else u["email"], "criada_em": u["criado_em"],
                       "entrada": u["provedor"], "sem_conta": bool(u["convidado"])},
             "perfil": json.loads(perfil["dados"]) if perfil else {}, "vagas": vagas, "buscas": buscas, "exportado_em": agora()}
    return JSONResponse(dados, headers={"Content-Disposition": 'attachment; filename="job-hunter-meus-dados.json"'})


@rota.delete("/api/conta")
def apagar_conta(c: Confirmacao, u=Depends(usuario_atual)):
    if not c.confirmar:
        raise HTTPException(422, M("Confirme para apagar.", "Confirm to delete."))
    with conexao() as con:
        apagar_usuario(con, u["id"])
    return {"ok": True}


@rota.delete("/api/curriculo")
def apagar_curriculo(u=Depends(usuario_atual)):
    """Apaga o currículo e tudo que a IA leu dele; as preferências de busca e as vagas continuam."""
    with conexao() as con:
        r = con.execute("SELECT dados FROM perfis WHERE user_id = ?", (u["id"],)).fetchone()
        atual = json.loads(r["dados"]) if r else {}
        manter = {k: atual[k] for k in ("modelos", "cidades", "aceita_internacional", "pretensao_minima", "fontes") if k in atual}
        con.execute("INSERT OR REPLACE INTO perfis VALUES (?, ?)", (u["id"], json.dumps(manter)))
    return {"ok": True}
