"""Verificador de currículo para ATS (sistemas de triagem como Gupy, Indeed, InfoJobs, LinkedIn, Workday e Greenhouse).

Como funciona
1. simular_leitura(): faz o que um ATS faz ao receber o arquivo: tira o texto, procura contato,
   seções, datas e palavras-chave. Se o texto não sai do PDF, o ATS também não lê.
2. checagens(): regras objetivas (contato, seções com nome padrão, datas, tamanho, resultados com
   números, verbos de ação, caracteres que confundem leitores). Cada regra tem peso e dica.
3. notas_por_plataforma(): cada plataforma pesa as regras de um jeito e tem dicas próprias.
4. Com IA disponível, revisao_ia() pede a visão de uma recrutadora: o que ela leu, 5 melhorias e
   reescritas de tópicos. Sem IA, o resultado das regras já é completo.

Para acrescentar uma plataforma, inclua uma entrada em PLATAFORMAS (pesos e dicas pt/en).
"""
from __future__ import annotations

import re

from app.analise import TERMOS, anonimizar, ia_disponivel, ia_json, nome_termo, normalizar

SECOES = {
    "resumo": r"\b(resumo|perfil profissional|objetivo|summary|profile|objective|about me|sobre mim)\b",
    "experiencia": r"\b(experi[eê]ncia|hist[oó]rico profissional|experience|work history|employment)\b",
    "formacao": r"\b(forma[cç][aã]o|escolaridade|educa[cç][aã]o|education|academic)\b",
    "competencias": r"\b(compet[eê]ncias|habilidades|conhecimentos|skills|technical skills|ferramentas)\b",
    "idiomas": r"\b(idiomas|l[ií]nguas|languages)\b",
}
VERBOS = r"\b(liderei|criei|reduzi|aumentei|implantei|implementei|desenvolvi|melhorei|automatizei|conduzi|gerenciei|organizei|analisei|entreguei|treinei|monitorei|led|built|created|reduced|increased|implemented|developed|improved|automated|managed|delivered|trained|designed|launched|cut|grew)\b"

# rótulos curtos de cada regra: (pt, en)
REGRAS = {
    "texto": ("O texto sai do arquivo", "Text can be extracted"),
    "email": ("E-mail visível", "Email visible"),
    "telefone": ("Telefone visível", "Phone visible"),
    "linkedin": ("Link do LinkedIn", "LinkedIn link"),
    "secoes": ("Seções com nomes padrão", "Standard section headings"),
    "datas": ("Datas em formato que o ATS entende", "Dates in an ATS-friendly format"),
    "tamanho": ("Tamanho de 1 a 2 páginas", "Length of 1 to 2 pages"),
    "numeros": ("Resultados com números", "Results with numbers"),
    "verbos": ("Tópicos com verbos de ação", "Bullets start with action verbs"),
    "simbolos": ("Sem ícones e caracteres estranhos", "No icons or odd characters"),
    "palavras": ("Palavras-chave da vaga", "Keywords from the job"),
}
DICAS = {
    "texto": ("Gere o PDF a partir do Word ou Google Docs (Arquivo > Baixar > PDF). PDF escaneado ou feito de imagem chega vazio no ATS.",
              "Export the PDF from Word or Google Docs. A scanned or image-only PDF reaches the ATS empty."),
    "email": ("Coloque o e-mail em texto no topo, não dentro de imagem ou cabeçalho do Word.", "Put your email as plain text at the top, not inside an image or a Word header."),
    "telefone": ("Coloque o telefone com DDD (e +55 para vagas de fora) no topo.", "Add your phone with country code at the top."),
    "linkedin": ("Inclua o endereço do LinkedIn (linkedin.com/in/seu-nome). Recrutadores conferem.", "Add your LinkedIn URL (linkedin.com/in/your-name). Recruiters check it."),
    "secoes": ("Use títulos simples: Resumo, Experiência, Formação, Competências, Idiomas (ou Summary, Experience, Education, Skills, Languages).",
               "Use plain headings: Summary, Experience, Education, Skills, Languages."),
    "datas": ("Escreva as datas como 03/2022 a 05/2024 (ou Mar 2022 to May 2024) em todas as experiências.", "Write dates like Mar 2022 to May 2024 for every job."),
    "tamanho": ("Mire em 1 página até uns 7 anos de experiência e 2 páginas acima disso.", "Aim for 1 page up to about 7 years of experience, 2 pages beyond that."),
    "numeros": ("Troque tarefas por resultados: \"reduzi reclamações em 18%\" pesa mais que \"responsável por reclamações\".", "Turn duties into results: \"cut complaints by 18%\" beats \"responsible for complaints\"."),
    "verbos": ("Comece cada tópico com um verbo no passado: reduzi, implantei, automatizei, treinei.", "Start each bullet with a past-tense verb: reduced, implemented, automated, trained."),
    "simbolos": ("Tire ícones, emojis, gráficos de nível de habilidade e colunas lado a lado. O ATS lê fora de ordem ou descarta.",
                 "Remove icons, emojis, skill-level bars and side-by-side columns. ATS parsers scramble or drop them."),
    "palavras": ("Repita, com as mesmas palavras do anúncio, as ferramentas e competências que você realmente tem.", "Reuse the job ad's exact wording for the tools and skills you really have."),
}

# Peso de cada regra por plataforma (soma não precisa dar 100; a nota é proporcional)
PLATAFORMAS = {
    "gupy": {"nome": "Gupy", "pesos": dict(texto=20, email=8, telefone=8, linkedin=4, secoes=12, datas=10, tamanho=6, numeros=8, verbos=4, simbolos=8, palavras=22),
             "dicas": (["A Gupy compara o seu perfil com a vaga por palavras-chave: preencha os campos do perfil na Gupy (experiências, competências, idiomas) além de anexar o PDF.",
                        "Use os mesmos nomes de cargo e ferramentas que aparecem no anúncio.",
                        "Responda as perguntas eliminatórias com cuidado: elas costumam pesar mais que o currículo."],
                       ["Gupy matches your profile to the job by keywords: fill in the Gupy profile fields (jobs, skills, languages) besides attaching the PDF.",
                        "Use the same job titles and tool names the ad uses.",
                        "Answer the screening questions carefully: they often weigh more than the résumé."])},
    "indeed": {"nome": "Indeed", "pesos": dict(texto=20, email=8, telefone=8, linkedin=2, secoes=12, datas=10, tamanho=6, numeros=8, verbos=6, simbolos=10, palavras=18),
               "dicas": (["Mantenha o Currículo Indeed atualizado: na candidatura simplificada ele é o que a empresa vê primeiro.",
                          "Coloque no título do currículo o cargo que você busca (ex.: Analista de Qualidade).",
                          "Ative a visibilidade do currículo para recrutadores encontrarem você na busca."],
                         ["Keep your Indeed Resume up to date: in Easy Apply it is what the employer sees first.",
                          "Put the job title you want as your résumé headline.",
                          "Make your résumé visible so recruiters can find you in search."])},
    "infojobs": {"nome": "InfoJobs", "pesos": dict(texto=18, email=8, telefone=10, linkedin=2, secoes=14, datas=10, tamanho=6, numeros=8, verbos=4, simbolos=8, palavras=18),
                 "dicas": (["No InfoJobs o currículo é o formulário do site: preencha objetivo profissional, pretensão e cada experiência com datas.",
                            "Escreva o objetivo com o cargo exato que você busca.",
                            "Mantenha o currículo atualizado: currículos recentes aparecem antes para as empresas."],
                           ["On InfoJobs the résumé is the site form: fill in your goal, expected salary and every job with dates.",
                            "Write your goal with the exact job title you want.",
                            "Keep it updated: recent résumés show up first for employers."])},
    "linkedin": {"nome": "LinkedIn", "pesos": dict(texto=16, email=6, telefone=6, linkedin=10, secoes=10, datas=10, tamanho=6, numeros=10, verbos=6, simbolos=8, palavras=20),
                 "dicas": (["O título do perfil e a seção Sobre contam como currículo: use o cargo e as palavras-chave da sua área.",
                            "Na candidatura simplificada, anexe o PDF no idioma da vaga.",
                            "Liste competências no perfil: recrutadores filtram por elas."],
                           ["Your headline and About section act as a résumé: use your target title and keywords.",
                            "In Easy Apply, attach the PDF in the job's language.",
                            "List skills on your profile: recruiters filter by them."])},
    "internacional": {"nome": "Workday · Greenhouse · Lever", "pesos": dict(texto=22, email=8, telefone=6, linkedin=8, secoes=12, datas=10, tamanho=10, numeros=10, verbos=8, simbolos=8, palavras=18),
                      "dicas": (["Para vagas de fora, mande o currículo em inglês, sem foto, idade, estado civil ou documentos.",
                                 "Use 1 ou 2 páginas, datas como Mar 2022 to May 2024 e cidade com país (Fortaleza, Brazil).",
                                 "Informe fuso horário e disponibilidade para trabalho remoto quando a vaga for global."],
                                ["For roles abroad, send an English résumé with no photo, age, marital status or ID numbers.",
                                 "Keep it to 1 or 2 pages, with dates like Mar 2022 to May 2024 and city plus country.",
                                 "State your time zone and remote availability for global roles."])},
}


def simular_leitura(texto: str) -> dict:
    """O que um ATS consegue tirar do arquivo."""
    t = texto or ""
    n = normalizar(t)
    email = re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", t)
    telefone = re.search(r"(\+?\d{2}\s?)?\(?\d{2}\)?\s?9?\d{4}[-\s]?\d{4}", t)
    linkedin = re.search(r"linkedin\.com/in/[\w-]+", t, re.I)
    secoes = [k for k, rx in SECOES.items() if re.search(rx, n)]
    datas = re.findall(r"\b(0?[1-9]|1[0-2])/(19|20)\d{2}\b|\b(jan|fev|feb|mar|abr|apr|mai|may|jun|jul|ago|aug|set|sep|out|oct|nov|dez|dec)[a-z]*\.?\s+(19|20)\d{2}\b|\b(19|20)\d{2}\s*[-–a]\s*((19|20)\d{2}|atual|present)", n)
    palavras = len(re.findall(r"\w+", t))
    numeros = len(re.findall(r"\d+\s?%|\bR\$\s?\d|\$\s?\d|\b\d{2,}\b", t))
    linhas = [l.strip() for l in t.splitlines() if l.strip()]
    topicos = [l for l in linhas if re.match(r"^[•\-–▪●◦*]\s*", l)]
    com_verbo = [l for l in linhas if re.search(VERBOS, normalizar(l[:40]))]
    estranhos = len(re.findall(r"[\u2600-\u27BF\U0001F300-\U0001FAFF\uE000-\uF8FF]", t))
    ferramentas = [k for k, rx in TERMOS.items() if re.search(rx, n)]
    return {"email": email.group(0) if email else "", "telefone": telefone.group(0) if telefone else "",
            "linkedin": linkedin.group(0) if linkedin else "", "secoes": secoes, "datas": len(datas), "palavras": palavras,
            "paginas_estimadas": max(1, round(palavras / 450)), "numeros": numeros, "topicos": len(topicos),
            "linhas_com_verbo": len(com_verbo), "estranhos": estranhos, "competencias_lidas": ferramentas[:30],
            "caracteres": len(t)}


def checagens(leitura: dict, vaga: str = "", contato_removido: bool = False) -> list[dict]:
    """Cada regra: ok (True/False/None quando não dá para avaliar), detalhe e dica."""
    r = []
    def add(k, ok, det_pt, det_en):
        r.append({"regra": k, "ok": ok, "detalhe": (det_pt, det_en)})
    add("texto", leitura["caracteres"] >= 400, f"{leitura['caracteres']} caracteres lidos", f"{leitura['caracteres']} characters read")
    if contato_removido:
        for k in ("email", "telefone", "linkedin"):
            add(k, None, "não avaliado: o currículo salvo fica sem contatos", "not checked: the saved résumé has contacts removed")
    else:
        add("email", bool(leitura["email"]), leitura["email"] or "não encontrado", leitura["email"] or "not found")
        add("telefone", bool(leitura["telefone"]), leitura["telefone"] or "não encontrado", leitura["telefone"] or "not found")
        add("linkedin", bool(leitura["linkedin"]), leitura["linkedin"] or "não encontrado", leitura["linkedin"] or "not found")
    s = leitura["secoes"]
    add("secoes", all(x in s for x in ("experiencia", "formacao")) and len(s) >= 3,
        f"{len(s)} de 5 encontradas", f"{len(s)} of 5 found")
    add("datas", leitura["datas"] >= 2, f"{leitura['datas']} datas reconhecidas", f"{leitura['datas']} dates recognized")
    p = leitura["palavras"]
    add("tamanho", 250 <= p <= 1100, f"{p} palavras (cerca de {leitura['paginas_estimadas']} página(s))", f"{p} words (about {leitura['paginas_estimadas']} page(s))")
    add("numeros", leitura["numeros"] >= 3, f"{leitura['numeros']} números ou porcentagens", f"{leitura['numeros']} numbers or percentages")
    add("verbos", leitura["linhas_com_verbo"] >= 3, f"{leitura['linhas_com_verbo']} linhas começam com verbo de ação", f"{leitura['linhas_com_verbo']} lines start with an action verb")
    add("simbolos", leitura["estranhos"] == 0, f"{leitura['estranhos']} ícones ou símbolos", f"{leitura['estranhos']} icons or symbols")
    if vaga.strip():
        pedidas = [k for k, rx in TERMOS.items() if re.search(rx, normalizar(vaga))]
        tem = [k for k in pedidas if k in leitura["competencias_lidas"]]
        pct = round(100 * len(tem) / len(pedidas)) if pedidas else 100
        r.append({"regra": "palavras", "ok": pct >= 60, "detalhe": (f"{len(tem)} de {len(pedidas)} ({pct}%)", f"{len(tem)} of {len(pedidas)} ({pct}%)"),
                  "encontradas": tem, "faltando": [k for k in pedidas if k not in tem], "pct": pct})
    else:
        r.append({"regra": "palavras", "ok": None, "detalhe": ("cole uma vaga para comparar", "paste a job ad to compare")})
    return r


def notas_por_plataforma(regras: list[dict]) -> list[dict]:
    """Nota 0 a 100 por plataforma: regras avaliadas, pesadas pelo que cada ATS valoriza."""
    estado = {x["regra"]: x for x in regras}
    saida = []
    for chave, p in PLATAFORMAS.items():
        total = ganho = 0
        for regra, peso in p["pesos"].items():
            x = estado.get(regra)
            if not x or x["ok"] is None:
                continue
            total += peso
            if regra == "palavras":
                ganho += peso * min(1, x.get("pct", 0) / 80)
            elif x["ok"]:
                ganho += peso
        nota = round(100 * ganho / total) if total else 0
        saida.append({"chave": chave, "nome": p["nome"], "nota": nota, "dicas": p["dicas"]})
    return saida


PROMPT_ATS = """Você é uma recrutadora que usa um ATS (sistema de triagem). Leia o CURRÍCULO como o ATS leria e responda só com JSON válido, em {IDIOMA}.
Regras: use só o que está no currículo; nunca invente; seja específica e gentil.
Formato:
{"cargo_lido": "título profissional que o ATS identificaria",
 "anos_experiencia": 0,
 "experiencias_lidas": [{"cargo": "", "empresa": "", "periodo": ""}],
 "competencias_lidas": ["..."],
 "primeira_impressao": "2 frases: o que a recrutadora entende em 6 segundos",
 "melhorias": ["5 mudanças concretas, da mais importante para a menos"],
 "reescritas": [{"antes": "tópico fraco copiado do currículo", "depois": "versão com verbo de ação e resultado, sem inventar números"}],
 "cargos_que_combina": ["4 cargos de busca, 1 ou 2 em inglês"]}
{VAGA}
CURRÍCULO:
{cv}
"""

IDIOMA = {"pt": "português do Brasil", "en": "inglês (English)"}


def revisao_ia(texto: str, vaga: str, lingua: str) -> dict | None:
    if not ia_disponivel():
        return None
    extra = f"Compare também com esta VAGA e cite palavras-chave que faltam:\n{vaga[:6000]}\n" if vaga.strip() else ""
    try:
        dados, motor = ia_json(PROMPT_ATS.replace("{IDIOMA}", IDIOMA.get(lingua, IDIOMA["pt"])).replace("{VAGA}", extra).replace("{cv}", texto[:15000]))
    except Exception:
        return None
    def lista(k, n=8):
        v = dados.get(k) or []
        return [str(x)[:300] for x in v][:n] if isinstance(v, list) else []
    reesc = [{"antes": str(x.get("antes", ""))[:300], "depois": str(x.get("depois", ""))[:300]} for x in (dados.get("reescritas") or []) if isinstance(x, dict)][:5]
    exps = [{k: str(x.get(k, ""))[:120] for k in ("cargo", "empresa", "periodo")} for x in (dados.get("experiencias_lidas") or []) if isinstance(x, dict)][:8]
    try:
        anos = int(float(dados.get("anos_experiencia") or 0))
    except (TypeError, ValueError):
        anos = 0
    return {"motor": motor, "cargo_lido": str(dados.get("cargo_lido", ""))[:120], "anos_experiencia": anos, "experiencias_lidas": exps,
            "competencias_lidas": lista("competencias_lidas", 20), "primeira_impressao": str(dados.get("primeira_impressao", ""))[:500],
            "melhorias": lista("melhorias", 6), "reescritas": reesc, "cargos_que_combina": lista("cargos_que_combina", 6)}


def analisar(texto: str, vaga: str = "", lingua: str = "pt", contato_removido: bool = False, usar_ia: bool = True) -> dict:
    en = lingua == "en"
    leitura = simular_leitura(texto)
    regras = checagens(leitura, vaga, contato_removido)
    for x in regras:
        k = x["regra"]
        x["rotulo"] = REGRAS[k][1 if en else 0]
        x["detalhe"] = x["detalhe"][1 if en else 0]
        x["dica"] = DICAS[k][1 if en else 0]
    for x in regras:  # nomes das palavras-chave no idioma da tela
        for k in ("encontradas", "faltando"):
            if k in x:
                x[k] = [nome_termo(n, lingua) for n in x[k]]
    leitura["competencias_lidas"] = [nome_termo(n, lingua) for n in leitura["competencias_lidas"]]
    plataformas = notas_por_plataforma(regras)
    for p in plataformas:
        p["dicas"] = p["dicas"][1 if en else 0]
    avaliadas = [x for x in regras if x["ok"] is not None]
    geral = round(sum(p["nota"] for p in plataformas) / len(plataformas))
    return {"nota_geral": geral, "leitura": leitura, "regras": regras, "plataformas": plataformas,
            "aprovadas": sum(1 for x in avaliadas if x["ok"]), "avaliadas": len(avaliadas),
            "ia": revisao_ia(texto, vaga, lingua) if usar_ia else None}


# ---------------------------------------------------------------- adaptar o currículo para outro idioma
IDIOMAS_CV = {"pt": "português do Brasil", "en": "inglês americano (US English)", "es": "espanhol neutro (latino-americano)"}

PROMPT_ADAPTAR = """Você é especialista em currículos para ATS. Reescreva o CURRÍCULO em {IDIOMA}, adaptado ao padrão de recrutamento desse idioma e pronto para ATS.
Regras:
- Use só fatos do currículo. Nunca invente empresa, cargo, data, número, certificação ou ferramenta. Pode reescrever a frase, não o fato.
- Traduza cargos para o equivalente usado no mercado desse idioma (ex.: Analista de Qualidade Pleno -> Quality Analyst).
- Tópicos começam com verbo de ação no passado e mantêm os números que já existem.
- Datas no formato do idioma (inglês: Mar 2022 - Present; espanhol: mar. 2022 - actualidad; português: 03/2022 - atual).
- Sem foto, idade, estado civil, CPF ou documentos.
- Os marcadores [e-mail], [telefone] e [link] substituem dados pessoais: não os traduza nem os repita.
{VAGA}
Responda só com JSON:
{"nome": "", "titulo": "título profissional", "local": "cidade, país",
 "resumo": "3 frases",
 "experiencias": [{"cargo": "", "empresa": "", "local": "", "periodo": "", "topicos": ["..."]}],
 "formacao": ["curso, instituição, ano"], "certificacoes": ["..."],
 "competencias": ["..."], "idiomas": ["Português (nativo)"]}

CURRÍCULO:
{cv}
"""


def contatos_do_texto(texto: str) -> dict:
    """E-mail, telefone e LinkedIn do próprio currículo, devolvidos só para a própria pessoa (não vão para a IA)."""
    email = re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", texto or "")
    tel = re.search(r"(\+?\d{2}\s?)?\(?\d{2}\)?\s?9?\d{4}[-\s]?\d{4}", texto or "")
    lk = re.search(r"linkedin\.com/in/[\w-]+", texto or "", re.I)
    return {"email": email.group(0) if email else "", "telefone": tel.group(0) if tel else "", "linkedin": lk.group(0) if lk else ""}


def adaptar(texto: str, idioma: str, vaga: str = "") -> dict:
    seguro, _ = anonimizar(texto)
    extra = f"Destaque, sem inventar, o que conversa com esta VAGA:\n{vaga[:5000]}\n" if vaga.strip() else ""
    dados, motor = ia_json(PROMPT_ADAPTAR.replace("{IDIOMA}", IDIOMAS_CV.get(idioma, IDIOMAS_CV["en"])).replace("{VAGA}", extra).replace("{cv}", seguro[:15000]))
    def lista(v, n=30, tam=300):
        return [str(x)[:tam] for x in (v or []) if str(x).strip()][:n] if isinstance(v, list) else []
    exps = []
    for e in (dados.get("experiencias") or [])[:10]:
        if isinstance(e, dict):
            exps.append({k: str(e.get(k, ""))[:140] for k in ("cargo", "empresa", "local", "periodo")} | {"topicos": lista(e.get("topicos"), 8)})
    return {"idioma": idioma, "motor": motor, "nome": str(dados.get("nome", ""))[:80], "titulo": str(dados.get("titulo", ""))[:120],
            "local": str(dados.get("local", ""))[:80], "resumo": str(dados.get("resumo", ""))[:900], "experiencias": exps,
            "formacao": lista(dados.get("formacao"), 8), "certificacoes": lista(dados.get("certificacoes"), 10),
            "competencias": lista(dados.get("competencias"), 30, 60), "idiomas": lista(dados.get("idiomas"), 6, 60),
            "contatos": contatos_do_texto(texto)}


# ---------------------------------------------------------------- exportar o currículo adaptado
ROTULOS_CV = {"en": ["Summary", "Experience", "Education", "Certifications", "Skills", "Languages"],
              "es": ["Perfil", "Experiencia", "Formación", "Certificaciones", "Competencias", "Idiomas"],
              "pt": ["Resumo", "Experiência", "Formação", "Certificações", "Competências", "Idiomas"]}
TERRACOTA = (180, 96, 77)


def _linha_contato(cv: dict) -> str:
    c = cv.get("contatos") or {}
    return " · ".join(x for x in [cv.get("local", ""), c.get("email", ""), c.get("telefone", ""), c.get("linkedin", "")] if x)


def gerar_pdf(cv: dict) -> bytes:
    """PDF com texto selecionável (o ATS lê), fontes padrão e uma coluna só."""
    from fpdf import FPDF

    def t(s) -> str:  # as fontes padrão do PDF usam Latin-1: troca o que não cabe
        s = str(s or "").replace("–", "-").replace("—", "-").replace("•", "-").replace("’", "'").replace("“", '"').replace("”", '"').replace("·", "|")
        return s.encode("latin-1", "replace").decode("latin-1")

    r = ROTULOS_CV.get(cv.get("idioma"), ROTULOS_CV["en"])
    pdf = FPDF(format="A4")
    pdf.set_margins(18, 16, 18)
    pdf.set_auto_page_break(True, 16)
    pdf.add_page()
    pdf.set_title(t(cv.get("nome", "CV")))
    pdf.set_author(t(cv.get("nome", "")))
    pdf.set_font("Helvetica", "B", 20)
    pdf.cell(0, 9, t(cv.get("nome", "")).upper(), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "B", 12)
    pdf.set_text_color(*TERRACOTA)
    pdf.cell(0, 7, t(cv.get("titulo", "")), new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(90, 84, 76)
    pdf.set_font("Helvetica", "", 9.5)
    pdf.multi_cell(0, 5, t(_linha_contato(cv)), new_x="LMARGIN", new_y="NEXT")

    def secao(titulo):
        pdf.ln(3)
        pdf.set_font("Helvetica", "B", 10)
        pdf.set_text_color(*TERRACOTA)
        pdf.cell(0, 6, t(titulo).upper(), new_x="LMARGIN", new_y="NEXT")
        y = pdf.get_y()
        pdf.set_draw_color(217, 210, 200)
        pdf.line(pdf.l_margin, y, pdf.w - pdf.r_margin, y)
        pdf.ln(1.5)
        pdf.set_text_color(43, 38, 34)
        pdf.set_font("Helvetica", "", 10)

    def texto(s):
        pdf.multi_cell(0, 5.2, t(s), new_x="LMARGIN", new_y="NEXT")

    if cv.get("resumo"):
        secao(r[0]); texto(cv["resumo"])
    if cv.get("experiencias"):
        secao(r[1])
        for e in cv["experiencias"]:
            pdf.set_font("Helvetica", "B", 10.5)
            pdf.cell(pdf.epw * 0.68, 6, t(e.get("cargo", "")))
            pdf.set_font("Helvetica", "", 9.5)
            pdf.cell(0, 6, t(e.get("periodo", "")), align="R", new_x="LMARGIN", new_y="NEXT")
            pdf.set_font("Helvetica", "I", 9.5)
            pdf.cell(0, 5, t(" | ".join(x for x in [e.get("empresa", ""), e.get("local", "")] if x)), new_x="LMARGIN", new_y="NEXT")
            pdf.set_font("Helvetica", "", 10)
            for tp in e.get("topicos", []):
                pdf.set_x(pdf.l_margin + 3)
                pdf.multi_cell(0, 5.2, t("- " + tp), new_x="LMARGIN", new_y="NEXT")
            pdf.ln(1)
    for i, k in ((2, "formacao"), (3, "certificacoes")):
        if cv.get(k):
            secao(r[i])
            for x in cv[k]:
                texto(x)
    for i, k in ((4, "competencias"), (5, "idiomas")):
        if cv.get(k):
            secao(r[i]); texto(" | ".join(cv[k]))
    return bytes(pdf.output())


def gerar_docx(cv: dict) -> bytes:
    """Word editável, com títulos simples e sem tabelas (o jeito que o ATS lê melhor)."""
    import io as _io
    from docx import Document
    from docx.enum.text import WD_TAB_ALIGNMENT
    from docx.shared import Pt, RGBColor, Cm

    r = ROTULOS_CV.get(cv.get("idioma"), ROTULOS_CV["en"])
    doc = Document()
    for s in doc.sections:
        s.left_margin = s.right_margin = Cm(1.8)
        s.top_margin = s.bottom_margin = Cm(1.6)
    estilo = doc.styles["Normal"]
    estilo.font.name = "Arial"
    estilo.font.size = Pt(10.5)

    def par(texto="", negrito=False, tamanho=None, cor=None, italico=False, depois=2):
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(depois)
        run = p.add_run(texto)
        run.bold, run.italic = negrito, italico
        if tamanho:
            run.font.size = Pt(tamanho)
        if cor:
            run.font.color.rgb = RGBColor(*cor)
        return p

    par(cv.get("nome", "").upper(), True, 20, depois=0)
    par(cv.get("titulo", ""), True, 12, TERRACOTA, depois=0)
    par(_linha_contato(cv), tamanho=9.5, cor=(90, 84, 76), depois=6)

    def secao(titulo):
        par(titulo.upper(), True, 10.5, TERRACOTA, depois=2)

    if cv.get("resumo"):
        secao(r[0]); par(cv["resumo"], depois=6)
    if cv.get("experiencias"):
        secao(r[1])
        for e in cv["experiencias"]:
            p = doc.add_paragraph()
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.tab_stops.add_tab_stop(Cm(17.4), WD_TAB_ALIGNMENT.RIGHT)
            a = p.add_run(e.get("cargo", "")); a.bold = True
            p.add_run("\t" + e.get("periodo", ""))
            par(" | ".join(x for x in [e.get("empresa", ""), e.get("local", "")] if x), italico=True, tamanho=9.5, cor=(90, 84, 76), depois=1)
            for tp in e.get("topicos", []):
                b = doc.add_paragraph(tp, style="List Bullet")
                b.paragraph_format.space_after = Pt(1)
            par(depois=2)
    for i, k in ((2, "formacao"), (3, "certificacoes")):
        if cv.get(k):
            secao(r[i])
            for x in cv[k]:
                par(x, depois=1)
            par(depois=2)
    for i, k in ((4, "competencias"), (5, "idiomas")):
        if cv.get(k):
            secao(r[i]); par(" | ".join(cv[k]), depois=6)
    buf = _io.BytesIO()
    doc.save(buf)
    return buf.getvalue()
