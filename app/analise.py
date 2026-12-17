"""Comparação automática entre currículo e vaga.

Dois motores, com a mesma saída:
- IA, quando há chave de um provedor: Gemini ou Groq (grátis), OpenRouter ou Anthropic;
- heurística local por palavras-chave, quando não há chave (e nos testes).

A saída traz as notas parciais que alimentam scoring/scoring.py, os requisitos
atendidos e faltando, pontos fortes e fracos, dicas e palavras-chave. A IA só pode
usar fatos que estão no currículo: o prompt proíbe inventar experiência.
"""
from __future__ import annotations

import base64
import io
import json
import os
import re
import unicodedata


PROMPT = """Você é uma recrutadora técnica experiente. Compare o CURRÍCULO com a VAGA e responda só com um objeto JSON válido, em português do Brasil, sem texto antes ou depois.

Regras:
- Use apenas fatos que estão no currículo. Se algo não aparece no currículo, conte como não comprovado. Nunca invente experiência, número ou certificação.
- Seja honesta: aponte o que é forte e o que é fraco, sem inflar.
- Notas parciais (números inteiros): cargo de 0 a 30 (aderência do cargo e das atividades), ferramentas de 0 a 20, modelo de 0 a 15 (15 se remoto ou se o local serve à pessoa; 5 se exige presencial em outra cidade), senioridade de 0 a 10 (10 se o nível bate), idioma de 0 a 10.
- penalidades: lista de [motivo curto, valor negativo de -3 a -5] para cada requisito obrigatório importante que falta. No máximo 4.
- combinacao_rara: quantos itens da lista COMBINAÇÃO RARA a vaga pede e o currículo comprova.

Formato:
{"resumo": "2 frases sobre o encaixe",
 "notas": {"cargo": 0, "ferramentas": 0, "modelo": 0, "senioridade": 0, "idioma": 0},
 "requisitos": [{"requisito": "...", "atende": "sim|parcial|nao", "evidencia": "trecho curto do currículo ou 'não aparece no currículo'"}],
 "pontos_fortes": ["..."], "pontos_fracos": ["..."],
 "penalidades": [["motivo", -5]],
 "combinacao_rara": 0,
 "palavras_chave_faltando": ["termos da vaga que valem entrar no currículo, se forem verdade"],
 "dicas": ["o que destacar na candidatura ou na entrevista"]}

COMBINAÇÃO RARA DO PERFIL: {rara}

CURRÍCULO:
{cv}

VAGA ({titulo} | {empresa}):
{vaga}
"""

# termos que a heurística reconhece: nome mostrado -> padrões (sem acento, minúsculas)
TERMOS = {
    "Power BI": [r"power ?bi"], "SQL": [r"\bsql\b"], "Excel avançado": [r"excel"], "Python": [r"python"],
    "Jira": [r"\bjira\b"], "Zendesk": [r"zendesk"], "Salesforce": [r"salesforce"], "HubSpot": [r"hubspot"],
    "Looker": [r"looker"], "Tableau": [r"tableau"], "Google Sheets": [r"google sheets|planilhas google"],
    "Inglês": [r"ingles|english"], "Espanhol": [r"espanhol|spanish"],
    "DMAIC / Lean Six Sigma": [r"dmaic|six sigma|lean"], "Causa raiz": [r"causa raiz|root cause|\brca\b|ishikawa|5 porques"],
    "Monitoria de qualidade": [r"monitoria|quality assurance|\bqa\b|auditoria de (atendimento|tickets)"],
    "Indicadores (KPIs)": [r"kpi|indicador"], "CSAT / NPS": [r"csat|\bnps\b"], "FCR / TMA / SLA": [r"\bfcr\b|\btma\b|\bsla\b"],
    "Dashboards": [r"dashboard|painel"], "Automação": [r"automa"], "IA generativa": [r"inteligencia artificial|\bia\b|\bai\b|llm|gpt|claude"],
    "Prevenção a fraude": [r"fraude|fraud"], "Customer Success": [r"customer success|sucesso do cliente|onboarding"],
    "Processos / BPMN": [r"bpmn|mapeamento de processos|melhoria continua|processos"], "WFM": [r"\bwfm\b|workforce|dimensionamento"],
    "Liderança de equipe": [r"lideranca|gestao de equipe|coordenar equipe|lider de"],
}
FERRAMENTAS = {"Power BI", "SQL", "Excel avançado", "Python", "Jira", "Zendesk", "Salesforce", "HubSpot", "Looker", "Tableau", "Google Sheets"}


def normalizar(texto: str) -> str:
    texto = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode()
    return texto.lower()


def extrair_texto_pdf(conteudo_base64: str) -> str:
    from pypdf import PdfReader

    leitor = PdfReader(io.BytesIO(base64.b64decode(conteudo_base64)))
    return "\n".join((p.extract_text() or "") for p in leitor.pages).strip()


def _tem(termo: str, texto_norm: str) -> bool:
    return any(re.search(p, texto_norm) for p in TERMOS[termo])


def analisar_heuristica(cv: str, vaga: str, titulo: str = "", rara: list[str] | None = None) -> dict:
    cvn, van = normalizar(cv), normalizar(f"{titulo}\n{vaga}")
    pedidos = [t for t in TERMOS if _tem(t, van)]
    atende = [t for t in pedidos if _tem(t, cvn)]
    faltam = [t for t in pedidos if t not in atende]
    ferr_pedidas = [t for t in pedidos if t in FERRAMENTAS]
    ferr_ok = [t for t in ferr_pedidas if t in atende]
    palavras_titulo = [w for w in re.findall(r"[a-z]{4,}", normalizar(titulo)) if w not in {"analista", "pleno", "senior", "junior", "remoto"}]
    cargo_ratio = (sum(w in cvn for w in palavras_titulo) / len(palavras_titulo)) if palavras_titulo else 0.5
    dominio_ratio = len(atende) / len(pedidos) if pedidos else 0.5
    senior = re.search(r"senior|especialista|coordenad|gerente|lider", van)
    junior = re.search(r"junior|\bjr\b|assistente|auxiliar|trainee", van)
    idioma_pedido = _tem("Inglês", van) or _tem("Espanhol", van)
    idioma_ok = (not _tem("Inglês", van) or _tem("Inglês", cvn)) and (not _tem("Espanhol", van) or _tem("Espanhol", cvn))
    presencial = re.search(r"presencial|hibrido", van) and not re.search(r"100% remoto|home office|remoto", van)
    notas = {
        "cargo": round(10 + 20 * (0.5 * cargo_ratio + 0.5 * dominio_ratio)),
        "ferramentas": round(20 * len(ferr_ok) / len(ferr_pedidas)) if ferr_pedidas else 12,
        "modelo": 5 if presencial else 15 if re.search(r"remoto|home office|remote", van) else 10,
        "senioridade": 6 if senior else 9 if junior else 8,
        "idioma": (10 if idioma_ok else 3) if idioma_pedido else 8,
    }
    itens_raros = 0
    for item in rara or []:
        palavras = [w for w in re.findall(r"[a-z]{3,}", normalizar(item))]
        if palavras and any(w in van for w in palavras) and any(w in cvn for w in palavras):
            itens_raros += 1
    return {
        "motor": "heurística (sem IA)",
        "resumo": f"A vaga pede {len(pedidos)} competências que reconheço; o currículo comprova {len(atende)}.",
        "notas": notas,
        "requisitos": [{"requisito": t, "atende": "sim" if t in atende else "nao",
                        "evidencia": "aparece no currículo" if t in atende else "não aparece no currículo"} for t in pedidos],
        "pontos_fortes": [f"Você comprova {t}, que a vaga pede." for t in atende] or ["Nenhum termo da vaga foi encontrado no currículo."],
        "pontos_fracos": [f"A vaga pede {t} e o currículo não mostra." for t in faltam] or ["Nenhuma lacuna encontrada pelos termos conhecidos."],
        "penalidades": [[f"Falta {t}", -5] for t in faltam[:3]],
        "combinacao_rara": itens_raros,
        "palavras_chave_faltando": faltam,
        "dicas": (["Se você tem " + ", ".join(faltam[:3]) + ", deixe isso explícito no currículo."] if faltam else [])
        + (["Abra a candidatura com o resultado mais forte ligado a " + atende[0] + "."] if atende else []),
    }


def _json_da_resposta(texto: str) -> dict:
    inicio, fim = texto.find("{"), texto.rfind("}")
    if inicio < 0 or fim < 0:
        raise ValueError("A IA não devolveu JSON")
    return json.loads(texto[inicio:fim + 1])


# ---------------------------------------------------------------- provedores de IA
# Gemini (Google AI Studio) e Groq têm camada gratuita, sem cartão; OpenRouter tem
# modelos ":free"; Anthropic é pago. O primeiro com chave definida é usado, ou o
# que JOBHUNTER_IA indicar (gemini, groq, openrouter, anthropic).

PROVEDORES = {
    "gemini": ("GEMINI_API_KEY", "GEMINI_MODEL", "gemini-2.5-flash"),
    "groq": ("GROQ_API_KEY", "GROQ_MODEL", "llama-3.3-70b-versatile"),
    "openrouter": ("OPENROUTER_API_KEY", "OPENROUTER_MODEL", "meta-llama/llama-3.3-70b-instruct:free"),
    "anthropic": ("ANTHROPIC_API_KEY", "JOBHUNTER_MODEL", "claude-sonnet-5-5"),
}
URLS_OPENAI = {"groq": "https://api.groq.com/openai/v1/chat/completions",
               "openrouter": "https://openrouter.ai/api/v1/chat/completions"}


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
    import urllib.request

    req = urllib.request.Request(url, data=json.dumps(corpo).encode(), method="POST",
                                 headers={"Content-Type": "application/json", **cabecalhos})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode())


def chamar_ia(nome: str, prompt: str) -> str:
    chave = os.environ[PROVEDORES[nome][0]]
    if nome == "gemini":
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{modelo(nome)}:generateContent"
        r = _post_json(url, {"contents": [{"parts": [{"text": prompt}]}],
                             "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json"}},
                       {"x-goog-api-key": chave})
        return "".join(p.get("text", "") for p in r["candidates"][0]["content"]["parts"])
    if nome in URLS_OPENAI:
        r = _post_json(URLS_OPENAI[nome], {"model": modelo(nome), "temperature": 0.2,
                                          "response_format": {"type": "json_object"},
                                          "messages": [{"role": "user", "content": prompt}]},
                       {"Authorization": f"Bearer {chave}"})
        return r["choices"][0]["message"]["content"]
    import anthropic

    msg = anthropic.Anthropic().messages.create(model=modelo(nome), max_tokens=2000,
                                                messages=[{"role": "user", "content": prompt}])
    return "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")


def montar_prompt(cv: str, vaga: str, titulo: str, empresa: str, rara: list[str]) -> str:
    return (PROMPT.replace("{rara}", ", ".join(rara) or "não informada").replace("{cv}", cv[:15000])
            .replace("{vaga}", vaga[:12000]).replace("{titulo}", titulo or "sem título")
            .replace("{empresa}", empresa or "empresa não informada"))


def analisar_com_ia(cv: str, vaga: str, titulo: str, empresa: str, rara: list[str]) -> dict:
    nome = provedor()
    dados = _json_da_resposta(chamar_ia(nome, montar_prompt(cv, vaga, titulo, empresa, rara)))
    dados["motor"] = f"IA ({nome}: {modelo(nome)})"
    return dados


def analisar(cv: str, vaga: str, titulo: str = "", empresa: str = "", rara: list[str] | None = None, usar_ia: bool = True) -> dict:
    rara = rara or []
    if usar_ia and ia_disponivel():
        try:
            return limpar(analisar_com_ia(cv, vaga, titulo, empresa, rara))
        except Exception as erro:  # cai para a heurística sem derrubar a tela
            r = analisar_heuristica(cv, vaga, titulo, rara)
            r["motor"] += f" (a IA falhou: {type(erro).__name__})"
            return limpar(r)
    return limpar(analisar_heuristica(cv, vaga, titulo, rara))


def limpar(r: dict) -> dict:
    """Garante tipos e limites, venha a resposta da IA ou da heurística."""
    maximos = {"cargo": 30, "ferramentas": 20, "modelo": 15, "senioridade": 10, "idioma": 10}
    notas = r.get("notas") or {}
    r["notas"] = {k: max(0, min(int(round(float(notas.get(k, 0) or 0))), m)) for k, m in maximos.items()}
    pens = []
    for p in (r.get("penalidades") or [])[:4]:
        try:
            pens.append([str(p[0])[:80], -min(5, abs(float(p[1])))])
        except (TypeError, ValueError, IndexError):
            continue
    r["penalidades"] = pens
    r["combinacao_rara"] = max(0, int(r.get("combinacao_rara") or 0))
    for k in ["requisitos", "pontos_fortes", "pontos_fracos", "palavras_chave_faltando", "dicas"]:
        r[k] = list(r.get(k) or [])[:12]
    r["requisitos_faltando"] = sum(1 for q in r["requisitos"] if isinstance(q, dict) and q.get("atende") == "nao")
    r["resumo"] = str(r.get("resumo", ""))[:400]
    return r
