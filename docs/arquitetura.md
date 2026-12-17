# Arquitetura

```mermaid
flowchart LR
  A[Tarefa agendada diária] --> B[Controle: janela desde a última rodada concluída]
  B --> C[Busca em paralelo: Indeed, LinkedIn vagas e posts, Gupy, sites de vagas, X]
  C --> D[Verificação em URL real e antifraude]
  D --> E[Chave de duplicidade]
  E --> F[Notas em código: índice 0-100 e chance 1-5]
  F --> G{Prioridade = índice x chance}
  G -->|e-mail pedido no anúncio| H[Envio com CV certo e frases-prova]
  G -->|LinkedIn / Gupy| I[Candidatura no navegador, com limite diário]
  G -->|exige conta, CAPTCHA, teste| J[Lista 'não funciona' com texto pronto]
  G -->|acima do limite| K[Fila para o dia seguinte]
  H & I & J & K --> L[Planilha de candidaturas]
  L --> M[Painel, relatório HTML e e-mail diário]
  M --> N[Varredura do Gmail: respostas, etapas, negativas]
  N --> L
  N --> B
```

## Peças

| Peça | Papel |
|---|---|
| Prompt (`prompts/`) | Regras de negócio, fontes, metas mínimas, limites e formato de entrega |
| Agente (Claude, tarefa agendada) | Executa a rodada, usa subagentes em paralelo para buscar |
| Conectores | Indeed, Gmail, Google Sheets, Google Drive |
| Navegador integrado | LinkedIn e Gupy com a sessão da própria candidata (o agente nunca digita senha) |
| `scoring/` | Notas determinísticas e auditáveis, com testes |
| Planilha | Fonte da verdade das candidaturas, aba Controle (estado) e aba Fila |
| Memória em Markdown | Vagas já vistas, mapa de perfil, radar, histórico |
| Painel e relatório HTML | Visão do dia e evolução por rodada |

## Recuperação de falhas

A aba Controle guarda a data da última rodada concluída. A janela de busca começa nessa data (menos 12 horas de folga), então uma rodada que falhou (computador desligado, limite de API) é coberta pela seguinte. A data só é gravada no fim, depois que planilha, painel, memória e e-mail foram atualizados.
