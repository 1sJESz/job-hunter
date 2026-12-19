"""Inteligência do Job Hunter.

1. extrair_perfil: lê o currículo e monta o perfil (resumo, competências, cargos-alvo,
   combinação rara, destaques comprovados).
2. analisar_lote: para cada vaga encontrada, resume a vaga e compara com o perfil
   (pontos fortes, pontos fracos, requisitos atendidos e notas parciais).
3. gerar_carta: escreve a mensagem de candidatura daquela vaga.

Com chave de IA (Gemini ou Groq, grátis; OpenRouter; Anthropic), quem faz é a IA.
Sem chave, ou se a IA falhar, uma análise local por palavras-chave responde no
mesmo formato. A IA só pode usar fatos do currículo: os prompts proíbem inventar.
As notas finais (índice e chance) são sempre calculadas por scoring/scoring.py.
"""
from __future__ import annotations

import base64
import io
import json
import os
import re
import time
import unicodedata
import urllib.error
import urllib.request

# ---------------------------------------------------------------- utilidades

def normalizar(texto: str) -> str:
    texto = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode()
    return texto.lower()


def extrair_texto_pdf(conteudo_base64: str) -> str:
    from pypdf import PdfReader

    leitor = PdfReader(io.BytesIO(base64.b64decode(conteudo_base64)))
    return "\n".join((p.extract_text() or "") for p in leitor.pages).strip()


def extrair_texto_arquivo(conteudo_base64: str, nome: str = "") -> str:
    """Texto de um currículo em PDF, Word (.docx), Markdown (.md) ou texto (.txt)."""
    n = (nome or "").lower()
    bruto = base64.b64decode(conteudo_base64)
    if n.endswith(".docx") or bruto[:2] == b"PK":
        from docx import Document
        doc = Document(io.BytesIO(bruto))
        partes = [p.text for p in doc.paragraphs]
        for tabela in doc.tables:  # currículos em tabela: o ATS também lê célula por célula
            for linha in tabela.rows:
                partes.append(" | ".join(c.text for c in linha.cells))
        return "\n".join(x for x in partes if x.strip()).strip()
    if n.endswith((".md", ".txt", ".markdown")) or not bruto.startswith(b"%PDF"):
        texto = bruto.decode("utf-8", errors="ignore")
        return re.sub(r"[#*_`>]+", "", texto).strip()  # tira marcação do Markdown
    return extrair_texto_pdf(conteudo_base64)


def pdf_sem_texto(conteudo_base64: str) -> bool:
    """PDF que só tem imagem (escaneado ou impresso com 'Microsoft Print to PDF'): nenhum ATS lê."""
    try:
        bruto = base64.b64decode(conteudo_base64)
        return bruto.startswith(b"%PDF") and not extrair_texto_pdf(conteudo_base64)
    except Exception:
        return False


DADOS_PESSOAIS = [
    ("email", re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")),
    ("link", re.compile(r"(?:https?://|www\.)\S+|\b(?:linkedin|github|instagram|facebook)\.com/\S+", re.I)),
    ("cpf", re.compile(r"\b\d{3}\.?\d{3}\.?\d{3}-?\d{2}\b")),
    ("cep", re.compile(r"\b\d{5}-\d{3}\b")),
    ("telefone", re.compile(r"(?:\+?55[\s.-]?)?\(?\b\d{2}\)?[\s.-]?9?\d{4}[\s.-]?\d{4}\b")),
]
MARCAS = {"email": "[e-mail]", "link": "[link]", "cpf": "[CPF]", "cep": "[CEP]", "telefone": "[telefone]"}


def anonimizar(texto: str) -> tuple[str, dict]:
    """Tira do currículo e-mail, links, CPF, CEP e telefone antes de guardar ou mandar para a IA."""
    removidos = {}
    for nome, padrao in DADOS_PESSOAIS:
        texto, n = padrao.subn(MARCAS[nome], texto)
        if n:
            removidos[nome] = n
    return texto, removidos


def _json_da_resposta(texto: str) -> dict:
    inicio, fim = texto.find("{"), texto.rfind("}")
    if inicio < 0 or fim < 0:
        raise ValueError("A IA não devolveu JSON")
    return json.loads(texto[inicio:fim + 1])


def _lista(v, n=12, tam=220) -> list[str]:
    if isinstance(v, str):
        v = [v]
    return [str(x).strip()[:tam] for x in (v or []) if str(x).strip()][:n]


# competências que a análise local reconhece (nome mostrado -> padrão sem acento)
TERMOS = {
    # dados e tecnologia
    "SQL": r"\bsql\b", "Python": r"python", "Power BI": r"power ?bi", "Excel": r"excel", "Tableau": r"tableau",
    "Looker": r"looker", "Google Sheets": r"google sheets|planilhas google", "Pandas": r"pandas",
    "Estatística": r"estatistic|statistic", "Machine Learning": r"machine learning|aprendizado de maquina", "ETL": r"\betl\b",
    "Java": r"\bjava\b", "JavaScript": r"javascript", "TypeScript": r"typescript", "React": r"\breact\b",
    "Node.js": r"node\.?js", "C#": r"c#|\.net", "PHP": r"\bphp\b", "AWS": r"\baws\b|amazon web services",
    "Azure": r"\bazure\b", "GCP": r"\bgcp\b|google cloud", "Docker": r"docker", "Kubernetes": r"kubernetes|\bk8s\b",
    "Git": r"\bgit\b|github|gitlab", "APIs": r"\bapis?\b|\brest\b", "Testes / QA": r"\bqa\b|testes automatizados|cypress|selenium|tester",
    "Figma": r"figma", "UX/UI": r"\bux\b|\bui\b|experiencia do usuario", "SAP": r"\bsap\b", "ERP": r"\berp\b", "CRM": r"\bcrm\b",
    "Salesforce": r"salesforce", "HubSpot": r"hubspot", "Zendesk": r"zendesk", "Jira": r"\bjira\b", "Notion": r"\bnotion\b",
    "IA generativa": r"inteligencia artificial|\bllm\b|chatgpt|\bgpt\b|ia generativa|engenharia de prompt",
    "Automação": r"automac|automatiz|\brpa\b|power automate|zapier",
    # gestão e processos
    "Indicadores (KPIs)": r"\bkpis?\b|indicadores|metrics", "Dashboards": r"dashboard", "Melhoria contínua": r"melhoria continua|kaizen|continuous improvement",
    "Lean / Six Sigma": r"\blean\b|six sigma|dmaic", "Análise de causa raiz": r"causa raiz|root cause|ishikawa|5 porques",
    "Mapeamento de processos": r"mapeamento de processos|bpmn|fluxogram|process mapping", "Gestão de projetos": r"gestao de projetos|project management|pmbok|\bpmo\b",
    "Metodologias ágeis": r"scrum|kanban|\bageis\b|metodologias? agil|agile", "Liderança de equipe": r"lideranca|gestao de equipe|lider de equipe|coordenacao de equipe|team lead|leadership",
    "Treinamento": r"treinamento|capacitacao|\btraining\b|\btrained\b|trainer", "Auditoria": r"auditoria|\baudit", "Compliance": r"compliance",
    "Prevenção a fraude": r"fraude|\bfraud", "Qualidade / monitoria": r"monitoria|controle de qualidade|quality assurance|garantia da qualidade|quality monitoring|quality analyst|\bqa analyst",
    # negócios e atendimento
    "Atendimento ao cliente": r"atendimento ao cliente|customer service|\bsac\b|call center|central de atendimento",
    "Suporte técnico": r"suporte tecnico|help ?desk|service desk|technical support|tech support", "Customer Success": r"customer success|sucesso do cliente",
    "CSAT / NPS": r"csat|\bnps\b", "SLA / TMA / FCR": r"\bsla\b|\btma\b|\bfcr\b|\baht\b", "WFM": r"\bwfm\b|workforce",
    "Vendas": r"\bvendas\b|prospeccao|inside sales|\bsdr\b|\bbdr\b", "Marketing digital": r"marketing digital|\bseo\b|trafego pago|google ads|meta ads",
    "Redes sociais": r"redes sociais|social media", "Copywriting": r"copywrit|redacao publicitaria",
    "Financeiro": r"financeir|contas a pagar|contas a receber|tesouraria", "Contabilidade": r"contabil|\bfiscal\b|tribut",
    "Recursos Humanos": r"recursos humanos|recrutamento|departamento pessoal|folha de pagamento",
    "Logística": r"logistic|supply chain|estoque", "Compras": r"\bcompras\b|procurement|suprimentos",
    "Jurídico": r"juridic|advocacia", "Administrativo": r"administrativ|rotinas de escritorio",
    # idiomas
    "Inglês": r"ingles|english", "Espanhol": r"espanhol|spanish",
}

# nomes dos termos em inglês, para as telas em inglês
TERMOS_EN = {"Estatística": "Statistics", "IA generativa": "Generative AI", "Automação": "Automation", "Indicadores (KPIs)": "KPIs",
    "Melhoria contínua": "Continuous improvement", "Análise de causa raiz": "Root-cause analysis", "Mapeamento de processos": "Process mapping",
    "Gestão de projetos": "Project management", "Metodologias ágeis": "Agile methods", "Liderança de equipe": "Team leadership",
    "Treinamento": "Training", "Auditoria": "Auditing", "Prevenção a fraude": "Fraud prevention", "Qualidade / monitoria": "Quality assurance / monitoring",
    "Atendimento ao cliente": "Customer service", "Suporte técnico": "Technical support", "SLA / TMA / FCR": "SLA / AHT / FCR",
    "Vendas": "Sales", "Marketing digital": "Digital marketing", "Redes sociais": "Social media", "Financeiro": "Finance",
    "Contabilidade": "Accounting", "Recursos Humanos": "Human resources", "Logística": "Logistics", "Compras": "Procurement",
    "Jurídico": "Legal", "Administrativo": "Administration", "Inglês": "English", "Espanhol": "Spanish", "Testes / QA": "Testing / QA"}


def nome_termo(nome: str, lingua: str = "pt") -> str:
    return TERMOS_EN.get(nome, nome) if lingua == "en" else nome

FERRAMENTAS = {"SQL", "Python", "Power BI", "Excel", "Tableau", "Looker", "Google Sheets", "Pandas", "Java", "JavaScript",
               "TypeScript", "React", "Node.js", "C#", "PHP", "AWS", "Azure", "GCP", "Docker", "Kubernetes", "Git", "Figma",
               "SAP", "ERP", "CRM", "Salesforce", "HubSpot", "Zendesk", "Jira", "Notion"}
GENERICAS = {"analista", "assistente", "auxiliar", "junior", "pleno", "senior", "especialista", "remoto", "remota", "vaga",
             "home", "office", "hibrido", "presencial", "para", "com", "das", "dos", "and", "the", "remote", "brasil", "brazil"}


def tokens(texto: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9+#]{3,}", normalizar(texto)) if w not in GENERICAS}


def termos_no_texto(texto: str) -> list[str]:
    t = normalizar(texto)
    return [nome for nome, p in TERMOS.items() if re.search(p, t)]


# ---------------------------------------------------------------- provedores de IA
# Gemini (Google AI Studio) e Groq têm camada gratuita, sem cartão; OpenRouter tem
# modelos ":free"; Anthropic é pago. O primeiro com chave definida é usado, ou o
# que JOBHUNTER_IA indicar (gemini, groq, openrouter, anthropic).

PROVEDORES = {
    "gemini": ("GEMINI_API_KEY", "GEMINI_MODEL", "gemini-4-hydrogen"),
    "groq": ("GROQ_API_KEY", "GROQ_MODEL", "llama-3.3-70b-versatile"),
    "openrouter": ("OPENROUTER_API_KEY", "OPENROUTER_MODEL", "meta-llama/llama-3.3-70b-instruct:free"),
    "anthropic": ("ANTHROPIC_API_KEY", "JOBHUNTER_MODEL", "claude-sonnet-5-5"),
}
URLS_OPENAI = {"groq": "https://api.groq.com/openai/v1/chat/completions",
               "openrouter": "https://openrouter.ai/api/v1/chat/completions"}
GEMINI_RESERVA = os.environ.get("GEMINI_MODEL_RESERVA", "gemini-3.5-flash-lite")


def provedor() -> str | None:
    escolhido = os.environ.get("JOBHUNTER_IA", "").strip().lower()
    if escolhido in PROVEDORES and os.environ.get(PROVEDORES[escolhido][0]):
        return escolhido
    for nome, (chave, _, _) in PROVEDORES.items():
        if os.environ.get(chave):
            return nome
    return None


def ia_disponivel() -> bool:
    return provedor() is not None


def modelo(nome: str) -> str:
    _, var, padrao = PROVEDORES[nome]
    return os.environ.get(var, padrao)


def _post_json(url: str, corpo: dict, cabecalhos: dict) -> dict:
    req = urllib.request.Request(url, data=json.dumps(corpo).encode(), method="POST",
                                 headers={"Content-Type": "application/json", **cabecalhos})
    with urllib.request.urlopen(req, timeout=90) as resp:
        return json.loads(resp.read().decode())


def _gemini(prompt: str, chave: str, nome_modelo: str) -> str:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{nome_modelo}:generateContent"
    r = _post_json(url, {"contents": [{"parts": [{"text": prompt}]}],
                         "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json"}},
                   {"x-goog-api-key": chave})
    return "".join(p.get("text", "") for p in r["candidates"][0]["content"]["parts"])


def chamar_ia(nome: str, prompt: str) -> str:
    chave = os.environ[PROVEDORES[nome][0]]
    if nome == "gemini":
        # o Gemini grátis às vezes responde "alta demanda" (503) ou "limite" (429): espera e tenta de novo,
        # depois tenta o modelo reserva; modelo inexistente (404) pula direto para o reserva
        modelos = [modelo(nome)] + ([GEMINI_RESERVA] if GEMINI_RESERVA and GEMINI_RESERVA != modelo(nome) else [])
        ultimo = None
        for m in modelos:
            for tentativa in range(3):
                try:
                    return _gemini(prompt, chave, m)
                except urllib.error.HTTPError as e:
                    ultimo = e
                    if e.code == 404:
                        break
                    if e.code in (429, 500, 503) and tentativa < 2:
                        time.sleep(3 * (tentativa + 1))
                        continue
                    if e.code in (429, 500, 503):
                        break
                    raise
                except (TimeoutError, urllib.error.URLError) as e:  # demorou demais: tenta o modelo reserva
                    ultimo = e
                    break
        raise ultimo
    if nome in URLS_OPENAI:
        r = _post_json(URLS_OPENAI[nome], {"model": modelo(nome), "temperature": 0.2,
                                          "response_format": {"type": "json_object"},
                                          "messages": [{"role": "user", "content": prompt}]},
                       {"Authorization": f"Bearer {chave}"})
        return r["choices"][0]["message"]["content"]
    import anthropic

    msg = anthropic.Anthropic().messages.create(model=modelo(nome), max_tokens=6000,
                                                messages=[{"role": "user", "content": prompt}])
    return "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")


ULTIMO_ERRO_IA = {"quando": "", "detalhe": ""}  # diagnóstico sem segredos, mostrado em /api/health


def _registrar_erro_ia(erro: Exception):
    from datetime import datetime, timezone
    detalhe = type(erro).__name__
    if isinstance(erro, urllib.error.HTTPError):
        try:
            corpo = erro.read().decode("utf-8", "replace")
            msg = json.loads(corpo).get("error", {}).get("message", corpo)
        except Exception:
            msg = ""
        detalhe = f"HTTP {erro.code}: {str(msg)[:300]}"
    ULTIMO_ERRO_IA.update(quando=datetime.now(timezone.utc).isoformat(timespec="seconds"), detalhe=detalhe)
    print(f"[job-hunter] falha na IA ({provedor()}): {detalhe}", flush=True)


def ia_json(prompt: str) -> tuple[dict, str]:
    nome = provedor()
    try:
        return _json_da_resposta(chamar_ia(nome, prompt)), f"IA · {nome} ({modelo(nome)})"
    except Exception as erro:
        _registrar_erro_ia(erro)
        raise


# ---------------------------------------------------------------- 1. perfil a partir do currículo

PROMPT_PERFIL = """Você é especialista em recrutamento. Leia o CURRÍCULO e responda só com um objeto JSON válido. Escreva os textos em {IDIOMA}.

Regras: use apenas o que está no currículo; nunca invente. Se algo não aparece, deixe vazio.
- cargos_alvo: de 4 a 6 termos curtos de busca de vaga (como a pessoa digitaria num site de empregos), coerentes com a experiência; inclua 1 ou 2 em inglês se o currículo mostrar inglês.
- combinacao_rara: de 3 a 5 competências que, juntas, são incomuns no mercado e esta pessoa comprova.
- destaques: até 5 conquistas comprovadas, de preferência com números, copiando os fatos do currículo.

Formato:
{"nome": "", "titulo": "título profissional curto", "resumo": "3 frases em terceira pessoa",
 "senioridade": "Estágio|Júnior|Pleno|Sênior|Especialista|Gestão", "anos_experiencia": 0,
 "competencias": ["..."], "ferramentas": ["..."], "idiomas": [{"idioma": "Inglês", "nivel": "Avançado"}],
 "formacao": ["..."], "cargos_alvo": ["..."], "combinacao_rara": ["..."], "destaques": ["..."],
 "cidade": "", "estado": ""}

CURRÍCULO:
{cv}
"""

NIVEIS = ["Estágio", "Júnior", "Pleno", "Sênior", "Especialista", "Gestão"]


def perfil_heuristico(cv: str, lingua: str = "pt") -> dict:
    linhas = [l.strip() for l in cv.splitlines() if l.strip()]
    nome = linhas[0][:80] if linhas else ""
    titulo = next((l for l in linhas[1:6] if 6 < len(l) < 80 and not re.search(r"@|\d{4,}|http", l)), "")
    achados = termos_no_texto(cv)
    anos = [int(a) for a in re.findall(r"\b(19[89]\d|20[0-2]\d)\b", cv)]
    exp = (max(anos) - min(anos)) if len(anos) >= 2 else 0
    cvn = normalizar(cv)
    senior = "Sênior" if exp >= 8 else "Pleno" if exp >= 4 else "Júnior"
    if re.search(r"coordenador|gerente|head of|supervisor", cvn):
        senior = "Gestão"
    idiomas = []
    for idi, pad in [("Inglês", r"ingles|english"), ("Espanhol", r"espanhol|spanish")]:
        m = re.search("(?:" + pad + r")[^\n]{0,40}", cvn)
        if m:
            trecho = m.group(0)
            nivel = ("Fluente" if re.search(r"fluente|fluent|nativ", trecho) else
                     "Avançado" if re.search(r"avanc|advanced|c1|c2", trecho) else
                     "Intermediário" if re.search(r"intermedi|b1|b2", trecho) else "Básico")
            idiomas.append({"idioma": idi, "nivel": nivel})
    base_cargo = re.sub(r"\s*[|•\-–].*$", "", titulo).strip()
    cargos = [base_cargo] if base_cargo else []
    m = re.match(r"(.+?\b(?:de|of)\s)(.+)", base_cargo, re.I)
    if m:
        partes = [x.strip() for x in re.split(r"\s+e\s+|\s+and\s+|/|,", m.group(2)) if x.strip()]
        if len(partes) > 1:
            cargos = [m.group(1) + x for x in partes]
    return {
        "nome": nome, "titulo": titulo, "senioridade": senior, "anos_experiencia": exp,
        "resumo": (("Profissional" + (f" com cerca de {exp} anos de experiência" if exp else "") + " que comprova "
                    + (", ".join(achados[:6]) or "as competências listadas no currículo") + ".") if lingua != "en" else
                   ("Professional" + (f" with about {exp} years of experience" if exp else "") + " with proven "
                    + (", ".join(achados[:6]) or "skills listed in the résumé") + ".")),
        "competencias": [t for t in achados if t not in FERRAMENTAS and t not in {"Inglês", "Espanhol"}][:15],
        "ferramentas": [t for t in achados if t in FERRAMENTAS][:15],
        "idiomas": idiomas, "formacao": [], "cargos_alvo": cargos[:4],
        "combinacao_rara": achados[:4], "destaques": [l for l in linhas if re.search(r"\d+\s?%", l)][:5],
        "cidade": "", "estado": "",
    }


def limpar_perfil(p: dict) -> dict:
    try:
        anos = max(0, min(60, int(float(p.get("anos_experiencia") or 0))))
    except (TypeError, ValueError):
        anos = 0
    return {
        "nome": str(p.get("nome", ""))[:120], "titulo": str(p.get("titulo", ""))[:140],
        "resumo": str(p.get("resumo", ""))[:900],
        "senioridade": p.get("senioridade") if p.get("senioridade") in NIVEIS else "Pleno",
        "anos_experiencia": anos,
        "competencias": _lista(p.get("competencias"), 20, 60), "ferramentas": _lista(p.get("ferramentas"), 20, 60),
        "formacao": _lista(p.get("formacao"), 6, 160), "cargos_alvo": _lista(p.get("cargos_alvo"), 8, 60),
        "combinacao_rara": _lista(p.get("combinacao_rara"), 6, 80), "destaques": _lista(p.get("destaques"), 6, 240),
        "cidade": str(p.get("cidade", ""))[:80], "estado": str(p.get("estado", ""))[:40],
        "idiomas": [{"idioma": str(i.get("idioma", ""))[:30], "nivel": str(i.get("nivel", ""))[:30]}
                    for i in (p.get("idiomas") or []) if isinstance(i, dict) and i.get("idioma")][:5],
    }


IDIOMAS = {"pt": "português do Brasil", "en": "inglês (English)"}


def extrair_perfil(cv: str, usar_ia: bool = True, lingua: str = "pt") -> dict:
    if usar_ia and ia_disponivel():
        try:
            dados, motor = ia_json(PROMPT_PERFIL.replace("{cv}", cv[:20000]).replace("{IDIOMA}", IDIOMAS.get(lingua, IDIOMAS["pt"])))
            p = limpar_perfil(dados)
            p["motor"] = motor
            return p
        except Exception as erro:
            p = limpar_perfil(perfil_heuristico(cv, lingua))
            p["motor"] = f"análise local (a IA falhou: {type(erro).__name__})"
            return p
    p = limpar_perfil(perfil_heuristico(cv, lingua))
    p["motor"] = "análise local"
    return p


# ---------------------------------------------------------------- 2. vagas x perfil

PROMPT_LOTE = """Você é uma recrutadora técnica experiente. Para cada VAGA, compare com o PERFIL e o CURRÍCULO da pessoa.
Responda só com um objeto JSON válido. Escreva todos os textos em {IDIOMA}, qualquer que seja o idioma da vaga.

Regras:
- Use apenas fatos do currículo. O que não aparece conta como não comprovado. Nunca invente experiência.
- Seja honesta e específica: cite a ferramenta, a atividade ou o número.
- resumo_vaga: 2 frases dizendo o que a pessoa faria e o que a empresa pede.
- encaixe: 1 frase com o veredito para esta pessoa.
- notas (inteiros): cargo 0-30 (aderência das atividades à experiência), ferramentas 0-20, senioridade 0-10 (10 se o nível bate), idioma 0-10 (10 se não pede idioma ou se ela tem o nível).
- penalidades: [motivo curto, valor de -3 a -5] por requisito obrigatório importante que falta; no máximo 4.
- combinacao_rara: quantos itens da COMBINAÇÃO RARA a vaga pede e o currículo comprova.
- contrato: CLT, PJ, Estágio, Temporário ou Não informado. salario_min e salario_max: valor mensal em reais, só números; se a vaga não informa, estime pelo mercado brasileiro e marque salario_estimado true; se não der para estimar, null.
- generica_entrada: true se for vaga genérica de entrada com muitas pessoas concorrendo (ex.: operador de telemarketing).
- alerta: se a vaga tiver sinal de golpe ou de anúncio pouco confiável (pede pagamento, taxa, Pix ou compra de material; contato só por WhatsApp ou e-mail pessoal; salário muito acima do mercado para pouca exigência; empresa não identificada; promessa de renda fácil), escreva o motivo em 1 frase; se não houver, deixe "".

Formato:
{"vagas": [{"id": "v1", "resumo_vaga": "", "encaixe": "",
  "notas": {"cargo": 0, "ferramentas": 0, "senioridade": 0, "idioma": 0},
  "requisitos": [{"requisito": "", "atende": "sim|parcial|nao", "evidencia": "trecho curto do currículo ou 'não aparece no currículo'"}],
  "pontos_fortes": ["até 3"], "pontos_fracos": ["até 3"], "penalidades": [["motivo", -5]],
  "combinacao_rara": 0, "palavras_chave_faltando": ["termos da vaga que valem entrar no currículo, se forem verdade"],
  "dica": "o que destacar na candidatura", "nivel": "Júnior|Pleno|Sênior|...", "contrato": "CLT",
  "salario_min": null, "salario_max": null, "salario_estimado": false, "generica_entrada": false, "alerta": ""}]}

PERFIL: {perfil}
COMBINAÇÃO RARA: {rara}

CURRÍCULO:
{cv}

VAGAS:
{vagas}
"""


def _resumo_perfil(perfil: dict) -> str:
    idi = ", ".join(f"{i['idioma']} {i['nivel']}" for i in perfil.get("idiomas", []))
    return (f"{perfil.get('titulo', '')} · {perfil.get('senioridade', '')} · {perfil.get('anos_experiencia', 0)} anos · "
            f"competências: {', '.join(perfil.get('competencias', [])[:15])} · ferramentas: {', '.join(perfil.get('ferramentas', [])[:15])} · "
            f"idiomas: {idi or 'não informado'}")


def _salario_do_texto(texto: str) -> tuple[float | None, float | None]:
    valores = []
    for m in re.finditer(r"r\$\s?(\d{1,3}(?:\.\d{3})+|\d{3,6})(?:,\d{2})?", normalizar(texto)):
        v = float(m.group(1).replace(".", ""))
        if 800 <= v <= 60000:
            valores.append(v)
    if not valores:
        return None, None
    return min(valores), max(valores)


def contrato_do_texto(texto: str) -> str:
    t = normalizar(texto)
    if re.search(r"\bpj\b|pessoa juridica|contractor|freelanc", t):
        return "PJ"
    if re.search(r"estagi|internship", t):
        return "Estágio"
    if re.search(r"\bclt\b|efetiv", t):
        return "CLT"
    return "Não informado"


def analisar_heuristica(perfil: dict, vaga: dict, lingua: str = "pt") -> dict:
    en = lingua == "en"
    cv = perfil.get("curriculo_texto", "")
    texto_vaga = f"{vaga.get('titulo', '')}\n{vaga.get('descricao', '')}"
    cvn = normalizar(cv + " " + " ".join(perfil.get("competencias", []) + perfil.get("ferramentas", [])))
    van = normalizar(texto_vaga)
    pedidos = termos_no_texto(texto_vaga)
    for c in perfil.get("competencias", []) + perfil.get("ferramentas", []):  # termos do próprio perfil citados na vaga
        cn = normalizar(c)
        if len(cn) > 3 and cn in van and c not in pedidos:
            pedidos.append(c)
    atende = [t for t in pedidos if (t in TERMOS and re.search(TERMOS[t], cvn)) or normalizar(t) in cvn]
    faltam = [t for t in pedidos if t not in atende]
    ferr_ped = [t for t in pedidos if t in FERRAMENTAS]
    ferr_ok = [t for t in ferr_ped if t in atende]
    alvo = tokens(" ".join(perfil.get("cargos_alvo", []) + [perfil.get("titulo", "")]))
    tit = tokens(vaga.get("titulo", ""))
    cargo_ratio = len(tit & alvo) / len(tit) if tit else 0.3
    dominio = len(atende) / len(pedidos) if pedidos else 0.4
    nivel_vaga = ("Sênior" if re.search(r"senior|\bsr\b|especialista|\blead\b|lider", van)
                  else "Júnior" if re.search(r"junior|\bjr\b|assistente|auxiliar|trainee|estagi", van)
                  else "Pleno")
    ordem = {n: i for i, n in enumerate(NIVEIS)}
    dif = abs(ordem.get(nivel_vaga, 2) - ordem.get(perfil.get("senioridade", "Pleno"), 2))
    pede_ingles, pede_esp = bool(re.search(TERMOS["Inglês"], van)), bool(re.search(TERMOS["Espanhol"], van))
    tem = {i["idioma"] for i in perfil.get("idiomas", [])}
    idioma_ok = (not pede_ingles or "Inglês" in tem) and (not pede_esp or "Espanhol" in tem)
    smin, smax = _salario_do_texto(vaga.get("descricao", "") + " " + vaga.get("salario_texto", ""))
    frases = re.split(r"(?<=[.!?])\s+", re.sub(r"\s+", " ", vaga.get("descricao", "")).strip())
    resumo_vaga = " ".join(frases[:2])[:320] or ("This job description is short; open the ad for details." if en else
                                                 "A descrição desta vaga é curta; abra o anúncio para ver os detalhes.")
    return {
        "motor": "análise rápida (palavras-chave)",
        "resumo_vaga": resumo_vaga,
        "encaixe": (f"The job mentions {len(pedidos)} skills I recognise; your profile proves {len(atende)}." if en else
                    f"A vaga cita {len(pedidos)} competências que reconheço; seu perfil comprova {len(atende)}."),
        "notas": {"cargo": round(6 + 24 * (0.55 * cargo_ratio + 0.45 * dominio)),
                  "ferramentas": round(20 * len(ferr_ok) / len(ferr_ped)) if ferr_ped else 12,
                  "senioridade": max(2, 10 - 4 * dif),
                  "idioma": (10 if idioma_ok else 3) if (pede_ingles or pede_esp) else 10},
        "requisitos": [{"requisito": t, "atende": "sim" if t in atende else "nao",
                        "evidencia": (("shown in your profile" if en else "aparece no seu perfil") if t in atende else
                                      ("not in the résumé" if en else "não aparece no currículo"))} for t in pedidos][:12],
        "pontos_fortes": [(f"You prove {t}, which the job asks for." if en else f"Você comprova {t}, que a vaga pede.") for t in atende[:3]],
        "pontos_fracos": [(f"The job asks for {t} and your résumé does not show it." if en else f"A vaga pede {t} e seu currículo não mostra.") for t in faltam[:3]],
        "penalidades": [[(f"Missing {t}" if en else f"Falta {t}"), -4] for t in faltam[:3]],
        "combinacao_rara": sum(1 for r in perfil.get("combinacao_rara", []) if normalizar(r) in van),
        "palavras_chave_faltando": faltam[:8],
        "dica": ((f"Open your application with a result tied to {atende[0]}." if en else f"Abra a candidatura com um resultado ligado a {atende[0]}.") if atende else
                 ("Highlight the experience closest to the duties in the ad." if en else "Destaque a experiência mais próxima das atividades descritas no anúncio.")),
        "nivel": nivel_vaga, "contrato": contrato_do_texto(texto_vaga),
        "salario_min": smin, "salario_max": smax, "salario_estimado": False,
        "generica_entrada": bool(re.search(r"telemarketing|operador de atendimento|operador de caixa|repositor", van)),
        "alerta": alerta_golpe(texto_vaga, vaga.get("empresa", ""), en),
    }


GOLPE = re.compile(r"taxa de (inscri|cadastro|ades)|pagar (uma )?taxa|pague|deposito|dep[oó]sito|via pix|kit (inicial|de trabalho)|"
                   r"renda extra|ganhe (at[eé] )?r\$|ganhos de at[eé]|trabalhe de casa ganhando|sem experi[eê]ncia.{0,40}r\$ ?\d{2}\.?\d{3}|"
                   r"chame no whats|s[oó] (pelo|por) whats|bit\.ly|encurtador|investimento inicial", re.I)


def alerta_golpe(texto: str, empresa: str = "", en: bool = False) -> str:
    """Sinais comuns de anúncio falso. A IA faz uma checagem mais completa; esta é a rede de segurança."""
    m = GOLPE.search(normalizar(texto))
    if m:
        return (f'Possible scam: the ad mentions "{m.group(0)}".' if en else f'Possível golpe: o anúncio fala em "{m.group(0)}".')
    if not empresa.strip() or empresa.strip().lower() in {"empresa não informada", "confidencial", "sigilosa"}:
        return ("Company not identified: check the ad carefully." if en else "Empresa não identificada: confira o anúncio com cuidado.")
    return ""


def limpar(r: dict) -> dict:
    """Garante tipos e limites, venha a resposta da IA ou da análise local."""
    maximos = {"cargo": 30, "ferramentas": 20, "senioridade": 10, "idioma": 10}
    notas = r.get("notas") or {}

    def num(x, padrao=0.0):
        try:
            return float(x)
        except (TypeError, ValueError):
            return padrao

    r["notas"] = {k: int(max(0, min(round(num(notas.get(k))), m))) for k, m in maximos.items()}
    pens = []
    for p in (r.get("penalidades") or [])[:4]:
        try:
            pens.append([str(p[0])[:80], -min(5, abs(float(p[1])))])
        except (TypeError, ValueError, IndexError):
            continue
    r["penalidades"] = pens
    r["combinacao_rara"] = max(0, int(num(r.get("combinacao_rara"))))
    reqs = []
    for q in (r.get("requisitos") or [])[:12]:
        if isinstance(q, dict) and q.get("requisito"):
            reqs.append({"requisito": str(q["requisito"])[:140],
                         "atende": q.get("atende") if q.get("atende") in {"sim", "parcial", "nao"} else "parcial",
                         "evidencia": str(q.get("evidencia", ""))[:200]})
    r["requisitos"] = reqs
    r["pontos_fortes"], r["pontos_fracos"] = _lista(r.get("pontos_fortes"), 4), _lista(r.get("pontos_fracos"), 4)
    r["palavras_chave_faltando"] = _lista(r.get("palavras_chave_faltando"), 10, 60)
    r["requisitos_faltando"] = sum(1 for q in reqs if q["atende"] == "nao")
    for k, n in [("resumo_vaga", 500), ("encaixe", 300), ("dica", 300), ("nivel", 30), ("motor", 120)]:
        r[k] = str(r.get(k) or "")[:n]
    r["contrato"] = r.get("contrato") if r.get("contrato") in {"CLT", "PJ", "Estágio", "Temporário"} else "Não informado"
    for k in ("salario_min", "salario_max"):
        v = num(r.get(k), None) if r.get(k) not in (None, "") else None
        r[k] = v if v and 300 <= v <= 200000 else None
    r["salario_estimado"] = bool(r.get("salario_estimado")) and (r["salario_min"] or r["salario_max"]) is not None
    r["generica_entrada"] = bool(r.get("generica_entrada"))
    r["alerta"] = str(r.get("alerta") or "")[:200]
    r["ia"] = r["motor"].startswith("IA")
    return r


def analisar_lote(perfil: dict, vagas: list[dict], usar_ia: bool = True, lingua: str = "pt") -> list[dict]:
    """Analisa uma lista de vagas (até 5 por chamada de IA). Devolve na mesma ordem."""
    if not (usar_ia and ia_disponivel()):
        return [limpar(analisar_heuristica(perfil, v, lingua)) for v in vagas]
    blocos = "\n\n".join(f"### id=v{i + 1} | {v.get('titulo', '')} | {v.get('empresa', '')} | {v.get('local', '')}\n"
                         f"{(v.get('descricao') or '')[:2600]}" for i, v in enumerate(vagas))
    prompt = (PROMPT_LOTE.replace("{perfil}", _resumo_perfil(perfil))
              .replace("{rara}", ", ".join(perfil.get("combinacao_rara", [])) or "não informada")
              .replace("{cv}", perfil.get("curriculo_texto", "")[:9000]).replace("{vagas}", blocos)
              .replace("{IDIOMA}", IDIOMAS.get(lingua, IDIOMAS["pt"])))
    try:
        dados, motor = ia_json(prompt)
        por_id = {str(x.get("id")): x for x in dados.get("vagas", []) if isinstance(x, dict)}
        falhou = ""
    except Exception as erro:
        motor, por_id, falhou = "", {}, type(erro).__name__
    saida = []
    for i, v in enumerate(vagas):
        a = por_id.get(f"v{i + 1}")
        if a:
            a["motor"] = motor
            if not a.get("alerta"):  # rede de segurança: sinais óbvios de golpe que a IA deixou passar
                a["alerta"] = alerta_golpe(f"{v.get('titulo', '')}\n{v.get('descricao', '')}", v.get("empresa", ""), lingua == "en")
            saida.append(limpar(a))
        else:
            h = analisar_heuristica(perfil, v, lingua)
            if falhou:
                h["motor"] = f"análise rápida (a IA falhou: {falhou})"
            saida.append(limpar(h))
    return saida


# ---------------------------------------------------------------- 3. mensagem de candidatura

PROMPT_CARTA = """Escreva a mensagem de candidatura desta pessoa para a VAGA, no idioma em que a vaga está escrita.
Regras: até 170 palavras; tom profissional e direto; use só fatos do CURRÍCULO, de preferência com números; ligue 2 ou 3 experiências dela ao que a vaga pede; nada de clichês; termine com o nome dela.
Responda só com JSON: {"assunto": "", "mensagem": ""}

PERFIL: {perfil}
CURRÍCULO:
{cv}

VAGA ({titulo} | {empresa}):
{vaga}
"""


def gerar_carta(perfil: dict, vaga: dict, usar_ia: bool = True, lingua: str = "pt") -> dict:
    motor = "modelo pronto"
    if usar_ia and ia_disponivel():
        try:
            prompt = (PROMPT_CARTA.replace("{perfil}", _resumo_perfil(perfil))
                      .replace("{cv}", perfil.get("curriculo_texto", "")[:9000])
                      .replace("{titulo}", vaga.get("titulo", "")).replace("{empresa}", vaga.get("empresa", ""))
                      .replace("{vaga}", (vaga.get("descricao") or "")[:5000]))
            dados, motor = ia_json(prompt)
            if dados.get("mensagem"):
                return {"assunto": str(dados.get("assunto", ""))[:200], "mensagem": str(dados["mensagem"])[:3000], "motor": motor, "ia": True}
        except Exception as erro:
            motor = f"modelo pronto (a IA falhou: {type(erro).__name__})"
    a = vaga.get("analise") or {}
    limpo = lambda s: re.sub(r"^(Você comprova|You prove) |(, que a vaga pede| which the job asks for)\.?$|,$", "", s)
    fortes = [limpo(s) for s in a.get("pontos_fortes", [])[:3]]
    destaque = (perfil.get("destaques") or [""])[0]
    nome = perfil.get("nome") or ""
    emp, tit, cargo = vaga.get("empresa", ""), vaga.get("titulo", ""), perfil.get("titulo")
    anos = perfil.get("anos_experiencia")
    if lingua == "en":
        partes = [f"Hello {emp} hiring team,",
                  f"I am interested in the {tit} position. I am a {cargo or 'professional in the field'}"
                  + (f" with {anos} years of experience" if anos else "") + (f", bringing experience in {', '.join(fortes)}" if fortes else "") + "."]
        if destaque:
            partes.append(f"A recent result: {destaque}")
        partes += ["My résumé is attached and I would be glad to talk.", nome]
        assunto = f"Application: {tit}"
    else:
        partes = [f"Olá, equipe de recrutamento da {emp}.",
                  f"Tenho interesse na vaga de {tit}. Sou {cargo or 'profissional da área'}"
                  + (f", com {anos} anos de experiência" if anos else "") + (f", e trago experiência em {', '.join(fortes)}" if fortes else "") + "."]
        if destaque:
            partes.append(f"Um resultado recente: {destaque}")
        partes += ["Envio meu currículo em anexo e fico à disposição para conversar.", nome]
        assunto = f"Candidatura: {tit}"
    return {"assunto": assunto + (f" – {nome}" if nome else ""), "mensagem": "\n\n".join(p for p in partes if p), "motor": motor, "ia": False}
