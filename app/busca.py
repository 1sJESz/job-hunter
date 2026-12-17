"""Busca de vagas: o coração do Job Hunter.

Para cada conta, a busca:
1. pega os cargos-alvo do perfil (montados pela IA a partir do currículo);
2. consulta as fontes em paralelo (LinkedIn, Gupy, páginas de carreira, Remotive, Jobicy e, com chave, Adzuna e Jooble);
3. junta, tira duplicadas e o que a pessoa já viu, e filtra pelo modelo de trabalho e pela cidade;
4. faz uma triagem rápida e manda as melhores para a IA, que resume a vaga e compara com o perfil;
5. calcula índice de match e chance com scoring/scoring.py e guarda tudo como "Encontrada".

O progresso fica gravado na tabela buscas, e a tela acompanha em tempo real.
"""
from __future__ import annotations

import json
import os
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timezone

from app import fontes as F
from app.analise import analisar_heuristica, analisar_lote, ia_disponivel, limpar, normalizar, tokens
from app.db import conexao
from scoring.scoring import PISO_PADRAO, SALARIO_MINIMO, Vaga, chance_unica, indice_match, prioridade

LIMITE_IA_DIA = int(os.environ.get("JOBHUNTER_LIMITE_IA_DIA", "25"))  # chamadas de IA por conta por dia
MAX_RESULTADOS = int(os.environ.get("JOBHUNTER_MAX_RESULTADOS", "60"))  # vagas novas guardadas por busca
MAX_IA_POR_BUSCA = int(os.environ.get("JOBHUNTER_MAX_IA_BUSCA", "20"))  # quantas a IA analisa (o resto: análise rápida)
LOTE_IA = 5
FONTES_PADRAO = ["linkedin", "indeed", "gupy", "carreiras", "google", "remotive", "jobicy", "adzuna", "jooble"]


def agora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# ---------------------------------------------------------------- perfil e uso de IA

def ler_perfil(con, uid: int) -> dict:
    row = con.execute("SELECT dados FROM perfis WHERE user_id = ?", (uid,)).fetchone()
    return json.loads(row["dados"]) if row else {}


def usadas_hoje(con, uid: int) -> int:
    r = con.execute("SELECT n FROM uso_ia WHERE user_id = ? AND dia = ?", (uid, date.today().isoformat())).fetchone()
    return int(r["n"]) if r else 0


def ia_restante(con, uid: int) -> int:
    return max(0, LIMITE_IA_DIA - usadas_hoje(con, uid)) if ia_disponivel() else 0


def registrar_uso(con, uid: int, n: int = 1):
    con.execute("INSERT INTO uso_ia VALUES (?, ?, ?) ON CONFLICT (user_id, dia) DO UPDATE SET n = uso_ia.n + ?",
                (uid, date.today().isoformat(), n, n))


# ---------------------------------------------------------------- notas

def chave(v: dict) -> str:
    norm = lambda s: " ".join(re.sub(r"\b(ltda|s\.?a\.?|eireli|me)\b", "", normalizar(s)).split())
    return f"{norm(v.get('empresa', ''))}|{norm(v.get('titulo', ''))}"


def nota_modelo(v: dict, perfil: dict) -> float:
    prefs = perfil.get("modelos") or ["remoto"]
    cidades = [normalizar(c) for c in perfil.get("cidades") or [] if c.strip()]
    local = normalizar(v.get("local", ""))
    m = v.get("modelo", "")
    if m == "remoto":
        return 15 if "remoto" in prefs else 8
    if m in ("hibrido", "presencial"):
        if m not in prefs:
            return 3
        if not cidades or any(c in local for c in cidades):
            return 15
        return 3
    return 10  # não informado


MOTIVOS_EN = [
    (r"candidatos não informados \(base 3\)", "applicants not reported (base 3)"),
    (r"(\d+) candidatos \(base (\d)\)", r"\1 applicants (base \2)"),
    (r"pede a combinação rara do perfil \(\+1\)", "asks for your rare skill mix (+1)"),
    (r"publicada há menos de 24 h ou fora dos grandes sites \(\+1\)", "posted under 24 h ago or outside the big job boards (+1)"),
    (r"candidatura simplificada de marca grande ou vaga genérica \(−1\)", "big-brand easy apply or generic role (−1)"),
    (r"exige 2 ou mais coisas que ela não tem \(−1\)", "requires 2 or more things you do not have (−1)"),
]


def traduzir_motivo(txt: str, lingua: str) -> str:
    if lingua != "en":
        return txt
    for padrao, novo in MOTIVOS_EN:
        txt = re.sub(padrao, novo, txt)
    return txt


def pontuar(v: dict, perfil: dict, lingua: str = "pt") -> dict:
    a = v.get("analise") or {}
    notas = a.get("notas") or {}
    pretensao = float(perfil.get("pretensao_minima") or 0)
    vaga = Vaga(
        titulo=v.get("titulo", ""), empresa=v.get("empresa", ""),
        contrato="PJ" if a.get("contrato") == "PJ" else "CLT",
        modelo_trabalho="remoto" if v.get("modelo") == "remoto" else "local",
        salario_min=a.get("salario_min"), salario_max=a.get("salario_max"), salario_estimado=bool(a.get("salario_estimado")),
        cargo=notas.get("cargo", 0), ferramentas=notas.get("ferramentas", 0), modelo=nota_modelo(v, perfil),
        senioridade=notas.get("senioridade", 0), idioma=notas.get("idioma", 0),
        penalidades=[tuple(p) for p in a.get("penalidades", [])], confirmada=True,
        candidatos=v.get("candidatos"), horas_desde_publicacao=F.horas_desde(v.get("publicado_em", "")),
        origem=v.get("origem", "busca"), combinacao_rara=a.get("combinacao_rara", 0),
        generica_entrada=bool(a.get("generica_entrada")), requisitos_faltando=a.get("requisitos_faltando", 0),
        piso_remoto_clt=pretensao or SALARIO_MINIMO, piso_padrao=pretensao or PISO_PADRAO,
    )
    m, c = indice_match(vaga), chance_unica(vaga)
    n = round(m["indice"])
    faixa = "excelente" if n >= 80 else "bom" if n >= 65 else "parcial" if n >= 50 else "baixo"
    return {"indice": n, "faixa": faixa, "partes": m["partes"], "decomposicao": m["decomposicao"],
            "chance": c["chance"], "motivo_chance": traduzir_motivo(c["motivo"], lingua), "prioridade": prioridade(vaga)}


# ---------------------------------------------------------------- progresso

def _salvar_progresso(bid: int, status: str, prog: dict):
    with conexao() as con:
        con.execute("UPDATE buscas SET status = ?, progresso = ?, atualizado_em = ? WHERE id = ?",
                    (status, json.dumps(prog, ensure_ascii=False), agora(), bid))


def iniciar(uid: int, lingua: str = "pt") -> int:
    """Cria a busca e a executa em segundo plano (ou na hora, nos testes)."""
    with conexao() as con:
        ativa = con.execute("SELECT id, atualizado_em FROM buscas WHERE user_id = ? AND status = 'rodando' ORDER BY id DESC",
                            (uid,)).fetchone()
        if ativa:
            idade = (datetime.now(timezone.utc) - datetime.fromisoformat(ativa["atualizado_em"])).total_seconds()
            if idade < 600:
                return ativa["id"]
            con.execute("UPDATE buscas SET status = 'erro' WHERE id = ?", (ativa["id"],))
        cur = con.execute("INSERT INTO buscas (user_id, status, progresso, criado_em, atualizado_em) VALUES (?, 'rodando', ?, ?, ?)",
                          (uid, json.dumps({"etapa": "preparando"}), agora(), agora()))
        bid = cur.lastrowid
    if os.environ.get("JOBHUNTER_BUSCA_SINCRONA"):
        executar(bid, uid, lingua)
    else:
        threading.Thread(target=executar, args=(bid, uid, lingua), daemon=True).start()
    return bid


def executar(bid: int, uid: int, lingua: str = "pt"):
    try:
        _executar(bid, uid, lingua)
    except Exception as erro:  # nunca deixa a busca "rodando" para sempre
        _salvar_progresso(bid, "erro", {"etapa": "erro", "erro": type(erro).__name__})


def _executar(bid: int, uid: int, lingua: str = "pt"):
    with conexao() as con:
        perfil = ler_perfil(con, uid)
        vistas = {chave(json.loads(r["dados"])) for r in con.execute("SELECT dados FROM vagas WHERE user_id = ?", (uid,))}
    termos = [t for t in (perfil.get("cargos_alvo") or []) if t.strip()][:6] or [perfil.get("titulo") or "analista"]
    max_dias = int(perfil.get("max_dias", 14) or 0)  # 0 = qualquer data
    prefs = perfil.get("modelos") or ["remoto"]
    so_remoto = prefs == ["remoto"]
    cidades = [c for c in perfil.get("cidades") or [] if c.strip()]
    ativas = {f["id"] for f in F.fontes_disponiveis() if f["ativa"]}
    escolhidas = [f for f in (perfil.get("fontes") or FONTES_PADRAO) if f in ativas]
    if not perfil.get("aceita_internacional", True) or "remoto" not in prefs:
        escolhidas = [f for f in escolhidas if f not in F.INTERNACIONAIS]
    prog = {"etapa": "buscando", "termos": termos, "encontradas": 0, "novas": 0, "analisadas_ia": 0, "total_ia": 0,
            "fontes": {f: {"nome": F.FONTES[f]["nome"], "status": "buscando", "n": 0, "erro": ""} for f in escolhidas},
            "inicio": agora()}
    _salvar_progresso(bid, "rodando", prog)

    # 1. consulta as fontes em paralelo (LinkedIn em sequência, com pausa, para não ser bloqueado)
    brutas: list[dict] = []
    trava = threading.Lock()

    def rodar(fonte: str):
        achadas, erros = [], []
        # Google Vagas e Indeed (Apify) têm cota mensal: usam só os primeiros cargos-alvo
        for i, termo in enumerate(termos[:2] if fonte == "google" else termos[:4] if fonte == "indeed" else termos):
            locais = [None] if so_remoto or not cidades else cidades[:2]
            for local in locais:
                try:
                    achadas += F.buscar(fonte, termo, so_remoto, local or "")
                except F.FonteErro as e:
                    erros.append(str(e))
                except Exception:
                    erros.append("inesperado")
                if fonte == "linkedin" and i < len(termos) - 1:
                    time.sleep(1.2)
        with trava:
            brutas.extend(achadas)
            prog["fontes"][fonte].update(status="ok" if achadas or not erros else "erro", n=len(achadas),
                                         erro=erros[0] if erros and not achadas else "")
            prog["encontradas"] = len(brutas)
            _salvar_progresso(bid, "rodando", prog)

    with ThreadPoolExecutor(max_workers=6) as ex:
        for f in as_completed([ex.submit(rodar, f) for f in escolhidas]):
            f.result()

    # 2. junta, tira duplicadas e filtra
    alvo = tokens(" ".join(termos + [perfil.get("titulo", "")] + (perfil.get("competencias") or [])[:10]))
    unicas, chaves = [], set()
    for v in brutas:
        k = chave(v)
        if not v.get("titulo") or k in chaves or k in vistas:
            continue
        m = v.get("modelo", "")
        if m == "remoto" and "remoto" not in prefs:
            continue
        if m in ("hibrido", "presencial") and (m not in prefs or (cidades and v.get("local") and
                                                                 not any(normalizar(c) in normalizar(v["local"]) for c in cidades))):
            continue
        if not (tokens(v["titulo"]) & alvo):  # título sem nada a ver com o perfil
            continue
        idade = F.horas_desde(v.get("publicado_em", ""))
        if max_dias and idade is not None and idade > max_dias * 24:  # publicada antes do período escolhido
            continue
        chaves.add(k)
        unicas.append(v)

    # 3. triagem rápida
    for v in unicas:
        v["analise"] = limpar(analisar_heuristica(perfil, v, lingua))
    unicas.sort(key=lambda v: -pontuar(v, perfil)["indice"])
    selecionadas = unicas[:MAX_RESULTADOS]
    prog.update(etapa="detalhando", novas=len(selecionadas))
    _salvar_progresso(bid, "rodando", prog)
    for v in [v for v in selecionadas if v["fonte"] == "LinkedIn"][:12]:  # descrição e número de candidatos
        try:
            F.detalhar_linkedin(v)
            v["analise"] = limpar(analisar_heuristica(perfil, v, lingua))
            time.sleep(0.6)
        except Exception:
            continue
    selecionadas = [v for v in selecionadas if not (v.get("modelo") in ("hibrido", "presencial") and v["fonte"] == "LinkedIn"
                                                    and (v["modelo"] not in prefs or (cidades and not any(
                                                        normalizar(c) in normalizar(v.get("local", "")) for c in cidades))))]
    selecionadas.sort(key=lambda v: -pontuar(v, perfil)["indice"])

    # 4. IA nas melhores, em lotes de 5, respeitando o limite diário da conta
    with conexao() as con:
        lotes_possiveis = ia_restante(con, uid)
    n_ia = min(len(selecionadas), MAX_IA_POR_BUSCA, lotes_possiveis * LOTE_IA)
    prog.update(etapa="analisando", total_ia=n_ia)
    _salvar_progresso(bid, "rodando", prog)
    for i in range(0, n_ia, LOTE_IA):
        lote = selecionadas[i:i + LOTE_IA]
        analises = analisar_lote(perfil, lote, lingua=lingua)
        with conexao() as con:
            registrar_uso(con, uid)
        for v, a in zip(lote, analises):
            v["analise"] = a
        prog["analisadas_ia"] = min(n_ia, i + len(lote))
        _salvar_progresso(bid, "rodando", prog)

    # 5. guarda
    with conexao() as con:
        for v in selecionadas:
            v.update(busca_id=bid, origem="busca", encontrada_em=agora())
            con.execute("INSERT INTO vagas (user_id, dados, status, criado_em, atualizado_em) VALUES (?, ?, 'Encontrada', ?, ?)",
                        (uid, json.dumps(v, ensure_ascii=False), agora(), agora()))
    prog.update(etapa="concluida", fim=agora(), novas=len(selecionadas),
                sem_resposta=[f["nome"] for f in prog["fontes"].values() if f["status"] == "erro"])
    _salvar_progresso(bid, "concluida", prog)
