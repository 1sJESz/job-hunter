# Histórico de versões do prompt

Cada mudança no prompt nasceu de um problema observado numa rodada real (ciclo PDCA: planejar, rodar, conferir o relatório, ajustar).

| Versão | Data | O que mudou | Problema que resolveu |
|---|---|---|---|
| rev. 1 | 22/11/2026 | Busca diária com índice de match provisório e relatório no chat | Busca manual tomava horas e as vagas boas se perdiam entre dezenas de sites |
| rev. 2 | 22/11/2026 | Separação nacional x internacional; só remoto ou vagas na cidade da candidata; pesquisa web além dos conectores; e-mail diário com cartão de gráficos | Vagas presenciais em outras cidades poluíam o ranking; o relatório só existia no chat |
| rev. 3 | 25/11/2026 | Novas direções (dados júnior, coordenação de qualidade, customer success); metas mínimas de pesquisa (400 resultados, 30 vagas verificadas); subagentes em paralelo; relatório HTML autocontido; painel fixo | Pesquisa rasa trazia sempre as mesmas 10 vagas; faltava visão consolidada |
| rev. 4 | 17/12/2026 | O agente passa a se candidatar (e-mail, LinkedIn, Gupy) com limite diário; recuperação de rodada que falhou; mapeamento único do perfil com "frases-prova"; busca em posts do LinkedIn e do X; chave de duplicidade; nota de 1 a 5 de chance de ser a única candidata; cursos gratuitos; varredura do Gmail | O gargalo deixou de ser achar vagas e virou candidatar-se a tempo; rodadas que falhavam deixavam buracos |
| rev. 5 | 17/12/2026 | Uma tarefa única, diária, no horário em que o computador está ligado | Duas tarefas (nuvem e computador) eram difíceis de manter em sincronia |
| rev. 6 | 17/12/2026 | Identidade visual "Espresso Editorial" em todos os materiais | Painel, relatório e e-mail tinham estilos diferentes entre si e do portfólio |
| app 1.1 | 17/12/2026 | Aplicativo web: currículo no perfil e análise automática currículo x vaga por IA, com pontos fortes, fracos e notas preenchidas | Notas manuais eram lentas e subjetivas |
| app 1.2–1.3 | 17/12/2026 | Postgres, limite diário de IA, publicação no Render; provedores de IA gratuitos (Gemini, Groq, OpenRouter) | Dados sumiam a cada reinício; a IA paga era uma barreira |
| app 2.0 | 17/12/2026 | O app passa a **caçar vagas**: a IA monta o perfil a partir do currículo, a busca consulta Gupy, LinkedIn, Remotive e Jobicy (e Adzuna e Jooble com chave), tira duplicadas, filtra por modelo e cidade e a IA resume e compara cada vaga; site novo com página inicial, mensagem de candidatura por IA e exportação para Excel | A versão anterior só guardava vagas coladas à mão: era um organizador, não um buscador |
| app 2.1 | 17/12/2026 | Identidade Espresso aplicada à risca (títulos em caixa-alta e vazados, botões Rosé em pílula, blocos Névoa com canto orgânico); modo noturno e diurno; site e IA em português e inglês | A 2.0 fugia da paleta e das fontes do guia de identidade |
| app 2.2 | 17/12/2026 | Uso sem conta (apagado após 7 dias sem uso), login com Google e LinkedIn, currículo anonimizado antes da IA, baixar e apagar dados, travas de login, expiração de sessão e cabeçalhos de segurança | Pedir cadastro afastava quem só queria testar, e o currículo ia inteiro para a IA grátis |
