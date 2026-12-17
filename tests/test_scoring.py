from scoring.scoring import Vaga, indice_match, chance_unica, nota_salario, prioridade, equivalente_clt


def vaga_base(**kw):
    d = dict(titulo="Analista de Qualidade", empresa="Empresa X", cargo=28, ferramentas=16, modelo=15, senioridade=8, idioma=9,
             salario_min=4000, salario_max=5000)
    d.update(kw)
    return Vaga(**d)


def test_pesos_somam_ate_100():
    v = vaga_base(cargo=30, ferramentas=20, modelo=15, senioridade=10, idioma=10)
    assert indice_match(v)["indice"] == 100


def test_notas_parciais_nao_passam_do_peso():
    v = vaga_base(cargo=99)
    assert indice_match(v)["partes"]["cargo"] == 30


def test_salario_estimado_vale_80_por_cento():
    assert nota_salario(vaga_base(salario_estimado=True)) == 12.0


def test_pj_desconta_30_por_cento():
    assert equivalente_clt(5000, "PJ") == 3500
    v = vaga_base(contrato="PJ", salario_min=4000, salario_max=4500)  # 2.800 a 3.150 CLT-equivalente
    assert nota_salario(v) == 3.0


def test_remoto_clt_aceita_salario_minimo():
    v = vaga_base(salario_min=1700, salario_max=1900)
    assert nota_salario(v) == 15.0
    local = vaga_base(salario_min=1700, salario_max=1900, modelo_trabalho="local")
    assert nota_salario(local) == 3.0


def test_salario_nao_informado_nao_corta():
    assert nota_salario(vaga_base(salario_min=None, salario_max=None)) == 8.0


def test_penalidades_tem_limite():
    v = vaga_base(penalidades=[("a", -5), ("b", -5), ("c", -5), ("d", -5)])
    r = indice_match(v)
    assert "soma -15" in r["decomposicao"]


def test_fonte_nao_confirmada_tem_teto_50():
    v = vaga_base(confirmada=False, cargo=30, ferramentas=20)
    assert indice_match(v)["indice"] == 50


def test_chance_muitos_candidatos_e_1():
    assert chance_unica(vaga_base(candidatos=350))["chance"] == 1


def test_chance_vaga_de_nicho_recente_e_5():
    v = vaga_base(candidatos=12, combinacao_rara=4, horas_desde_publicacao=3)
    assert chance_unica(v)["chance"] == 5


def test_chance_fica_entre_1_e_5():
    v = vaga_base(candidatos=900, marca_grande_simplificada=True, requisitos_faltando=3)
    assert chance_unica(v)["chance"] == 1


def test_prioridade_e_indice_vezes_chance():
    v = vaga_base(candidatos=40)
    assert prioridade(v) == indice_match(v)["indice"] * chance_unica(v)["chance"]


def test_limpar_garante_limites_da_resposta_da_ia():
    from app.analise import limpar
    r = limpar({"notas": {"cargo": 99, "ferramentas": -3, "modelo": "12"}, "penalidades": [["x", -20], ["ruim"]],
                "requisitos": [{"requisito": "SQL", "atende": "nao"}]})
    assert r["notas"]["cargo"] == 30 and r["notas"]["ferramentas"] == 0 and r["notas"]["modelo"] == 12
    assert r["penalidades"] == [["x", -5]] and r["requisitos_faltando"] == 1


def test_provedores_de_ia(monkeypatch):
    import app.analise as an
    for k in ["GEMINI_API_KEY", "GROQ_API_KEY", "OPENROUTER_API_KEY", "ANTHROPIC_API_KEY", "JOBHUNTER_IA"]:
        monkeypatch.delenv(k, raising=False)
    assert an.provedor() is None
    monkeypatch.setenv("GROQ_API_KEY", "x")
    monkeypatch.setenv("GEMINI_API_KEY", "y")
    assert an.provedor() == "gemini"
    monkeypatch.setenv("JOBHUNTER_IA", "groq")
    assert an.provedor() == "groq"
    chamadas = []
    resposta = {"choices": [{"message": {"content": '{"resumo": "bom", "notas": {"cargo": 22}}'}}]}
    monkeypatch.setattr(an, "_post_json", lambda url, corpo, cab: chamadas.append((url, cab)) or resposta)
    r = an.analisar("cv " * 100, "vaga de analista de qualidade", "Analista")
    assert r["motor"].startswith("IA (groq") and r["notas"]["cargo"] == 22
    assert "groq.com" in chamadas[0][0] and chamadas[0][1]["Authorization"] == "Bearer x"
    monkeypatch.setenv("JOBHUNTER_IA", "gemini")
    monkeypatch.setattr(an, "_post_json", lambda url, corpo, cab: chamadas.append((url, cab)) or
                        {"candidates": [{"content": {"parts": [{"text": '{"resumo": "ok", "notas": {"idioma": 9}}'}]}}]})
    r = an.analisar("cv " * 100, "vaga", "Analista")
    assert r["motor"].startswith("IA (gemini") and r["notas"]["idioma"] == 9
    assert "generativelanguage.googleapis.com" in chamadas[-1][0] and chamadas[-1][1]["x-goog-api-key"] == "y"
