<picture>
  <source media="(prefers-color-scheme: light)" srcset="docs/img/banner_job_hunter_light.png">
  <img alt="Job Hunter: você envia o currículo, a IA caça as vagas" src="docs/img/banner_job_hunter_dark.png" width="100%">
</picture>

<p align="center">
  <a href="https://job-hunter-s16e.onrender.com"><img alt="Abrir o site" src="https://img.shields.io/badge/site%20no%20ar-job--hunter-E08A76?style=for-the-badge&labelColor=302A24"></a>
  <img alt="Python" src="https://img.shields.io/badge/Python-3.12-8F86D6?style=for-the-badge&logo=python&logoColor=E4E4DE&labelColor=302A24">
  <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-API-8F86D6?style=for-the-badge&logo=fastapi&logoColor=E4E4DE&labelColor=302A24">
  <img alt="PostgreSQL" src="https://img.shields.io/badge/PostgreSQL-Neon-8F86D6?style=for-the-badge&logo=postgresql&logoColor=E4E4DE&labelColor=302A24">
  <img alt="Gemini" src="https://img.shields.io/badge/IA-Gemini-E2CFA2?style=for-the-badge&logo=googlegemini&logoColor=302A24&labelColor=302A24">
  <img alt="Testes" src="https://img.shields.io/badge/testes-40%20passando-E2CFA2?style=for-the-badge&labelColor=302A24">
  <img alt="MIT" src="https://img.shields.io/badge/licen%C3%A7a-MIT-E4E4DE?style=for-the-badge&labelColor=302A24">
</p>

<p align="center">
  <a href="https://job-hunter-s16e.onrender.com"><b>Abrir o site</b></a> ·
  <a href="#como-funciona-para-quem-usa">Como funciona</a> ·
  <a href="#onde-a-busca-procura">Fontes</a> ·
  <a href="#como-mexer-no-código">Como mexer</a> ·
  <a href="#como-usar-o-agente">Prompt do agente</a> ·
  <a href="README.en.md">English</a>
</p>

**Você envia o currículo. A IA caça as vagas.** O Job Hunter lê o currículo, monta o perfil profissional, procura vagas reais no LinkedIn, no Indeed, na Gupy, no Google Vagas e em páginas de carreira, e explica, vaga por vaga, onde a pessoa é forte, o que falta e qual a chance de se destacar.

> No ar em **[job-hunter-s16e.onrender.com](https://job-hunter-s16e.onrender.com)**. Dá para usar sem cadastro; os dados de quem não cria conta são apagados em 24 horas. No plano grátis, o primeiro acesso depois de um tempo parado leva cerca de 1 minuto.

![Vagas encontradas, com o índice de match e a análise da IA](docs/img/app_vagas.png)

## Como funciona para quem usa

1. **Cria a conta e envia o currículo em PDF.** A IA lê experiência, ferramentas, idiomas e resultados e monta o perfil: resumo, senioridade, cargos-alvo (os termos que a busca digita nos sites), competências e a "combinação rara" que poucas pessoas têm. Tudo fica editável.
2. **Clica em Buscar vagas.** A busca consulta várias fontes ao mesmo tempo e a tela mostra o andamento de cada uma.
3. **Recebe as vagas já analisadas.** Para cada uma: resumo da vaga em duas frases, pontos fortes e pontos de atenção, requisitos atendidos ou não com a evidência do currículo, palavras-chave para o currículo, índice de match de 0 a 100 com a conta aberta e chance de destaque de 1 a 5.
4. **Decide e acompanha.** Salva a vaga, gera a mensagem de candidatura com IA, move no quadro (salvas, candidatadas, entrevista, proposta, encerradas) e exporta tudo para o Excel.

| Filtros antes da busca | Detalhe: requisitos e como o match foi calculado |
|---|---|
| ![Filtros](docs/img/app_busca.png) | ![Detalhe](docs/img/app_vaga_detalhe.png) |

| Candidaturas em quadro | Painel | No celular |
|---|---|---|
| ![Quadro](docs/img/app_quadro.png) | ![Painel](docs/img/app_painel.png) | ![Celular](docs/img/app_celular.png) |

**Menu no topo e gaveta de vidro fosco:** a lateral aparece quando o mouse chega na borda esquerda, com a foto da pessoa, o uso de IA do dia e a conta. **Alerta de golpe:** a IA e uma checagem automática marcam anúncios que pedem taxa, Pix ou contato só por WhatsApp.

| Gaveta lateral | Alerta de golpe |
|---|---|
| ![Gaveta](docs/img/app_gaveta.png) | ![Golpe](docs/img/app_golpe.png) |

<sub>As imagens usam um currículo e vagas de exemplo, com empresas fictícias.</sub>

**Modo noturno e diurno, em português e inglês.** O site abre no tema e no idioma do aparelho e lembra a escolha. Com o idioma em inglês, a IA também escreve o perfil, as análises e as mensagens em inglês.

![Modo diurno, em inglês](docs/img/app_claro_en.png)

## Teste ATS

Antes de se candidatar, a pessoa envia o PDF e vê o currículo como os sistemas de triagem leem: nota de 0 a 100 para **Gupy, Indeed, InfoJobs, LinkedIn e Workday · Greenhouse · Lever** (vagas de fora), checklist (texto legível, contato, seções, datas, tamanho, resultados com números, verbos de ação, ícones), palavras-chave que faltam frente a uma vaga colada e, com IA, o que o ATS entendeu, as 5 melhorias mais importantes e reescritas de tópicos. O arquivo é lido e descartado. Código em `app/ats.py`.

Os termos do site (índice de match, chance de destaque, ATS, combinação rara, CLT/PJ) têm um botão **?** com a explicação, em português e inglês.

## Onde a busca procura

| Fonte | O que traz | Precisa de chave? |
|---|---|---|
| LinkedIn | A fonte principal: vagas públicas, com o número de candidatos (páginas públicas, sem login) | Não |
| Indeed (via Apify) | O maior site de vagas, direto da fonte: o Apify roda o robô de coleta (cerca de US$ 0,10 por mil vagas; o plano grátis dá US$ 5 por mês) | Sim, `APIFY_TOKEN` |
| Gupy | Vagas de empresas brasileiras, com a descrição completa | Não |
| Páginas de carreira (Greenhouse, Ashby, Lever) | Empresas que contratam no Brasil ou remoto para a América Latina (Stone, VTEX, QuintoAndar, XP, C6, BTG, EBANX, GitLab e outras; lista configurável) | Não |
| Remotive e Jobicy | Vagas remotas internacionais; só entram as que aceitam quem mora no Brasil | Não |
| Google Vagas (via SerpAPI) | O quadro de vagas da busca do Google, que junta Indeed, InfoJobs, Catho e outros; a IA marca sinais de golpe | Sim, plano grátis mensal |
| Adzuna e Jooble | Agregadores com vagas brasileiras | Sim, grátis |

LinkedIn e Gupy não têm API pública oficial para candidatos: o app lê as páginas públicas, em baixo volume e sem login. Numa versão comercial, elas podem ser desligadas com `JOBHUNTER_FONTES_NAO_OFICIAIS=0`, ficando só as fontes oficiais. A busca junta tudo, tira as duplicadas, descarta o que a pessoa já viu e filtra por modelo de trabalho e cidade, inclusive vagas do LinkedIn marcadas como remotas que o texto mostra serem presenciais.

## A IA, de graça

O servidor usa o primeiro provedor que encontrar configurado:

| Provedor | Custo | Variável |
|---|---|---|
| Google Gemini | Grátis, sem cartão (aistudio.google.com) | `GEMINI_API_KEY` |
| Groq | Grátis, sem cartão | `GROQ_API_KEY` |
| OpenRouter | Modelos `:free` | `OPENROUTER_API_KEY` |
| Anthropic | Pago | `ANTHROPIC_API_KEY` (e `pip install anthropic`) |

- **Gasto controlado:** as vagas vão para a IA em lotes de 5 e cada conta tem um limite diário de chamadas. Se a cota do Gemini acabar, o servidor troca para o modelo reserva.
- **Sem IA, continua funcionando:** a análise por palavras-chave responde no mesmo formato, e a tela avisa qual análise foi usada.
- **Notas em código:** a IA dá as notas parciais e o índice final sai sempre de `scoring/scoring.py`, com pesos fixos e auditáveis.
- **Privacidade:** na camada grátis do Gemini, o Google pode usar o conteúdo enviado (currículo e vagas) para melhorar os produtos dele. Por isso o app tira e-mail, telefone, CPF, CEP e links do currículo antes de salvar ou enviar.

## Contas, privacidade e segurança

- **Sem cadastro:** dá para usar tudo sem criar conta. Os dados ficam ligados ao navegador e são apagados 24 horas depois do último uso; a qualquer momento a pessoa cria a conta e leva perfil e vagas junto.
- **Login com Google e LinkedIn** (OAuth 2.0 / OpenID Connect), além de e-mail e senha.
- **Currículo anonimizado:** e-mail, telefone, CPF, CEP e links saem do texto antes de salvar ou de ir para a IA.
- **Controle dos dados:** baixar tudo em JSON, apagar só o currículo ou apagar a conta inteira, com confirmação.
- **Proteções:** senha com PBKDF2 e sal, 5 tentativas erradas travam o login por 15 minutos, sessão expira em 30 dias, limite de acessos sem conta por IP, cabeçalhos de segurança (CSP, HSTS, X-Frame-Options) e isolamento entre contas testado.
- Aviso de privacidade em `/privacidade` e termos de uso em `/termos`.

### Ativar o login com Google

1. Em console.cloud.google.com, crie um projeto e configure a *Tela de consentimento OAuth* (tipo Externo, escopos `openid`, `email` e `profile`). Publique o app para que qualquer pessoa consiga entrar.
2. Em *Credenciais*, crie um *ID do cliente OAuth* do tipo *Aplicativo da Web* com o URI de redirecionamento `https://SEU-SITE/api/auth/google/retorno`.
3. No Render, defina `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` e `JOBHUNTER_URL_BASE` (`https://SEU-SITE`).

### Ativar o login com LinkedIn

1. Em linkedin.com/developers/apps, crie um app (o LinkedIn exige associar uma página de empresa) e adicione o produto *Sign In with LinkedIn using OpenID Connect*.
2. Na aba *Auth*, cadastre a URL de redirecionamento `https://SEU-SITE/api/auth/linkedin/retorno`.
3. No Render, defina `LINKEDIN_CLIENT_ID` e `LINKEDIN_CLIENT_SECRET`.

Os botões só aparecem quando as chaves estão configuradas.

## Colocar online de graça

1. **IA:** em aistudio.google.com, clique em *Get API key* e crie a chave.
2. **Banco:** em neon.tech, crie um projeto e copie a *connection string* (`postgresql://...`).
3. **Servidor:** em render.com, entre com o GitHub, clique em *New*, depois em *Blueprint* e escolha este repositório. Cole a chave em `GEMINI_API_KEY` e a connection string em `DATABASE_URL`.

O `render.yaml` já traz o resto. No plano grátis do Render, o site dorme depois de uns 15 minutos sem uso e o primeiro acesso seguinte leva cerca de um minuto.

## Rodar no computador

```bash
pip install -r requirements-dev.txt
python -m pytest -q            # testes das notas, das fontes e da API
uvicorn app.main:app --reload  # abra http://127.0.0.1:8000
```

Sem `DATABASE_URL`, o app usa SQLite. Sem chave de IA, usa a análise por palavras-chave.

## Filtros, volume e confiança

- **Antes de buscar:** período de publicação (24 horas a 1 mês), modelo de trabalho e vagas internacionais. A escolha fica salva.
- **Volume:** até 6 cargos-alvo por busca, 2 páginas por site, até 60 vagas novas guardadas e 20 analisadas pela IA.
- **Golpes:** a IA e uma checagem automática marcam anúncios suspeitos (pede taxa ou Pix, só WhatsApp, empresa não identificada) e eles vão para o fim da lista.

## Como mexer no código

O guia [docs/COMO_MEXER.md](docs/COMO_MEXER.md) mostra onde fica cada coisa e o passo a passo para acrescentar um site de vagas, trocar a IA, mudar pesos, cores e textos.

## Como é por dentro

FastAPI, Postgres ou SQLite, HTML, CSS e JavaScript sem framework, `pypdf` para o currículo e `openpyxl` para o Excel. Arquitetura em [docs/arquitetura_app.md](docs/arquitetura_app.md).

| Pasta | Conteúdo |
|---|---|
| `app/fontes.py` | Conectores dos sites de vagas |
| `app/busca.py` | Busca em segundo plano, com progresso ao vivo |
| `app/analise.py` | Prompts, provedores de IA e análise local |
| `app/main.py` | API, contas e exportação para Excel |
| `app/static/` | Página inicial e aplicativo |
| `scoring/` | Índice de match e chance de destaque |
| `tests/` | Testes com fontes simuladas, isolamento entre contas e leitura dos sites |
| `prompts/`, `dashboard/` | O agente agendado que deu origem ao projeto |

## A origem: um agente que rodou de verdade

Antes do site, o Job Hunter foi um agente de IA agendado no Claude que fez a minha própria busca de emprego por quase um mês: buscava, verificava, pontuava, se candidatava dentro de um limite diário e lia o e-mail para registrar respostas.

## Resultados reais (22/11 a 17/12/2026)

| | |
|---|---|
| Rodadas | 19 |
| Resultados triados | cerca de 23.500 |
| Vagas verificadas em URL real | cerca de 740 |
| Vagas únicas no ranking | cerca de 330 |
| Candidaturas | 53, sendo 10 em processo seletivo (cerca de 19%) |

Mais em [docs/metricas.md](docs/metricas.md).

## Como usar o agente

> **Faça o seu.** O prompt em [`prompts/prompt_maquina_candidaturas.md`](prompts/prompt_maquina_candidaturas.md) é o agente que fazia a minha busca de vagas todo dia, como tarefa agendada dentro do próprio Claude. Ele está sem os meus dados: troque os campos entre chaves pelos seus, ajuste os cargos, os filtros e as regras ao seu perfil, e adapte à sua realidade. O melhor caçador de vagas é o que conhece a sua história.

1. Copie `config.example.env` para `.env` e preencha (planilha, pasta do Drive, currículos, cidade).
2. Gere o seu prompt: `python prompts/preencher_prompt.py .env prompts/prompt_maquina_candidaturas.md > meu_prompt.md`.
3. Crie uma tarefa agendada no Claude com os conectores Gmail, Google Sheets, Google Drive e Indeed, e cole o prompt.
4. Para LinkedIn e Gupy, entre uma vez nas duas plataformas no navegador do app Claude. O agente nunca digita senha.

## Próximos passos

- Busca automática diária, com aviso por e-mail das vagas acima de 80%.
- Candidatura por e-mail com o currículo certo, quando o anúncio pede e-mail.
- Leitura do Gmail (com autorização da pessoa) para marcar respostas e entrevistas no quadro.

## Decisões e limites

- A IA nunca escreve sobre a pessoa algo que não esteja no currículo.
- As notas têm pesos fixos em código, para serem auditáveis e comparáveis.
- O LinkedIn é lido só pelas páginas públicas, em baixo volume. O app não entra na conta de ninguém nem se candidata sozinho no LinkedIn, que proíbe automação nos termos de uso.

Mais em [docs/decisoes_e_limites.md](docs/decisoes_e_limites.md) e a evolução em [docs/historico_de_versoes.md](docs/historico_de_versoes.md).

## Identidade visual

Site, relatório e gráficos seguem a identidade "Espresso Editorial": fundo Espresso #302A24, cards Grafite #3A332C, blocos claros em Névoa #E4E4DE com canto orgânico, Rosé #E08A76 como assinatura (botões e destaques), Lavanda #8F86D6 como série principal e Areia #E2CFA2 como apoio. Títulos em Archivo Black, em caixa-alta e vazados nas seções; texto em Montserrat. O modo diurno inverte a base (Névoa no fundo, blocos em Espresso). Arquivos em [docs/identidade/](docs/identidade/).

## Autora

Desenvolvido por **[1sJESz](https://github.com/1sJESz)** (Jesica Sousa), analista de qualidade e dados. [LinkedIn](https://www.linkedin.com/in/jesica-sousa/)

Licença MIT.
