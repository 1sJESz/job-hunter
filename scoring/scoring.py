"""Notas de cada vaga: índice de match (0 a 100) e chance de ser a única candidata (1 a 5).

As regras vêm do prompt do agente (seção "Notas"). O agente decide as notas parciais
lendo a vaga (cargo, ferramentas, modelo, senioridade, idioma); este módulo aplica os
pesos, o salário frente ao piso, as penalidades e os tetos de forma determinística, para
que toda nota tenha decomposição visível e possa ser auditada.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

# Pesos máximos de cada critério (somam 100)
PESOS = {"cargo": 30, "ferramentas": 20, "salario": 15, "modelo": 15, "senioridade": 10, "idioma": 10}

# Pisos mensais em equivalente CLT, por tipo de vaga
SALARIO_MINIMO = 1621.0  # valor de referência: confira o salário mínimo oficial do ano e ajuste
PISO_PADRAO = 3500.0
DESCONTO_PJ = 0.30  # PJ e contractor perdem 30% na comparação com CLT
PESO_ESTIMADO = 0.8  # salário só estimado vale 80% da nota
LIMITE_PENALIDADES = -15  # soma máxima das penalidades comuns
TETO_NAO_CONFIRMADA = 50

FAIXAS = [(80, "Melhores correspondências"), (65, "Boas oportunidades"), (50, "Vale uma olhada")]


@dataclass
class Vaga:
    titulo: str
    empresa: str
    contrato: str = "CLT"  # CLT, PJ, contractor
    modelo_trabalho: str = "remoto"  # remoto, local, outro
    salario_min: Optional[float] = None  # valor mensal informado ou estimado, na moeda já convertida
    salario_max: Optional[float] = None
    salario_estimado: bool = False
    # notas parciais dadas pelo agente
    cargo: float = 0
    ferramentas: float = 0
    modelo: float = 0
    senioridade: float = 0
    idioma: float = 0
    penalidades: list[tuple[str, float]] = field(default_factory=list)
    confirmada: bool = True
    # dados para a chance de ser a única
    candidatos: Optional[int] = None
    horas_desde_publicacao: Optional[float] = None
    origem: str = "busca"  # busca, post, email, pagina_carreira
    combinacao_rara: int = 0  # quantos itens raros do perfil a vaga pede
    marca_grande_simplificada: bool = False
    generica_entrada: bool = False
    requisitos_faltando: int = 0
    # pisos do usuário (no SaaS cada conta define os seus)
    piso_remoto_clt: float = SALARIO_MINIMO
    piso_padrao: float = PISO_PADRAO


def piso(vaga: Vaga) -> float:
    """Piso da vaga: remoto CLT aceita 1 salário mínimo; o resto, R$ 3.500."""
    if vaga.contrato.upper() == "CLT" and vaga.modelo_trabalho == "remoto":
        return vaga.piso_remoto_clt
    return vaga.piso_padrao


def equivalente_clt(valor: Optional[float], contrato: str) -> Optional[float]:
    if valor is None:
        return None
    if contrato.upper() in {"PJ", "CONTRACTOR"}:
        return round(valor * (1 - DESCONTO_PJ), 2)
    return valor


def nota_salario(vaga: Vaga) -> float:
    mn = equivalente_clt(vaga.salario_min, vaga.contrato)
    mx = equivalente_clt(vaga.salario_max, vaga.contrato)
    p = piso(vaga)
    if mn is None and mx is None:
        nota = 8.0  # não informado: não corta, nota intermediária
    elif mn is not None and mn >= p:
        nota = 15.0
    elif mx is not None and mx < p:
        nota = 3.0
    else:
        nota = 10.0
    if vaga.salario_estimado:
        nota *= PESO_ESTIMADO
    return round(nota, 1)


def _limitar(valor: float, maximo: float) -> float:
    return max(0.0, min(float(valor), float(maximo)))


def indice_match(vaga: Vaga) -> dict:
    partes = {
        "cargo": _limitar(vaga.cargo, PESOS["cargo"]),
        "ferramentas": _limitar(vaga.ferramentas, PESOS["ferramentas"]),
        "salario": nota_salario(vaga),
        "modelo": _limitar(vaga.modelo, PESOS["modelo"]),
        "senioridade": _limitar(vaga.senioridade, PESOS["senioridade"]),
        "idioma": _limitar(vaga.idioma, PESOS["idioma"]),
    }
    soma_pen = max(LIMITE_PENALIDADES, sum(v for _, v in vaga.penalidades))
    total = sum(partes.values()) + soma_pen
    teto = None if vaga.confirmada else TETO_NAO_CONFIRMADA
    if teto is not None:
        total = min(total, teto)
    total = round(max(0.0, total), 1)
    return {
        "indice": total,
        "faixa": faixa(total),
        "partes": partes,
        "penalidades": vaga.penalidades,
        "teto": teto,
        "decomposicao": decomposicao(partes, vaga, soma_pen, teto, total),
    }


def faixa(indice: float) -> str:
    for minimo, nome in FAIXAS:
        if indice >= minimo:
            return nome
    return "Descartar (<50%)"


def decomposicao(partes, vaga, soma_pen, teto, total) -> str:
    txt = " · ".join(f"{k} {v:g}/{PESOS[k]}" for k, v in partes.items())
    if vaga.salario_estimado:
        txt += " (salário estimado ×0,8)"
    pen = "; ".join(f"{m} ({v:g})" for m, v in vaga.penalidades) or "nenhuma"
    txt += f" · penalidades: {pen} (soma {soma_pen:g})"
    if teto is not None:
        txt += f" · teto {teto}"
    return txt + f" = {total:g}"


def chance_unica(vaga: Vaga) -> dict:
    """Chance de 1 a 5 de a candidata ser a única com esse perfil na vaga."""
    motivos = []
    c = vaga.candidatos
    if c is None:
        base = 3
        motivos.append("candidatos não informados (base 3)")
    elif c > 200:
        base = 1
        motivos.append(f"{c} candidatos (base 1)")
    elif c >= 100:
        base = 2
        motivos.append(f"{c} candidatos (base 2)")
    elif c >= 25:
        base = 3
        motivos.append(f"{c} candidatos (base 3)")
    else:
        base = 4
        motivos.append(f"{c} candidatos (base 4)")
    nota = base
    if vaga.combinacao_rara >= 3:
        nota += 1
        motivos.append("pede a combinação rara do perfil (+1)")
    recente = vaga.horas_desde_publicacao is not None and vaga.horas_desde_publicacao < 24
    if recente or vaga.origem in {"post", "email", "pagina_carreira"}:
        nota += 1
        motivos.append("publicada há menos de 24 h ou fora dos grandes sites (+1)")
    if vaga.marca_grande_simplificada or vaga.generica_entrada:
        nota -= 1
        motivos.append("candidatura simplificada de marca grande ou vaga genérica (−1)")
    if vaga.requisitos_faltando >= 2:
        nota -= 1
        motivos.append("exige 2 ou mais coisas que ela não tem (−1)")
    nota = max(1, min(5, nota))
    return {"chance": nota, "motivo": "; ".join(motivos)}


def prioridade(vaga: Vaga) -> float:
    """Ordem de candidatura: índice × chance."""
    return round(indice_match(vaga)["indice"] * chance_unica(vaga)["chance"], 1)
