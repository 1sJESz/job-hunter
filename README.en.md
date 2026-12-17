# Job Hunter

[Versão em português](README.md)

**You upload your résumé. The AI hunts the jobs.** Job Hunter reads the résumé, builds a professional profile, searches real openings on Gupy, LinkedIn and remote-job boards, and explains, job by job, where the candidate is strong, what is missing and how likely they are to stand out.

<!-- LINK_SITE -->

![Home page](docs/img/site_inicio.png)

## How it works

1. **Sign up and upload a PDF résumé.** The AI builds the profile: summary, seniority, target roles (the search terms), skills and a "rare combination" of skills. Everything is editable.
2. **Click Search jobs.** Several sources are queried in parallel, with live progress per source.
3. **Get analysed jobs.** For each one: a two-sentence summary, strengths and gaps, requirements met or not with evidence from the résumé, keywords worth adding, a 0–100 match score with the full breakdown and a 1–5 "stand-out chance".
4. **Decide and track.** Save, generate an AI cover message, move cards on the board and export everything to Excel.

![Jobs found](docs/img/app_vagas.png)

**Dark and light mode, in Portuguese and English.** The site follows the device theme and language and remembers your choice; in English, the AI also writes the profile, analyses and messages in English.

![Light mode in English](docs/img/app_claro_en.png)

## Sources

Gupy and LinkedIn public pages (Brazil), Remotive and Jobicy (remote, filtered to roles open to Brazil), plus Adzuna and Jooble with free keys. Results are merged, de-duplicated, filtered by work model and city, and only the best go to the AI.

## Accounts, privacy and security

Use it without an account (data deleted after 7 days without use), or sign in with Google, LinkedIn or email. Email, phone, CPF, postcode and links are stripped from the résumé before it is saved or sent to the AI. Users can download all their data as JSON, delete the résumé or delete the account. PBKDF2 passwords, login lockout after 5 failures, 30-day sessions, security headers (CSP, HSTS) and tested account isolation. Privacy notice at `/privacidade`.

## Free AI

Google Gemini (free, no card), Groq (free), OpenRouter (`:free` models) or Anthropic (paid). Jobs are sent in batches of 5 with a per-account daily limit; without AI, a keyword analysis answers in the same format. The final score always comes from `scoring/scoring.py`.

## Deploy for free

1. Gemini key at aistudio.google.com. 2. Free Postgres at neon.tech. 3. Render: *New > Blueprint*, pick this repo, set `GEMINI_API_KEY` and `DATABASE_URL`.

## Run locally

```bash
pip install -r requirements-dev.txt
python -m pytest -q
uvicorn app.main:app --reload
```

## Stack

FastAPI, Postgres or SQLite, vanilla HTML/CSS/JS, `pypdf`, `openpyxl`. Architecture in [docs/arquitetura_app.md](docs/arquitetura_app.md). The project started as a scheduled AI agent that ran my own job search for almost a month (see `prompts/`).

## Author

Built by **[1sJESz](https://github.com/1sJESz)** (Jesica Sousa), quality and data analyst. MIT License.
