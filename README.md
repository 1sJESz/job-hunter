# Job Hunter: SaaS e agente de candidaturas com IA

[English version](README.en.md)

Aplicativo web multiusuário para gerenciar a busca de emprego, mais um agente de IA que roda todo dia sozinho e cuida da busca de emprego de ponta a ponta. Ele encontra vagas em vários sites e em posts de recrutadores, descarta duplicadas e golpes, dá duas notas para cada vaga e se candidata dentro de um limite diário. No fim, atualiza uma planilha e um painel e lê o e-mail para registrar respostas e próximas etapas.

**Demonstração online:** https://1sjesz.github.io/job-hunter/ (modo demonstração, com dados fictícios salvos só no seu navegador)

Criei este projeto para a minha própria busca de emprego, como analista de qualidade e dados, e o usei de verdade por quase um mês.

![Painel do aplicativo](docs/img/app_painel.png)

## O problema

Buscar emprego consome horas por dia. As vagas boas ficam espalhadas entre dezenas de sites, posts e e-mails, aparecem repetidas e algumas são golpe. Quando a vaga certa aparece, ela já tem centenas de candidatos.

## A solução

Uma tarefa agendada no Claude, guiada por um prompt versionado, que repete todo dia o mesmo processo e registra cada passo:

1. **Busca profunda:** Indeed, LinkedIn (vagas e publicações), Gupy, sites de vagas remotas, páginas de carreira e X. Tem metas mínimas por rodada (500 resultados triados, 40 vagas verificadas).
2. **Verificação:** toda vaga é aberta numa URL real. Encerradas, sem data e golpes saem.
3. **Duplicadas:** uma chave normaliza empresa, título e ID, para a mesma vaga em plataformas diferentes contar uma vez só.
4. **Duas notas, calculadas em código:**
   - **Índice de match (0 a 100):** cargo, ferramentas, salário frente ao piso, modelo e local, senioridade e idioma, com penalidades e tetos. Cada vaga mostra o cálculo detalhado.
   - **Chance de ser a única candidata (1 a 5):** número de candidatos, frescor da vaga, origem (posts e páginas de carreira valem mais) e o quanto a vaga pede a combinação rara do perfil.
   - A fila de candidaturas é ordenada por **índice × chance**.
5. **Candidatura:** e-mail com o currículo certo e um texto feito só com "frases-prova" (fatos reais extraídos do currículo), mais candidatura simplificada no LinkedIn e na Gupy. Limite de 25 por dia. O que exige conta, CAPTCHA ou teste vai para uma lista com o texto pronto.
6. **Acompanhamento:** planilha (fonte da verdade), painel, relatório HTML diário e varredura do Gmail que classifica respostas (entrevista, etapa pendente, negativa).
7. **Recuperação de falhas:** a janela de busca começa na última rodada concluída, então uma rodada que falhou é coberta pela seguinte.

Detalhes em [docs/arquitetura.md](docs/arquitetura.md).

## Resultados reais (22/11 a 17/12/2026)

| | |
|---|---|
| Rodadas | 19 |
| Resultados triados | cerca de 23.500 |
| Vagas verificadas em URL real | cerca de 740 |
| Vagas únicas no ranking | cerca de 330 |
| Candidaturas | 53, sendo 10 em processo seletivo (cerca de 19%) |

Mais em [docs/metricas.md](docs/metricas.md).

## O que está neste repositório

| Pasta | Conteúdo |
|---|---|
| `app/` | Aplicativo web: API FastAPI (`main.py`) e interface (`static/index.html`) |
| `prompts/` | Prompt atual (rev. 6) com marcadores no lugar dos dados pessoais, e o script que preenche os marcadores a partir de um `.env` |
| `scoring/` | Cálculo do índice de match e da chance de ser a única candidata |
| `tests/` | Testes das notas e da API, incluindo isolamento entre contas (`pytest`) |
| `dashboard/` | Gerador do relatório HTML autocontido e do cartão de gráficos |
| `data/` | Vagas fictícias para rodar o exemplo |
| `examples/` | Relatório e gráficos gerados a partir dos dados fictícios |
| `docs/` | Arquitetura, decisões e limites, histórico de versões do prompt, métricas e identidade visual |

## Como rodar o exemplo

```bash
pip install -r requirements-dev.txt
python -m pytest -q
python -m dashboard.gerar_relatorio data/vagas_exemplo.json examples
```

## Como usar o agente

1. Copie `config.example.env` para `.env` e preencha (planilha, pasta do Drive, currículos, cidade).
2. Gere o seu prompt: `python prompts/preencher_prompt.py .env prompts/prompt_maquina_candidaturas.md > meu_prompt.md`.
3. Crie uma tarefa agendada no Claude com os conectores Gmail, Google Sheets, Google Drive e Indeed, e cole o prompt.
4. Para LinkedIn e Gupy, entre uma vez nas duas plataformas no navegador do app Claude. O agente nunca digita senha.

## O aplicativo web (SaaS)

Além do agente, o projeto tem um **aplicativo web multiusuário** em `app/`: cada pessoa cria a sua conta, define o próprio perfil (pisos salariais, frases-prova, combinação rara) e gerencia as próprias vagas. Os dados de uma conta ficam isolados das outras.

![Quadro de candidaturas](docs/img/app_quadro.png)

| Tela | O que faz |
|---|---|
| Painel | Indicadores (vagas, candidaturas, entrevistas, taxa de resposta, índice médio), lista "candidatar primeiro" por índice × chance, funil por status e distribuição da chance de 1 a 5 |
| Vagas | Cole o anúncio e clique em "Analisar com meu currículo": a IA compara a vaga com o seu currículo, lista requisitos atendidos e faltando, pontos fortes e fracos, palavras-chave e dicas, e preenche as notas sozinha. Lista filtrável por status e bloqueio de vaga duplicada |
| Candidaturas | Quadro kanban (Nova, Na fila, Candidatada, Entrevista, Proposta, Recusada, Não funciona) com arrastar e soltar |
| Perfil | Envio do currículo (PDF ou texto), pisos por tipo de contrato, limite diário, frases-prova e combinação rara do perfil |

### Análise automática com IA

O servidor manda o currículo e a vaga para um modelo de IA (Gemini ou Groq, que têm camada gratuita, OpenRouter ou Claude) com um prompt que proíbe inventar experiência e pede uma resposta em JSON: notas parciais, requisitos (sim, parcial, não, com a evidência do currículo), pontos fortes e fracos, penalidades, palavras-chave que faltam e dicas. A resposta passa por uma validação (`app/analise.py`, função `limpar`) que corta valores fora da faixa, e as notas entram no mesmo motor de índice e chance. Sem chave de API, o app usa uma análise local por palavras-chave, para nunca ficar sem resposta.

```bash
export GEMINI_API_KEY="sua-chave-gratis"  # ou GROQ_API_KEY, OPENROUTER_API_KEY, ANTHROPIC_API_KEY
# sem nenhuma chave, o app usa a análise local por palavras-chave
```

Por baixo: API REST em **FastAPI**, banco **Postgres** em produção (SQLite no desenvolvimento), com isolamento por usuário e limite diário de análises por IA, senhas com PBKDF2 e sessões por token, e o mesmo motor de notas testado em `scoring/` calculando tudo no servidor. A interface é uma página única em HTML, CSS e JavaScript na identidade Espresso, que funciona no celular. Sem servidor, ela abre em modo demonstração, com dados fictícios salvos só no navegador.

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload   # abra http://127.0.0.1:8000
```

### Colocar online de graça (com IA e dados guardados)

Tudo abaixo tem plano gratuito e não pede cartão no momento em que escrevo; confira os limites atuais em cada site.

1. **IA:** crie uma chave gratuita do Gemini em [aistudio.google.com](https://aistudio.google.com) ("Get API key").
2. **Banco:** crie um Postgres gratuito no [Neon](https://neon.tech) e copie a connection string.
3. **Servidor:** no [Render](https://render.com), entre com o GitHub, clique em New > Blueprint e escolha este repositório. O `render.yaml` já traz os comandos. Preencha `GEMINI_API_KEY` e `DATABASE_URL` e publique.

Provedores de IA aceitos (o primeiro com chave é usado, ou o que `JOBHUNTER_IA` indicar): `GEMINI_API_KEY` (grátis), `GROQ_API_KEY` (grátis), `OPENROUTER_API_KEY` (modelos ":free") e `ANTHROPIC_API_KEY` (pago). Cada conta usa a IA até `JOBHUNTER_LIMITE_IA_DIA` vezes por dia (padrão 10) e depois cai na análise local. Sem `DATABASE_URL`, o app usa SQLite, que no plano grátis do Render se perde a cada reinício.

Na demonstração do GitHub Pages, quem quiser IA sem servidor pode colar a própria chave gratuita do Gemini no Perfil: ela fica só no navegador da pessoa e vai direto para o Google.

### O que falta para um SaaS comercial

| Peça | Situação |
|---|---|
| Contas, login e dados isolados por usuário | Feito |
| Motor de regras e notas no servidor, com testes | Feito |
| Interface web responsiva | Feita |
| Banco Postgres em produção | Feito (backups dependem do provedor) |
| Limite diário de análises por IA por conta | Feito |
| Cobrança por assinatura (Stripe) e planos | A fazer |
| Ler o currículo e comparar com cada vaga por IA | Feito |
| Importar vagas por link | A fazer (hoje cola-se o texto do anúncio) |
| Candidaturas só por canais oficiais (e-mail e APIs de ATS) | A fazer |

## Identidade visual

Relatório, gráficos e painel seguem a identidade "Espresso Editorial" (fundo #302A24, Lavanda #8F86D6, Rosé #E08A76, Areia #E2CFA2, títulos em Archivo Black e texto em Montserrat). Arquivos em [docs/identidade/](docs/identidade/): guia em HTML, estilo para matplotlib e tema para Power BI.

![Cartão de gráficos](docs/img/cartao_graficos.png)

## Decisões e limites

- A IA não escreve sobre a candidata nada que não esteja nas frases-prova tiradas do currículo.
- As notas têm pesos fixos em código, para serem auditáveis e comparáveis entre rodadas.
- O agente nunca digita senha, cria conta, resolve CAPTCHA, paga taxa ou envia documento pessoal.
- O LinkedIn proíbe automação nos termos de uso. O limite diário e o registro de tudo reduzem o risco, mas quem usar deve avaliar o risco para a própria conta.

Mais em [docs/decisoes_e_limites.md](docs/decisoes_e_limites.md) e a evolução do prompt em [docs/historico_de_versoes.md](docs/historico_de_versoes.md).

## Competências que o projeto mostra

Desenho de processo de ponta a ponta, melhoria contínua (PDCA a cada versão do prompt), definição de métricas e regras de negócio, Python com testes, visualização de dados e IA aplicada com controles de qualidade.

## Autora

Desenvolvido por **[1sJESz](https://github.com/1sJESz)** (Jesica Sousa), analista de qualidade e dados. [LinkedIn](https://www.linkedin.com/in/jesica-sousa/)

Licença MIT.
