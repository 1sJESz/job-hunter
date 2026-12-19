# Como mexer no Job Hunter

Guia para quem vai manter o código: onde fica cada coisa e o passo a passo das mudanças mais comuns.

## Mapa do projeto

```
app/
  main.py        API (rotas /api/...), perfil, vagas, Excel, painel e páginas do site
  contas.py      contas: e-mail e senha, uso sem conta, login com Google e LinkedIn, apagar e baixar dados
  comum.py       peças compartilhadas: idioma, sessão, senha, limpeza automática de dados vencidos
  db.py          banco: Postgres (produção, DATABASE_URL) ou SQLite (no computador); cria as tabelas sozinho
  fontes.py      UMA FUNÇÃO POR SITE DE VAGAS, todas devolvendo o mesmo formato
  busca.py       a busca em si: junta as fontes, filtra, chama a IA, calcula as notas e guarda
  analise.py     tudo de IA: prompts, provedores (Gemini, Groq...), análise rápida sem IA, alerta de golpe
  static/
    index.html   página inicial
    app.html     estrutura do aplicativo (menu do topo, gaveta lateral, área das páginas)
    js/app.js    o aplicativo (cada página é uma função: paginaPerfil, paginaVagas...)
    js/preferencias.js  tema (noturno/diurno) e idioma (pt/en)
    css/estilo.css      cores e fontes da identidade Espresso (mude as cores aqui)
    css/app.css         layout do aplicativo
scoring/scoring.py  pesos do índice de match e regras da chance de destaque
tests/              testes automáticos (rode antes de cada Push)
```

## Fluxo de uma busca

1. `main.py › nova_busca` recebe os filtros da tela e chama `busca.py › iniciar`.
2. `busca.py › _executar` chama `fontes.py › buscar(fonte, termo, ...)` para cada fonte e cada cargo-alvo, em paralelo.
3. Junta, tira duplicadas, filtra por modelo de trabalho, cidade e data de publicação.
4. Faz a análise rápida em todas e manda as melhores para a IA (`analise.py › analisar_lote`, em lotes de 5).
5. `busca.py › pontuar` usa `scoring/scoring.py` para o índice e a chance, e grava no banco.

## Receitas

### Acrescentar um site de vagas

1. Em `app/fontes.py`, escreva `buscar_meusite(termo, so_remoto, local)` que devolva uma lista de `_vaga(...)`
   (veja `buscar_remotive` como exemplo curto).
2. Registre em `FONTES` (nome, tipo, chave se precisar) e em `buscar()` (o `if fonte == "meusite"`).
3. Coloque o id em `FONTES_PADRAO` em `app/busca.py` para entrar nas buscas de quem já tem perfil.
4. Escreva um teste em `tests/test_fontes.py` com um exemplo da resposta do site.

### Trocar o modelo ou o provedor de IA

- Modelo: variável `GEMINI_MODEL` no Render (o reserva é `GEMINI_MODEL_RESERVA`). Sem mexer no código.
- Provedor: defina a chave dele (`GROQ_API_KEY`, `OPENROUTER_API_KEY` ou `ANTHROPIC_API_KEY`) e, se tiver mais de uma,
  `JOBHUNTER_IA=groq` (por exemplo). A chamada fica em `analise.py › chamar_ia`.
- Texto que a IA recebe: os prompts `PROMPT_PERFIL`, `PROMPT_LOTE` e `PROMPT_CARTA` em `analise.py`.

### Mudar o peso de um critério do match

`scoring/scoring.py › PESOS` (a soma precisa dar 100). Depois rode os testes.

### Mudar cores ou fontes

`app/static/css/estilo.css`, no topo: as variáveis `--fundo`, `--rose`, `--lavanda`... valem para o modo noturno
(primeiro bloco) e para o diurno (bloco `data-theme="light"`).

### Mudar um texto da tela

Os textos estão em `app/static/js/app.js` no formato `L("português", "english")`. Nos arquivos `.html`, o texto em
português fica no elemento e o inglês no atributo `data-en`.

## Variáveis de ambiente (no Render, em Environment)

| Variável | Para quê |
|---|---|
| `DATABASE_URL` | Banco Postgres (Neon). Sem ela, os dados somem quando o servidor reinicia |
| `GEMINI_API_KEY` | IA do Google |
| `GEMINI_MODEL`, `GEMINI_MODEL_RESERVA` | Modelos da IA |
| `JOBHUNTER_LIMITE_IA_DIA` | Chamadas de IA por conta por dia (padrão 25) |
| `JOBHUNTER_MAX_RESULTADOS`, `JOBHUNTER_MAX_IA_BUSCA` | Vagas guardadas por busca (60) e quantas a IA analisa (20) |
| `JOBHUNTER_FONTES_NAO_OFICIAIS` | `0` desliga LinkedIn e Gupy (sem API oficial) |
| `JOBHUNTER_CARREIRAS` | Lista de páginas de carreira, ex.: `greenhouse:vtex,ashby:supabase` |
| `APIFY_TOKEN` | Indeed direto, pelo robô do Apify (troque o robô em `APIFY_ATOR_INDEED`) |
| `SERPAPI_KEY` | Google Vagas (inclui vagas do Indeed, InfoJobs e Catho) |
| `ADZUNA_APP_ID`, `ADZUNA_APP_KEY`, `JOOBLE_API_KEY` | Fontes extras grátis |
| `JOBHUNTER_URL_BASE`, `GOOGLE_CLIENT_ID/SECRET`, `LINKEDIN_CLIENT_ID/SECRET` | Login com Google e LinkedIn |

## Antes de cada Push

```bash
python -m pytest -q
```

Se algum teste falhar, a mensagem diz qual regra quebrou. No Render, depois do Push, clique em **Manual Deploy**
se a publicação não começar sozinha.


## Teste ATS (versão 2.5)

- `app/ats.py`: regras do verificador (`REGRAS`, `DICAS`), pesos por plataforma (`PLATAFORMAS`) e o pedido para a IA (`PROMPT_ATS`). Para acrescentar uma plataforma, inclua uma entrada em `PLATAFORMAS` com pesos e dicas em português e inglês.
- Rota `POST /api/ats` em `app/main.py`; tela `paginaAts()` em `app/static/js/app.js`.
- Dicas "?": textos no objeto `GLOSSARIO` em `app.js`; use `${dica("chave")}` ao lado de qualquer termo.
