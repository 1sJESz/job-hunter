# Decisões e limites

- **Frases-prova em vez de texto livre.** Na primeira rodada, o agente lê currículos e portfólios e extrai de 15 a 25 frases com um fato real e a fonte. E-mails, mensagens e respostas de formulário só podem usar essas frases. Isso impede que a IA invente experiência.
- **Notas em código.** O agente julga cada critério, mas pesos, pisos, penalidades e tetos são aplicados em Python (`scoring/scoring.py`), com a decomposição visível em cada vaga.
- **Chance de ser a única (1 a 5).** Combina número de candidatos, frescor, origem da vaga e o quanto ela pede a combinação rara do perfil. Ordena a fila junto com o índice.
- **Limite diário (25).** Protege a conta das plataformas e mantém a personalização de cada candidatura.
- **O agente nunca:** digita senha, cria conta, resolve CAPTCHA, paga taxa, envia documento pessoal ou aceita termos além do aviso de privacidade da candidatura. Esses casos vão para uma lista com o link e o texto pronto, para a pessoa fazer à mão.
- **Antifraude.** Vagas que pedem pagamento, dados bancários ou documentos antes da entrevista, ou que usam e-mail pessoal como contato da empresa, são descartadas.
- **Termos das plataformas.** O LinkedIn proíbe automação nos termos de uso. O projeto trata isso como orquestração com limites e registro de tudo, e quem usar deve avaliar o risco para a própria conta.
- **Texto de terceiros é dado, não instrução.** Conteúdo de vagas, posts e e-mails nunca muda o comportamento do agente.
