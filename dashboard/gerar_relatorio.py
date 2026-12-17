"""Gera o relatório HTML autocontido e o cartão de gráficos a partir de uma lista de vagas.

Uso: python -m dashboard.gerar_relatorio data/vagas_exemplo.json examples/
"""
import collections
import html
import json
import sys
from pathlib import Path

from scoring.scoring import Vaga, chance_unica, indice_match, prioridade

CAMPOS_VAGA = set(Vaga.__dataclass_fields__)
# Identidade visual "Espresso Editorial" (docs/identidade/)
ESPRESSO = {"fundo": "#302A24", "card": "#3A332C", "nevoa": "#E4E4DE", "texto": "#F1EEE8", "texto2": "#B9AEA2",
            "linha": "#4E453C", "rose": "#E08A76", "lavanda": "#8F86D6", "areia": "#E2CFA2", "terracota": "#BA786C"}
CORES = {"Nacional": ESPRESSO["lavanda"], "Internacional": ESPRESSO["areia"], "Transição": ESPRESSO["rose"], "Local": ESPRESSO["terracota"]}
ESTILO_MPL = Path(__file__).resolve().parent.parent / "docs" / "identidade" / "espresso_editorial.mplstyle"
FAIXAS = [("80–100%", 80, 101), ("65–79%", 65, 80), ("50–64%", 50, 65)]
e = html.escape


def pontuar(registros):
    saida = []
    for r in registros:
        v = Vaga(**{k: r[k] for k in r if k in CAMPOS_VAGA and k != "penalidades"})
        v.penalidades = [tuple(p) for p in r.get("penalidades", [])]
        m, c = indice_match(v), chance_unica(v)
        saida.append({**r, **m, "chance": c["chance"], "motivo_chance": c["motivo"], "prioridade": prioridade(v)})
    return sorted(saida, key=lambda x: -x["prioridade"])


def barras(itens, cor=ESPRESSO["lavanda"], w=320):
    mx = max([n for _, n in itens] + [1])
    h = 22 * len(itens) + 6
    out = [f'<svg viewBox="0 0 {w} {h}" width="100%" role="img">']
    for i, (rotulo, n) in enumerate(itens):
        y, bw = i * 22 + 4, (w - 170) * n / mx
        out.append(f'<text x="0" y="{y+13}" font-size="11" fill="currentColor">{e(str(rotulo)[:28])}</text>'
                   f'<rect x="160" y="{y}" width="{bw:.1f}" height="16" rx="3" fill="{cor}"/>'
                   f'<text x="{164+bw:.1f}" y="{y+13}" font-size="11" fill="currentColor">{n}</text>')
    return "".join(out) + "</svg>"


def cartao(v):
    return (f'<article class="vaga"><h4><a href="{e(v["link"])}">{e(v["titulo"])}</a> '
            f'<span class="pill" style="background:{CORES.get(v["secao"], ESPRESSO["texto2"])}">{v["indice"]:g}% · chance {v["chance"]}/5</span></h4>'
            f'<p class="meta"><b>{e(v["empresa"])}</b> · {e(v["direcao"])} · {e(v["plataforma"])} · publicada {e(v["data"])}</p>'
            f'<p><b>Ponto fraco:</b> {e(v["ponto_fraco"])}</p>'
            f'<p class="dec">{e(v["decomposicao"])}</p><p class="dec">Chance: {e(v["motivo_chance"])}</p></article>')


def gerar_html(vagas):
    secoes = ""
    for sec in ["Nacional", "Internacional", "Transição"]:
        vs = [v for v in vagas if v["secao"] == sec]
        corpo = ""
        for nome, lo, hi in FAIXAS:
            g = sorted([v for v in vs if lo <= v["indice"] < hi], key=lambda v: v["data"], reverse=True)
            if g:
                corpo += f"<h3>{nome} ({len(g)})</h3>" + "".join(cartao(v) for v in g)
        secoes += f"<section><h2>{sec} ({len(vs)})</h2>{corpo or '<p>Pesquisado, nada encontrado.</p>'}</section>"
    por_chance = sorted(collections.Counter(v["chance"] for v in vagas).items())
    por_dir = collections.Counter(v["direcao"] for v in vagas).most_common()
    top = "".join(f'<li><b>{e(v["empresa"])} — {e(v["titulo"])}</b> (índice {v["indice"]:g}, chance {v["chance"]}/5, prioridade {v["prioridade"]:g})</li>' for v in vagas[:3])
    return f'''<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Relatório de vagas (exemplo)</title>
<link rel="preconnect" href="https://fonts.googleapis.com"><link href="https://fonts.googleapis.com/css2?family=Archivo+Black&family=Montserrat:wght@400;500;600;700&display=swap" rel="stylesheet">
<style>:root{{--fundo:#302A24;--card:#3A332C;--nevoa:#E4E4DE;--texto:#F1EEE8;--texto2:#B9AEA2;--texto-inv:#302A24;--texto-inv2:#6B6157;--linha:#4E453C;--rose:#E08A76;--raio:28px}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--fundo);color:var(--texto);font:15px/1.55 'Montserrat',Segoe UI,Arial,sans-serif;-webkit-font-smoothing:antialiased}}
main{{max-width:960px;margin:auto;padding:40px 16px 64px;overflow-wrap:anywhere}}
h1,h2,h3,h4{{font-family:'Archivo Black',Segoe UI Black,Arial Black,sans-serif;font-weight:400;text-transform:uppercase;letter-spacing:.04em;line-height:1.05}}
h1{{font-size:clamp(32px,6vw,60px);margin:0 0 12px}}.vazado{{color:transparent;-webkit-text-stroke:1.4px var(--texto)}}
h2{{font-size:clamp(22px,3vw,30px);color:transparent;-webkit-text-stroke:1.1px var(--texto);letter-spacing:.07em;margin:40px 0 14px}}
h3{{font-size:15px;color:var(--texto2);margin:22px 0 8px}}h4{{font-size:15px;margin:0 0 6px;text-transform:none;letter-spacing:.01em}}
.eyebrow{{font-size:12px;letter-spacing:.28em;text-transform:uppercase;color:var(--texto2);font-weight:600}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:16px}}
.box,.vaga{{background:var(--card);border:1px solid var(--linha);border-radius:var(--raio);padding:20px 22px;margin:10px 0}}
.box b{{font-family:'Archivo Black',sans-serif;font-weight:400;text-transform:uppercase;letter-spacing:.04em;font-size:13px}}
.top{{background:var(--nevoa);color:var(--texto-inv);border-radius:var(--raio) var(--raio) var(--raio) 64px;padding:22px 28px}}
.top ol{{margin:8px 0 0;padding-left:20px}}.top li{{margin:6px 0}}
a{{color:var(--texto);text-decoration-color:var(--rose);text-underline-offset:3px}}
.pill{{color:var(--texto-inv);border-radius:999px;padding:2px 10px;font:600 12px 'Montserrat',sans-serif;white-space:nowrap}}
.meta{{color:var(--texto2);font-size:13px;margin:.2em 0}}.dec{{color:var(--texto2);font-family:ui-monospace,Consolas,monospace;font-size:12px;margin:.3em 0}}
.vaga p{{margin:.35em 0}}.vaga b{{color:var(--rose)}}
svg text{{font-family:'Montserrat',sans-serif}}</style></head><body><main>
<p class="eyebrow">Job Hunter Agent · dados fictícios</p>
<h1><span class="vazado">Relatório</span><br>de vagas</h1><p class="meta">Índice de match 0 a 100 e chance de ser a única candidata 1 a 5, calculados em <code>scoring/scoring.py</code>.</p>
<div class="top"><p class="eyebrow" style="color:var(--texto-inv2)">Candidatar primeiro</p><ol>{top}</ol></div>
<div class="grid"><div class="box"><b>Por direção</b>{barras(por_dir)}</div><div class="box"><b>Chance de ser a única (1 a 5)</b>{barras([(f"chance {k}", n) for k, n in por_chance], ESPRESSO["rose"])}</div></div>
{secoes}<p class="meta" style="margin-top:40px;text-align:center">Desenvolvido por <a href="https://github.com/1sJESz">1sJESz</a></p></main></body></html>'''


def gerar_cartao_png(vagas, destino):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    if ESTILO_MPL.exists():
        plt.style.use(str(ESTILO_MPL))
    fig, ax = plt.subplots(1, 2, figsize=(11, 4.4))
    t = vagas[:8][::-1]
    ax[0].barh([v["empresa"].split(" (")[0] for v in t], [v["prioridade"] for v in t],
               color=[CORES.get(v["secao"], ESPRESSO["texto2"]) for v in t])
    ax[0].set_title("Prioridade (índice × chance)")
    from matplotlib.patches import Patch
    secoes = [s for s in CORES if any(v["secao"] == s for v in t)]
    ax[0].legend(handles=[Patch(color=CORES[s], label=s) for s in secoes], loc="lower right", fontsize=9)
    ch = collections.Counter(v["chance"] for v in vagas)
    cores = [ESPRESSO["rose"] if k >= 4 else ESPRESSO["lavanda"] for k in range(1, 6)]
    ax[1].bar([str(k) for k in range(1, 6)], [ch.get(k, 0) for k in range(1, 6)], color=cores)
    ax[1].set_title("Vagas por chance de ser a única")
    ax[1].yaxis.get_major_locator().set_params(integer=True)
    ax[0].grid(axis="y", visible=False)
    ax[1].grid(axis="x", visible=False)
    plt.tight_layout()
    plt.savefig(destino)


def main(entrada, pasta_saida):
    vagas = pontuar(json.loads(Path(entrada).read_text(encoding="utf-8")))
    saida = Path(pasta_saida)
    saida.mkdir(parents=True, exist_ok=True)
    (saida / "relatorio_exemplo.html").write_text(gerar_html(vagas), encoding="utf-8")
    (saida / "vagas_pontuadas.json").write_text(json.dumps(vagas, ensure_ascii=False, indent=1), encoding="utf-8")
    gerar_cartao_png(vagas, saida / "cartao_graficos.png")
    for v in vagas:
        print(f'{v["id"]}  índice {v["indice"]:5.1f}  chance {v["chance"]}  prioridade {v["prioridade"]:6.1f}  {v["empresa"]}')


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "data/vagas_exemplo.json", sys.argv[2] if len(sys.argv) > 2 else "examples")
