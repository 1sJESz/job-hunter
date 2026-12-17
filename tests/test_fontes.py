import json

from app import fontes as F
from app.analise import analisar_lote, limpar

GUPY = json.dumps({"data": [{"id": 13041565, "name": "Analista de Qualidade (QA) Pleno - Home Office", "description": "Vaga CLT, 100% home office.",
                             "careerPageName": "Ativa GR", "careerPageLogo": "", "type": "vacancy_type_effective",
                             "publishedDate": "2026-12-16T16:27:30.037Z", "workplaceType": "remote", "city": "", "state": "",
                             "jobUrl": "https://ativagr.gupy.io/job/x"}], "pagination": {"total": 1}})

GREENHOUSE = json.dumps({"jobs": [
    {"id": 1, "title": "Analista de Qualidade", "company_name": "Stone", "location": {"name": "Remoto, Brasil"},
     "absolute_url": "https://job-boards.greenhouse.io/stone/jobs/1", "content": "&lt;p&gt;Monitoria e &lt;b&gt;SQL&lt;/b&gt;&lt;/p&gt;",
     "first_published": "2026-12-10T10:00:00-03:00"},
    {"id": 2, "title": "Engineer", "company_name": "Stone", "location": {"name": "Dublin, Ireland"}, "absolute_url": "x", "content": ""}]})

ASHBY = json.dumps({"jobs": [
    {"id": "a", "title": "Data Analyst", "location": "Remote, AMER", "isRemote": True, "workplaceType": "Remote", "isListed": True,
     "jobUrl": "https://jobs.ashbyhq.com/acme/a", "descriptionPlain": "SQL and dashboards", "publishedAt": "2026-12-01T00:00:00Z"},
    {"id": "b", "title": "Data Analyst", "location": "San Francisco", "isRemote": False, "workplaceType": "OnSite", "isListed": True,
     "jobUrl": "x", "descriptionPlain": ""}]})

REMOTIVE = json.dumps({"jobs": [
    {"id": 1, "url": "https://remotive.com/1", "title": "Data Analyst", "company_name": "Acme", "candidate_required_location": "Worldwide",
     "description": "<p>SQL</p>", "publication_date": "2026-12-14T20:34:41", "salary": "$50k"},
    {"id": 2, "url": "https://remotive.com/2", "title": "Data Analyst", "company_name": "OnlyUS", "candidate_required_location": "USA only",
     "description": "x", "publication_date": "2026-12-14T20:34:41"}]})


def test_parse_gupy():
    v = F.parse_gupy(GUPY)[0]
    assert v["empresa"] == "Ativa GR" and v["modelo"] == "remoto" and v["url"].startswith("https://")


def test_paginas_de_carreira_so_brasil_e_remoto_latam():
    gh = F.parse_greenhouse(GREENHOUSE, "stone")
    assert [v["titulo"] for v in gh] == ["Analista de Qualidade"] and gh[0]["modelo"] == "remoto"
    assert gh[0]["descricao"] == "Monitoria e SQL"
    ab = F.parse_ashby(ASHBY, "acme")
    assert len(ab) == 1 and ab[0]["modelo"] == "remoto" and ab[0]["empresa"] == "Acme"


LINKEDIN = """<li><div class="base-card base-search-card" data-entity-urn="urn:li:jobPosting:4500359473">
<a class="base-card__full-link absolute" href="https://www.linkedin.com/jobs/view/quality-analyst-4500359473?position=1&amp;x=2"><span class="sr-only">Quality Analyst</span></a>
<div class="base-search-card__info"><h3 class="base-search-card__title">
        Quality Analyst
      </h3><h4 class="base-search-card__subtitle"><a class="hidden-nested-link" href="#">Leonardo DRS</a></h4>
<div class="base-search-card__metadata"><span class="job-search-card__location">São Paulo, Brasil</span>
<time class="job-search-card__listdate" datetime="2026-12-15">Há 2 dias</time></div></div></div></li>"""

DETALHE = """<div class="show-more-less-html__markup relative">Monitorar <strong>qualidade</strong>. Trabalho presencial no escritório.<br>Inglês avançado.</div>
<figcaption class="num-applicants__caption">Mais de 200 candidatos</figcaption>"""


def test_linkedin_lista_detalhe_e_presencial_disfarcado(monkeypatch):
    v = F.parse_linkedin_lista(LINKEDIN)[0]
    assert v["titulo"] == "Quality Analyst" and v["empresa"] == "Leonardo DRS" and v["id_externo"] == "4500359473"
    assert v["url"] == "https://www.linkedin.com/jobs/view/quality-analyst-4500359473"
    assert F.candidatos_do_texto("Seja um dos 25 primeiros a se candidatar") == 24
    v["modelo"] = "remoto"
    monkeypatch.setattr(F, "_get", lambda *a, **k: DETALHE)
    F.detalhar_linkedin(v)
    assert v["candidatos"] == 201 and "qualidade" in v["descricao"] and v["modelo"] == "presencial"


def test_linkedin_e_gupy_ligados_por_padrao_e_desligaveis(monkeypatch):
    monkeypatch.delenv("JOBHUNTER_FONTES_NAO_OFICIAIS", raising=False)
    ativas = {f["id"]: f["ativa"] for f in F.fontes_disponiveis()}
    assert ativas["linkedin"] and ativas["gupy"] and ativas["carreiras"]
    monkeypatch.setenv("JOBHUNTER_FONTES_NAO_OFICIAIS", "0")
    ativas = {f["id"]: f["ativa"] for f in F.fontes_disponiveis()}
    assert not ativas["linkedin"] and not ativas["gupy"] and ativas["carreiras"]


def test_remotive_so_aceita_quem_mora_no_brasil():
    vagas = F.parse_remotive(REMOTIVE)
    assert [v["empresa"] for v in vagas] == ["Acme"]


def test_analise_local_no_mesmo_formato_da_ia():
    perfil = {"curriculo_texto": "Power BI, SQL, causa raiz, inglês avançado", "competencias": ["Análise de causa raiz"],
              "ferramentas": ["Power BI", "SQL"], "idiomas": [{"idioma": "Inglês", "nivel": "Avançado"}],
              "cargos_alvo": ["Analista de Qualidade"], "senioridade": "Pleno"}
    a = analisar_lote(perfil, [{"titulo": "Analista de Qualidade", "descricao": "Power BI, Python e inglês. PJ. R$ 5.000"}], usar_ia=False)[0]
    assert a["notas"]["ferramentas"] < 20 and a["contrato"] == "PJ" and a["salario_min"] == 5000
    assert any("Python" in f for f in a["pontos_fracos"])


def test_limpar_corta_valores_da_ia():
    r = limpar({"notas": {"cargo": 99, "ferramentas": -3}, "penalidades": [["x", -50], ["y"]], "requisitos": [{"requisito": "SQL", "atende": "talvez"}],
                "contrato": "Freela", "salario_min": "abc", "motor": "IA · teste"})
    assert r["notas"]["cargo"] == 30 and r["notas"]["ferramentas"] == 0
    assert r["penalidades"] == [["x", -5]] and r["requisitos"][0]["atende"] == "parcial"
    assert r["contrato"] == "Não informado" and r["salario_min"] is None and r["ia"] is True


def test_alerta_de_golpe_e_google_vagas(monkeypatch):
    from app.analise import alerta_golpe
    assert "golpe" in alerta_golpe("Trabalhe de casa! Pague a taxa de inscrição via Pix", "Empresa X").lower()
    assert alerta_golpe("Analista de dados com SQL e Power BI", "Stone") == ""
    resposta = json.dumps({"jobs_results": [{"title": "Analista de Qualidade", "company_name": "Beta", "location": "Fortaleza, CE",
        "description": "Monitoria", "detected_extensions": {"posted_at": "há 3 dias", "work_from_home": True},
        "apply_options": [{"title": "Indeed", "link": "https://br.indeed.com/vaga/1"}], "job_id": "abc"}]})
    monkeypatch.setenv("SERPAPI_KEY", "teste")
    monkeypatch.setattr(F, "_get", lambda *a, **k: resposta)
    v = F.buscar_google("analista de qualidade", True)[0]
    assert v["fonte"] == "Google (Indeed)" and v["modelo"] == "remoto" and v["url"].startswith("https://br.indeed.com")
    assert 60 < F.horas_desde(v["publicado_em"]) < 80


def test_indeed_pelo_apify_le_formatos_diferentes(monkeypatch):
    itens = [
        {"key": "abc123", "title": "Analista de Qualidade", "employer": {"name": "Empresa A"},
         "location": {"formatted": {"long": "Fortaleza, CE"}}, "description": {"text": "Monitoria e SQL. Home office."},
         "datePublished": 1797000000000, "url": "https://br.indeed.com/viewjob?jk=abc123"},
        {"jobKey": "def456", "jobTitle": "Analista de Dados Remoto", "companyName": "Empresa B", "formattedLocation": "Remoto",
         "descriptionText": "Power BI", "salaryMin": 4000, "salaryMax": 5000, "postedAt": "há 2 dias"},
    ]
    monkeypatch.setenv("APIFY_TOKEN", "teste")
    monkeypatch.setattr(F, "_get", lambda *a, **k: json.dumps(itens))
    a, b = F.buscar_indeed("analista", False)
    assert a["fonte"] == "Indeed" and a["empresa"] == "Empresa A" and a["local"] == "Fortaleza, CE" and a["publicado_em"].startswith("2026")
    assert b["empresa"] == "Empresa B" and b["modelo"] == "remoto" and b["url"].endswith("jk=def456") and b["salario_texto"].startswith("R$ 4.000")
    monkeypatch.delenv("APIFY_TOKEN")
    assert F.buscar_indeed("analista", False) == []
