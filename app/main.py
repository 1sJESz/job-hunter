"""Job Hunter: API e aplicação web (SaaS multiusuário).

Rodar localmente:
    pip install -r requirements.txt
    uvicorn app.main:app --reload
    abra http://127.0.0.1:8000

Cada conta tem os próprios dados (perfil, vagas, candidaturas). As notas são
calculadas no servidor pelo mesmo motor testado em scoring/scoring.py.
"""
from __future__ import annotations

import hashlib
import json
import os
import secrets
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Optional

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from app.analise import analisar, extrair_texto_pdf, ia_disponivel
from app.db import PG, conexao, iniciar_banco
from scoring.scoring import PISO_PADRAO, SALARIO_MINIMO, Vaga, chance_unica, indice_match, prioridade

LIMITE_IA_DIA = int(os.environ.get("JOBHUNTER_LIMITE_IA_DIA", "10"))
STATIC = Path(__file__).resolve().parent / "static"
STATUS = ["Nova", "Na fila", "Candidatada", "Entrevista", "Proposta", "Recusada", "Não funciona"]

app = FastAPI(title="Job Hunter", version="1.2.0")

# ---------------------------------------------------------------- banco (app/db.py)

iniciar_banco()


def agora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def hash_senha(senha: str, sal: str) -> str:
    return hashlib.pbkdf2_hmac("sha256", senha.encode(), bytes.fromhex(sal), 200_000).hex()


# ---------------------------------------------------------------- modelos

class Cadastro(BaseModel):
    email: str = Field(min_length=3, max_length=200)
    nome: str = Field(min_length=1, max_length=120)
    senha: str = Field(min_length=6, max_length=200)
    com_exemplos: bool = True


class Login(BaseModel):
    email: str
    senha: str


class Perfil(BaseModel):
    cidade: str = ""
    cidades_locais: str = ""
    piso_remoto_clt: float = SALARIO_MINIMO
    piso_padrao: float = PISO_PADRAO
    frases_prova: list[str] = []
    combinacao_rara: list[str] = []
    limite_diario: int = 25
    curriculo_nome: str = ""
    curriculo_texto: str = ""


class VagaIn(BaseModel):
    titulo: str = Field(min_length=1, max_length=200)
    empresa: str = Field(min_length=1, max_length=200)
    link: str = ""
    plataforma: str = "LinkedIn"
    secao: str = "Nacional"  # Nacional, Internacional, Transição, Local
    direcao: str = ""
    data: str = Field(default_factory=lambda: date.today().isoformat())
    contrato: str = "CLT"
    modelo_trabalho: str = "remoto"
    salario_min: Optional[float] = None
    salario_max: Optional[float] = None
    salario_estimado: bool = False
    cargo: float = 0
    ferramentas: float = 0
    modelo: float = 15
    senioridade: float = 0
    idioma: float = 0
    penalidades: list[tuple[str, float]] = []
    confirmada: bool = True
    candidatos: Optional[int] = None
    horas_desde_publicacao: Optional[float] = None
    origem: str = "busca"
    combinacao_rara: int = 0
    marca_grande_simplificada: bool = False
    generica_entrada: bool = False
    requisitos_faltando: int = 0
    ponto_fraco: str = ""
    observacoes: str = ""
    descricao: str = ""
    analise: Optional[dict] = None


class CurriculoIn(BaseModel):
    nome: str = "curriculo"
    texto: str = ""
    pdf_base64: str = ""


class AnaliseIn(BaseModel):
    titulo: str = ""
    empresa: str = ""
    descricao: str = Field(min_length=20, max_length=30000)


class StatusIn(BaseModel):
    status: str


# ---------------------------------------------------------------- autenticação

def usuario_atual(authorization: str = Header(default="")):
    token = authorization.removeprefix("Bearer ").strip()
    if not token:
        raise HTTPException(401, "Faça login")
    with conexao() as con:
        u = con.execute(
            "SELECT u.* FROM sessions s JOIN users u ON u.id = s.user_id WHERE s.token = ?", (token,)
        ).fetchone()
    if not u:
        raise HTTPException(401, "Sessão expirada")
    return u


def criar_sessao(con, user_id: int) -> str:
    token = secrets.token_urlsafe(32)
    con.execute("INSERT INTO sessions VALUES (?, ?, ?)", (token, user_id, agora()))
    return token


@app.post("/api/auth/cadastro")
def cadastro(dados: Cadastro):
    email = dados.email.strip().lower()
    sal = secrets.token_hex(16)
    with conexao() as con:
        if con.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone():
            raise HTTPException(409, "Este e-mail já tem conta")
        cur = con.execute(
            "INSERT INTO users (email, nome, senha_hash, sal, criado_em) VALUES (?, ?, ?, ?, ?)",
            (email, dados.nome.strip(), hash_senha(dados.senha, sal), sal, agora()),
        )
        uid = cur.lastrowid
        con.execute("INSERT INTO perfis VALUES (?, ?)", (uid, Perfil().model_dump_json()))
        if dados.com_exemplos:
            exemplos = json.loads((Path(__file__).resolve().parent.parent / "data" / "vagas_exemplo.json").read_text("utf-8"))
            for i, ex in enumerate(exemplos):
                vin = VagaIn(**{k: v for k, v in ex.items() if k in VagaIn.model_fields})
                st = ["Candidatada", "Na fila", "Entrevista", "Nova", "Candidatada", "Recusada", "Não funciona"][i % 7]
                con.execute(
                    "INSERT INTO vagas (user_id, dados, status, criado_em, atualizado_em) VALUES (?, ?, ?, ?, ?)",
                    (uid, vin.model_dump_json(), st, agora(), agora()),
                )
        token = criar_sessao(con, uid)
    return {"token": token, "nome": dados.nome.strip(), "email": email}


@app.post("/api/auth/login")
def login(dados: Login):
    with conexao() as con:
        u = con.execute("SELECT * FROM users WHERE email = ?", (dados.email.strip().lower(),)).fetchone()
        if not u or not secrets.compare_digest(u["senha_hash"], hash_senha(dados.senha, u["sal"])):
            raise HTTPException(401, "E-mail ou senha incorretos")
        token = criar_sessao(con, u["id"])
    return {"token": token, "nome": u["nome"], "email": u["email"]}


@app.post("/api/auth/sair")
def sair(authorization: str = Header(default="")):
    with conexao() as con:
        con.execute("DELETE FROM sessions WHERE token = ?", (authorization.removeprefix("Bearer ").strip(),))
    return {"ok": True}


@app.get("/api/me")
def me(u=Depends(usuario_atual)):
    with conexao() as con:
        restantes = max(0, LIMITE_IA_DIA - usadas_hoje(con, u["id"])) if ia_disponivel() else 0
    return {"nome": u["nome"], "email": u["email"], "ia_restantes_hoje": restantes, "limite_ia_dia": LIMITE_IA_DIA}


# ---------------------------------------------------------------- perfil

def ler_perfil(con, uid: int) -> Perfil:
    row = con.execute("SELECT dados FROM perfis WHERE user_id = ?", (uid,)).fetchone()
    return Perfil(**json.loads(row["dados"])) if row else Perfil()


@app.get("/api/perfil")
def get_perfil(u=Depends(usuario_atual)):
    with conexao() as con:
        return ler_perfil(con, u["id"])


@app.put("/api/perfil")
def put_perfil(p: Perfil, u=Depends(usuario_atual)):
    with conexao() as con:
        con.execute("INSERT OR REPLACE INTO perfis VALUES (?, ?)", (u["id"], p.model_dump_json()))
    return p


# ---------------------------------------------------------------- vagas

def pontuar(v: VagaIn, perfil: Perfil) -> dict:
    campos = {k: getattr(v, k) for k in Vaga.__dataclass_fields__ if hasattr(v, k)}
    campos["penalidades"] = [tuple(p) for p in v.penalidades]
    campos["piso_remoto_clt"], campos["piso_padrao"] = perfil.piso_remoto_clt, perfil.piso_padrao
    vaga = Vaga(**campos)
    m, c = indice_match(vaga), chance_unica(vaga)
    return {"indice": m["indice"], "faixa": m["faixa"], "decomposicao": m["decomposicao"],
            "chance": c["chance"], "motivo_chance": c["motivo"], "prioridade": prioridade(vaga)}


def serializar(row, perfil: Perfil) -> dict:
    v = VagaIn(**json.loads(row["dados"]))
    return {"id": row["id"], "status": row["status"], "criado_em": row["criado_em"],
            "atualizado_em": row["atualizado_em"], **v.model_dump(), **pontuar(v, perfil)}


def buscar_vaga(con, uid: int, vid: int):
    row = con.execute("SELECT * FROM vagas WHERE id = ? AND user_id = ?", (vid, uid)).fetchone()
    if not row:
        raise HTTPException(404, "Vaga não encontrada")
    return row


@app.get("/api/vagas")
def listar_vagas(status: Optional[str] = None, u=Depends(usuario_atual)):
    with conexao() as con:
        perfil = ler_perfil(con, u["id"])
        sql, args = "SELECT * FROM vagas WHERE user_id = ?", [u["id"]]
        if status:
            sql += " AND status = ?"
            args.append(status)
        vagas = [serializar(r, perfil) for r in con.execute(sql, args)]
    return sorted(vagas, key=lambda x: -x["prioridade"])


@app.post("/api/vagas/previa")
def previa(v: VagaIn, u=Depends(usuario_atual)):
    with conexao() as con:
        return pontuar(v, ler_perfil(con, u["id"]))


def chave(v: VagaIn) -> str:
    norm = lambda s: " ".join(s.lower().replace("ltda", "").replace("s.a.", "").split())
    return f"{norm(v.empresa)}|{norm(v.titulo)}"


@app.post("/api/vagas", status_code=201)
def criar_vaga(v: VagaIn, u=Depends(usuario_atual)):
    with conexao() as con:
        for r in con.execute("SELECT dados FROM vagas WHERE user_id = ?", (u["id"],)):
            if chave(VagaIn(**json.loads(r["dados"]))) == chave(v):
                raise HTTPException(409, "Vaga duplicada: mesma empresa e mesmo título")
        cur = con.execute(
            "INSERT INTO vagas (user_id, dados, status, criado_em, atualizado_em) VALUES (?, ?, 'Nova', ?, ?)",
            (u["id"], v.model_dump_json(), agora(), agora()),
        )
        return serializar(buscar_vaga(con, u["id"], cur.lastrowid), ler_perfil(con, u["id"]))


@app.put("/api/vagas/{vid}")
def editar_vaga(vid: int, v: VagaIn, u=Depends(usuario_atual)):
    with conexao() as con:
        buscar_vaga(con, u["id"], vid)
        con.execute("UPDATE vagas SET dados = ?, atualizado_em = ? WHERE id = ?", (v.model_dump_json(), agora(), vid))
        return serializar(buscar_vaga(con, u["id"], vid), ler_perfil(con, u["id"]))


@app.patch("/api/vagas/{vid}/status")
def mudar_status(vid: int, s: StatusIn, u=Depends(usuario_atual)):
    if s.status not in STATUS:
        raise HTTPException(422, f"Status inválido. Use: {', '.join(STATUS)}")
    with conexao() as con:
        buscar_vaga(con, u["id"], vid)
        con.execute("UPDATE vagas SET status = ?, atualizado_em = ? WHERE id = ?", (s.status, agora(), vid))
        return serializar(buscar_vaga(con, u["id"], vid), ler_perfil(con, u["id"]))


@app.delete("/api/vagas/{vid}")
def apagar_vaga(vid: int, u=Depends(usuario_atual)):
    with conexao() as con:
        buscar_vaga(con, u["id"], vid)
        con.execute("DELETE FROM vagas WHERE id = ?", (vid,))
    return {"ok": True}


# ---------------------------------------------------------------- currículo e análise automática

@app.post("/api/curriculo")
def enviar_curriculo(c: CurriculoIn, u=Depends(usuario_atual)):
    texto = c.texto.strip()
    if c.pdf_base64:
        try:
            texto = extrair_texto_pdf(c.pdf_base64)
        except Exception:
            raise HTTPException(422, "Não consegui ler esse PDF. Cole o texto do currículo.")
    if len(texto) < 200:
        raise HTTPException(422, "O currículo precisa ter pelo menos 200 caracteres de texto.")
    with conexao() as con:
        p = ler_perfil(con, u["id"])
        p.curriculo_nome, p.curriculo_texto = c.nome[:120], texto[:30000]
        con.execute("INSERT OR REPLACE INTO perfis VALUES (?, ?)", (u["id"], p.model_dump_json()))
    return {"nome": p.curriculo_nome, "caracteres": len(p.curriculo_texto)}


def usadas_hoje(con, uid: int) -> int:
    r = con.execute("SELECT n FROM uso_ia WHERE user_id = ? AND dia = ?", (uid, date.today().isoformat())).fetchone()
    return int(r["n"]) if r else 0


def analisar_com_limite(con, uid: int, cv: str, descricao: str, titulo: str, empresa: str, rara: list[str]) -> dict:
    """Usa a IA até o limite diário por conta; depois, a heurística local (sem custo)."""
    if ia_disponivel() and usadas_hoje(con, uid) < LIMITE_IA_DIA:
        con.execute(
            "INSERT INTO uso_ia VALUES (?, ?, 1) ON CONFLICT (user_id, dia) DO UPDATE SET n = uso_ia.n + 1",
            (uid, date.today().isoformat()),
        )
        return analisar(cv, descricao, titulo, empresa, rara)
    r = analisar(cv, descricao, titulo, empresa, rara, usar_ia=False)
    if ia_disponivel():
        r["motor"] += f" (limite de {LIMITE_IA_DIA} análises com IA por dia atingido)"
    return r


def aplicar_analise(v: VagaIn, a: dict) -> VagaIn:
    dados = v.model_dump()
    dados.update(a["notas"])
    dados.update(penalidades=a["penalidades"], combinacao_rara=a["combinacao_rara"],
                 requisitos_faltando=a["requisitos_faltando"], analise=a)
    if a.get("pontos_fracos"):
        dados["ponto_fraco"] = a["pontos_fracos"][0]
    return VagaIn(**dados)


@app.post("/api/analise")
def analisar_texto(a: AnaliseIn, u=Depends(usuario_atual)):
    with conexao() as con:
        p = ler_perfil(con, u["id"])
        if not p.curriculo_texto:
            raise HTTPException(422, "Envie seu currículo no Perfil antes de analisar vagas.")
        return analisar_com_limite(con, u["id"], p.curriculo_texto, a.descricao, a.titulo, a.empresa, p.combinacao_rara)


@app.post("/api/vagas/{vid}/analisar")
def analisar_vaga(vid: int, u=Depends(usuario_atual)):
    with conexao() as con:
        row = buscar_vaga(con, u["id"], vid)
        p = ler_perfil(con, u["id"])
        v = VagaIn(**json.loads(row["dados"]))
        if not p.curriculo_texto:
            raise HTTPException(422, "Envie seu currículo no Perfil antes de analisar vagas.")
        if len(v.descricao.strip()) < 20:
            raise HTTPException(422, "Cole a descrição da vaga antes de analisar.")
        v = aplicar_analise(v, analisar_com_limite(con, u["id"], p.curriculo_texto, v.descricao, v.titulo, v.empresa, p.combinacao_rara))
        con.execute("UPDATE vagas SET dados = ?, atualizado_em = ? WHERE id = ?", (v.model_dump_json(), agora(), vid))
        return serializar(buscar_vaga(con, u["id"], vid), p)


# ---------------------------------------------------------------- painel

@app.get("/api/painel")
def painel(u=Depends(usuario_atual)):
    vagas = listar_vagas(None, u)
    por_status = {s: sum(1 for v in vagas if v["status"] == s) for s in STATUS}
    enviadas = sum(por_status[s] for s in ["Candidatada", "Entrevista", "Proposta", "Recusada"])
    respostas = por_status["Entrevista"] + por_status["Proposta"] + por_status["Recusada"]
    return {
        "total": len(vagas),
        "por_status": por_status,
        "candidaturas": enviadas,
        "entrevistas": por_status["Entrevista"] + por_status["Proposta"],
        "taxa_resposta": round(100 * respostas / enviadas, 1) if enviadas else 0,
        "indice_medio": round(sum(v["indice"] for v in vagas) / len(vagas), 1) if vagas else 0,
        "por_chance": {str(k): sum(1 for v in vagas if v["chance"] == k) for k in range(1, 6)},
        "top": vagas[:5],
    }


@app.get("/api/health")
def health():
    return {"ok": True, "app": "job-hunter", "versao": app.version, "ia": ia_disponivel(), "banco": "postgres" if PG else "sqlite"}


@app.get("/", response_class=HTMLResponse)
def index():
    corpo = (STATIC / "index.html").read_text(encoding="utf-8")
    return f'<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">{corpo}</html>'

