# Arquitetura do aplicativo (v2.0)

```mermaid
flowchart LR
  CV[Currículo em PDF] --> P[IA monta o perfil: resumo, cargos-alvo, combinação rara]
  P --> B[Busca em paralelo]
  B --> G[Gupy]
  B --> L[LinkedIn, páginas públicas]
  B --> R[Remotive e Jobicy, só vagas que aceitam o Brasil]
  B --> X[Adzuna e Jooble, com chave grátis]
  G & L & R & X --> D[Junta, tira duplicadas e o que já foi visto, filtra modelo e cidade]
  D --> T[Triagem rápida por palavras-chave]
  T --> IA[IA em lotes de 5: resumo, fortes, fracos, requisitos, contrato, salário]
  IA --> S[scoring/scoring.py: índice 0-100 e chance 1-5]
  S --> BD[(Postgres ou SQLite)]
  BD --> UI[Site: vagas, quadro de candidaturas, painel, Excel]
```

| Arquivo | Papel |
|---|---|
| `app/fontes.py` | Uma função por site de vagas, todas devolvendo o mesmo formato |
| `app/busca.py` | Orquestra a busca em segundo plano e grava o progresso, que a tela acompanha |
| `app/analise.py` | Prompts e provedores de IA, com análise local por palavras-chave quando não há IA |
| `scoring/scoring.py` | Pesos fixos e auditáveis do índice e da chance |
| `app/main.py` | API, contas, exportação para Excel e páginas |
| `app/static/` | Página inicial e aplicativo (HTML, CSS e JavaScript, sem framework) |

Controles:
- A IA só usa fatos do currículo; a resposta passa por `limpar()`, que corta valores fora da faixa.
- Cada conta tem um limite diário de chamadas de IA; acima dele, a análise local assume, sem custo.
- O LinkedIn é consultado só pelas páginas públicas, sem login, em sequência e com pausas.
- Remotive e Jobicy ficam em cache por 3 horas, como os próprios sites pedem.
