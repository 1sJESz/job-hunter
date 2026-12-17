import io
import os
import tempfile

os.environ["JOBHUNTER_DB"] = os.path.join(tempfile.mkdtemp(), "teste.db")
os.environ["JOBHUNTER_BUSCA_SINCRONA"] = "1"
for k in ("GEMINI_API_KEY", "GROQ_API_KEY", "OPENROUTER_API_KEY", "ANTHROPIC_API_KEY"):
    os.environ.pop(k, None)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import fontes as F  # noqa: E402
from app.main import app  # noqa: E402

cli = TestClient(app)

CV = """Maria Exemplo
Analista de Qualidade e Dados
Fortaleza, CE
Experiência
2019-2024 Empresa Alfa: monitoria de qualidade, análise de causa raiz, indicadores (KPIs) em Power BI e Excel avançado.
Reduzi reclamações em 18% com DMAIC. SQL intermediário. Atendimento ao cliente e treinamento de equipe.
Idiomas: Inglês avançado.
"""

VAGAS_FALSAS = {
    "gupy": [
        {"fonte": "Gupy", "id_externo": "1", "titulo": "Analista de Qualidade Pleno", "empresa": "Beta", "local": "Brasil",
         "modelo": "remoto", "url": "https://beta.gupy.io/job/1", "descricao": "Buscamos analista de qualidade com Power BI, SQL e causa raiz. CLT. Salário R$ 4.500.",
         "publicado_em": "2026-12-16T10:00:00Z", "salario_texto": "", "candidatos": None, "logo": ""},
        {"fonte": "Gupy", "id_externo": "2", "titulo": "Desenvolvedor Java Sênior", "empresa": "Gama", "local": "Brasil",
         "modelo": "remoto", "url": "https://gama.gupy.io/job/2", "descricao": "Java, Spring, Kubernetes.",
         "publicado_em": "", "salario_texto": "", "candidatos": None, "logo": ""},
        {"fonte": "Gupy", "id_externo": "3", "titulo": "Analista de Dados", "empresa": "Delta", "local": "São Paulo, SP",
         "modelo": "presencial", "url": "https://delta.gupy.io/job/3", "descricao": "Analista de dados presencial em SP com SQL.",
         "publicado_em": "", "salario_texto": "", "candidatos": None, "logo": ""},
    ],
    "linkedin": [
        {"fonte": "LinkedIn", "id_externo": "9", "titulo": "Analista de Qualidade Pleno", "empresa": "Beta", "local": "Brasil",
         "modelo": "remoto", "url": "https://www.linkedin.com/jobs/view/9", "descricao": "", "publicado_em": "",
         "salario_texto": "", "candidatos": None, "logo": ""},
    ],
}


@pytest.fixture(autouse=True)
def fontes_falsas(monkeypatch):
    def falso(fonte, termo, so_remoto, local=""):
        if fonte == "remotive":
            raise F.FonteErro("o site não respondeu")
        return [dict(v) for v in VAGAS_FALSAS.get(fonte, [])]
    monkeypatch.setattr(F, "buscar", falso)
    monkeypatch.setattr(F, "detalhar_linkedin", lambda v: v)


def conta(email):
    r = cli.post("/api/auth/cadastro", json={"email": email, "nome": "Teste", "senha": "segredo1"})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["token"]}


def test_paginas_e_health():
    assert "Job Hunter" in cli.get("/").text
    assert cli.get("/app").status_code == 200
    assert cli.get("/static/js/app.js").status_code == 200
    assert cli.get("/api/health").json()["app"] == "job-hunter"


def test_cadastro_login_e_senha_errada():
    conta("ana@exemplo.com")
    assert cli.post("/api/auth/login", json={"email": "ana@exemplo.com", "senha": "segredo1"}).status_code == 200
    assert cli.post("/api/auth/login", json={"email": "ana@exemplo.com", "senha": "errada"}).status_code == 401
    assert cli.post("/api/auth/cadastro", json={"email": "ana@exemplo.com", "nome": "x", "senha": "segredo1"}).status_code == 409


def test_rotas_exigem_login():
    assert cli.get("/api/vagas").status_code == 401
    assert cli.post("/api/buscas").status_code == 401


def test_busca_exige_curriculo():
    h = conta("sem.cv@exemplo.com")
    assert cli.post("/api/buscas", headers=h).status_code == 422


def test_curriculo_monta_perfil_sozinho():
    h = conta("cv@exemplo.com")
    r = cli.post("/api/curriculo", json={"nome": "cv.txt", "texto": CV}, headers=h)
    assert r.status_code == 200, r.text
    p = r.json()
    assert "Power BI" in p["ferramentas"] and p["cargos_alvo"]
    assert any(i["idioma"] == "Inglês" for i in p["idiomas"])
    assert cli.get("/api/me", headers=h).json()["tem_curriculo"] is True


def test_busca_encontra_filtra_deduplica_e_pontua():
    h = conta("busca@exemplo.com")
    cli.post("/api/curriculo", json={"nome": "cv.txt", "texto": CV}, headers=h)
    perfil = cli.get("/api/perfil", headers=h).json()
    perfil.update(cargos_alvo=["Analista de Qualidade", "Analista de Dados"], modelos=["remoto"], fontes=["gupy", "linkedin", "remotive"])
    assert cli.put("/api/perfil", json=perfil, headers=h).status_code == 200
    bid = cli.post("/api/buscas", headers=h).json()["id"]
    b = cli.get(f"/api/buscas/{bid}", headers=h).json()
    assert b["status"] == "concluida", b
    assert b["fontes"]["remotive"]["status"] == "erro"
    vagas = cli.get("/api/vagas?status=Encontrada", headers=h).json()
    titulos = [(v["empresa"], v["titulo"]) for v in vagas]
    assert titulos.count(("Beta", "Analista de Qualidade Pleno")) == 1  # duplicada entre Gupy e LinkedIn
    assert not any(v["titulo"].startswith("Desenvolvedor Java") for v in vagas)  # nada a ver com o perfil
    assert not any(v["modelo"] == "presencial" for v in vagas)  # perfil só remoto
    v = vagas[0]
    assert 0 <= v["indice"] <= 100 and 1 <= v["chance"] <= 5
    assert v["analise"]["pontos_fortes"] and v["analise"]["resumo_vaga"]
    # segunda busca não repete o que já foi visto
    bid2 = cli.post("/api/buscas", headers=h).json()["id"]
    assert cli.get(f"/api/buscas/{bid2}", headers=h).json()["novas"] == 0


def test_status_carta_excel_e_isolamento():
    h = conta("fluxo@exemplo.com")
    cli.post("/api/curriculo", json={"nome": "cv.txt", "texto": CV}, headers=h)
    cli.post("/api/buscas", headers=h)
    v = cli.get("/api/vagas", headers=h).json()[0]
    r = cli.patch(f"/api/vagas/{v['id']}", json={"status": "Candidatada", "observacoes": "falei com a recrutadora"}, headers=h)
    assert r.json()["status"] == "Candidatada" and r.json()["candidatada_em"]
    assert cli.patch(f"/api/vagas/{v['id']}", json={"status": "Inventado"}, headers=h).status_code == 422
    carta = cli.post(f"/api/vagas/{v['id']}/carta", headers=h).json()
    assert v["empresa"] in carta["mensagem"]
    x = cli.get("/api/vagas/exportar.xlsx", headers=h)
    assert x.status_code == 200 and x.content[:2] == b"PK"
    from openpyxl import load_workbook
    ws = load_workbook(io.BytesIO(x.content)).active
    assert ws["A1"].value == "Encontrada em" and ws.max_row >= 2
    outra = conta("outra@exemplo.com")
    assert cli.get("/api/vagas", headers=outra).json() == []
    assert cli.patch(f"/api/vagas/{v['id']}", json={"status": "Salva"}, headers=outra).status_code == 404
    painel = cli.get("/api/painel", headers=h).json()
    assert painel["candidaturas"] == 1


def test_vaga_manual_analisada():
    h = conta("manual@exemplo.com")
    cli.post("/api/curriculo", json={"nome": "cv.txt", "texto": CV}, headers=h)
    r = cli.post("/api/vagas/manual", headers=h, json={"titulo": "Especialista em Qualidade", "empresa": "Ômega", "modelo": "remoto",
                                                      "descricao": "Vaga remota para qualidade com Power BI, causa raiz e inglês avançado. PJ."})
    assert r.status_code == 201, r.text
    assert r.json()["status"] == "Salva" and r.json()["analise"]["contrato"] == "PJ"


def test_ingles_de_ponta_a_ponta():
    h = conta("english@exemplo.com")
    h["X-Lang"] = "en"
    assert cli.post("/api/buscas", headers=h).json()["detail"].startswith("Upload your résumé")
    cli.post("/api/curriculo", json={"nome": "cv.txt", "texto": CV}, headers=h)
    bid = cli.post("/api/buscas", json={"lingua": "en"}, headers=h).json()["id"]
    assert cli.get(f"/api/buscas/{bid}", headers=h).json()["status"] == "concluida"
    v = cli.get("/api/vagas", headers=h).json()[0]
    assert v["faixa"] in {"excelente", "bom", "parcial", "baixo"}
    assert v["analise"]["pontos_fortes"][0].startswith("You prove")
    assert "applicants" in v["motivo_chance"]
    assert cli.post(f"/api/vagas/{v['id']}/carta", headers=h).json()["mensagem"].startswith("Hello")
    from openpyxl import load_workbook
    x = cli.get("/api/vagas/exportar.xlsx?lingua=en", headers=h)
    assert load_workbook(io.BytesIO(x.content)).active["A1"].value == "Found on"
