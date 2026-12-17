"""Fontes de vagas reais, todas gratuitas.

Sem chave nenhuma:
- Gupy (portal público de vagas do Brasil);
- LinkedIn (páginas públicas de vagas, sem login; pode limitar o número de pedidos);
- Remotive e Jobicy (vagas remotas internacionais, filtradas para quem mora no Brasil).

Com chave grátis, opcionais:
- Adzuna Brasil (ADZUNA_APP_ID e ADZUNA_APP_KEY);
- Jooble Brasil (JOOBLE_API_KEY).

Cada fonte devolve vagas no mesmo formato (dict):
fonte, id_externo, titulo, empresa, local, modelo (remoto|hibrido|presencial|""),
url, descricao (texto puro), publicado_em (ISO), salario_texto, candidatos (int ou None), logo.
"""
from __future__ import annotations

import html
import json
import os
import re
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/131.0 Safari/537.36")
TIMEOUT = 20
_CACHE: dict[str, tuple[float, str]] = {}
CACHE_SEG = 3 * 3600  # Remotive e Jobicy pedem poucas consultas por dia


class FonteErro(Exception):
    pass


def _get(url: str, cabecalhos: dict | None = None, cache: bool = False, corpo: dict | None = None) -> str:
    if cache and url in _CACHE and time.time() - _CACHE[url][0] < CACHE_SEG:
        return _CACHE[url][1]
    dados = json.dumps(corpo).encode() if corpo is not None else None
    req = urllib.request.Request(url, data=dados, method="POST" if dados else "GET",
                                 headers={"User-Agent": UA, "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.8",
                                          **({"Content-Type": "application/json"} if dados else {}),
                                          **(cabecalhos or {})})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            texto = r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        if e.code == 429:
            raise FonteErro("o site limitou os pedidos agora; tente mais tarde") from e
        raise FonteErro(f"o site respondeu com erro {e.code}") from e
    except Exception as e:  # timeout, DNS etc.
        raise FonteErro("o site não respondeu") from e
    if cache:
        _CACHE[url] = (time.time(), texto)
    return texto


def texto_puro(conteudo: str) -> str:
    conteudo = re.sub(r"(?i)<br\s*/?>|</p>|</li>|</h\d>", "\n", conteudo or "")
    conteudo = re.sub(r"<[^>]+>", " ", conteudo)
    conteudo = html.unescape(conteudo)
    conteudo = re.sub(r"[ \t\xa0]+", " ", conteudo)
    return re.sub(r"\n\s*\n+", "\n", conteudo).strip()


def _vaga(**k) -> dict:
    base = {"fonte": "", "id_externo": "", "titulo": "", "empresa": "", "local": "", "modelo": "",
            "url": "", "descricao": "", "publicado_em": "", "salario_texto": "", "candidatos": None, "logo": ""}
    base.update({c: v for c, v in k.items() if v is not None})
    base["titulo"] = texto_puro(base["titulo"])[:200]
    base["empresa"] = texto_puro(base["empresa"])[:200] or "Empresa não informada"
    return base


# ---------------------------------------------------------------- Gupy

GUPY_MODELO = {"remote": "remoto", "hybrid": "hibrido", "on-site": "presencial", "onsite": "presencial"}


def parse_gupy(texto: str) -> list[dict]:
    vagas = []
    for j in json.loads(texto).get("data", []):
        local = ", ".join(x for x in [j.get("city"), j.get("state")] if x)
        vagas.append(_vaga(fonte="Gupy", id_externo=str(j.get("id", "")), titulo=j.get("name", ""),
                           empresa=j.get("careerPageName", ""), local=local or "Brasil",
                           modelo=GUPY_MODELO.get((j.get("workplaceType") or "").lower(), ""),
                           url=j.get("jobUrl", ""), descricao=texto_puro(j.get("description", "")),
                           publicado_em=j.get("publishedDate", ""), logo=j.get("careerPageLogo", "")))
    return vagas


def buscar_gupy(termo: str, so_remoto: bool, limite: int = 30) -> list[dict]:
    q = {"jobName": termo, "limit": limite, "offset": 0}
    if so_remoto:
        q["workplaceType"] = "remote"
    return parse_gupy(_get("https://portal.gupy.io/api/job-search/jobs?" + urllib.parse.urlencode(q)))


# ---------------------------------------------------------------- LinkedIn (páginas públicas)

def _primeiro(padrao: str, texto: str) -> str:
    m = re.search(padrao, texto, re.S)
    return texto_puro(m.group(1)) if m else ""


def parse_linkedin_lista(texto: str) -> list[dict]:
    vagas = []
    for bloco in re.split(r"<li[\s>]", texto)[1:]:
        jid = _primeiro(r"urn:li:jobPosting:(\d+)", bloco)
        titulo = _primeiro(r'class="base-search-card__title"[^>]*>(.*?)</h3>', bloco)
        if not jid or not titulo:
            continue
        url = _primeiro(r'class="base-card__full-link[^"]*"[^>]*href="([^"?]+)', bloco)
        vagas.append(_vaga(fonte="LinkedIn", id_externo=jid, titulo=titulo,
                           empresa=_primeiro(r'class="base-search-card__subtitle"[^>]*>(.*?)</h4>', bloco),
                           local=_primeiro(r'class="job-search-card__location"[^>]*>(.*?)</span>', bloco),
                           url=url or f"https://www.linkedin.com/jobs/view/{jid}",
                           publicado_em=_primeiro(r'<time[^>]*datetime="([^"]+)"', bloco),
                           salario_texto=_primeiro(r'class="job-search-card__salary-info"[^>]*>(.*?)</span>', bloco)))
    return vagas


def candidatos_do_texto(t: str) -> int | None:
    t = (t or "").lower()
    n = re.search(r"(\d[\d.]*)", t)
    if not n:
        return None
    valor = int(n.group(1).replace(".", ""))
    if "primeiros" in t or "first" in t:
        return max(0, valor - 1)
    if "mais de" in t or "over" in t:
        return valor + 1
    return valor


def parse_linkedin_detalhe(texto: str) -> dict:
    desc = re.search(r'class="show-more-less-html__markup[^"]*"[^>]*>(.*?)</div>', texto, re.S)
    criterios = [texto_puro(c) for c in re.findall(r'class="description__job-criteria-item"[^>]*>(.*?)</li>', texto, re.S)]
    aplic = _primeiro(r'class="num-applicants__caption[^"]*"[^>]*>(.*?)</', texto) or \
        _primeiro(r'<figcaption class="num-applicants__caption"[^>]*>(.*?)</figcaption>', texto)
    return {"descricao": texto_puro(desc.group(1)) if desc else "", "candidatos": candidatos_do_texto(aplic),
            "criterios": criterios}


def buscar_linkedin(termo: str, so_remoto: bool, local: str = "Brasil") -> list[dict]:
    q = {"keywords": termo, "location": local or "Brasil", "f_TPR": "r1209600", "start": 0}
    if not local or local.lower() in {"brasil", "brazil"}:
        q["geoId"] = "106057199"  # Brasil
    if so_remoto:
        q["f_WT"] = "2"
    vagas = parse_linkedin_lista(_get("https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search?"
                                      + urllib.parse.urlencode(q)))
    for v in vagas:
        if so_remoto:
            v["modelo"] = "remoto"
    return vagas


def detalhar_linkedin(v: dict) -> dict:
    d = parse_linkedin_detalhe(_get(f"https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/{v['id_externo']}"))
    v["descricao"] = d["descricao"] or v["descricao"]
    v["candidatos"] = d["candidatos"]
    return v


# ---------------------------------------------------------------- vagas remotas internacionais

GEO_OK = re.compile(r"worldwide|anywhere|global|brazil|brasil|latam|latin america|south america|americas", re.I)


def parse_remotive(texto: str) -> list[dict]:
    vagas = []
    for j in json.loads(texto).get("jobs", []):
        geo = j.get("candidate_required_location") or ""
        if geo and not GEO_OK.search(geo):
            continue
        vagas.append(_vaga(fonte="Remotive", id_externo=str(j.get("id", "")), titulo=j.get("title", ""),
                           empresa=j.get("company_name", ""), local=f"Remoto ({geo or 'mundo'})", modelo="remoto",
                           url=j.get("url", ""), descricao=texto_puro(j.get("description", "")),
                           publicado_em=j.get("publication_date", ""), salario_texto=j.get("salary", ""),
                           logo=j.get("company_logo_url") or j.get("company_logo", "")))
    return vagas


def buscar_remotive(termo: str) -> list[dict]:
    return parse_remotive(_get("https://remotive.com/api/remote-jobs?" + urllib.parse.urlencode({"search": termo, "limit": 50}),
                               cache=True))


def parse_jobicy(texto: str) -> list[dict]:
    vagas = []
    for j in json.loads(texto).get("jobs", []):
        geo = j.get("jobGeo") or ""
        if geo and not GEO_OK.search(geo):
            continue
        sal = ""
        if j.get("salaryMin"):
            sal = f"{j.get('salaryCurrency', '')} {j['salaryMin']:,}–{j.get('salaryMax') or j['salaryMin']:,} / {j.get('salaryPeriod', '')}"
        vagas.append(_vaga(fonte="Jobicy", id_externo=str(j.get("id", "")), titulo=j.get("jobTitle", ""),
                           empresa=j.get("companyName", ""), local=f"Remoto ({geo or 'mundo'})", modelo="remoto",
                           url=j.get("url", ""), descricao=texto_puro(j.get("jobDescription") or j.get("jobExcerpt", "")),
                           publicado_em=j.get("pubDate", ""), salario_texto=sal, logo=j.get("companyLogo", "")))
    return vagas


def buscar_jobicy(termo: str) -> list[dict]:
    tag = re.sub(r"[^a-z0-9 ]", "", termo.lower()).strip().replace(" ", "-")
    return parse_jobicy(_get("https://jobicy.com/api/v2/remote-jobs?" + urllib.parse.urlencode({"count": 50, "tag": tag}),
                             cache=True))


# ---------------------------------------------------------------- opcionais com chave grátis

def buscar_adzuna(termo: str, so_remoto: bool, local: str = "") -> list[dict]:
    app_id, app_key = os.environ.get("ADZUNA_APP_ID"), os.environ.get("ADZUNA_APP_KEY")
    if not (app_id and app_key):
        return []
    q = {"app_id": app_id, "app_key": app_key, "what": termo + (" remoto" if so_remoto else ""),
         "results_per_page": 30, "content-type": "application/json"}
    if local and not so_remoto:
        q["where"] = local
    dados = json.loads(_get("https://api.adzuna.com/v1/api/jobs/br/search/1?" + urllib.parse.urlencode(q)))
    vagas = []
    for j in dados.get("results", []):
        sal = ""
        if j.get("salary_min"):
            sal = f"R$ {j['salary_min']:,.0f}–{j.get('salary_max') or j['salary_min']:,.0f}"
        vagas.append(_vaga(fonte="Adzuna", id_externo=str(j.get("id", "")), titulo=j.get("title", ""),
                           empresa=(j.get("company") or {}).get("display_name", ""),
                           local=(j.get("location") or {}).get("display_name", ""),
                           url=j.get("redirect_url", ""), descricao=texto_puro(j.get("description", "")),
                           publicado_em=j.get("created", ""), salario_texto=sal))
    return vagas


def buscar_jooble(termo: str, so_remoto: bool, local: str = "") -> list[dict]:
    chave = os.environ.get("JOOBLE_API_KEY")
    if not chave:
        return []
    corpo = {"keywords": termo + (" remoto" if so_remoto else ""), "location": "" if so_remoto else local}
    dados = json.loads(_get(f"https://br.jooble.org/api/{chave}", corpo=corpo))
    return [_vaga(fonte="Jooble", id_externo=str(j.get("id", "")), titulo=j.get("title", ""), empresa=j.get("company", ""),
                  local=j.get("location", ""), url=j.get("link", ""), descricao=texto_puro(j.get("snippet", "")),
                  publicado_em=j.get("updated", ""), salario_texto=j.get("salary", ""))
            for j in dados.get("jobs", [])]


# ---------------------------------------------------------------- catálogo

FONTES = {
    "gupy": {"nome": "Gupy", "tipo": "Brasil", "chave": None},
    "linkedin": {"nome": "LinkedIn", "tipo": "Brasil e mundo", "chave": None},
    "remotive": {"nome": "Remotive", "tipo": "Remoto internacional", "chave": None},
    "jobicy": {"nome": "Jobicy", "tipo": "Remoto internacional", "chave": None},
    "adzuna": {"nome": "Adzuna", "tipo": "Brasil", "chave": "ADZUNA_APP_KEY"},
    "jooble": {"nome": "Jooble", "tipo": "Brasil", "chave": "JOOBLE_API_KEY"},
}
INTERNACIONAIS = {"remotive", "jobicy"}


def fontes_disponiveis() -> list[dict]:
    return [{"id": k, **v, "ativa": not v["chave"] or bool(os.environ.get(v["chave"]))} for k, v in FONTES.items()]


def buscar(fonte: str, termo: str, so_remoto: bool, local: str = "") -> list[dict]:
    if fonte == "gupy":
        return buscar_gupy(termo, so_remoto)
    if fonte == "linkedin":
        return buscar_linkedin(termo, so_remoto, local or "Brasil")
    if fonte == "remotive":
        return buscar_remotive(termo)
    if fonte == "jobicy":
        return buscar_jobicy(termo)
    if fonte == "adzuna":
        return buscar_adzuna(termo, so_remoto, local)
    if fonte == "jooble":
        return buscar_jooble(termo, so_remoto, local)
    raise FonteErro("fonte desconhecida")


def horas_desde(iso: str) -> float | None:
    if not iso:
        return None
    try:
        d = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    except ValueError:
        return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return max(0.0, (datetime.now(timezone.utc) - d).total_seconds() / 3600)
