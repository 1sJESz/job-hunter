"""Fontes de vagas reais, todas gratuitas.

- LinkedIn (páginas públicas de vagas, sem login; a fonte principal) e Gupy (portal de vagas do Brasil).
  Nenhuma das duas tem API pública oficial para candidatos; ficam ligadas por padrão e podem ser
  desligadas com JOBHUNTER_FONTES_NAO_OFICIAIS=0 (por exemplo, numa versão comercial).
- Páginas de carreira de empresas que usam Greenhouse, Ashby ou Lever (APIs públicas oficiais).
- Remotive e Jobicy (vagas remotas internacionais, filtradas para quem mora no Brasil).
- Indeed, pelo Apify (APIFY_TOKEN; o plano grátis do Apify dá US$ 5 por mês, cerca de US$ 0,10 por mil vagas).
- Com chave grátis: Google Vagas via SerpAPI (SERPAPI_KEY; inclui Indeed, InfoJobs e Catho), Adzuna Brasil
  (ADZUNA_APP_ID e ADZUNA_APP_KEY) e Jooble Brasil (JOOBLE_API_KEY).

Para acrescentar um site, veja docs/COMO_MEXER.md.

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
from datetime import datetime, timedelta, timezone

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/131.0 Safari/537.36")
TIMEOUT = 20
_CACHE: dict[str, tuple[float, str]] = {}
CACHE_SEG = 3 * 3600  # Remotive e Jobicy pedem poucas consultas por dia


class FonteErro(Exception):
    """Erro de uma fonte. A mensagem é um código: limite, http, sem_resposta ou inesperado."""


def _get(url: str, cabecalhos: dict | None = None, cache: bool = False, corpo: dict | None = None, timeout: int = TIMEOUT) -> str:
    if cache and url in _CACHE and time.time() - _CACHE[url][0] < CACHE_SEG:
        return _CACHE[url][1]
    dados = json.dumps(corpo).encode() if corpo is not None else None
    req = urllib.request.Request(url, data=dados, method="POST" if dados else "GET",
                                 headers={"User-Agent": UA, "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.8",
                                          **({"Content-Type": "application/json"} if dados else {}),
                                          **(cabecalhos or {})})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            texto = r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        if e.code == 429:
            raise FonteErro("limite") from e
        raise FonteErro("http") from e
    except Exception as e:  # timeout, DNS etc.
        raise FonteErro("sem_resposta") from e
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


def buscar_gupy(termo: str, so_remoto: bool, limite: int = 50, paginas: int = 2) -> list[dict]:
    """Até 100 vagas por termo (2 páginas de 50)."""
    vagas = []
    for pagina in range(paginas):
        q = {"jobName": termo, "limit": limite, "offset": pagina * limite}
        if so_remoto:
            q["workplaceType"] = "remote"
        lote = parse_gupy(_get("https://portal.gupy.io/api/job-search/jobs?" + urllib.parse.urlencode(q)))
        vagas += lote
        if len(lote) < limite:
            break
    return vagas


# ---------------------------------------------------------------- páginas de carreira (APIs públicas oficiais)
# Greenhouse, Ashby e Lever publicam as vagas das empresas clientes numa API aberta, feita para isso.
# A lista abaixo tem empresas que contratam no Brasil ou remoto para a América Latina; troque com
# JOBHUNTER_CARREIRAS="greenhouse:vtex,ashby:supabase,lever:empresa".

CARREIRAS_PADRAO = ("greenhouse:vtex,greenhouse:quintoandar,greenhouse:ebanx,greenhouse:wildlifestudios,greenhouse:c6bank,"
                    "greenhouse:xpinc,greenhouse:gympass,greenhouse:rdstation,greenhouse:stone,greenhouse:btgpactual,"
                    "greenhouse:turing,greenhouse:gitlab,greenhouse:canonical,ashby:supabase,ashby:posthog,ashby:oyster,"
                    "ashby:linear,ashby:zapier")
LOCAL_OK = re.compile(r"brazil|brasil|latam|latin america|south america|americas|\bamer\b|worldwide|anywhere|global|"
                      r"s[aã]o paulo|rio de janeiro|belo horizonte|curitiba|porto alegre|florian[oó]polis|recife|fortaleza|"
                      r"salvador|campinas|bras[ií]lia|goi[aâ]nia|manaus|bel[eé]m|natal|vit[oó]ria", re.I)
REMOTO = re.compile(r"remot|home ?office|anywhere|worldwide|distributed", re.I)
HIBRIDO = re.compile(r"h[ií]brid|hybrid", re.I)


def carreiras() -> list[tuple[str, str]]:
    lista = os.environ.get("JOBHUNTER_CARREIRAS", CARREIRAS_PADRAO)
    return [tuple(x.strip().split(":", 1)) for x in lista.split(",") if ":" in x]


def _modelo_por_texto(*textos: str) -> str:
    junto = " ".join(t or "" for t in textos)
    return "remoto" if REMOTO.search(junto) else "hibrido" if HIBRIDO.search(junto) else "presencial"


def parse_greenhouse(texto: str, empresa: str) -> list[dict]:
    vagas = []
    for j in json.loads(texto).get("jobs", []):
        local = (j.get("location") or {}).get("name", "")
        if not LOCAL_OK.search(local):
            continue
        vagas.append(_vaga(fonte="Página de carreira", id_externo=f"gh-{j.get('id')}", titulo=j.get("title", ""),
                           empresa=j.get("company_name") or empresa, local=local, url=j.get("absolute_url", ""),
                           modelo=_modelo_por_texto(local, j.get("title", "")),
                           descricao=texto_puro(html.unescape(j.get("content", ""))),
                           publicado_em=j.get("first_published") or j.get("updated_at", "")))
    return vagas


def parse_ashby(texto: str, empresa: str) -> list[dict]:
    vagas = []
    for j in json.loads(texto).get("jobs", []):
        if j.get("isListed") is False:
            continue
        locais = " ".join([j.get("location") or ""] + [(s or {}).get("location", "") for s in j.get("secondaryLocations") or []])
        if not LOCAL_OK.search(locais):
            continue
        tipo = (j.get("workplaceType") or "").lower()
        modelo = "remoto" if j.get("isRemote") or tipo == "remote" else "hibrido" if tipo == "hybrid" else _modelo_por_texto(locais)
        sal = ((j.get("compensation") or {}).get("compensationTierSummary") or "")
        vagas.append(_vaga(fonte="Página de carreira", id_externo=f"ab-{j.get('id')}", titulo=j.get("title", ""),
                           empresa=empresa.replace("-", " ").title(), local=locais.strip(), modelo=modelo,
                           url=j.get("jobUrl", ""), descricao=j.get("descriptionPlain") or texto_puro(j.get("descriptionHtml", "")),
                           publicado_em=j.get("publishedAt", ""), salario_texto=sal))
    return vagas


def parse_lever(texto: str, empresa: str) -> list[dict]:
    vagas = []
    for j in json.loads(texto):
        cat = j.get("categories") or {}
        locais = " ".join([cat.get("location") or ""] + list(cat.get("allLocations") or []))
        if not LOCAL_OK.search(locais):
            continue
        tipo = (j.get("workplaceType") or "").lower()
        modelo = "remoto" if tipo == "remote" else "hibrido" if tipo == "hybrid" else _modelo_por_texto(locais)
        vagas.append(_vaga(fonte="Página de carreira", id_externo=f"lv-{j.get('id')}", titulo=j.get("text", ""),
                           empresa=empresa.replace("-", " ").title(), local=locais.strip(), modelo=modelo,
                           url=j.get("hostedUrl", ""), descricao=j.get("descriptionPlain") or texto_puro(j.get("description", "")),
                           publicado_em=""))
    return vagas


URLS_CARREIRA = {
    "greenhouse": ("https://boards-api.greenhouse.io/v1/boards/{t}/jobs?content=true", parse_greenhouse),
    "ashby": ("https://api.ashbyhq.com/posting-api/job-board/{t}?includeCompensation=true", parse_ashby),
    "lever": ("https://api.lever.co/v0/postings/{t}?mode=json", parse_lever),
}


def buscar_carreiras(termo: str) -> list[dict]:
    """Baixa (com cache de 3 h) as vagas das empresas da lista e devolve as que têm a ver com o termo."""
    from concurrent.futures import ThreadPoolExecutor

    def uma(par):
        sistema, token = par
        if sistema not in URLS_CARREIRA:
            return []
        url, parser = URLS_CARREIRA[sistema]
        try:
            return parser(_get(url.format(t=urllib.parse.quote(token)), cache=True), token)
        except Exception:
            return []

    with ThreadPoolExecutor(max_workers=8) as ex:
        todas = [v for lista in ex.map(uma, carreiras()) for v in lista]
    palavras = {w for w in re.findall(r"[a-z0-9]{3,}", _sem_acento(termo)) if w not in {"analista", "analyst", "junior", "pleno", "senior"}}
    if not palavras:
        return todas[:60]
    return [v for v in todas if palavras & set(re.findall(r"[a-z0-9]{3,}", _sem_acento(v["titulo"])))]


def _sem_acento(s: str) -> str:
    import unicodedata
    return unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()


# ---------------------------------------------------------------- LinkedIn (páginas públicas de vagas, sem login)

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
    aplic = _primeiro(r'class="num-applicants__caption[^"]*"[^>]*>(.*?)</', texto) or \
        _primeiro(r'<figcaption class="num-applicants__caption"[^>]*>(.*?)</figcaption>', texto)
    criterios = " ".join(texto_puro(c) for c in re.findall(r'class="description__job-criteria-item"[^>]*>(.*?)</li>', texto, re.S))
    return {"descricao": texto_puro(desc.group(1)) if desc else "", "candidatos": candidatos_do_texto(aplic), "criterios": criterios}


def buscar_linkedin(termo: str, so_remoto: bool, local: str = "Brasil", paginas: int = 2) -> list[dict]:
    """Até 50 vagas por termo (2 páginas de 25), publicadas nos últimos 14 dias."""
    vagas = []
    for pagina in range(paginas):
        q = {"keywords": termo, "location": local or "Brasil", "f_TPR": "r1209600", "start": pagina * 25}
        if not local or local.lower() in {"brasil", "brazil"}:
            q["geoId"] = "106057199"  # Brasil
        if so_remoto:
            q["f_WT"] = "2"
        try:
            lote = parse_linkedin_lista(_get("https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search?"
                                             + urllib.parse.urlencode(q)))
        except FonteErro:
            if vagas:  # a segunda página falhou: fica com a primeira
                break
            raise
        vagas += lote
        if len(lote) < 20:
            break
        time.sleep(1.0)  # pausa entre páginas, para o LinkedIn não bloquear
    for v in vagas:
        if so_remoto:
            v["modelo"] = "remoto"
    return vagas


def detalhar_linkedin(v: dict) -> dict:
    d = parse_linkedin_detalhe(_get(f"https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/{v['id_externo']}"))
    v["descricao"] = d["descricao"] or v["descricao"]
    v["candidatos"] = d["candidatos"]
    # o filtro de remoto do LinkedIn às vezes devolve vaga presencial: o texto da vaga decide
    texto = f"{v.get('local', '')} {d['criterios']} {d['descricao'][:1500]}"
    if re.search(r"presencial|on-?site|no escrit[oó]rio", texto, re.I) and not REMOTO.search(texto):
        v["modelo"] = "presencial"
    elif HIBRIDO.search(texto) and v.get("modelo") == "remoto":
        v["modelo"] = "hibrido"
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


def _data_relativa(texto: str) -> str:
    """Converte "há 3 dias", "2 days ago", "há 5 horas" em data ISO."""
    t = (texto or "").lower()
    n = re.search(r"(\d+)", t)
    if not n:
        return ""
    valor = int(n.group(1))
    horas = valor * (1 if re.search(r"hora|hour", t) else 24 * 7 if re.search(r"semana|week", t) else
                     24 * 30 if re.search(r"m[eê]s|month", t) else 24)
    return (datetime.now(timezone.utc) - timedelta(hours=horas)).isoformat(timespec="seconds")


def buscar_google(termo: str, so_remoto: bool, local: str = "") -> list[dict]:
    """Google Vagas (o quadro de vagas da busca do Google) pela SerpAPI, que tem plano grátis mensal.

    O Google junta vagas de muitos sites, inclusive Indeed, InfoJobs, Catho e Vagas.com, que não têm API
    pública. Como nem toda vaga indexada é confiável, a IA marca sinais de golpe (campo "alerta").
    """
    chave = os.environ.get("SERPAPI_KEY")
    if not chave:
        return []
    q = {"engine": "google_jobs", "q": termo + (" remoto" if so_remoto else ""), "hl": "pt", "gl": "br",
         "location": (local or "Brazil") if not so_remoto else "Brazil", "api_key": chave}
    dados = json.loads(_get("https://serpapi.com/search.json?" + urllib.parse.urlencode(q)))
    vagas = []
    for j in dados.get("jobs_results", []):
        ext = j.get("detected_extensions") or {}
        opcoes = j.get("apply_options") or []
        url = (opcoes[0].get("link") if opcoes else "") or j.get("share_link", "")
        site = (opcoes[0].get("title") if opcoes else "") or j.get("via", "").replace("via ", "")
        remoto = ext.get("work_from_home") or bool(REMOTO.search(j.get("location", "")))
        vagas.append(_vaga(fonte=f"Google ({site})" if site else "Google Vagas", id_externo=str(j.get("job_id", ""))[:80],
                           titulo=j.get("title", ""), empresa=j.get("company_name", ""), local=j.get("location", ""),
                           modelo="remoto" if remoto else "", url=url, descricao=texto_puro(j.get("description", "")),
                           publicado_em=_data_relativa(ext.get("posted_at", "")), salario_texto=ext.get("salary", "")))
    return vagas


# ---------------------------------------------------------------- Indeed, via Apify
# O Indeed não tem API pública e bloqueia acesso direto de servidores. O Apify roda um robô de coleta
# ("Actor") que contorna isso, cobrando cerca de US$ 0,10 por mil vagas; o plano grátis do Apify dá
# US$ 5 de crédito por mês. Precisa de APIFY_TOKEN; o robô pode ser trocado em APIFY_ATOR_INDEED.

ATOR_INDEED = os.environ.get("APIFY_ATOR_INDEED", "valig~indeed-jobs-scraper")


def _pegar(d, *caminhos, padrao=""):
    """Lê o primeiro campo que existir entre vários nomes possíveis (ex.: "employer.name" ou "companyName")."""
    for caminho in caminhos:
        atual = d
        for parte in caminho.split("."):
            atual = atual.get(parte) if isinstance(atual, dict) else None
            if atual is None:
                break
        if atual not in (None, "", [], {}):
            return atual
    return padrao


def _data_indeed(valor) -> str:
    if isinstance(valor, (int, float)) and valor > 0:  # milissegundos desde 1970
        return datetime.fromtimestamp(valor / 1000 if valor > 1e11 else valor, timezone.utc).isoformat(timespec="seconds")
    if isinstance(valor, str):
        return valor if re.match(r"\d{4}-\d{2}-\d{2}", valor) else _data_relativa(valor)
    return ""


def parse_indeed(itens: list) -> list[dict]:
    vagas = []
    for j in itens if isinstance(itens, list) else []:
        if not isinstance(j, dict):
            continue
        local = _pegar(j, "location.formatted.long", "formattedLocation", "location.fullAddress", "location.city", "location")
        if isinstance(local, dict):
            local = " ".join(str(v) for v in local.values() if isinstance(v, str))
        descricao = _pegar(j, "description.text", "descriptionText", "description.html", "descriptionHtml", "description", "snippet")
        if isinstance(descricao, dict):
            descricao = descricao.get("text") or descricao.get("html") or ""
        sal_min = _pegar(j, "baseSalary.range.min", "salary.min", "salaryMin", "compensation.baseSalary.range.min", padrao=None)
        sal_max = _pegar(j, "baseSalary.range.max", "salary.max", "salaryMax", "compensation.baseSalary.range.max", padrao=None)
        sal_txt = _pegar(j, "salary.text", "salaryText", "salarySnippet.text", "compensation.estimated.formattedText")
        if not sal_txt and (sal_min or sal_max):
            sal_txt = f"R$ {sal_min or sal_max:,.0f}".replace(",", ".") + (f" a {sal_max:,.0f}".replace(",", ".") if sal_max and sal_min and sal_max != sal_min else "")
        texto_local = f"{local} {_pegar(j, 'remoteWorkModel', 'workplaceType', 'attributes')}"
        chave = str(_pegar(j, "key", "jobKey", "jobkey", "id"))
        vagas.append(_vaga(fonte="Indeed", id_externo=chave[:80], titulo=_pegar(j, "title", "jobTitle", "displayTitle"),
                           empresa=_pegar(j, "employer.name", "companyName", "company", "employer.companyName"),
                           local=str(local), modelo=_modelo_por_texto(texto_local, _pegar(j, "title", "jobTitle")),
                           url=_pegar(j, "url", "jobUrl", "link", "applyUrl") or (f"https://br.indeed.com/viewjob?jk={chave}" if chave else ""),
                           descricao=texto_puro(str(descricao)),
                           publicado_em=_data_indeed(_pegar(j, "datePublished", "dateOnIndeed", "pubDate", "postedAt", "datePosted", padrao=None)),
                           salario_texto=str(sal_txt)))
    return vagas


def buscar_indeed(termo: str, so_remoto: bool, local: str = "") -> list[dict]:
    token = os.environ.get("APIFY_TOKEN")
    if not token:
        return []
    entrada = {"country": "br", "title": termo, "location": "remoto" if so_remoto else (local or "Brasil"), "limit": 40, "datePosted": "14"}
    url = (f"https://api.apify.com/v2/acts/{ATOR_INDEED}/run-sync-get-dataset-items?"
           + urllib.parse.urlencode({"token": token, "timeout": 120, "clean": "true"}))
    return parse_indeed(json.loads(_get(url, corpo=entrada, timeout=150)))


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
    "linkedin": {"nome": "LinkedIn", "tipo": "Brasil e mundo", "chave": None, "oficial": False},
    "gupy": {"nome": "Gupy", "tipo": "Brasil", "chave": None, "oficial": False},
    "carreiras": {"nome": "Páginas de carreira", "tipo": "Brasil e remoto", "chave": None, "oficial": True},
    "remotive": {"nome": "Remotive", "tipo": "Remoto internacional", "chave": None, "oficial": True},
    "jobicy": {"nome": "Jobicy", "tipo": "Remoto internacional", "chave": None, "oficial": True},
    "indeed": {"nome": "Indeed", "tipo": "Brasil", "chave": "APIFY_TOKEN", "oficial": True},
    "google": {"nome": "Google Vagas", "tipo": "Brasil (inclui Indeed, InfoJobs, Catho)", "chave": "SERPAPI_KEY", "oficial": True},
    "adzuna": {"nome": "Adzuna", "tipo": "Brasil", "chave": "ADZUNA_APP_KEY", "oficial": True},
    "jooble": {"nome": "Jooble", "tipo": "Brasil", "chave": "JOOBLE_API_KEY", "oficial": True},
}
INTERNACIONAIS = {"remotive", "jobicy"}


def nao_oficiais_ligadas() -> bool:
    """LinkedIn e Gupy (sem API pública oficial para candidatos) ficam ligados, a menos que o servidor desligue
    com JOBHUNTER_FONTES_NAO_OFICIAIS=0, por exemplo numa versão comercial."""
    return os.environ.get("JOBHUNTER_FONTES_NAO_OFICIAIS", "1").lower() not in ("0", "false", "nao", "não", "no")


def fontes_disponiveis() -> list[dict]:
    return [{"id": k, **v, "ativa": (not v["chave"] or bool(os.environ.get(v["chave"]))) and (v["oficial"] or nao_oficiais_ligadas())}
            for k, v in FONTES.items()]


def buscar(fonte: str, termo: str, so_remoto: bool, local: str = "") -> list[dict]:
    if fonte == "gupy":
        return buscar_gupy(termo, so_remoto)
    if fonte == "linkedin":
        return buscar_linkedin(termo, so_remoto, local or "Brasil")
    if fonte == "carreiras":
        return buscar_carreiras(termo)
    if fonte == "remotive":
        return buscar_remotive(termo)
    if fonte == "jobicy":
        return buscar_jobicy(termo)
    if fonte == "indeed":
        return buscar_indeed(termo, so_remoto, local)
    if fonte == "google":
        return buscar_google(termo, so_remoto, local)
    if fonte == "adzuna":
        return buscar_adzuna(termo, so_remoto, local)
    if fonte == "jooble":
        return buscar_jooble(termo, so_remoto, local)
    raise FonteErro("inesperado")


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
