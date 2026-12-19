<picture>
  <source media="(prefers-color-scheme: light)" srcset="docs/img/banner_job_hunter_en_light.png">
  <img alt="Job Hunter: upload your résumé, the AI hunts the jobs" src="docs/img/banner_job_hunter_en_dark.png" width="100%">
</picture>

<p align="center">
  <a href="https://job-hunter-s16e.onrender.com"><img alt="Live app" src="https://img.shields.io/badge/live%20app-job--hunter-E08A76?style=for-the-badge&labelColor=302A24"></a>
  <img alt="Python" src="https://img.shields.io/badge/Python-3.12-8F86D6?style=for-the-badge&logo=python&logoColor=E4E4DE&labelColor=302A24">
  <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-API-8F86D6?style=for-the-badge&logo=fastapi&logoColor=E4E4DE&labelColor=302A24">
  <img alt="PostgreSQL" src="https://img.shields.io/badge/PostgreSQL-Neon-8F86D6?style=for-the-badge&logo=postgresql&logoColor=E4E4DE&labelColor=302A24">
  <img alt="Gemini" src="https://img.shields.io/badge/AI-Gemini-E2CFA2?style=for-the-badge&logo=googlegemini&logoColor=302A24&labelColor=302A24">
  <img alt="Tests" src="https://img.shields.io/badge/tests-42%20passing-E2CFA2?style=for-the-badge&labelColor=302A24">
  <img alt="MIT" src="https://img.shields.io/badge/license-MIT-E4E4DE?style=for-the-badge&labelColor=302A24">
</p>

<p align="center">
  <a href="https://job-hunter-s16e.onrender.com"><b>Open the app</b></a> ·
  <a href="#how-it-works">How it works</a> ·
  <a href="#ats-check">ATS check</a> ·
  <a href="#sources">Sources</a> ·
  <a href="#build-your-own-agent">Agent prompt</a> ·
  <a href="README.pt-BR.md">Português</a>
</p>

**You upload your résumé. The AI hunts the jobs.** Job Hunter reads the résumé, builds a professional profile, searches real openings on LinkedIn, Indeed, Gupy, Google Jobs and company career pages, and explains, job by job, where the candidate is strong, what is missing and how likely they are to stand out. It also checks whether the résumé gets through applicant tracking systems (ATS) and rewrites it in English or Spanish.

> Live at **[job-hunter-s16e.onrender.com](https://job-hunter-s16e.onrender.com)**. No sign-up needed; guest data is deleted after 24 hours. On the free plan, the first visit after some idle time takes about a minute.

![Jobs found, with the match index and the AI analysis](docs/img/en_jobs.png)

## How it works

1. **Upload a PDF résumé.** The AI reads experience, tools, languages and results and builds the profile: summary, seniority, target roles (the terms the search types into job sites), skills and the "rare skill mix" few people have. Everything is editable.
2. **Click Search jobs.** Pick the posting date, work model and whether to include international remote jobs. The search queries several sources at once and shows the progress of each.
3. **Get jobs already analysed.** For each one: a two-sentence summary, strengths and gaps, requirements met or not with the evidence from the résumé, keywords for the résumé, a 0-100 match index with the math shown and a 1-5 stand-out chance.
4. **Decide and track.** Save the job, generate a cover message with AI, move it on the board (saved, applied, interview, offer, closed) and export everything to Excel.

| Job detail: requirements and how the match was calculated | Cover message built only from real facts |
|---|---|
| ![Detail](docs/img/en_job_detail.png) | ![Cover message](docs/img/en_cover_message.png) |

| Applications board | Dashboard | On mobile |
|---|---|---|
| ![Board](docs/img/en_board.png) | ![Dashboard](docs/img/en_dashboard.png) | ![Mobile](docs/img/en_mobile.png) |

**Scam alerts:** the AI and an automatic check flag ads that ask for a fee, a wire transfer or contact only through WhatsApp, and push them to the end of the list.

![Scam alert](docs/img/en_scam.png)

<sub>Screenshots use an example résumé and fictional companies.</sub>

**Dark and light mode, in English and Portuguese.** The app follows the device theme and language and remembers the choice. Every key term (match index, stand-out chance, ATS, rare skill mix) has a **?** button that explains it.

## ATS check

Before applying, upload the PDF and see the résumé the way screening systems read it:

- **A 0-100 score per platform:** Gupy, Indeed, InfoJobs, LinkedIn and Workday · Greenhouse · Lever (companies abroad), each with its own tips.
- **Checklist:** readable text, contact details, standard section headings, dates, length, results with numbers, action verbs, icons that break parsers, each with a fix.
- **Missing keywords** compared with a pasted job ad.
- **With AI:** what the ATS understood (title, years, jobs, skills), the recruiter's first impression, the 5 most important fixes and bullet rewrites.
- **Adapt the résumé** to English, Spanish or Portuguese in one click, following that market's conventions and ATS-ready, without inventing anything. Download it as PDF or as a Word file.

The file is read and discarded, never stored. Code in `app/ats.py`.

| Score per platform | Fixes and rewrites | Résumé adapted to Spanish |
|---|---|---|
| ![ATS](docs/img/en_ats.png) | ![Rewrites](docs/img/en_ats_rewrites.png) | ![Adapted](docs/img/en_adapt.png) |

## Sources

| Source | What it brings | Key needed? |
|---|---|---|
| LinkedIn | Main source: public job pages with the number of applicants (no login) | No |
| Indeed (via Apify) | The largest job site: an Apify actor collects the jobs (about US$ 0.10 per thousand; the free plan gives US$ 5 a month) | Yes, `APIFY_TOKEN` |
| Gupy | Brazilian companies, with the full description | No |
| Career pages (Greenhouse, Ashby, Lever) | Companies hiring in Brazil or remote for Latin America (configurable list) | No |
| Remotive and Jobicy | International remote jobs; only those open to people in Brazil | No |
| Google Jobs (via SerpAPI) | Google's job board, which gathers Indeed, InfoJobs, Catho and others | Yes, free monthly plan |
| Adzuna and Jooble | Aggregators with Brazilian jobs | Yes, free |

LinkedIn and Gupy have no official public API for candidates: the app reads public pages at low volume, without logging in. A commercial version can switch them off with `JOBHUNTER_FONTES_NAO_OFICIAIS=0`. The search merges everything, removes duplicates and jobs already seen, and filters by work model and city.

## Free AI

The server uses the first provider it finds configured:

| Provider | Cost | Variable |
|---|---|---|
| Google Gemini | Free, no card (aistudio.google.com) | `GEMINI_API_KEY` |
| Groq | Free, no card | `GROQ_API_KEY` |
| OpenRouter | `:free` models | `OPENROUTER_API_KEY` |
| Anthropic | Paid | `ANTHROPIC_API_KEY` |

- **Controlled spending:** jobs go to the AI in batches of 5 and each account has a daily limit. If the Gemini quota runs out, the server switches to the backup model.
- **Works without AI:** keyword analysis answers in the same format, and the screen says which analysis was used.
- **Scores in code:** the AI gives partial scores and the final index always comes from `scoring/scoring.py`, with fixed, auditable weights.
- **Privacy:** on Gemini's free tier, Google may use the content sent to improve its products, so the app strips email, phone, ID numbers, postcodes and links from the résumé before storing or sending it.

## Accounts, privacy and security

- **No sign-up:** guest data is tied to the browser and deleted 24 hours after the last use; an account can be created at any time, keeping the profile and jobs.
- **Sign in with Google and LinkedIn** (OAuth 2.0 / OpenID Connect), plus email and password.
- **Data control:** download everything as JSON, delete only the résumé or the whole account.
- **Protections:** PBKDF2 passwords with salt, login lockout after 5 wrong attempts, 30-day sessions, guest rate limits, security headers (CSP, HSTS, X-Frame-Options) and tested account isolation.
- Privacy notice at `/privacidade` and terms of use at `/termos`.

## Deploy for free

1. **AI:** at aistudio.google.com, click *Get API key*.
2. **Database:** at neon.tech, create a project and copy the connection string (`postgresql://...`).
3. **Server:** at render.com, sign in with GitHub, choose *New › Blueprint* and this repository. Paste the key into `GEMINI_API_KEY` and the connection string into `DATABASE_URL`.

## Run locally

```bash
pip install -r requirements-dev.txt
python -m pytest -q            # scoring, sources, API and ATS tests
uvicorn app.main:app --reload  # open http://127.0.0.1:8000
```

Without `DATABASE_URL`, the app uses SQLite. Without an AI key, it uses keyword analysis.

## Under the hood

FastAPI, Postgres or SQLite, framework-free HTML, CSS and JavaScript, `pypdf` for résumés and `openpyxl` for Excel. The maintenance guide [docs/COMO_MEXER.md](docs/COMO_MEXER.md) (Portuguese) shows where everything lives.

| Folder | Content |
|---|---|
| `app/fontes.py` | Job site connectors |
| `app/busca.py` | Background search with live progress |
| `app/analise.py` | Prompts, AI providers and local analysis |
| `app/ats.py` | ATS check and résumé adaptation |
| `app/main.py` | API, accounts and Excel export |
| `app/static/` | Landing page and app |
| `scoring/` | Match index and stand-out chance |
| `tests/` | Tests with simulated sources and account isolation |
| `prompts/` | The scheduled agent that started the project |

## Where it started: an agent that really ran

Before the app, Job Hunter was a scheduled AI agent in Claude that ran my own job search for almost a month: it searched, verified, scored, applied within a daily limit and read my email to log replies.

| Real results (Nov 22 to Dec 17, 2026) | |
|---|---|
| Runs | 19 |
| Results screened | about 23,500 |
| Jobs verified on a real URL | about 740 |
| Unique jobs ranked | about 330 |
| Applications | 53, with 10 moving forward (about 19%) |

## Build your own agent

> **Make it yours.** The prompt in [`prompts/prompt_maquina_candidaturas.md`](prompts/prompt_maquina_candidaturas.md) is the agent that ran my daily job search as a scheduled task inside Claude. My data is removed: replace the fields in braces with yours and adjust roles, filters and rules to your profile. The best job hunter is the one that knows your story.

1. Copy `config.example.env` to `.env` and fill it in.
2. Generate your prompt: `python prompts/preencher_prompt.py .env prompts/prompt_maquina_candidaturas.md > my_prompt.md`.
3. Create a scheduled task in Claude with the Gmail, Google Sheets, Google Drive and Indeed connectors and paste the prompt.

## Decisions and limits

- The AI never writes anything about the person that is not in the résumé.
- Scores use fixed weights in code, so they are auditable and comparable.
- LinkedIn is read only through public pages at low volume; the app never logs into anyone's account or applies on LinkedIn by itself.

History of every version in [docs/historico_de_versoes.md](docs/historico_de_versoes.md).

## Visual identity

"Espresso Editorial": Espresso #302A24 background, Graphite #3A332C cards, Mist #E4E4DE light blocks with an organic corner, Rosé #E08A76 as the signature, Lavender #8F86D6 for the main series and Sand #E2CFA2 as support. Titles in Archivo Black, body in Montserrat. Files in [docs/identidade/](docs/identidade/).

## Author

<img src="docs/img/logo.png" alt="Job Hunter logo: Jesica with magnifying-glass glasses" width="72" align="left">

Built by **[1sJESz](https://github.com/1sJESz)** (Jesica Sousa), quality and data analyst. [LinkedIn](https://www.linkedin.com/in/1sjesz/)

MIT License.
