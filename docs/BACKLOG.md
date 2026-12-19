# Backlog: melhorias do Job Hunter

Lista de melhorias registradas por Jesica Sousa (19/12/2026). Status: **a fazer**, salvo indicação.

| # | Melhoria | Por quê | Como resolver | Esforço |
|---|---|---|---|---|
| 1 | Login com Google e LinkedIn mais simples | Hoje depende de criar credenciais OAuth nos dois serviços, o que é trabalhoso | Criar o cliente OAuth no Google Cloud e o app no LinkedIn Developers (passo a passo em `docs/COMO_MEXER.md`) e colocar as chaves no Render; ou trocar por login com link mágico por e-mail | Médio |
| 2 | Indicador de carregamento em todo o site | O plano grátis do Render dorme e o primeiro acesso demora cerca de 1 minuto; sem aviso, parece travado | Tela de "acordando o servidor" na primeira chamada, spinner nos botões e esqueleto (skeleton) nas listas enquanto carregam | Baixo |
| 3 | ✅ (2.6) Aceitar currículo em DOCX (Word) e Markdown | Muita gente tem o currículo em Word | Ler DOCX com `python-docx` e MD como texto no servidor; aceitar `.docx,.md` nos campos de envio (perfil e Teste ATS) | Baixo |
| 4 | ✅ (2.6) Área de envio fica verde quando o arquivo sobe | Hoje só aparece o nome do arquivo; falta confirmação visual | Estado "carregado" na zona de envio: borda e ícone verdes (ou lavanda da paleta), nome do arquivo e botão para trocar | Baixo |
| 5 | Gerar currículo ATS-friendly em português | Ter a versão em PT no mesmo padrão das versões EN e ES | **Já existe:** botão 🇧🇷 Português em Teste ATS > Adaptar o currículo. Melhorar: deixar o botão mais visível e renomear para "Gerar versão ATS-friendly" | Baixo |
| 6 | Site inteiro em espanhol | Público da América Latina | Acrescentar o terceiro idioma em `preferencias.js` e nos textos `L(pt, en)` | Alto |
| 7 | Palavras-chave com nomes traduzidos em todos os idiomas | Alguns termos ainda saem só em PT ou EN | Completar `TERMOS_EN` e criar `TERMOS_ES` em `app/analise.py` | Baixo |

## Já entregue
- 2.5: Teste ATS por plataforma, dicas "?" explicando os termos.
- 2.5.1: adaptar currículo para inglês, espanhol ou português; foto no crédito.
- 2.6: DOCX/MD/TXT, aviso de PDF só imagem, área verde, comparação com o teste anterior, currículo por voz, download em PDF e Word, logo novo.
