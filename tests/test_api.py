import os
import tempfile

os.environ["JOBHUNTER_DB"] = os.path.join(tempfile.mkdtemp(), "teste.db")

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

cli = TestClient(app)


def conta(email, exemplos=False):
    r = cli.post("/api/auth/cadastro", json={"email": email, "nome": "Teste", "senha": "segredo1", "com_exemplos": exemplos})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["token"]}


def test_pagina_e_health():
    assert cli.get("/").status_code == 200
    assert cli.get("/api/health").json()["app"] == "job-hunter"


def test_cadastro_login_e_senha_errada():
    conta("ana@exemplo.com")
    assert cli.post("/api/auth/login", json={"email": "ana@exemplo.com", "senha": "segredo1"}).status_code == 200
    assert cli.post("/api/auth/login", json={"email": "ana@exemplo.com", "senha": "errada"}).status_code == 401
    assert cli.post("/api/auth/cadastro", json={"email": "ana@exemplo.com", "nome": "x", "senha": "segredo1"}).status_code == 409


def test_rotas_exigem_login():
    assert cli.get("/api/vagas").status_code == 401


def test_vaga_pontuada_no_servidor_e_duplicada():
    h = conta("bia@exemplo.com")
    v = {"titulo": "Analista de Qualidade", "empresa": "Alfa", "cargo": 30, "ferramentas": 20, "modelo": 15,
         "senioridade": 10, "idioma": 10, "salario_min": 4000, "salario_max": 5000, "candidatos": 10,
         "combinacao_rara": 3, "horas_desde_publicacao": 2}
    r = cli.post("/api/vagas", json=v, headers=h)
    assert r.status_code == 201 and r.json()["indice"] == 100 and r.json()["chance"] == 5
    assert cli.post("/api/vagas", json=v, headers=h).status_code == 409


def test_dados_isolados_por_conta():
    h1, h2 = conta("c1@exemplo.com", exemplos=True), conta("c2@exemplo.com")
    assert len(cli.get("/api/vagas", headers=h1).json()) == 7
    assert cli.get("/api/vagas", headers=h2).json() == []
    vid = cli.get("/api/vagas", headers=h1).json()[0]["id"]
    assert cli.patch(f"/api/vagas/{vid}/status", json={"status": "Entrevista"}, headers=h2).status_code == 404


def test_status_painel_e_perfil():
    h = conta("d@exemplo.com", exemplos=True)
    vid = cli.get("/api/vagas", headers=h).json()[0]["id"]
    assert cli.patch(f"/api/vagas/{vid}/status", json={"status": "Inválido"}, headers=h).status_code == 422
    assert cli.patch(f"/api/vagas/{vid}/status", json={"status": "Proposta"}, headers=h).json()["status"] == "Proposta"
    p = cli.get("/api/painel", headers=h).json()
    assert p["total"] == 7 and p["por_status"]["Proposta"] >= 1
    perfil = cli.get("/api/perfil", headers=h).json()
    perfil["piso_padrao"] = 5000
    assert cli.put("/api/perfil", json=perfil, headers=h).json()["piso_padrao"] == 5000


CV = ("Analista de Qualidade com 7 anos em contact center. Monitoria de qualidade, causa raiz com DMAIC e Lean Six Sigma, "
      "indicadores FCR, TMA e CSAT. Dashboards em Power BI e Excel avançado, consultas SQL e automação com Python. "
      "Inglês avançado e espanhol intermediário. Prevenção a fraude em tickets multicanal.")
VAGA = ("Buscamos Analista de Qualidade Pleno, 100% remoto. Requisitos: monitoria de atendimento, Power BI, SQL, "
        "indicadores de CSAT e NPS, Zendesk e inglês avançado. Diferencial: Lean Six Sigma.")


def test_analise_exige_curriculo_e_compara():
    h = conta("e@exemplo.com")
    assert cli.post("/api/analise", json={"descricao": VAGA}, headers=h).status_code == 422
    assert cli.post("/api/curriculo", json={"texto": "curto"}, headers=h).status_code == 422
    assert cli.post("/api/curriculo", json={"nome": "cv.txt", "texto": CV * 2}, headers=h).status_code == 200
    a = cli.post("/api/analise", json={"titulo": "Analista de Qualidade", "descricao": VAGA}, headers=h).json()
    assert a["motor"].startswith("heurística")
    faltando = {r["requisito"] for r in a["requisitos"] if r["atende"] == "nao"}
    assert "Zendesk" in faltando and "Power BI" not in faltando
    assert a["notas"]["modelo"] == 15 and a["notas"]["idioma"] == 10


def test_analisar_vaga_salva_aplica_notas():
    h = conta("f@exemplo.com")
    cli.post("/api/curriculo", json={"texto": CV * 2}, headers=h)
    v = cli.post("/api/vagas", json={"titulo": "Analista de Qualidade", "empresa": "Beta", "descricao": VAGA}, headers=h).json()
    r = cli.post(f"/api/vagas/{v['id']}/analisar", headers=h).json()
    assert r["analise"]["pontos_fortes"] and r["ponto_fraco"].startswith("A vaga pede")
    assert r["indice"] != v["indice"]


def test_limite_diario_de_ia(monkeypatch):
    import app.analise as an
    import app.main as m
    monkeypatch.setattr(m, "ia_disponivel", lambda: True)
    monkeypatch.setattr(an, "ia_disponivel", lambda: True)
    monkeypatch.setattr(an, "analisar_com_ia", lambda *a, **k: {"motor": "IA (teste)", "resumo": "ok", "notas": {"cargo": 25}})
    monkeypatch.setattr(m, "LIMITE_IA_DIA", 2)
    h = conta("g@exemplo.com")
    cli.post("/api/curriculo", json={"texto": CV * 2}, headers=h)
    motores = [cli.post("/api/analise", json={"titulo": "Analista", "descricao": VAGA}, headers=h).json()["motor"] for _ in range(3)]
    assert motores[0] == "IA (teste)" and motores[1] == "IA (teste)"
    assert motores[2].startswith("heurística") and "limite de 2" in motores[2]
    assert cli.get("/api/me", headers=h).json()["ia_restantes_hoje"] == 0
