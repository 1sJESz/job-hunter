import io
import os
import tempfile

os.environ["JOBHUNTER_DB"] = os.path.join(tempfile.mkdtemp(), "teste.db")
os.environ["JOBHUNTER_BUSCA_SINCRONA"] = "1"
os.environ["JOBHUNTER_FONTES_NAO_OFICIAIS"] = "1"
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
    "carreiras": [
        {"fonte": "Página de carreira", "id_externo": "gh-9", "titulo": "Analista de Qualidade Pleno", "empresa": "Beta", "local": "Brasil",
         "modelo": "remoto", "url": "https://job-boards.greenhouse.io/beta/jobs/9", "descricao": "", "publicado_em": "",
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
    perfil.update(cargos_alvo=["Analista de Qualidade", "Analista de Dados"], modelos=["remoto"], fontes=["gupy", "carreiras", "remotive"])
    assert cli.put("/api/perfil", json=perfil, headers=h).status_code == 200
    bid = cli.post("/api/buscas", headers=h).json()["id"]
    b = cli.get(f"/api/buscas/{bid}", headers=h).json()
    assert b["status"] == "concluida", b
    assert b["fontes"]["remotive"]["status"] == "erro"
    vagas = cli.get("/api/vagas?status=Encontrada", headers=h).json()
    titulos = [(v["empresa"], v["titulo"]) for v in vagas]
    assert titulos.count(("Beta", "Analista de Qualidade Pleno")) == 1  # duplicada entre Gupy e página de carreira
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


def test_filtros_da_busca_tiram_vagas_antigas_e_ficam_no_perfil(monkeypatch):
    from datetime import datetime, timedelta, timezone
    antiga = (datetime.now(timezone.utc) - timedelta(days=65)).isoformat()
    nova = (datetime.now(timezone.utc) - timedelta(days=2)).isoformat()
    def falso(fonte, termo, so_remoto, local=""):
        if fonte != "gupy":
            return []
        base = {"fonte": "Gupy", "local": "Brasil", "modelo": "remoto", "url": "https://x.gupy.io/1", "descricao": "Qualidade, Power BI e SQL.",
                "salario_texto": "", "candidatos": None, "logo": ""}
        return [dict(base, id_externo="a", titulo="Analista de Qualidade", empresa="Antiga", publicado_em=antiga),
                dict(base, id_externo="b", titulo="Analista de Qualidade", empresa="Nova", publicado_em=nova)]
    monkeypatch.setattr(F, "buscar", falso)
    h = conta("filtros@exemplo.com")
    cli.post("/api/curriculo", json={"nome": "cv.txt", "texto": CV}, headers=h)
    cli.post("/api/buscas", json={"max_dias": 7, "modelos": ["remoto"], "aceita_internacional": False}, headers=h)
    empresas = {v["empresa"] for v in cli.get("/api/vagas", headers=h).json()}
    assert empresas == {"Nova"}
    p = cli.get("/api/perfil", headers=h).json()
    assert p["max_dias"] == 7 and p["aceita_internacional"] is False


def test_foto_do_perfil():
    h = conta("foto@exemplo.com")
    assert cli.put("/api/perfil/avatar", json={"imagem": "javascript:alert(1)"}, headers=h).status_code == 422
    img = "data:image/webp;base64,UklGRhoAAABXRUJQVlA4TA0AAAAvAAAAEAcQERGIiP4HAA=="
    assert cli.put("/api/perfil/avatar", json={"imagem": img}, headers=h).status_code == 200
    assert cli.get("/api/me", headers=h).json()["avatar"] == img


def test_ats_verifica_curriculo_e_plataformas(cliente_convidado=None):
    from fastapi.testclient import TestClient
    from app.main import app
    c = TestClient(app)
    tok = c.post("/api/auth/convidado").json()["token"]
    h = {"Authorization": f"Bearer {tok}", "X-Lang": "en"}
    cv = ("Ana Example\nQuality Analyst\nana@example.com | +55 11 90000-0000 | linkedin.com/in/ana-example\n"
          "Summary\nAnalyst with 7 years in quality.\nExperience\nQuality Analyst, Alpha, Mar 2022 to present\n"
          "- Reduced complaints by 18% with DMAIC\n- Built Power BI dashboards and SQL queries\n- Trained 20 agents\n"
          "Education\nSystems Analysis, 2023\nSkills\nPower BI, SQL, Excel, Python\nLanguages\nEnglish (advanced)\n") * 2
    r = c.post("/api/ats", json={"texto": cv, "vaga": "Quality analyst with SQL, Power BI and Tableau."}, headers=h)
    assert r.status_code == 200, r.text
    d = r.json()
    nomes = {p["chave"] for p in d["plataformas"]}
    assert {"gupy", "indeed", "infojobs", "linkedin", "internacional"} <= nomes
    kw = next(x for x in d["regras"] if x["regra"] == "palavras")
    assert "Tableau" in kw["faltando"]
    assert 0 <= d["nota_geral"] <= 100


def test_adaptar_sem_ia_avisa():
    import os
    from fastapi.testclient import TestClient
    from app.main import app
    c = TestClient(app)
    tok = c.post("/api/auth/convidado").json()["token"]
    for k in ("GEMINI_API_KEY", "GROQ_API_KEY", "OPENROUTER_API_KEY", "ANTHROPIC_API_KEY"):
        os.environ.pop(k, None)
    r = c.post("/api/ats/adaptar", json={"texto": "Analista de qualidade. " * 20, "idioma": "es"}, headers={"Authorization": f"Bearer {tok}"})
    assert r.status_code == 503


def _cliente_convidado():
    from fastapi.testclient import TestClient
    from app.main import app
    c = TestClient(app)
    tok = c.post("/api/auth/convidado").json()["token"]
    return c, {"Authorization": f"Bearer {tok}", "X-Lang": "pt"}


CV_TESTE = ("Ana Exemplo\nAnalista de Qualidade\nana@exemplo.com | (11) 90000-0000\n"
            "Resumo\nAnalista com 7 anos em qualidade.\nExperiência\nAnalista de Qualidade, Alfa, 2022 - atual\n"
            "- Reduzi reclamações em 18% com DMAIC\n- Painéis em Power BI e consultas SQL\n"
            "Formação\nAnálise de Sistemas, 2023\nCompetências\nPower BI, SQL, Excel\n") * 2


def test_ats_aceita_docx_e_md_e_compara_com_anterior():
    import base64, io
    from docx import Document
    c, h = _cliente_convidado()
    doc = Document()
    for linha in CV_TESTE.splitlines():
        doc.add_paragraph(linha)
    buf = io.BytesIO(); doc.save(buf)
    b64 = base64.b64encode(buf.getvalue()).decode()
    r1 = c.post("/api/ats", json={"pdf_base64": b64, "nome": "cv.docx"}, headers=h)
    assert r1.status_code == 200, r1.text
    assert r1.json()["anterior"] is None
    md = "# Ana Exemplo\n\n**Resumo**\n\n" + CV_TESTE
    r2 = c.post("/api/ats", json={"pdf_base64": base64.b64encode(md.encode()).decode(), "nome": "cv.md"}, headers=h)
    assert r2.status_code == 200, r2.text
    d = r2.json()
    assert d["anterior"]["arquivo"] == "cv.docx"
    assert d["anterior"]["nota"] == r1.json()["nota_geral"]
    assert len(d["historico"]) == 2


def test_pdf_sem_texto_explica_o_motivo():
    import base64
    from fpdf import FPDF
    pdf = FPDF(); pdf.add_page()  # página sem texto, como o "Microsoft Print to PDF" gera
    b64 = base64.b64encode(bytes(pdf.output())).decode()
    c, h = _cliente_convidado()
    r = c.post("/api/ats", json={"pdf_base64": b64, "nome": "cv.pdf"}, headers=h)
    assert r.status_code == 422
    assert "Print to PDF" in r.json()["detail"]


def test_exportar_cv_em_pdf_e_word_com_texto():
    import base64
    from app.analise import extrair_texto_arquivo
    c, h = _cliente_convidado()
    cv = {"nome": "Ana Exemplo", "titulo": "Analista de Qualidade", "contatos": {"email": "ana@exemplo.com"},
          "resumo": "Analista com 7 anos em qualidade.", "experiencias": [{"cargo": "Analista", "empresa": "Alfa",
          "periodo": "2022 - atual", "local": "", "topicos": ["Reduzi reclamações em 18%"]}],
          "formacao": [], "competencias": ["SQL"], "idiomas": [], "certificacoes": [], "idioma": "pt"}
    for formato, nome in (("pdf", "cv.pdf"), ("docx", "cv.docx")):
        r = c.post("/api/ats/exportar", json={"cv": cv, "formato": formato}, headers=h)
        assert r.status_code == 200, r.text
        texto = extrair_texto_arquivo(base64.b64encode(r.content).decode(), nome)
        assert "Reduzi" in texto and "ana exemplo" in texto.lower() and "ana@exemplo.com" in texto
