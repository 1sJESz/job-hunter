import json
import os
import tempfile

os.environ.setdefault("JOBHUNTER_DB", os.path.join(tempfile.mkdtemp(), "teste.db"))
os.environ["JOBHUNTER_BUSCA_SINCRONA"] = "1"

from fastapi.testclient import TestClient  # noqa: E402

from app import contas  # noqa: E402
from app.comum import limpar_expirados  # noqa: E402
from app.db import conexao  # noqa: E402
from app.main import app  # noqa: E402

cli = TestClient(app)
CV = ("Ana Teste\\nAnalista de Qualidade\\nana.teste@exemplo.com | (85) 99876-5432 | linkedin.com/in/anateste | CPF 123.456.789-00\\n"
      "2018-2024 Empresa Alfa: monitoria de qualidade, causa raiz, Power BI, SQL e Excel. Reduzi reclamações em 20%.\\n"
      "Idiomas: Inglês avançado.").replace("\\\\n", "\\n")


def test_convidado_usa_sem_conta_e_cv_sai_sem_dados_pessoais():
    r = cli.post("/api/auth/convidado")
    assert r.status_code == 200 and r.json()["convidado"]
    h = {"Authorization": "Bearer " + r.json()["token"]}
    me = cli.get("/api/me", headers=h).json()
    assert me["convidado"] and me["email"] == ""
    p = cli.post("/api/curriculo", json={"nome": "cv.txt", "texto": CV * 2}, headers=h).json()
    assert p["removidos"]["email"] >= 1 and p["removidos"]["telefone"] >= 1 and p["removidos"]["cpf"] >= 1
    dados = cli.get("/api/conta/exportar", headers=h).json()
    texto = dados["perfil"]["curriculo_texto"]
    assert "ana.teste@exemplo.com" not in texto and "99876" not in texto and "123.456.789-00" not in texto


def test_converter_convidado_em_conta_mantem_dados():
    h = {"Authorization": "Bearer " + cli.post("/api/auth/convidado").json()["token"]}
    cli.post("/api/curriculo", json={"nome": "cv.txt", "texto": CV * 2}, headers=h)
    r = cli.post("/api/auth/converter", json={"email": "virou@exemplo.com", "nome": "Virou", "senha": "segredo1"}, headers=h)
    assert r.status_code == 200
    me = cli.get("/api/me", headers=h).json()
    assert not me["convidado"] and me["tem_curriculo"] and me["email"] == "virou@exemplo.com"
    assert cli.post("/api/auth/login", json={"email": "virou@exemplo.com", "senha": "segredo1"}).status_code == 200


def test_apagar_curriculo_e_apagar_conta():
    r = cli.post("/api/auth/cadastro", json={"email": "apaga@exemplo.com", "nome": "Apaga", "senha": "segredo1"})
    h = {"Authorization": "Bearer " + r.json()["token"]}
    cli.post("/api/curriculo", json={"nome": "cv.txt", "texto": CV * 2}, headers=h)
    assert cli.delete("/api/curriculo", headers=h).status_code == 200
    assert cli.get("/api/me", headers=h).json()["tem_curriculo"] is False
    assert cli.request("DELETE", "/api/conta", json={"confirmar": False}, headers=h).status_code == 422
    assert cli.request("DELETE", "/api/conta", json={"confirmar": True}, headers=h).status_code == 200
    assert cli.get("/api/me", headers=h).status_code == 401
    assert cli.post("/api/auth/login", json={"email": "apaga@exemplo.com", "senha": "segredo1"}).status_code == 401
    with conexao() as con:
        assert con.execute("SELECT 1 FROM users WHERE email = ?", ("apaga@exemplo.com",)).fetchone() is None


def test_limite_de_tentativas_de_login():
    cli.post("/api/auth/cadastro", json={"email": "forca@exemplo.com", "nome": "F", "senha": "segredo1"})
    for _ in range(5):
        assert cli.post("/api/auth/login", json={"email": "forca@exemplo.com", "senha": "errada"}).status_code == 401
    assert cli.post("/api/auth/login", json={"email": "forca@exemplo.com", "senha": "segredo1"}).status_code == 429


def test_convidado_parado_e_apagado():
    h = {"Authorization": "Bearer " + cli.post("/api/auth/convidado").json()["token"]}
    uid = None
    with conexao() as con:
        uid = con.execute("SELECT user_id FROM sessions WHERE token = ?", (h["Authorization"][7:],)).fetchone()["user_id"]
        con.execute("UPDATE users SET ultimo_acesso = '2000-01-01T00:00:00+00:00' WHERE id = ?", (uid,))
    limpar_expirados(forcar=True)
    with conexao() as con:
        assert con.execute("SELECT 1 FROM users WHERE id = ?", (uid,)).fetchone() is None


def test_cabecalhos_de_seguranca():
    r = cli.get("/")
    assert "frame-ancestors 'none'" in r.headers["content-security-policy"]
    assert r.headers["x-frame-options"] == "DENY" and r.headers["x-content-type-options"] == "nosniff"
    assert cli.get("/privacidade").status_code == 200 and cli.get("/termos").status_code == 200


def test_login_google_de_ponta_a_ponta(monkeypatch):
    assert cli.get("/api/auth/provedores").json() == {"google": False, "linkedin": False}
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "id-teste")
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "segredo-teste")
    assert cli.get("/api/auth/provedores").json()["google"] is True
    conv = cli.post("/api/auth/convidado").json()["token"]
    r = cli.get(f"/api/auth/google/inicio?sessao={conv}", follow_redirects=False)
    assert r.status_code == 302 and r.headers["location"].startswith("https://accounts.google.com/")
    estado = dict(x.split("=", 1) for x in r.headers["location"].split("?", 1)[1].split("&"))["state"]
    monkeypatch.setattr(contas, "_post_form", lambda url, campos: {"access_token": "tk"})
    monkeypatch.setattr(contas, "_get_json", lambda url, tok: {"email": "Social@Exemplo.com", "email_verified": True, "name": "Social"})
    r = cli.get(f"/api/auth/google/retorno?code=abc&state={estado}", follow_redirects=False)
    assert r.headers["location"].startswith("/app#sessao=")
    h = {"Authorization": "Bearer " + r.headers["location"].split("=", 1)[1]}
    me = cli.get("/api/me", headers=h).json()
    assert me["email"] == "social@exemplo.com" and me["entrada"] == "google" and not me["convidado"]
    # o mesmo "state" não serve duas vezes
    r = cli.get(f"/api/auth/google/retorno?code=abc&state={estado}", follow_redirects=False)
    assert r.headers["location"] == "/app#erro=expirado"
    # conta social não entra por senha
    assert cli.post("/api/auth/login", json={"email": "social@exemplo.com", "senha": "qualquer1"}).status_code == 400
