import json

from app import fontes as F
from app.analise import analisar_lote, limpar

GUPY = json.dumps({"data": [{"id": 13041565, "name": "Analista de Qualidade (QA) Pleno - Home Office", "description": "Vaga CLT, 100% home office.",
                             "careerPageName": "Ativa GR", "careerPageLogo": "", "type": "vacancy_type_effective",
                             "publishedDate": "2026-12-16T16:27:30.037Z", "workplaceType": "remote", "city": "", "state": "",
                             "jobUrl": "https://ativagr.gupy.io/job/x"}], "pagination": {"total": 1}})

LINKEDIN = """<li><div class="base-card base-search-card" data-entity-urn="urn:li:jobPosting:4500359473">
<a class="base-card__full-link absolute" href="https://www.linkedin.com/jobs/view/quality-analyst-at-leonardo-drs-4500359473?position=1&amp;x=2"><span class="sr-only">Quality Analyst</span></a>
<div class="base-search-card__info"><h3 class="base-search-card__title">
        Quality Analyst
      </h3><h4 class="base-search-card__subtitle"><a class="hidden-nested-link" href="#">Leonardo DRS</a></h4>
<div class="base-search-card__metadata"><span class="job-search-card__location">São Paulo, Brasil</span>
<time class="job-search-card__listdate" datetime="2026-12-15">Há 2 dias</time></div></div></div></li>"""

DETALHE = """<div class="show-more-less-html__markup relative">Monitorar <strong>qualidade</strong>.<br>Inglês avançado.</div>
<figcaption class="num-applicants__caption">Mais de 200 candidatos</figcaption>"""

REMOTIVE = json.dumps({"jobs": [
    {"id": 1, "url": "https://remotive.com/1", "title": "Data Analyst", "company_name": "Acme", "candidate_required_location": "Worldwide",
     "description": "<p>SQL</p>", "publication_date": "2026-12-14T20:34:41", "salary": "$50k"},
    {"id": 2, "url": "https://remotive.com/2", "title": "Data Analyst", "company_name": "OnlyUS", "candidate_required_location": "USA only",
     "description": "x", "publication_date": "2026-12-14T20:34:41"}]})


def test_parse_gupy():
    v = F.parse_gupy(GUPY)[0]
    assert v["empresa"] == "Ativa GR" and v["modelo"] == "remoto" and v["url"].startswith("https://")


def test_parse_linkedin_lista_e_detalhe():
    v = F.parse_linkedin_lista(LINKEDIN)[0]
    assert v["titulo"] == "Quality Analyst" and v["empresa"] == "Leonardo DRS" and v["id_externo"] == "4500359473"
    assert v["url"] == "https://www.linkedin.com/jobs/view/quality-analyst-at-leonardo-drs-4500359473"
    d = F.parse_linkedin_detalhe(DETALHE)
    assert d["candidatos"] == 201 and "qualidade" in d["descricao"]
    assert F.candidatos_do_texto("Seja um dos 25 primeiros a se candidatar") == 24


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
