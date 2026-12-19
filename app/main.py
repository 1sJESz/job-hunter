"""Job Hunter: API e site (SaaS multiusuário).

Rodar localmente:
    pip install -r requirements.txt
    uvicorn app.main:app --reload
    abra http://127.0.0.1:8000

Fluxo: a pessoa cria a conta e envia o currículo; a IA monta o perfil; a busca
consulta sites de vagas reais, a IA resume cada vaga e compara com o perfil, e o
motor de scoring/scoring.py calcula o índice de match e a chance de destaque.
"""
from __future__ import annotations

import io
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app import ats as ats_mod
from app import busca as B
from app import contas
from app import fontes as F
from app.comum import HORAS_CONVIDADO, LINGUA, M, agora, limpar_expirados, usuario_atual
from app.analise import anonimizar, analisar_lote, extrair_perfil, extrair_texto_arquivo, extrair_texto_pdf, pdf_sem_texto, gerar_carta, ia_disponivel, limpar, provedor
from app.db import PG, conexao, iniciar_banco

STATIC = Path(__file__).resolve().parent / "static"
STATUS = ["Encontrada", "Salva", "Candidatada", "Entrevista", "Proposta", "Encerrada", "Descartada"]
FUNIL = ["Salva", "Candidatada", "Entrevista", "Proposta", "Encerrada"]

app = FastAPI(title="Job Hunter", version="2.6.0")
app.mount("/static", StaticFiles(directory=STATIC), name="static")
iniciar_banco()
limpar_expirados(forcar=True)  # ao ligar o servidor, já apaga convidados e sessões vencidos
app.include_router(contas.rota)

CSP = ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
       "font-src 'self' https://fonts.gstatic.com; img-src 'self' data: blob: https:; connect-src 'self'; "
       "frame-ancestors 'none'; base-uri 'self'; form-action 'self'")


@app.middleware("http")
async def lingua_e_seguranca(request: Request, call_next):
    LINGUA.set("en" if request.headers.get("x-lang", "").lower().startswith("en") else "pt")
    resp = await call_next(request)
    resp.headers.setdefault("Content-Security-Policy", CSP)
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    resp.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    if request.headers.get("x-forwarded-proto") == "https":
        resp.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    if request.url.path.startswith("/api/"):
        resp.headers["Cache-Control"] = "no-store"
    return resp



# ---------------------------------------------------------------- modelos

class Idioma(BaseModel):
    idioma: str
    nivel: str = ""


class PerfilIn(BaseModel):
    nome: str = ""
    titulo: str = ""
    resumo: str = ""
    senioridade: str = "Pleno"
    anos_experiencia: int = 0
    competencias: list[str] = []
    ferramentas: list[str] = []
    idiomas: list[Idioma] = []
    formacao: list[str] = []
    cargos_alvo: list[str] = []
    combinacao_rara: list[str] = []
    destaques: list[str] = []
    cidade: str = ""
    estado: str = ""
    modelos: list[str] = ["remoto"]
    cidades: list[str] = []
    aceita_internacional: bool = True
    pretensao_minima: float = 0
    max_dias: int = 14
    fontes: list[str] = B.FONTES_PADRAO


class CurriculoIn(BaseModel):
    nome: str = "curriculo"
    texto: str = ""
    pdf_base64: str = ""


class VagaManual(BaseModel):
    titulo: str = Field(min_length=2, max_length=200)
    empresa: str = Field(min_length=1, max_length=200)
    url: str = ""
    local: str = ""
    modelo: str = ""
    descricao: str = Field(min_length=40, max_length=30000)


class VagaPatch(BaseModel):
    status: Optional[str] = None
    observacoes: Optional[str] = None


@app.get("/api/me")
def me(u=Depends(usuario_atual)):
    with conexao() as con:
        p = B.ler_perfil(con, u["id"])
        restantes = B.ia_restante(con, u["id"])
    return {"nome": u["nome"], "email": "" if u["convidado"] else u["email"], "tem_curriculo": bool(p.get("curriculo_texto")),
            "convidado": bool(u["convidado"]), "horas_convidado": HORAS_CONVIDADO, "avatar": p.get("avatar", ""), "entrada": u["provedor"],
            "ia": ia_disponivel(), "ia_restante_hoje": restantes, "limite_ia_dia": B.LIMITE_IA_DIA}


# ---------------------------------------------------------------- perfil e currículo

def perfil_publico(p: dict) -> dict:
    base = PerfilIn(**{k: v for k, v in p.items() if k in PerfilIn.model_fields}).model_dump()
    base.update(curriculo_nome=p.get("curriculo_nome", ""), curriculo_caracteres=len(p.get("curriculo_texto", "")),
                perfil_motor=p.get("perfil_motor", ""), atualizado_em=p.get("atualizado_em", ""))
    return base


@app.get("/api/perfil")
def get_perfil(u=Depends(usuario_atual)):
    with conexao() as con:
        return perfil_publico(B.ler_perfil(con, u["id"]))


@app.put("/api/perfil")
def put_perfil(p: PerfilIn, u=Depends(usuario_atual)):
    with conexao() as con:
        atual = B.ler_perfil(con, u["id"])
        atual.update(p.model_dump())
        atual["modelos"] = [m for m in atual["modelos"] if m in ("remoto", "hibrido", "presencial")] or ["remoto"]
        atual["atualizado_em"] = agora()
        con.execute("INSERT OR REPLACE INTO perfis VALUES (?, ?)", (u["id"], json.dumps(atual, ensure_ascii=False)))
        return perfil_publico(atual)


SEM_TEXTO = ("Este PDF não tem texto, só imagem (acontece com PDF escaneado ou impresso pela impressora \"Microsoft Print to PDF\"). "
             "Nenhum ATS consegue ler. Gere de novo escolhendo \"Salvar como PDF\" no destino da impressão, ou envie em Word (.docx).",
             "This PDF has no text, only an image (scanned, or printed with \"Microsoft Print to PDF\"). No ATS can read it. "
             "Export it again choosing \"Save as PDF\" as the destination, or upload it as Word (.docx).")


def ler_arquivo(conteudo_base64: str, nome: str = "") -> str:
    """Lê PDF, DOCX, MD ou TXT e explica o problema quando o arquivo não tem texto."""
    if pdf_sem_texto(conteudo_base64):
        raise HTTPException(422, M(*SEM_TEXTO))
    try:
        return extrair_texto_arquivo(conteudo_base64, nome)
    except Exception:
        raise HTTPException(422, M("Não consegui ler esse arquivo. Envie PDF com texto, Word (.docx), Markdown (.md) ou texto (.txt).",
                                   "Could not read this file. Upload a text-based PDF, Word (.docx), Markdown (.md) or text (.txt)."))


@app.post("/api/curriculo")
def enviar_curriculo(c: CurriculoIn, u=Depends(usuario_atual)):
    texto = c.texto.strip()
    if c.pdf_base64:
        texto = ler_arquivo(c.pdf_base64, c.nome)
    if len(texto) < 200:
        raise HTTPException(422, M("Não encontrei texto suficiente no currículo. Se o PDF for uma imagem escaneada, envie uma versão com texto.", "Not enough text found in the résumé. If the PDF is a scanned image, upload a text-based version."))
    texto, removidos = anonimizar(texto)  # e-mail, telefone, CPF, CEP e links saem antes de guardar ou mandar para a IA
    with conexao() as con:
        atual = B.ler_perfil(con, u["id"])
        usar_ia = B.ia_restante(con, u["id"]) > 0
        if usar_ia:
            B.registrar_uso(con, u["id"])
    novo = extrair_perfil(texto, usar_ia=usar_ia, lingua=LINGUA.get())
    motor = novo.pop("motor")
    # preferências que a pessoa já definiu continuam valendo
    for k in ("modelos", "cidades", "aceita_internacional", "pretensao_minima", "fontes"):
        if k in atual:
            novo[k] = atual[k]
    if not novo.get("cidades") and novo.get("cidade"):
        novo["cidades"] = [novo["cidade"]]
    tem_ingles = any(i["idioma"].lower().startswith(("ingl", "engl")) for i in novo.get("idiomas", []))
    novo.setdefault("aceita_internacional", tem_ingles)
    novo.update(curriculo_nome=c.nome[:120], curriculo_texto=texto[:30000], perfil_motor=motor, atualizado_em=agora())
    novo["nome"] = novo.get("nome") or atual.get("nome") or u["nome"]
    with conexao() as con:
        con.execute("INSERT OR REPLACE INTO perfis VALUES (?, ?)", (u["id"], json.dumps(novo, ensure_ascii=False)))
    resposta = perfil_publico(novo)
    resposta["removidos"] = removidos
    return resposta


class AtsIn(BaseModel):
    pdf_base64: str = ""
    nome: str = ""
    texto: str = ""
    vaga: str = ""
    usar_salvo: bool = False


@app.post("/api/ats")
def verificar_ats(d: AtsIn, u=Depends(usuario_atual)):
    """Verificador de currículo para ATS. O arquivo enviado aqui não é guardado: é lido, avaliado e descartado."""
    contato_removido = False
    texto = d.texto.strip()
    if d.usar_salvo:
        with conexao() as con:
            texto = B.ler_perfil(con, u["id"]).get("curriculo_texto", "")
        contato_removido = True  # o currículo salvo já está sem e-mail e telefone
    elif d.pdf_base64:
        texto = ler_arquivo(d.pdf_base64, d.nome)
    if not texto:
        raise HTTPException(422, M("Envie um currículo (PDF, Word, Markdown ou texto) ou use o currículo salvo no perfil.", "Upload a résumé (PDF, Word, Markdown or text) or use the one saved in your profile."))
    with conexao() as con:
        usar_ia = B.ia_restante(con, u["id"]) > 0
        if usar_ia:
            B.registrar_uso(con, u["id"])
    seguro, _ = anonimizar(texto)  # a IA recebe o texto sem contatos
    r = ats_mod.analisar(texto, d.vaga, LINGUA.get(), contato_removido, usar_ia=False)
    r["ia"] = ats_mod.revisao_ia(seguro, d.vaga, LINGUA.get()) if usar_ia else None
    r["leitura"].pop("email", None); r["leitura"].pop("telefone", None)
    # histórico: compara com o teste anterior e guarda só o resumo (nada do texto do currículo)
    resumo = {"quando": agora(), "arquivo": (d.nome or ("currículo salvo" if d.usar_salvo else "texto"))[:80], "nota": r["nota_geral"],
              "plataformas": {p["chave"]: p["nota"] for p in r["plataformas"]}, "regras": {x["regra"]: x["ok"] for x in r["regras"]}}
    with conexao() as con:
        perfil = B.ler_perfil(con, u["id"])
        hist = perfil.get("ats_historico", [])
        r["anterior"] = hist[-1] if hist else None
        perfil["ats_historico"] = (hist + [resumo])[-10:]
        con.execute("INSERT OR REPLACE INTO perfis VALUES (?, ?)", (u["id"], json.dumps(perfil, ensure_ascii=False)))
    r["historico"] = perfil["ats_historico"]
    return r


class AdaptarIn(AtsIn):
    idioma: str = "en"


@app.post("/api/ats/adaptar")
def adaptar_curriculo(d: AdaptarIn, u=Depends(usuario_atual)):
    """Reescreve o currículo em inglês, espanhol ou português, no padrão ATS, sem inventar nada."""
    if d.idioma not in ("en", "es", "pt"):
        raise HTTPException(422, M("Idioma inválido.", "Invalid language."))
    texto = d.texto.strip()
    if d.usar_salvo:
        with conexao() as con:
            texto = B.ler_perfil(con, u["id"]).get("curriculo_texto", "")
    elif d.pdf_base64:
        texto = ler_arquivo(d.pdf_base64, d.nome)
    if len(texto) < 200:
        raise HTTPException(422, M("O texto é curto demais para montar um currículo. Escreva ou fale um pouco mais sobre a sua experiência.", "The text is too short to build a résumé. Write or say a bit more about your experience."))
    if not ia_disponivel():
        raise HTTPException(503, M("A adaptação precisa da IA, que não está configurada neste servidor.", "Adapting needs the AI, which is not set up on this server."))
    with conexao() as con:
        if B.ia_restante(con, u["id"]) <= 0:
            raise HTTPException(429, M("Você usou todas as análises com IA de hoje. Tente amanhã.", "You have used all of today's AI analyses. Try again tomorrow."))
        B.registrar_uso(con, u["id"])
    try:
        return ats_mod.adaptar(texto, d.idioma, d.vaga)
    except Exception:
        raise HTTPException(502, M("A IA não respondeu agora. Tente de novo em alguns minutos.", "The AI did not respond. Try again in a few minutes."))


class ExportarCvIn(BaseModel):
    cv: dict
    formato: str = "pdf"


@app.post("/api/ats/exportar")
def exportar_curriculo(d: ExportarCvIn, u=Depends(usuario_atual)):
    """Gera o currículo adaptado como PDF com texto de verdade (lido por ATS) ou Word (.docx)."""
    if d.formato not in ("pdf", "docx"):
        raise HTTPException(422, M("Formato inválido.", "Invalid format."))
    conteudo = ats_mod.gerar_pdf(d.cv) if d.formato == "pdf" else ats_mod.gerar_docx(d.cv)
    nome = re.sub(r"[^A-Za-z0-9]+", "_", (d.cv.get("nome") or "Curriculo")).strip("_") + "_" + str(d.cv.get("idioma", "pt")).upper()
    tipo = "application/pdf" if d.formato == "pdf" else "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    return StreamingResponse(io.BytesIO(conteudo), media_type=tipo, headers={"Content-Disposition": f'attachment; filename="{nome}.{d.formato}"'})


@app.get("/api/fontes")
def listar_fontes():
    return F.fontes_disponiveis()


# ---------------------------------------------------------------- busca

class BuscaIn(BaseModel):
    """Filtros escolhidos na tela antes de buscar; ficam salvos no perfil para a próxima vez."""
    lingua: str = "pt"
    max_dias: Optional[int] = None          # só vagas publicadas nos últimos N dias (0 = qualquer data)
    modelos: Optional[list[str]] = None     # remoto, hibrido, presencial
    aceita_internacional: Optional[bool] = None


@app.post("/api/buscas")
def nova_busca(b: Optional[BuscaIn] = None, u=Depends(usuario_atual)):
    with conexao() as con:
        p = B.ler_perfil(con, u["id"])
    if not p.get("curriculo_texto"):
        raise HTTPException(422, M("Envie seu currículo primeiro: é com ele que a busca encontra as vagas certas.", "Upload your résumé first: the search uses it to find the right jobs."))
    if b:  # guarda os filtros da tela no perfil, para a busca usar e a tela lembrar
        if b.max_dias is not None:
            p["max_dias"] = max(0, min(int(b.max_dias), 90))
        if b.modelos is not None:
            p["modelos"] = [m for m in b.modelos if m in ("remoto", "hibrido", "presencial")] or ["remoto"]
        if b.aceita_internacional is not None:
            p["aceita_internacional"] = bool(b.aceita_internacional)
        with conexao() as con:
            con.execute("INSERT OR REPLACE INTO perfis VALUES (?, ?)", (u["id"], json.dumps(p, ensure_ascii=False)))
    return {"id": B.iniciar(u["id"], "en" if (b and b.lingua == "en") else LINGUA.get())}


class AvatarIn(BaseModel):
    imagem: str = Field(default="", max_length=90_000)  # data URL pequena (o site reduz para 160 x 160)


@app.put("/api/perfil/avatar")
def salvar_avatar(a: AvatarIn, u=Depends(usuario_atual)):
    """Foto ou desenho da pessoa, guardado no próprio perfil. Vazio remove."""
    if a.imagem and not re.match(r"^data:image/(png|jpeg|webp);base64,[A-Za-z0-9+/=]+$", a.imagem):
        raise HTTPException(422, M("Envie uma imagem PNG, JPG ou WebP.", "Upload a PNG, JPG or WebP image."))
    with conexao() as con:
        p = B.ler_perfil(con, u["id"])
        p["avatar"] = a.imagem
        con.execute("INSERT OR REPLACE INTO perfis VALUES (?, ?)", (u["id"], json.dumps(p, ensure_ascii=False)))
    return {"ok": True}


def busca_publica(row) -> dict:
    return {"id": row["id"], "status": row["status"], "criado_em": row["criado_em"],
            "atualizado_em": row["atualizado_em"], **json.loads(row["progresso"])}


@app.get("/api/buscas/ultima")
def ultima_busca(u=Depends(usuario_atual)):
    with conexao() as con:
        row = con.execute("SELECT * FROM buscas WHERE user_id = ? ORDER BY id DESC", (u["id"],)).fetchone()
    return busca_publica(row) if row else None


@app.get("/api/buscas/{bid}")
def ver_busca(bid: int, u=Depends(usuario_atual)):
    with conexao() as con:
        row = con.execute("SELECT * FROM buscas WHERE id = ? AND user_id = ?", (bid, u["id"])).fetchone()
    if not row:
        raise HTTPException(404, M("Busca não encontrada", "Search not found"))
    return busca_publica(row)


# ---------------------------------------------------------------- vagas

def serializar(row, perfil: dict) -> dict:
    v = json.loads(row["dados"])
    v.pop("busca_id", None)
    return {"id": row["id"], "status": row["status"], "criado_em": row["criado_em"], "atualizado_em": row["atualizado_em"],
            **v, **B.pontuar(v, perfil, LINGUA.get())}


def buscar_vaga(con, uid: int, vid: int):
    row = con.execute("SELECT * FROM vagas WHERE id = ? AND user_id = ?", (vid, uid)).fetchone()
    if not row:
        raise HTTPException(404, M("Vaga não encontrada", "Job not found"))
    return row


def todas(uid: int, status: Optional[str] = None) -> list[dict]:
    with conexao() as con:
        perfil = B.ler_perfil(con, uid)
        sql, args = "SELECT * FROM vagas WHERE user_id = ?", [uid]
        if status:
            sql += " AND status = ?"
            args.append(status)
        vagas = [serializar(r, perfil) for r in con.execute(sql, args)]
    # vagas analisadas pela IA vêm antes das que só tiveram a análise rápida (que costuma ser otimista);
    # vagas com alerta de golpe vão para o fim
    peso = lambda x: (0.3 if (x.get("analise") or {}).get("alerta") else 1) * (1 if (x.get("analise") or {}).get("ia") else 0.85)
    return sorted(vagas, key=lambda x: (-x["prioridade"] * peso(x), -x["indice"]))


@app.get("/api/vagas")
def listar_vagas(status: Optional[str] = None, u=Depends(usuario_atual)):
    return todas(u["id"], status)


@app.patch("/api/vagas/{vid}")
def editar_vaga(vid: int, d: VagaPatch, u=Depends(usuario_atual)):
    if d.status is not None and d.status not in STATUS:
        raise HTTPException(422, M("Status inválido", "Invalid status") + f": {', '.join(STATUS)}")
    with conexao() as con:
        row = buscar_vaga(con, u["id"], vid)
        dados = json.loads(row["dados"])
        status = d.status or row["status"]
        if d.observacoes is not None:
            dados["observacoes"] = d.observacoes[:2000]
        if d.status == "Candidatada" and not dados.get("candidatada_em"):
            dados["candidatada_em"] = agora()
        con.execute("UPDATE vagas SET dados = ?, status = ?, atualizado_em = ? WHERE id = ?",
                    (json.dumps(dados, ensure_ascii=False), status, agora(), vid))
        return serializar(buscar_vaga(con, u["id"], vid), B.ler_perfil(con, u["id"]))


@app.delete("/api/vagas/{vid}")
def apagar_vaga(vid: int, u=Depends(usuario_atual)):
    with conexao() as con:
        buscar_vaga(con, u["id"], vid)
        con.execute("DELETE FROM vagas WHERE id = ?", (vid,))
    return {"ok": True}


def _analisar_uma(con, uid: int, perfil: dict, v: dict) -> dict:
    usar = B.ia_restante(con, uid) > 0
    if usar:
        B.registrar_uso(con, uid)
    return analisar_lote(perfil, [v], usar_ia=usar, lingua=LINGUA.get())[0]


@app.post("/api/vagas/{vid}/analisar")
def reanalisar(vid: int, u=Depends(usuario_atual)):
    with conexao() as con:
        row = buscar_vaga(con, u["id"], vid)
        perfil = B.ler_perfil(con, u["id"])
        v = json.loads(row["dados"])
        if B.ia_restante(con, u["id"]) <= 0:
            raise HTTPException(429, M("Você usou todas as análises com IA de hoje. Amanhã o limite renova.", "You used all of today's AI analyses. The limit resets tomorrow."))
        v["analise"] = _analisar_uma(con, u["id"], perfil, v)
        con.execute("UPDATE vagas SET dados = ?, atualizado_em = ? WHERE id = ?", (json.dumps(v, ensure_ascii=False), agora(), vid))
        return serializar(buscar_vaga(con, u["id"], vid), perfil)


@app.post("/api/vagas/manual", status_code=201)
def adicionar_manual(d: VagaManual, u=Depends(usuario_atual)):
    v = {"fonte": "Manual", "id_externo": "", "titulo": d.titulo.strip(), "empresa": d.empresa.strip(), "local": d.local,
         "modelo": d.modelo if d.modelo in ("remoto", "hibrido", "presencial") else "", "url": d.url.strip(),
         "descricao": d.descricao.strip(), "publicado_em": "", "salario_texto": "", "candidatos": None, "logo": "",
         "origem": "pagina_carreira", "encontrada_em": agora()}
    with conexao() as con:
        perfil = B.ler_perfil(con, u["id"])
        if not perfil.get("curriculo_texto"):
            raise HTTPException(422, M("Envie seu currículo primeiro.", "Upload your résumé first."))
        for r in con.execute("SELECT dados FROM vagas WHERE user_id = ?", (u["id"],)):
            if B.chave(json.loads(r["dados"])) == B.chave(v):
                raise HTTPException(409, M("Essa vaga já está na sua lista.", "This job is already on your list."))
        v["analise"] = _analisar_uma(con, u["id"], perfil, v)
        cur = con.execute("INSERT INTO vagas (user_id, dados, status, criado_em, atualizado_em) VALUES (?, ?, 'Salva', ?, ?)",
                          (u["id"], json.dumps(v, ensure_ascii=False), agora(), agora()))
        return serializar(buscar_vaga(con, u["id"], cur.lastrowid), perfil)


@app.post("/api/vagas/{vid}/carta")
def carta(vid: int, u=Depends(usuario_atual)):
    with conexao() as con:
        row = buscar_vaga(con, u["id"], vid)
        perfil = B.ler_perfil(con, u["id"])
        usar = B.ia_restante(con, u["id"]) > 0
        if usar:
            B.registrar_uso(con, u["id"])
    return gerar_carta(perfil, json.loads(row["dados"]), usar_ia=usar, lingua=LINGUA.get())


# ---------------------------------------------------------------- exportar para Excel

COLUNAS = [("Encontrada em", "Found on", 14), ("Status", "Status", 13), ("Cargo", "Job title", 38), ("Empresa", "Company", 26),
           ("Fonte", "Source", 11), ("Local", "Location", 24), ("Modelo", "Work model", 11), ("Contrato", "Contract", 12),
           ("Salário", "Salary", 20), ("Match (%)", "Match (%)", 10), ("Faixa", "Fit", 18), ("Chance (1-5)", "Chance (1-5)", 11),
           ("Candidatos", "Applicants", 11), ("Resumo da vaga", "Job summary", 60), ("Encaixe", "Fit summary", 50),
           ("Pontos fortes", "Strengths", 60), ("Pontos fracos", "Gaps", 60), ("Requisitos que faltam", "Missing requirements", 45),
           ("Palavras-chave para o currículo", "Résumé keywords", 40), ("Dica", "Tip", 50), ("Link", "Link", 45),
           ("Análise", "Analysis", 22), ("Candidatada em", "Applied on", 14), ("Observações", "Notes", 40)]
STATUS_EN = {"Encontrada": "Found", "Salva": "Saved", "Candidatada": "Applied", "Entrevista": "Interview", "Proposta": "Offer",
             "Encerrada": "Closed", "Descartada": "Dismissed"}
FAIXAS_NOME = {"excelente": ("Encaixe excelente", "Excellent fit"), "bom": ("Bom encaixe", "Good fit"),
               "parcial": ("Encaixe parcial", "Partial fit"), "baixo": ("Encaixe baixo", "Low fit")}


def _salario(v: dict) -> str:
    a = v.get("analise") or {}
    if v.get("salario_texto"):
        return v["salario_texto"]
    mn, mx = a.get("salario_min"), a.get("salario_max")
    if not (mn or mx):
        return "Não informado"
    txt = f"R$ {mn or mx:,.0f}".replace(",", ".") + (f" a {mx:,.0f}".replace(",", ".") if mx and mn and mx != mn else "")
    return txt + (" (estimado)" if a.get("salario_estimado") else "")


@app.get("/api/vagas/exportar.xlsx")
def exportar(lingua: str = "", u=Depends(usuario_atual)):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    if lingua in ("pt", "en"):
        LINGUA.set(lingua)
    en = LINGUA.get() == "en"
    vagas = [v for v in todas(u["id"]) if v["status"] != "Descartada"]
    wb = Workbook()
    ws = wb.active
    ws.title = "Jobs" if en else "Vagas"
    ws.append([c[1] if en else c[0] for c in COLUNAS])
    for i, (_, _, larg) in enumerate(COLUNAS, 1):
        cel = ws.cell(row=1, column=i)
        cel.font = Font(bold=True, color="FFFFFF")
        cel.fill = PatternFill("solid", fgColor="302A24")
        cel.alignment = Alignment(vertical="center", wrap_text=True)
        ws.column_dimensions[get_column_letter(i)].width = larg
    ws.row_dimensions[1].height = 30
    juntar = lambda xs: "\n".join(f"• {x}" for x in xs)
    for v in vagas:
        a = v.get("analise") or {}
        faltam = [q["requisito"] for q in a.get("requisitos", []) if q.get("atende") == "nao"]
        nomes_modelo = {"remoto": ("Remoto", "Remote"), "hibrido": ("Híbrido", "Hybrid"), "presencial": ("Presencial", "On-site")}
        modelo = nomes_modelo.get(v.get("modelo", ""), ("Não informado", "Not stated"))[en]
        ws.append([(v.get("encontrada_em") or v["criado_em"])[:10], STATUS_EN.get(v["status"], v["status"]) if en else v["status"],
                   v.get("titulo"), v.get("empresa"), v.get("fonte"), v.get("local"), modelo, a.get("contrato", ""), _salario(v),
                   v["indice"], FAIXAS_NOME.get(v["faixa"], ("", ""))[en], v["chance"],
                   v.get("candidatos"), a.get("resumo_vaga", ""), a.get("encaixe", ""), juntar(a.get("pontos_fortes", [])),
                   juntar(a.get("pontos_fracos", [])), juntar(faltam), ", ".join(a.get("palavras_chave_faltando", [])),
                   a.get("dica", ""), v.get("url", ""), a.get("motor", ""), (v.get("candidatada_em") or "")[:10],
                   v.get("observacoes", "")])
        r = ws.max_row
        link = ws.cell(row=r, column=21)
        if str(link.value or "").startswith("http"):
            link.hyperlink, link.font = link.value, Font(color="6B62B8", underline="single")
        m = ws.cell(row=r, column=10)
        m.fill = PatternFill("solid", fgColor="DCEFE4" if v["indice"] >= 80 else "F3EBD7" if v["indice"] >= 65 else "F7E1DB")
        for c in range(1, len(COLUNAS) + 1):
            ws.cell(row=r, column=c).alignment = Alignment(vertical="top", wrap_text=c in (3, 14, 15, 16, 17, 18, 20, 24))
    ws.freeze_panes = "D2"
    ws.auto_filter.ref = ws.dimensions
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    nome = f"job-hunter-{'jobs' if en else 'vagas'}-{datetime.now().strftime('%Y-%m-%d')}.xlsx"
    return StreamingResponse(buf, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                             headers={"Content-Disposition": f'attachment; filename="{nome}"'})


# ---------------------------------------------------------------- painel

@app.get("/api/painel")
def painel(u=Depends(usuario_atual)):
    vagas = todas(u["id"])
    ativas = [v for v in vagas if v["status"] != "Descartada"]
    por_status = {s: sum(1 for v in vagas if v["status"] == s) for s in STATUS}
    enviadas = sum(por_status[s] for s in ["Candidatada", "Entrevista", "Proposta", "Encerrada"])
    respostas = por_status["Entrevista"] + por_status["Proposta"]
    por_fonte: dict[str, int] = {}
    for v in ativas:
        por_fonte[v.get("fonte", "?")] = por_fonte.get(v.get("fonte", "?"), 0) + 1
    faixas = {"80 a 100": 0, "65 a 79": 0, "50 a 64": 0, "abaixo de 50": 0}
    for v in ativas:
        k = "80 a 100" if v["indice"] >= 80 else "65 a 79" if v["indice"] >= 65 else "50 a 64" if v["indice"] >= 50 else "abaixo de 50"
        faixas[k] += 1
    return {
        "encontradas": len(vagas), "salvas": por_status["Salva"], "candidaturas": enviadas,
        "entrevistas": respostas, "taxa_resposta": round(100 * respostas / enviadas) if enviadas else 0,
        "indice_medio": round(sum(v["indice"] for v in ativas) / len(ativas)) if ativas else 0,
        "por_status": por_status, "por_fonte": dict(sorted(por_fonte.items(), key=lambda x: -x[1])), "faixas": faixas,
        "top": [v for v in ativas if v["status"] in ("Encontrada", "Salva")][:5],
    }


# ---------------------------------------------------------------- saúde e páginas

@app.get("/api/health")
def health():
    from app.analise import ULTIMO_ERRO_IA
    return {"ok": True, "app": "job-hunter", "versao": app.version, "ia": provedor() or "nenhuma", "ia_ultimo_erro": ULTIMO_ERRO_IA,
            "banco": "postgres" if PG else "sqlite", "fontes": [f["id"] for f in F.fontes_disponiveis() if f["ativa"]]}


@app.get("/")
def landing():
    return FileResponse(STATIC / "index.html")


@app.get("/app")
def aplicativo():
    return FileResponse(STATIC / "app.html")


@app.get("/privacidade")
def privacidade():
    return FileResponse(STATIC / "privacidade.html")


@app.get("/termos")
def termos():
    return FileResponse(STATIC / "termos.html")
