# Job Hunter: a SaaS and AI job application agent

[Versão em português](README.md)

An AI agent that runs every day on its own and handles the job search end to end. It finds openings across job boards and recruiter posts, drops duplicates and scams, gives each job two scores and applies within a daily limit. At the end it updates a spreadsheet and a dashboard, and reads the inbox to log replies and next steps.

**Live demo:** https://1sjesz.github.io/job-hunter/ (demo mode, fictitious data stored only in your browser)

I built it for my own job search, as a quality and data analyst, and used it for real for almost a month.

![App dashboard](docs/img/app_painel.png)

## How it works

1. **Deep search:** Indeed, LinkedIn (jobs and posts), Gupy, remote job boards, career pages and X, with minimum targets per run (500 results screened, 40 jobs verified).
2. **Verification:** every job is opened at a real URL. Closed, undated and scam postings are dropped.
3. **Duplicates:** a normalized key (company, title, job ID) makes the same job on different platforms count once.
4. **Two scores, computed in code:**
   - **Match index (0 to 100):** role, tools, pay against the floor, work model and location, seniority and language, with penalties and caps. Each job shows the full breakdown.
   - **Chance of being the only candidate (1 to 5):** number of applicants, freshness, source (posts and career pages score higher) and how much the job asks for the profile's rare skill mix.
   - The application queue is sorted by **index × chance**.
5. **Applying:** e-mail with the right resume and a message built only from "proof phrases" (real facts extracted from the resume), plus Easy Apply on LinkedIn and Gupy. Limit of 25 per day. Anything that needs an account, a CAPTCHA or a test goes to a list with the text ready.
6. **Tracking:** spreadsheet (single source of truth), dashboard, daily HTML report and an inbox sweep that classifies replies (interview, pending step, rejection).
7. **Failure recovery:** the search window starts at the last completed run, so a failed run is covered by the next one.

## Real results (Nov 22 to Dec 17, 2026)

19 runs · about 23,500 results screened · about 740 jobs verified · about 330 unique jobs ranked · 53 applications, 10 of them in a hiring process (about 19%).

## Run the example

```bash
pip install -r requirements.txt
python -m pytest -q
python -m dashboard.gerar_relatorio data/vagas_exemplo.json examples
```

The prompt (in Portuguese) is in `prompts/`, with placeholders instead of personal data. Fill them from a `.env` with `prompts/preencher_prompt.py`.

## The web app (SaaS)

`app/` is a multi-user web app: each person signs up, sets their own profile (pay floors, proof phrases, rare skill mix) and manages their own jobs, with data isolated per account. Paste a job ad and the app compares it with your resume through Claude (Anthropic API): requirements met and missing with evidence, strengths, weaknesses, keywords and tips, and it fills in the scores automatically (local keyword analysis when no API key is set). Screens: dashboard (KPIs, "apply first" list by index × chance, funnel, chance distribution), jobs (filters, live score preview, duplicate blocking), a drag-and-drop kanban of applications, and profile. Stack: FastAPI REST API, SQLite with per-user isolation, PBKDF2 passwords and token sessions, the tested scoring engine running server-side, and a responsive single-page UI. Without a server it opens in demo mode with fictitious data.

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Still missing for a commercial SaaS: managed Postgres, Stripe billing, job import by link, resume parsing, and applications only through official channels.

## Visual identity

Reports, charts and dashboard follow the "Espresso Editorial" identity (background #302A24, lavender #8F86D6, rose #E08A76, sand #E2CFA2, Archivo Black and Montserrat). Files in `docs/identidade/`.

## Guardrails

The agent never writes anything about the candidate that isn't in the proof phrases, never types passwords, creates accounts, solves CAPTCHAs, pays fees or sends ID documents. LinkedIn's terms forbid automation; the daily limit and full logging reduce the risk, but each user should weigh the risk to their own account.

## Author

Developed by **[1sJESz](https://github.com/1sJESz)** (Jesica Sousa), quality and data analyst. [LinkedIn](https://www.linkedin.com/in/jesica-sousa/) · MIT License.
