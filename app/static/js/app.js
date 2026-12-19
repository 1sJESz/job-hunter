/* Job Hunter — aplicativo do site (JavaScript puro, sem framework), em português e inglês.

   Como este arquivo está organizado (procure pelos títulos "/* ----"):
   - utilidades ........ toast (avisos), api() (toda chamada ao servidor passa por aqui), datas e ícones
   - autenticação ...... criar conta, entrar, usar sem conta, sair
   - início ............ carrega a pessoa logada (/api/me), desenha avatar e uso da IA, roteia as páginas
   - perfil ............ envio do currículo, dados que a IA leu, preferências, foto, privacidade
   - busca e vagas ..... filtros antes da busca, progresso ao vivo e os cartões das vagas
   - diálogos .......... janelas (mensagem de candidatura, notas, confirmar exclusão)
   - candidaturas ...... quadro com arrastar e soltar e exportação para Excel
   - painel ............ números e gráficos
   Textos: L("português", "english") escolhe o idioma da tela. Cores e fontes ficam em css/estilo.css. */
"use strict";

const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const urlSegura = (u) => (/^https?:\/\//i.test(u || "") ? u : "");
const EN = () => window.JH && JH.lingua === "en";
const L = (pt, en) => (EN() ? en : pt);
const LOC = () => (EN() ? "en-US" : "pt-BR");

const guardar = {
  get(k) { try { return localStorage.getItem(k); } catch { return null; } },
  set(k, v) { try { v == null ? localStorage.removeItem(k) : localStorage.setItem(k, v); } catch { /* sem armazenamento */ } },
};

const S = { token: guardar.get("jh_token"), me: null, perfil: null, vagas: [], busca: null, fontes: [], timer: null, perfilNovo: false,
  filtros: { lista: "todas", fonte: "", minimo: 0, idade: 0, ordem: "prioridade" } };

const STATUS_QUADRO = ["Salva", "Candidatada", "Entrevista", "Proposta", "Encerrada"];
const NOME_STATUS = {
  Salva: ["Salvas", "Saved"], Candidatada: ["Candidatadas", "Applied"], Entrevista: ["Em entrevista", "Interviewing"],
  Proposta: ["Proposta", "Offer"], Encerrada: ["Encerradas", "Closed"], Descartada: ["Remover do quadro", "Remove from board"],
};
const nomeStatus = (s) => L(...(NOME_STATUS[s] || [s, s]));
const MODELOS = { remoto: ["Remoto", "Remote"], hibrido: ["Híbrido", "Hybrid"], presencial: ["Presencial", "On-site"] };
const nomeModelo = (m) => (MODELOS[m] ? L(...MODELOS[m]) : "");
const NIVEIS = { "Estágio": "Internship", "Júnior": "Junior", "Pleno": "Mid-level", "Sênior": "Senior", "Especialista": "Specialist", "Gestão": "Management" };
const FAIXA = { excelente: ["Encaixe excelente", "Excellent fit"], bom: ["Bom encaixe", "Good fit"], parcial: ["Encaixe parcial", "Partial fit"], baixo: ["Encaixe baixo", "Low fit"] };
const ERRO_FONTE = { limite: ["limitou os pedidos agora", "rate-limited right now"], http: ["respondeu com erro", "returned an error"],
  sem_resposta: ["não respondeu", "did not respond"], inesperado: ["resposta inesperada", "unexpected response"] };

/* ---------------- utilidades */
/* ---------------- dicas "?" (passe o mouse ou toque para ver o que o termo significa) */
const GLOSSARIO = {
  match: ["Índice de match: de 0 a 100, mede quanto a vaga combina com o seu currículo (cargo, ferramentas, salário, modelo, senioridade e idioma). A conta aparece aberta em cada vaga.", "Match index: 0 to 100, how well the job fits your résumé (role, tools, salary, work model, seniority and language). The math is shown on every job."],
  chance: ["Chance de destaque: de 1 a 5, o quanto você tende a se destacar entre os candidatos. Sobe com poucos candidatos, vaga recente e quando a vaga pede a sua combinação rara.", "Stand-out chance: 1 to 5, how likely you are to stand out among applicants. It rises with few applicants, fresh posts and when the job asks for your rare skill mix."],
  prioridade: ["Mais vale a pena: ordena pelo índice de match vezes a chance de destaque.", "Most worth it: sorts by match index times stand-out chance."],
  rara: ["Combinação rara: 3 a 5 competências que, juntas, poucas pessoas têm. Vagas que pedem essa combinação são onde você mais se destaca.", "Rare skill mix: 3 to 5 skills few people have together. Jobs asking for this mix are where you stand out most."],
  alvo: ["Cargos-alvo: os termos que a busca digita nos sites de vagas. Inclua versões em inglês para achar vagas de fora.", "Target roles: the terms the search types into job sites. Add English versions to find jobs abroad."],
  ats: ["ATS (Applicant Tracking System): o sistema que as empresas usam para receber e filtrar currículos, como Gupy, Workday e Greenhouse. Ele lê o texto do arquivo e compara com a vaga antes de uma pessoa ver.", "ATS (Applicant Tracking System): the software companies use to receive and filter résumés, like Gupy, Workday and Greenhouse. It reads your file and compares it with the job before a person sees it."],
  resposta: ["Taxa de resposta: das candidaturas enviadas, quantas tiveram retorno (entrevista, proposta ou negativa).", "Response rate: of the applications sent, how many got a reply (interview, offer or rejection)."],
  clt: ["CLT, PJ e contractor: CLT é o emprego com carteira no Brasil; PJ e contractor são contratos como prestador. Para comparar, o app desconta 30% do valor PJ ou contractor.", "CLT, PJ and contractor: CLT is a formal Brazilian employment contract; PJ and contractor are service contracts. To compare, the app takes 30% off PJ or contractor pay."],
  palavras: ["Palavras-chave: as ferramentas e competências escritas no anúncio. O ATS procura essas palavras exatas no currículo.", "Keywords: the tools and skills written in the job ad. The ATS looks for these exact words in your résumé."],
};
function dica(chave) {
  const g = GLOSSARIO[chave];
  if (!g) return "";
  const txt = esc(L(g[0], g[1]));
  return `<span class="dica" tabindex="0" role="button" aria-label="${txt}" data-dica="${txt}">?</span>`;
}

function toast(msg, erro = false) {
  const t = $("#toast");
  t.textContent = msg;
  t.className = erro ? "on erro" : "on";
  clearTimeout(toast._t);
  toast._t = setTimeout(() => (t.className = ""), 4200);
}

/* ---------------- carregando: barra no topo, aviso com tempo estimado e caixas "lendo" com contagem */
// Tempo médio (segundos) de cada chamada; vale para a estimativa mostrada ao usuário.
const ESTIMATIVA = [[/\/api\/ats\/adaptar/, 25], [/\/api\/ats\/exportar/, 4], [/\/api\/ats/, 10], [/\/api\/curriculo/, 20],
  [/\/api\/buscas?/, 6], [/\/carta/, 15], [/\/api\/vagas\/manual/, 15], [/.*/, 3]];
const estimar = (c) => ESTIMATIVA.find(([re]) => re.test(c))[1];
const CARGA = { ativas: 0, inicio: 0, est: 3, timer: null, primeira: true };
function htmlLendo(msg, seg) {
  return `<div class="lendo" data-est="${seg}" data-ini="${Date.now()}"><span class="giro"></span><div class="lendo-txt"><div>${msg}</div>
    <div class="lendo-barra"><i></i></div><small class="lendo-tempo">${L(`cerca de ${seg} s`, `about ${seg} s`)}</small></div></div>`;
}
function atualizarCargas() {
  const agora = Date.now();
  document.querySelectorAll(".lendo[data-est]").forEach((n) => {
    const est = +n.dataset.est, pass = (agora - +n.dataset.ini) / 1000;
    const pct = Math.min(95, (pass / est) * 90);
    const b = n.querySelector(".lendo-barra i"); if (b) b.style.width = pct + "%";
    const tt = n.querySelector(".lendo-tempo");
    if (tt) tt.textContent = pass < est ? L(`faltam cerca de ${Math.ceil(est - pass)} s`, `about ${Math.ceil(est - pass)} s left`)
      : pass < est * 3 ? L("quase lá, a IA está terminando...", "almost there, the AI is finishing...")
      : L("está demorando mais que o normal; o servidor gratuito pode estar acordando (até 1 min)", "taking longer than usual; the free server may be waking up (up to 1 min)");
  });
  const g = $("#carga");
  if (g && CARGA.ativas > 0) {
    const pass = (agora - CARGA.inicio) / 1000;
    g.querySelector("i").style.width = Math.min(92, 10 + (pass / CARGA.est) * 80) + "%";
    const aviso = $("#carga-aviso");
    const temCaixa = [...document.querySelectorAll(".lendo[data-est]")].some((n) => n.offsetParent !== null && !n.closest(".pagina-carregando"));
    if (pass > 0.8 && !temCaixa) {
      aviso.classList.add("on");
      aviso.querySelector("span").textContent = pass > 8 && CARGA.primeira
        ? L("Acordando o servidor gratuito... o primeiro acesso leva até 1 min", "Waking up the free server... the first visit takes up to 1 min")
        : pass < CARGA.est ? L(`Carregando... cerca de ${Math.ceil(CARGA.est - pass)} s`, `Loading... about ${Math.ceil(CARGA.est - pass)} s`)
        : L("Carregando... quase lá", "Loading... almost there");
    } else aviso.classList.remove("on");
  }
}
setInterval(atualizarCargas, 250);
function cargaInicio(caminho) {
  if (CARGA.ativas++ === 0) { CARGA.inicio = Date.now(); CARGA.est = estimar(caminho); const g = $("#carga"); if (g) { g.classList.add("on"); g.querySelector("i").style.width = "10%"; } }
  else CARGA.est = Math.max(CARGA.est, estimar(caminho));
}
function cargaFim() {
  if (--CARGA.ativas > 0) return;
  CARGA.ativas = 0; CARGA.primeira = false;
  const g = $("#carga"); if (g) { g.querySelector("i").style.width = "100%"; setTimeout(() => g.classList.remove("on"), 250); }
  $("#carga-aviso")?.classList.remove("on");
}
// Botão ocupado: desabilita, mostra um giro e devolve uma função para restaurar.
function ocupar(btn) {
  if (!btn) return () => {};
  const html = btn.innerHTML; btn.disabled = true; btn.classList.add("ocupado");
  btn.innerHTML = `<span class="giro giro-p"></span> ${html}`;
  return () => { btn.disabled = false; btn.classList.remove("ocupado"); btn.innerHTML = html; };
}

async function api(caminho, { metodo = "GET", corpo, bruto = false } = {}) {
  let r;
  cargaInicio(caminho);
  try { return await apiReal(caminho, { metodo, corpo, bruto }); } finally { cargaFim(); }
}
async function apiReal(caminho, { metodo, corpo, bruto }) {
  let r;
  try {
    r = await fetch(caminho, {
      method: metodo,
      headers: { "Content-Type": "application/json", "X-Lang": EN() ? "en" : "pt", ...(S.token ? { Authorization: "Bearer " + S.token } : {}) },
      body: corpo ? JSON.stringify(corpo) : undefined,
    });
  } catch {
    throw new Error(L("Não foi possível falar com o servidor. Verifique sua internet e tente de novo.", "Could not reach the server. Check your connection and try again."));
  }
  if (r.status === 401 && S.token) {
    sairLocal();
    throw new Error(L("Sua sessão expirou. Entre de novo.", "Your session expired. Please sign in again."));
  }
  if (!r.ok) {
    let msg = `${L("Erro", "Error")} ${r.status}`;
    try { const j = await r.json(); msg = typeof j.detail === "string" ? j.detail : (j.detail?.[0]?.msg || msg); } catch { /* corpo vazio */ }
    throw new Error(msg);
  }
  return bruto ? r : r.json();
}

function relTempo(iso) {
  if (!iso) return "";
  const d = new Date(iso);
  if (isNaN(d)) return "";
  const h = (Date.now() - d.getTime()) / 36e5;
  if (h < 1) return L("publicada agora", "posted just now");
  if (h < 24) return L(`publicada há ${Math.round(h)} h`, `posted ${Math.round(h)} h ago`);
  const dias = Math.round(h / 24);
  return dias === 1 ? L("publicada ontem", "posted yesterday") : L(`publicada há ${dias} dias`, `posted ${dias} days ago`);
}
const corMatch = (n) => (n >= 65 ? "var(--lavanda)" : n >= 50 ? "var(--areia)" : "var(--rose)");
const icone = {
  local: '<svg viewBox="0 0 24 24"><path d="M12 21s-7-6-7-11a7 7 0 0114 0c0 5-7 11-7 11z"/><circle cx="12" cy="10" r="2.5"/></svg>',
  pessoas: '<svg viewBox="0 0 24 24"><circle cx="9" cy="8" r="3.5"/><path d="M2 20c0-3.5 3-5.5 7-5.5s7 2 7 5.5M16 4a3.5 3.5 0 010 7M18 14.5c2.5.5 4 2.3 4 5.5"/></svg>',
  relogio: '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg>',
  dinheiro: '<svg viewBox="0 0 24 24"><rect x="2" y="6" width="20" height="12" rx="2"/><circle cx="12" cy="12" r="2.5"/></svg>',
  externo: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 01-1 1H5a1 1 0 01-1-1V7a1 1 0 011-1h5"/></svg>',
  upload: '<svg viewBox="0 0 24 24"><path d="M12 16V4M7 9l5-5 5 5M4 16v3a1 1 0 001 1h14a1 1 0 001-1v-3"/></svg>',
  baixar: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 4v12M7 11l5 5 5-5M4 20h16"/></svg>',
  busca: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><circle cx="11" cy="11" r="7"/><path d="M20 20l-4-4"/></svg>',
};
const ICONE_SOCIAL = {
  google: '<svg viewBox="0 0 24 24"><path fill="#4285F4" d="M23.5 12.3c0-.8-.1-1.6-.2-2.3H12v4.4h6.5a5.6 5.6 0 01-2.4 3.6v3h3.9c2.3-2.1 3.5-5.2 3.5-8.7z"/><path fill="#34A853" d="M12 24c3.2 0 6-1.1 8-2.9l-3.9-3c-1.1.7-2.5 1.2-4.1 1.2-3.1 0-5.8-2.1-6.7-5H1.3v3.1A12 12 0 0012 24z"/><path fill="#FBBC05" d="M5.3 14.3a7.2 7.2 0 010-4.6V6.6H1.3a12 12 0 000 10.8l4-3.1z"/><path fill="#EA4335" d="M12 4.8c1.8 0 3.3.6 4.6 1.8l3.4-3.4A12 12 0 001.3 6.6l4 3.1c.9-2.9 3.6-4.9 6.7-4.9z"/></svg>',
  linkedin: '<svg viewBox="0 0 24 24"><rect width="24" height="24" rx="4" fill="#0A66C2"/><path fill="#fff" d="M7 9.5H4.5V19H7V9.5zM5.8 5a1.5 1.5 0 100 3 1.5 1.5 0 000-3zM19.5 13.6c0-2.6-1.4-4.3-3.6-4.3-1.3 0-2.2.7-2.6 1.4V9.5h-2.4V19h2.5v-5c0-1.3.6-2.1 1.7-2.1s1.6.8 1.6 2.1v5h2.5l.3-5.4z"/></svg>',
};
let PROVEDORES = { google: false, linkedin: false };
async function carregarProvedores() { try { PROVEDORES = await api("/api/auth/provedores"); } catch { /* sem login social */ } }
function botoesSociais(comSessao = false) {
  return Object.entries(PROVEDORES).filter(([, ativo]) => ativo).map(([nome]) => {
    const rot = nome === "google" ? "Google" : "LinkedIn";
    const url = `/api/auth/${nome}/inicio${comSessao && S.token ? "?sessao=" + encodeURIComponent(S.token) : ""}`;
    return `<a class="btn btn-social" href="${url}">${ICONE_SOCIAL[nome]}${L("Continuar com", "Continue with")} ${rot}</a>`;
  }).join("");
}
function faixaConvidado() {
  if (!S.me?.convidado) return "";
  return `<div class="faixa-convidado"><span>${L(`<b>Você está usando sem conta.</b> Seus dados são apagados ${S.me.horas_convidado} horas depois do último uso.`,
    `<b>You are using Job Hunter without an account.</b> Your data is deleted ${S.me.horas_convidado} hours after your last use.`)}</span>
    <button class="btn btn-primario" data-acao="converter">${L("Criar conta e guardar", "Create account and keep it")}</button></div>`;
}
const alternadores = '<span class="alternadores"><button class="alt" data-alternar="lingua"></button><button class="alt" data-alternar="tema"></button></span>';
const topoMovel = () => "";  // o menu do topo agora fica fixo no app.html

function avatarHtml(tamanho) {
  const nome = S.me?.convidado ? "" : (S.me?.nome || "");
  const iniciais = nome.split(" ").filter(Boolean).slice(0, 2).map((p) => p[0].toUpperCase()).join("") || "JH";
  const estilo = `width:${tamanho}px;height:${tamanho}px;font-size:${Math.round(tamanho * 0.36)}px`;
  return S.me?.avatar ? `<span class="avatar" style="${estilo}"><img src="${esc(S.me.avatar)}" alt=""></span>`
    : `<span class="avatar" style="${estilo}" aria-hidden="true">${esc(iniciais)}</span>`;
}

/* gaveta lateral: abre ao passar o mouse na borda esquerda (CSS) ou pelo botão de menu */
function abrirGaveta(abrir) {
  $("#gaveta").classList.toggle("aberta", abrir);
  $("#abrir-gaveta").setAttribute("aria-expanded", String(abrir));
}
$("#abrir-gaveta").onclick = () => abrirGaveta(!$("#gaveta").classList.contains("aberta"));
document.addEventListener("keydown", (e) => { if (e.key === "Escape") abrirGaveta(false); });
document.addEventListener("click", (e) => {
  if ($("#gaveta").classList.contains("aberta") && !e.target.closest("#gaveta, #abrir-gaveta")) abrirGaveta(false);
});

function finalizarPagina() {
  const pag = $("#conteudo .pagina");
  if (pag && S.me?.convidado && !$(".faixa-convidado", pag)) pag.insertAdjacentHTML("afterbegin", faixaConvidado());
  JH.aplicarTextos(); JH.aplicarTema();
}

/* ---------------- autenticação */
let modoAuth = "cadastro";
function mostrarAuth(modo) {
  modoAuth = modo === "entrar" ? "entrar" : "cadastro";
  $("#tela-app").hidden = true;
  $("#tela-auth").hidden = false;
  const c = modoAuth === "cadastro";
  $("#aba-cadastro").setAttribute("aria-selected", c);
  $("#aba-entrar").setAttribute("aria-selected", !c);
  $("#campo-nome").hidden = !c;
  $("#auth-titulo").textContent = c ? L("Crie sua conta", "Create your account") : L("Entre na sua conta", "Sign in to your account");
  $("#auth-sub").textContent = c ? L("Depois você envia o currículo e a primeira busca começa.", "Then you upload your résumé and the first search starts.")
    : L("Suas vagas e o seu perfil continuam onde você deixou.", "Your jobs and profile are right where you left them.");
  $("#btn-auth").textContent = c ? L("Criar conta", "Create account") : L("Entrar", "Sign in");
  $("input[name=senha]").autocomplete = c ? "new-password" : "current-password";
  $("#erro-auth").textContent = "";
  $("#social").innerHTML = botoesSociais();
  document.title = (c ? L("Criar conta", "Create account") : L("Entrar", "Sign in")) + " | Job Hunter";
}
$("#aba-cadastro").onclick = () => { history.replaceState(null, "", "#cadastro"); mostrarAuth("cadastro"); };
$("#aba-entrar").onclick = () => { history.replaceState(null, "", "#entrar"); mostrarAuth("entrar"); };
$("#form-auth").onsubmit = async (e) => {
  e.preventDefault();
  const f = new FormData(e.target);
  const dados = { email: f.get("email").trim(), senha: f.get("senha") };
  const erro = $("#erro-auth");
  erro.textContent = "";
  if (modoAuth === "cadastro") {
    dados.nome = f.get("nome").trim();
    if (!dados.nome) return (erro.textContent = L("Informe seu nome.", "Enter your name."));
  }
  if (!dados.email.includes("@")) return (erro.textContent = L("Informe um e-mail válido.", "Enter a valid email."));
  if ((dados.senha || "").length < 6) return (erro.textContent = L("A senha precisa ter pelo menos 6 caracteres.", "The password needs at least 6 characters."));
  const b = $("#btn-auth");
  b.disabled = true;
  try {
    const r = await api(`/api/auth/${modoAuth === "cadastro" ? "cadastro" : "login"}`, { metodo: "POST", corpo: dados });
    S.token = r.token;
    guardar.set("jh_token", r.token);
    e.target.reset();
    await iniciarApp(modoAuth === "cadastro" ? "perfil" : null);
  } catch (err) {
    erro.textContent = err.message;
  } finally {
    b.disabled = false;
  }
};

async function entrarComoConvidado() {
  const b = $("#btn-convidado");
  if (b) b.disabled = true;
  try {
    const r = await api("/api/auth/convidado", { metodo: "POST" });
    S.token = r.token;
    guardar.set("jh_token", r.token);
    await iniciarApp("perfil");
  } catch (e) { $("#erro-auth").textContent = e.message; mostrarAuth(modoAuth); }
  finally { if (b) b.disabled = false; }
}
$("#btn-convidado").onclick = entrarComoConvidado;

function sairLocal() {
  S.token = null; S.me = null; S.perfil = null; S.vagas = [];
  clearInterval(S.timer);
  guardar.set("jh_token", null);
  history.replaceState(null, "", "#entrar");
  mostrarAuth("entrar");
}
async function sair() {
  if (S.me?.convidado) {
    abrirDialogo(`<div class="dlg-in"><h2>${L("Sair sem conta", "Leave without an account")}</h2>
      <p>${L("Sem conta, ao sair você perde o acesso a este perfil e às vagas. Crie uma conta para guardar, ou saia apagando tudo agora.",
        "Without an account, leaving means losing access to this profile and jobs. Create an account to keep them, or leave and delete everything now.")}</p>
      <div class="dlg-acoes"><button class="btn btn-fantasma" data-fechar>${L("Cancelar", "Cancel")}</button>
        <button class="btn btn-perigo btn-sec" id="sair-apagar">${L("Sair e apagar meus dados", "Leave and delete my data")}</button>
        <button class="btn btn-primario" data-acao="converter">${L("Criar conta", "Create account")}</button></div></div>`);
    $("#sair-apagar").onclick = async () => {
      try { await api("/api/conta", { metodo: "DELETE", corpo: { confirmar: true } }); } catch { /* já apagado */ }
      $("#dlg").close(); sairLocal(); toast(L("Seus dados foram apagados.", "Your data was deleted."));
    };
    return;
  }
  try { await api("/api/auth/sair", { metodo: "POST" }); } catch { /* já saiu */ }
  sairLocal();
}
$("#btn-sair").onclick = sair;

/* ---------------- início */
function desenharUso() {
  const u = $("#uso-ia");
  if (!S.me) return;
  if (S.me.ia) {
    const pct = Math.round((100 * S.me.ia_restante_hoje) / S.me.limite_ia_dia);
    u.innerHTML = L(`Análises com IA hoje: <b>${S.me.ia_restante_hoje} de ${S.me.limite_ia_dia}</b> disponíveis`, `AI analyses today: <b>${S.me.ia_restante_hoje} of ${S.me.limite_ia_dia}</b> left`)
      + `<div class="trilho"><i style="width:${pct}%"></i></div>`;
  } else {
    u.textContent = L("IA não configurada neste servidor. As vagas recebem a análise rápida por palavras-chave.", "AI is not configured on this server. Jobs get the quick keyword analysis.");
  }
}
async function carregarMe() {
  S.me = await api("/api/me");
  $("#quem-nome").textContent = S.me.convidado ? L("Sem conta", "No account") : S.me.nome;
  $("#quem-tipo").textContent = S.me.convidado ? L("Dados apagados em 24 h", "Data deleted in 24 h")
    : ({ google: "Google", linkedin: "LinkedIn" }[S.me.entrada] || S.me.email || "");
  $("#avatar-topo").innerHTML = avatarHtml(36);
  $("#avatar-gaveta").innerHTML = avatarHtml(52);
  desenharUso();
}

async function iniciarApp(rotaInicial) {
  try { await carregarMe(); } catch (e) { if (S.token) toast(e.message, true); return; }
  $("#tela-auth").hidden = true;
  $("#tela-app").hidden = false;
  try { S.fontes = await api("/api/fontes"); } catch { S.fontes = []; }
  await carregarProvedores();
  const h0 = location.hash.slice(1);
  const destino = rotaInicial || (S.me.tem_curriculo || h0 === "ats" ? (h0 || "vagas") : "perfil");
  if (location.hash.slice(1) !== destino) history.replaceState(null, "", "#" + destino);
  await rotear();
}

const ROTAS = { perfil: paginaPerfil, vagas: paginaVagas, candidaturas: paginaCandidaturas, painel: paginaPainel, ats: paginaAts };
const TITULOS = { perfil: ["Meu perfil", "My profile"], vagas: ["Vagas encontradas", "Jobs found"], candidaturas: ["Candidaturas", "Applications"], painel: ["Painel", "Dashboard"], ats: ["Teste ATS", "ATS check"] };
async function rotear() {
  if (!S.token) return mostrarAuth(location.hash === "#entrar" ? "entrar" : "cadastro");
  let rota = location.hash.slice(1);
  if (!ROTAS[rota]) rota = S.me?.tem_curriculo ? "vagas" : "perfil";
  $$(".menu a").forEach((a) => a.classList.toggle("ativo", a.dataset.rota === rota));
  abrirGaveta(false);
  document.title = L(...TITULOS[rota]) + " | Job Hunter";
  clearInterval(S.timer);
  const c = $("#conteudo");
  if (c) c.innerHTML = `<div class="pagina pagina-carregando">${htmlLendo(L(`Abrindo ${L(...TITULOS[rota])}...`, `Opening ${L(...TITULOS[rota])}...`), 3)}</div>`;
  try { await ROTAS[rota](); } catch (e) { toast(e.message, true); }
  finalizarPagina();
  $("#conteudo").focus({ preventScroll: true });
}
window.addEventListener("hashchange", () => {
  const h = location.hash.slice(1);
  if (!S.token) return mostrarAuth(h === "entrar" ? "entrar" : "cadastro");
  rotear();
});
document.addEventListener("click", (e) => {
  if (e.target.closest("[data-acao=sair]")) sair();
  if (e.target.closest("[data-acao=converter]")) dialogoConverter();
});

function dialogoConverter() {
  abrirDialogo(`<form class="dlg-in" id="form-converter"><h2>${L("Criar conta e guardar", "Create account and keep it")}</h2>
    <p class="apoio">${L("Seu perfil, currículo e vagas vão para a conta nova.", "Your profile, résumé and jobs move to the new account.")}</p>
    <div class="social">${botoesSociais(true)}</div>
    ${Object.values(PROVEDORES).some(Boolean) ? `<div class="ou"><span>${L("ou com e-mail", "or with email")}</span></div>` : ""}
    <label class="campo"><span>${L("Seu nome", "Your name")}</span><input class="entrada" name="nome" autocomplete="name" required></label>
    <label class="campo"><span>E-mail</span><input class="entrada" name="email" type="email" autocomplete="email" required></label>
    <label class="campo"><span>${L("Senha", "Password")}</span><small>${L("mínimo de 6 caracteres", "at least 6 characters")}</small><input class="entrada" name="senha" type="password" autocomplete="new-password" minlength="6" required></label>
    <p class="erro-form" id="erro-conv"></p>
    <div class="dlg-acoes"><button type="button" class="btn btn-fantasma" data-fechar>${L("Agora não", "Not now")}</button><button class="btn btn-primario" type="submit">${L("Criar conta", "Create account")}</button></div></form>`);
  $("#form-converter").onsubmit = async (e) => {
    e.preventDefault();
    const f = e.target;
    try {
      await api("/api/auth/converter", { metodo: "POST", corpo: { nome: f.nome.value.trim(), email: f.email.value.trim(), senha: f.senha.value } });
      $("#dlg").close(); await carregarMe(); toast(L("Conta criada. Seus dados estão guardados.", "Account created. Your data is saved.")); rotear();
    } catch (err) { $("#erro-conv").textContent = err.message; }
  };
}
document.addEventListener("jh:lingua", () => {
  if (!$("#tela-auth").hidden) return mostrarAuth(modoAuth);
  if (S.token && S.me) { desenharUso(); rotear(); }
});

/* ---------------- perfil */
function fichas(id, valores, classe = "", placeholder) {
  return `<div class="fichas ${classe}" data-fichas="${id}">${valores.map(fichaHtml).join("")}
    <input aria-label="${L("Adicionar", "Add")}" placeholder="${esc(placeholder || L("Digite e tecle Enter", "Type and press Enter"))}"></div>`;
}
const fichaHtml = (v) => `<span class="ficha" data-v="${esc(v)}">${esc(v)}<button type="button" aria-label="${L("Remover", "Remove")} ${esc(v)}">×</button></span>`;
function ligarFichas(raiz) {
  $$("[data-fichas]", raiz).forEach((box) => {
    const inp = $("input", box);
    const add = () => {
      const v = inp.value.replace(/,$/, "").trim();
      if (v && !lerFichas(box).includes(v)) inp.insertAdjacentHTML("beforebegin", fichaHtml(v));
      inp.value = "";
    };
    inp.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === ",") { e.preventDefault(); add(); }
      if (e.key === "Backspace" && !inp.value) $$(".ficha", box).pop()?.remove();
    });
    inp.addEventListener("blur", add);
    box.addEventListener("click", (e) => { if (e.target.matches(".ficha button")) e.target.parentElement.remove(); else inp.focus(); });
  });
}
const lerFichas = (box) => $$(".ficha", box).map((f) => f.dataset.v);

function zonaCurriculo() {
  return `<label class="solta" id="solta" tabindex="0">
    ${icone.upload}<h2>${L("Arraste o currículo aqui", "Drop your résumé here")}</h2>
    <p>${L("PDF com texto, Word (.docx), Markdown (.md) ou texto (.txt), até 5 MB.", "Text-based PDF, Word (.docx), Markdown (.md) or text (.txt), up to 5 MB.")}</p>
    <span class="btn btn-primario">${L("Escolher arquivo", "Choose file")}</span>
    <input type="file" id="arquivo-cv" accept=".pdf,.docx,.md,.txt" class="sr">
  </label>`;
}
function ligarCurriculo() {
  const zona = $("#solta"), inp = $("#arquivo-cv");
  if (!zona) return;
  zona.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); inp.click(); } });
  ["dragenter", "dragover"].forEach((ev) => zona.addEventListener(ev, (e) => { e.preventDefault(); zona.classList.add("sobre"); }));
  ["dragleave", "drop"].forEach((ev) => zona.addEventListener(ev, (e) => { e.preventDefault(); zona.classList.remove("sobre"); }));
  zona.addEventListener("drop", (e) => { if (e.dataTransfer.files[0]) enviarCurriculo(e.dataTransfer.files[0]); });
  inp.addEventListener("change", () => { if (inp.files[0]) enviarCurriculo(inp.files[0]); });
}

async function enviarCurriculo(arq) {
  if (arq.size > 5 * 1024 * 1024) return toast(L("O arquivo passa de 5 MB. Envie uma versão menor do PDF.", "The file is over 5 MB. Upload a smaller PDF."), true);
  const ehTexto = arq.type === "text/plain" || /\.(txt|md|markdown)$/i.test(arq.name);
  const area = $("#area-cv");
  $("#solta")?.classList.add("carregada");
  area.innerHTML = `<div class="carregado-ok"><span class="ic-ok">✓</span> ${L(`${esc(arq.name)} carregado`, `${esc(arq.name)} loaded`)}</div>${htmlLendo(L(`A IA está lendo ${esc(arq.name)} e montando o seu perfil.`, `The AI is reading ${esc(arq.name)} and building your profile.`), 20)}`;
  try {
    const corpo = { nome: arq.name };
    if (ehTexto) corpo.texto = await arq.text();
    else corpo.pdf_base64 = await new Promise((ok, falha) => {
      const fr = new FileReader();
      fr.onload = () => ok(String(fr.result).split(",")[1]);
      fr.onerror = () => falha(new Error(L("Não consegui abrir o arquivo.", "Could not open the file.")));
      fr.readAsDataURL(arq);
    });
    const novo = !S.me.tem_curriculo;
    S.perfil = await api("/api/curriculo", { metodo: "POST", corpo });
    S.removidos = S.perfil.removidos || {};
    await carregarMe();
    S.perfilNovo = novo;
    toast(L("Perfil montado a partir do seu currículo.", "Profile built from your résumé."));
    await paginaPerfil(true);
    finalizarPagina();
  } catch (e) {
    toast(e.message, true);
    await paginaPerfil();
    finalizarPagina();
  }
}

async function paginaPerfil(usarCache = false) {
  const c = $("#conteudo");
  if (!usarCache || !S.perfil) S.perfil = await api("/api/perfil");
  const p = S.perfil;
  if (!S.me.tem_curriculo) {
    c.innerHTML = `${topoMovel()}<div class="pagina"><div class="boas-vindas">
      <div><h1>${L(`Comece pelo seu currículo, ${esc((S.me.nome || "").split(" ")[0])}`, `Start with your résumé, ${esc((S.me.nome || "").split(" ")[0])}`)}</h1>
        <p>${L("A IA lê sua experiência, monta o perfil e define os cargos que combinam com você. Depois disso, a busca de vagas roda com um clique.",
          "The AI reads your experience, builds your profile and picks the roles that fit you. Then the job search runs with one click.")}</p></div>
      <div id="area-cv">${zonaCurriculo()}</div></div></div>`;
    ligarCurriculo();
    return;
  }
  const ia = (p.perfil_motor || "").startsWith("IA");
  const nivelOpc = Object.keys(NIVEIS).map((n) => `<option value="${n}" ${n === p.senioridade ? "selected" : ""}>${L(n, NIVEIS[n])}</option>`).join("");
  const fontesHtml = S.fontes.map((f) => `<label class="opcao"><input type="checkbox" name="fonte" value="${f.id}" ${p.fontes.includes(f.id) && f.ativa ? "checked" : ""} ${f.ativa ? "" : "disabled"}>
      <span>${esc(f.nome)}${f.ativa ? "" : L(" (precisa de chave)", " (needs a key)")}</span></label>`).join("");
  c.innerHTML = `${topoMovel()}<div class="pagina">
    <div class="cabeca"><div><h1 class="vazado">${L("Meu perfil", "My profile")}</h1>
      <p>${L("Montado a partir do currículo. A busca usa os cargos-alvo e as preferências daqui; ajuste o que quiser.", "Built from your résumé. The search uses the target roles and preferences below; edit anything.")}</p></div>
      <span class="motor ${ia ? "" : "local"}"><i></i>${ia ? L("Lido pela IA", "Read by the AI") : L("Lido pela análise rápida", "Read by the quick analysis")}</span></div>
    ${S.perfilNovo ? `<div class="bloco-inv chamada" style="margin-bottom:24px"><div><h2>${L("Seu perfil está pronto", "Your profile is ready")}</h2>
      <p style="margin-top:8px">${L("Confira os cargos-alvo abaixo. Quando estiver tudo certo, comece a primeira busca.", "Check the target roles below. When everything looks right, start your first search.")}</p></div>
      <button class="btn btn-primario btn-grande" data-acao="salvar-buscar">${icone.busca}${L("Buscar vagas agora", "Search jobs now")}</button></div>` : ""}
    <div class="card secao"><h2>${L("Sua foto ou desenho", "Your photo or drawing")}</h2>
      <p class="apoio">${L("Aparece no menu. Fica só na sua conta; ao apagar a conta, ela vai junto.", "Shown in the menu. It stays in your account and is deleted with it.")}</p>
      <div class="foto-perfil" style="margin-top:16px">${avatarHtml(84)}<div class="acoes">
        <label class="btn btn-sec">${L("Escolher imagem", "Choose image")}<input type="file" id="arquivo-foto" accept="image/png,image/jpeg,image/webp" class="sr"></label>
        ${S.me.avatar ? `<button type="button" class="btn btn-fantasma" id="remover-foto">${L("Remover", "Remove")}</button>` : ""}</div></div></div>

    <div class="card secao"><div class="arquivo"><div><b>${esc(p.curriculo_nome || L("Currículo", "Résumé"))}</b><br>
      <span>${L(`${p.curriculo_caracteres.toLocaleString(LOC())} caracteres lidos`, `${p.curriculo_caracteres.toLocaleString(LOC())} characters read`)}${p.atualizado_em ? L(", atualizado em ", ", updated on ") + new Date(p.atualizado_em).toLocaleDateString(LOC()) : ""}</span></div>
      <label class="btn btn-sec">${L("Trocar currículo", "Replace résumé")}<input type="file" id="arquivo-cv" accept=".pdf,.docx,.md,.txt" class="sr"></label></div>
      ${S.removidos && Object.keys(S.removidos).length ? `<p class="aviso-anon">${L("Para sua privacidade, removemos do texto salvo:", "For your privacy, we removed from the saved text:")} ${Object.entries(S.removidos).map(([k, n]) => `${n} ${L({ email: "e-mail", telefone: "telefone", cpf: "CPF", cep: "CEP", link: "link" }[k], { email: "email", telefone: "phone", cpf: "CPF", cep: "postcode", link: "link" }[k])}`).join(", ")}.</p>` : ""}
      <div id="area-cv" style="margin-top:12px"></div></div>

    <form id="form-perfil">
    <div class="card secao"><h2>${L("Como a IA leu você", "How the AI read you")}</h2><p class="apoio">${L("Tudo aqui veio do currículo. Nada foi inventado; se algo estiver errado, corrija.", "Everything here came from your résumé. Nothing was invented; if something is wrong, fix it.")}</p>
      <div class="perfil-grade">
        <label class="campo"><span>${L("Nome", "Name")}</span><input class="entrada" name="nome" value="${esc(p.nome)}"></label>
        <label class="campo"><span>${L("Título profissional", "Professional title")}</span><input class="entrada" name="titulo" value="${esc(p.titulo)}"></label>
        <label class="campo"><span>${L("Senioridade", "Seniority")}</span><select class="entrada" name="senioridade">${nivelOpc}</select></label>
        <label class="campo"><span>${L("Anos de experiência", "Years of experience")}</span><input class="entrada" name="anos_experiencia" type="number" min="0" max="60" value="${p.anos_experiencia}"></label>
        <label class="campo inteiro"><span>${L("Resumo", "Summary")}</span><textarea class="entrada" name="resumo">${esc(p.resumo)}</textarea></label>
        <div class="campo inteiro"><span>${L("Cargos-alvo", "Target roles")} ${dica("alvo")} <small>${L("os termos que a busca digita nos sites de vagas", "the terms the search types into job sites")}</small></span>${fichas("cargos_alvo", p.cargos_alvo, "alvo", L("Adicionar cargo", "Add role"))}</div>
        <div class="campo"><span>${L("Competências", "Skills")}</span>${fichas("competencias", p.competencias)}</div>
        <div class="campo"><span>${L("Ferramentas", "Tools")}</span>${fichas("ferramentas", p.ferramentas)}</div>
        <div class="campo"><span>${L("Combinação rara", "Rare skill mix")} ${dica("rara")} <small>${L("o que, junto, poucas pessoas têm", "what few people have together")}</small></span>${fichas("combinacao_rara", p.combinacao_rara, "rara")}</div>
        <div class="campo"><span>${L("Idiomas", "Languages")} <small>${L("no formato Inglês: Avançado", "as English: Advanced")}</small></span>${fichas("idiomas", p.idiomas.map((i) => i.idioma + (i.nivel ? ": " + i.nivel : "")))}</div>
        ${p.destaques.length ? `<div class="campo inteiro"><span>${L("Resultados que a IA destacou", "Results the AI highlighted")}</span><ul class="destaques">${p.destaques.map((d) => `<li>${esc(d)}</li>`).join("")}</ul></div>` : ""}
      </div></div>

    <div class="card secao"><h2>${L("Preferências de busca", "Search preferences")}</h2><p class="apoio">${L("Vagas fora destas preferências não entram nos resultados.", "Jobs outside these preferences are left out of the results.")}</p>
      <div class="perfil-grade">
        <div class="campo inteiro"><span>${L("Modelos de trabalho", "Work models")}</span><div class="opcoes">${Object.keys(MODELOS).map((k) =>
          `<label class="opcao"><input type="checkbox" name="modelo" value="${k}" ${p.modelos.includes(k) ? "checked" : ""}><span>${nomeModelo(k)}</span></label>`).join("")}</div></div>
        <div class="campo"><span>${L("Cidades para vagas híbridas ou presenciais", "Cities for hybrid or on-site jobs")}</span>${fichas("cidades", p.cidades, "", L("Ex.: Fortaleza", "E.g. Fortaleza"))}</div>
        <label class="campo"><span>${L("Pretensão mínima mensal (R$)", "Minimum monthly salary (R$)")}</span><small>${L("em CLT; vagas PJ são comparadas com desconto de 30%", "as a CLT employee; contractor (PJ) offers are compared with a 30% discount")}</small>
          <input class="entrada" name="pretensao_minima" type="number" min="0" step="100" value="${p.pretensao_minima || ""}" placeholder="3500"></label>
        <div class="campo inteiro"><span>${L("Vagas remotas de empresas de fora", "Remote jobs at foreign companies")}</span><div class="opcoes"><label class="opcao"><input type="checkbox" name="aceita_internacional" ${p.aceita_internacional ? "checked" : ""}>
          <span>${L("Incluir vagas internacionais que aceitam quem mora no Brasil", "Include international jobs open to people in Brazil")}</span></label></div></div>
        <div class="campo inteiro"><span>${L("Onde buscar", "Where to search")}</span><div class="opcoes">${fontesHtml}</div></div>
      </div></div>

    <div class="card secao"><h2>${L("Privacidade e dados", "Privacy and data")}</h2>
      <p class="apoio">${L("O currículo é salvo sem e-mail, telefone, CPF, CEP e links. A análise usa a IA do Google (Gemini).", "Your résumé is saved without email, phone, CPF, postcode or links. The analysis uses Google's AI (Gemini).")} <a href="/privacidade" target="_blank" rel="noopener">${L("Ver aviso de privacidade", "Read the privacy notice")}</a></p>
      <div class="privacidade-acoes">
        <button type="button" class="btn btn-sec" data-acao="exportar-dados">${icone.baixar}${L("Baixar meus dados", "Download my data")}</button>
        <button type="button" class="btn btn-sec btn-perigo" data-acao="apagar-cv">${L("Apagar currículo", "Delete résumé")}</button>
        <button type="button" class="btn btn-sec btn-perigo" data-acao="apagar-conta">${L("Apagar conta e todos os dados", "Delete account and all data")}</button>
      </div></div>

    <div class="salvar-barra"><button class="btn btn-sec" type="submit">${L("Salvar perfil", "Save profile")}</button>
      <button class="btn btn-primario" type="button" data-acao="salvar-buscar">${icone.busca}${L("Salvar e buscar vagas", "Save and search jobs")}</button></div>
    </form></div>`;
  ligarFichas(c);
  $("#arquivo-cv").addEventListener("change", (e) => { if (e.target.files[0]) enviarCurriculo(e.target.files[0]); });
  $("[data-acao=exportar-dados]", c).onclick = exportarDados;
  $("#arquivo-foto").addEventListener("change", (e) => { if (e.target.files[0]) enviarFoto(e.target.files[0]); });
  if ($("#remover-foto")) $("#remover-foto").onclick = () => salvarFoto("");
  $("[data-acao=apagar-cv]", c).onclick = () => confirmarApagar("cv");
  $("[data-acao=apagar-conta]", c).onclick = () => confirmarApagar("conta");
  $("#form-perfil").onsubmit = async (e) => { e.preventDefault(); if (await salvarPerfil()) toast(L("Perfil salvo.", "Profile saved.")); };
  $$("[data-acao=salvar-buscar]", c).forEach((b) => (b.onclick = async () => {
    if (await salvarPerfil()) { S.perfilNovo = false; location.hash = "#vagas"; setTimeout(iniciarBusca, 60); }
  }));
}

/* foto: reduz no navegador para 160 x 160 (recorte quadrado no centro) antes de enviar */
function enviarFoto(arq) {
  if (!/^image\/(png|jpeg|webp)$/.test(arq.type)) return toast(L("Use uma imagem PNG, JPG ou WebP.", "Use a PNG, JPG or WebP image."), true);
  const img = new Image();
  img.onload = () => {
    const lado = Math.min(img.width, img.height), tela = document.createElement("canvas");
    tela.width = tela.height = 160;
    tela.getContext("2d").drawImage(img, (img.width - lado) / 2, (img.height - lado) / 2, lado, lado, 0, 0, 160, 160);
    URL.revokeObjectURL(img.src);
    salvarFoto(tela.toDataURL("image/webp", 0.85));
  };
  img.onerror = () => toast(L("Não consegui abrir essa imagem.", "Could not open this image."), true);
  img.src = URL.createObjectURL(arq);
}
async function salvarFoto(dataUrl) {
  try {
    await api("/api/perfil/avatar", { metodo: "PUT", corpo: { imagem: dataUrl } });
    await carregarMe();
    toast(dataUrl ? L("Foto salva.", "Photo saved.") : L("Foto removida.", "Photo removed."));
    await paginaPerfil(true); finalizarPagina();
  } catch (e) { toast(e.message, true); }
}

async function salvarPerfil() {
  const f = $("#form-perfil");
  const box = (id) => lerFichas($(`[data-fichas=${id}]`, f));
  const corpo = {
    nome: f.nome.value.trim(), titulo: f.titulo.value.trim(), senioridade: f.senioridade.value,
    anos_experiencia: Number(f.anos_experiencia.value || 0), resumo: f.resumo.value.trim(),
    cargos_alvo: box("cargos_alvo"), competencias: box("competencias"), ferramentas: box("ferramentas"),
    combinacao_rara: box("combinacao_rara"), cidades: box("cidades"),
    idiomas: box("idiomas").map((t) => { const [idioma, nivel = ""] = t.split(":"); return { idioma: idioma.trim(), nivel: nivel.trim() }; }),
    formacao: S.perfil.formacao, destaques: S.perfil.destaques, cidade: S.perfil.cidade, estado: S.perfil.estado,
    modelos: $$("input[name=modelo]:checked", f).map((i) => i.value),
    aceita_internacional: f.aceita_internacional.checked,
    pretensao_minima: Number(f.pretensao_minima.value || 0),
    max_dias: S.perfil.max_dias ?? 14,
    fontes: $$("input[name=fonte]:checked", f).map((i) => i.value),
  };
  if (!corpo.cargos_alvo.length) { toast(L("Inclua pelo menos um cargo-alvo: é o que a busca digita nos sites.", "Add at least one target role: it is what the search types into the sites."), true); return false; }
  if (!corpo.modelos.length) { toast(L("Escolha pelo menos um modelo de trabalho.", "Choose at least one work model."), true); return false; }
  if (!corpo.fontes.length) { toast(L("Escolha pelo menos um lugar para buscar.", "Choose at least one place to search."), true); return false; }
  try { S.perfil = await api("/api/perfil", { metodo: "PUT", corpo }); return true; }
  catch (e) { toast(e.message, true); return false; }
}

async function exportarDados() {
  try {
    const r = await api("/api/conta/exportar", { bruto: true });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(await r.blob());
    a.download = "job-hunter-" + L("meus-dados", "my-data") + ".json";
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 2000);
  } catch (e) { toast(e.message, true); }
}

function confirmarApagar(oque) {
  const conta = oque === "conta";
  const palavra = L("APAGAR", "DELETE");
  abrirDialogo(`<form class="dlg-in" id="form-apagar"><h2>${conta ? L("Apagar conta e todos os dados", "Delete account and all data") : L("Apagar currículo", "Delete résumé")}</h2>
    <p>${conta ? L("Apaga de uma vez a conta, o currículo, o perfil, as vagas e o histórico de buscas. Não tem volta.", "Deletes the account, résumé, profile, jobs and search history at once. This cannot be undone.")
      : L("Apaga o currículo e tudo que a IA leu dele. Suas vagas e preferências continuam. Para buscar de novo, envie outro currículo.", "Deletes the résumé and everything the AI read from it. Your jobs and preferences stay. To search again, upload a résumé.")}</p>
    <label class="campo"><span>${L(`Para confirmar, digite ${palavra}`, `To confirm, type ${palavra}`)}</span><input class="entrada" name="conf" autocomplete="off"></label>
    <div class="dlg-acoes"><button type="button" class="btn btn-fantasma" data-fechar>${L("Cancelar", "Cancel")}</button>
      <button class="btn btn-sec btn-perigo" type="submit">${L("Apagar", "Delete")}</button></div></form>`);
  $("#form-apagar").onsubmit = async (e) => {
    e.preventDefault();
    if (e.target.conf.value.trim().toUpperCase() !== palavra) return toast(L(`Digite ${palavra} para confirmar.`, `Type ${palavra} to confirm.`), true);
    try {
      if (conta) {
        await api("/api/conta", { metodo: "DELETE", corpo: { confirmar: true } });
        $("#dlg").close(); sairLocal(); toast(L("Conta e dados apagados.", "Account and data deleted."));
      } else {
        await api("/api/curriculo", { metodo: "DELETE" });
        $("#dlg").close(); S.perfil = null; S.removidos = null; await carregarMe(); toast(L("Currículo apagado.", "Résumé deleted.")); rotear();
      }
    } catch (err) { toast(err.message, true); }
  };
}

/* ---------------- busca e vagas encontradas */
function mensagemBusca(b) {
  if (!b) return "";
  if (b.status === "erro") return L("A busca parou por um erro interno. Tente de novo.", "The search stopped because of an internal error. Try again.");
  if (b.status !== "concluida") return "";
  const sem = (b.sem_resposta || []).join(", ");
  const base = b.novas ? L(`${b.novas} vagas novas para o seu perfil.`, `${b.novas} new jobs for your profile.`)
    : L("Nenhuma vaga nova desta vez. Tente ampliar os cargos-alvo ou os modelos de trabalho no Perfil.", "No new jobs this time. Try adding target roles or work models in your profile.");
  return base + (sem ? L(` Sem resposta agora: ${sem}.`, ` Not responding right now: ${sem}.`) : "");
}

function htmlChamada() {
  const b = S.busca, rodando = b && b.status === "rodando";
  const termos = (S.perfil?.cargos_alvo || []).map((t) => `<span>${esc(t)}</span>`).join("");
  if (!rodando) {
    const ultima = b ? L(`Última busca em ${new Date(b.criado_em).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" })}.`, `Last search on ${new Date(b.criado_em).toLocaleString("en-US", { dateStyle: "short", timeStyle: "short" })}.`)
      : L("Você ainda não fez nenhuma busca.", "You have not searched yet.");
    const msg = mensagemBusca(b);
    const p = S.perfil || {}, dias = p.max_dias ?? 14, mods = p.modelos || ["remoto"];
    const periodo = [[1, L("Últimas 24 horas", "Last 24 hours")], [3, L("Últimos 3 dias", "Last 3 days")], [7, L("Última semana", "Last week")],
      [14, L("Últimas 2 semanas", "Last 2 weeks")], [30, L("Último mês", "Last month")], [0, L("Qualquer data", "Any date")]];
    return `<div class="bloco-inv chamada"><div><h2>${L("Buscar novas vagas", "Search for new jobs")}</h2>
      <p style="margin-top:8px">${ultima} ${L("A busca usa os cargos-alvo do seu perfil:", "The search uses your profile's target roles:")}</p><div class="termos">${termos}</div>
      <div class="filtros-busca">
        <label class="grupo">${L("Publicadas", "Posted")}<select id="fb-dias">${periodo.map(([v, n]) => `<option value="${v}" ${v === dias ? "selected" : ""}>${n}</option>`).join("")}</select></label>
        <div class="grupo">${L("Modelo de trabalho", "Work model")}<div class="opcoes">${Object.keys(MODELOS).map((k) =>
          `<label class="opcao"><input type="checkbox" name="fb-modelo" value="${k}" ${mods.includes(k) ? "checked" : ""}><span>${nomeModelo(k)}</span></label>`).join("")}</div></div>
        <div class="grupo">${L("Empresas de fora", "Foreign companies")}<div class="opcoes"><label class="opcao"><input type="checkbox" id="fb-intl" ${p.aceita_internacional !== false ? "checked" : ""}><span>${L("Incluir remotas internacionais", "Include international remote")}</span></label></div></div>
      </div>
      ${msg ? `<p class="aviso-fim">${esc(msg)}</p>` : ""}</div>
      <button class="btn btn-primario btn-grande" data-acao="buscar">${icone.busca}${L("Buscar vagas", "Search jobs")}</button></div>`;
  }
  const fontes = Object.values(b.fontes || {});
  const etapas = { preparando: ["Preparando a busca", "Getting the search ready"], buscando: ["Procurando nos sites de vagas", "Searching job sites"],
    detalhando: ["Abrindo os anúncios", "Opening the job ads"], analisando: ["A IA está lendo as vagas e comparando com o seu currículo", "The AI is reading the jobs and comparing them with your résumé"] };
  const etapa = L(...(etapas[b.etapa] || etapas.preparando));
  const pct = b.total_ia ? Math.round((100 * b.analisadas_ia) / b.total_ia) : 5;
  const status = (f) => f.status === "buscando" ? L("procurando", "searching") : f.status === "erro" ? L(...(ERRO_FONTE[f.erro] || ERRO_FONTE.sem_resposta)) : L(`${f.n} anúncios`, `${f.n} listings`);
  return `<div class="bloco-inv" aria-live="polite"><h2>${etapa}</h2>
    <p style="margin-top:8px">${L(`${b.encontradas || 0} anúncios encontrados até agora`, `${b.encontradas || 0} listings found so far`)}${b.novas ? L(`, ${b.novas} novos para o seu perfil`, `, ${b.novas} new for your profile`) : ""}.</p>
    <div class="progresso"><div class="etapas">${fontes.map((f) => `<div class="etapa-fonte"><b><span class="ponto ${f.status}"></span>${esc(f.nome)}</b><small>${status(f)}</small></div>`).join("")}</div>
      ${b.etapa === "analisando" ? `<div><p style="margin:0 0 8px">${L(`${b.analisadas_ia} de ${b.total_ia} vagas analisadas pela IA`, `${b.analisadas_ia} of ${b.total_ia} jobs analysed by the AI`)}</p><div class="barra-ia"><i style="width:${pct}%"></i></div></div>` : ""}
    </div></div>`;
}

async function iniciarBusca() {
  try {
    const corpo = { lingua: EN() ? "en" : "pt" };
    if ($("#fb-dias")) {  // filtros escolhidos no bloco de busca (ficam salvos no perfil)
      corpo.max_dias = Number($("#fb-dias").value);
      corpo.modelos = $$("input[name=fb-modelo]:checked").map((i) => i.value);
      corpo.aceita_internacional = $("#fb-intl").checked;
      if (!corpo.modelos.length) return toast(L("Escolha pelo menos um modelo de trabalho.", "Choose at least one work model."), true);
      Object.assign(S.perfil, { max_dias: corpo.max_dias, modelos: corpo.modelos, aceita_internacional: corpo.aceita_internacional });
    }
    const r = await api("/api/buscas", { metodo: "POST", corpo });
    S.busca = await api(`/api/buscas/${r.id}`);
    desenharChamada();
    acompanharBusca();
  } catch (e) { toast(e.message, true); desenharChamada(); }
}

function acompanharBusca() {
  clearInterval(S.timer);
  if (!S.busca || S.busca.status !== "rodando") return;
  S.timer = setInterval(async () => {
    try { S.busca = await api(`/api/buscas/${S.busca.id}`); } catch { return; }
    if (location.hash.slice(1) === "vagas") desenharChamada();
    if (S.busca.status !== "rodando") {
      clearInterval(S.timer);
      await carregarMe();
      if (location.hash.slice(1) === "vagas") { await carregarVagas(); desenharFiltroFontes(); desenharResultados(); }
      toast(mensagemBusca(S.busca), S.busca.status === "erro");
    }
  }, 1500);
}

function desenharChamada() {
  const z = $("#zona-busca");
  if (!z) return;
  z.innerHTML = htmlChamada();
  const b = $("[data-acao=buscar]", z);
  if (b) b.onclick = async () => { b.disabled = true; await iniciarBusca(); if (b.isConnected) b.disabled = false; };
}

async function carregarVagas() {
  S.vagas = await api("/api/vagas");
  const n = S.vagas.filter((v) => v.status === "Encontrada").length;
  $$(".cont-vagas").forEach((el) => (el.textContent = n ? String(n) : ""));
}

function desenharFiltroFontes() {
  const sel = $("#f-fonte");
  if (!sel) return;
  const fontes = [...new Set(S.vagas.map((v) => v.fonte))].sort();
  sel.innerHTML = `<option value="">${L("Todas as fontes", "All sources")}</option>` + fontes.map((f) => `<option>${esc(f)}</option>`).join("");
  sel.value = fontes.includes(S.filtros.fonte) ? S.filtros.fonte : "";
}

async function paginaVagas() {
  const c = $("#conteudo");
  if (!S.me.tem_curriculo) { location.hash = "#perfil"; return; }
  [S.perfil, S.busca] = await Promise.all([S.perfil ? S.perfil : api("/api/perfil"), api("/api/buscas/ultima")]);
  await carregarVagas();
  c.innerHTML = `${topoMovel()}<div class="pagina">
    <div class="cabeca"><div><h1 class="vazado">${L("Vagas encontradas", "Jobs found")}</h1>
      <p>${L("Vagas reais, ordenadas pelo que vale mais a pena: o índice de match vezes a chance de você se destacar.", "Real openings, ranked by what is most worth it: the match index times your chance to stand out.")}</p></div></div>
    <div id="zona-busca"></div>
    <div class="filtros" role="group" aria-label="${L("Filtros", "Filters")}">
      <select class="entrada" id="f-lista" aria-label="${L("Quais vagas", "Which jobs")}"><option value="todas">${L("Novas e salvas", "New and saved")}</option><option value="Encontrada">${L("Só as novas", "New only")}</option><option value="Salva">${L("Só as salvas", "Saved only")}</option></select>
      <select class="entrada" id="f-fonte" aria-label="${L("Fonte", "Source")}"></select>
      <select class="entrada" id="f-minimo" aria-label="${L("Match mínimo", "Minimum match")}"><option value="0">${L("Qualquer match", "Any match")}</option><option value="50">${L("Match a partir de 50%", "Match from 50%")}</option><option value="65">${L("A partir de 65%", "From 65%")}</option><option value="80">${L("A partir de 80%", "From 80%")}</option></select>
      <select class="entrada" id="f-idade" aria-label="${L("Publicadas", "Posted")}"><option value="0">${L("Qualquer data", "Any date")}</option><option value="1">${L("Últimas 24 horas", "Last 24 hours")}</option><option value="3">${L("Últimos 3 dias", "Last 3 days")}</option><option value="7">${L("Última semana", "Last week")}</option><option value="14">${L("Últimas 2 semanas", "Last 2 weeks")}</option></select>
      <select class="entrada" id="f-ordem" aria-label="${L("Ordenar", "Sort")}"><option value="prioridade">${L("Mais vale a pena", "Most worth it")}</option><option value="indice">${L("Maior match", "Highest match")}</option><option value="recentes">${L("Mais recentes", "Most recent")}</option></select>
      <span class="conta" id="f-conta"></span>
    </div>
    <div class="resultados" id="resultados"></div></div>`;
  desenharChamada();
  desenharFiltroFontes();
  const F = S.filtros;
  $("#f-lista").value = F.lista; $("#f-minimo").value = String(F.minimo); $("#f-idade").value = String(F.idade); $("#f-ordem").value = F.ordem;
  ["lista", "fonte", "minimo", "idade", "ordem"].forEach((k) => ($(`#f-${k}`).onchange = (e) => {
    F[k] = ["minimo", "idade"].includes(k) ? Number(e.target.value) : e.target.value; desenharResultados(); }));
  desenharResultados();
  acompanharBusca();
}

function desenharResultados() {
  const caixa = $("#resultados");
  if (!caixa) return;
  const F = S.filtros;
  let lista = S.vagas.filter((v) => (F.lista === "todas" ? ["Encontrada", "Salva"].includes(v.status) : v.status === F.lista));
  if (F.fonte) lista = lista.filter((v) => v.fonte === F.fonte);
  lista = lista.filter((v) => v.indice >= F.minimo);
  if (F.idade) lista = lista.filter((v) => !v.publicado_em || (Date.now() - new Date(v.publicado_em)) / 36e5 <= F.idade * 24);
  if (F.ordem === "indice") lista.sort((a, b) => b.indice - a.indice);
  if (F.ordem === "recentes") lista.sort((a, b) => (b.publicado_em || b.criado_em).localeCompare(a.publicado_em || a.criado_em));
  $("#f-conta").textContent = lista.length ? (lista.length === 1 ? L("1 vaga", "1 job") : L(`${lista.length} vagas`, `${lista.length} jobs`)) : "";
  if (!lista.length) {
    const nunca = !S.vagas.length;
    caixa.innerHTML = `<div class="vazio-grande"><h2>${nunca ? L("Nenhuma vaga ainda", "No jobs yet") : L("Nenhuma vaga com esses filtros", "No jobs match these filters")}</h2>
      <p>${nunca ? L("Clique em Buscar vagas. A IA procura nos sites, lê cada anúncio e compara com o seu currículo.", "Click Search jobs. The AI searches the sites, reads each ad and compares it with your résumé.")
        : L("Mude os filtros ou faça uma nova busca.", "Change the filters or run a new search.")}</p></div>`;
    return;
  }
  caixa.innerHTML = lista.map(cartaoVaga).join("") + `<p class="creditos-fontes">${L("Fontes das vagas:", "Job sources:")} LinkedIn, Gupy,
    <a href="https://www.adzuna.com.br" target="_blank" rel="noopener">Jobs by Adzuna</a>, <a href="https://jooble.org" target="_blank" rel="noopener">Jooble</a>,
    <a href="https://remotive.com" target="_blank" rel="noopener">Remotive</a>, <a href="https://jobicy.com" target="_blank" rel="noopener">Jobicy</a>,
    ${L("páginas de carreira (Greenhouse, Ashby, Lever)", "career pages (Greenhouse, Ashby, Lever)")}. ${L("Confirme os detalhes no anúncio original.", "Confirm the details in the original ad.")}</p>`;
}

function cartaoVaga(v) {
  const a = v.analise || {};
  const url = urlSegura(v.url);
  const fmt = (n) => Math.round(n).toLocaleString(LOC());
  const salario = v.salario_texto || (a.salario_min || a.salario_max ? `R$ ${fmt(a.salario_min || a.salario_max)}${a.salario_max && a.salario_min && a.salario_max !== a.salario_min ? L(" a ", " to ") + fmt(a.salario_max) : ""}${a.salario_estimado ? L(" (estimado)", " (estimated)") : ""}` : "");
  const contrato = a.contrato && a.contrato !== "Não informado" ? (EN() ? ({ "Estágio": "Internship", "Temporário": "Temporary", PJ: "Contractor (PJ)" }[a.contrato] || a.contrato) : a.contrato) : "";
  const bolas = [1, 2, 3, 4, 5].map((i) => `<i class="${i <= v.chance ? "on" : ""}"></i>`).join("");
  const lista = (xs, vazio) => (xs?.length ? xs.map((x) => `<li>${esc(x)}</li>`).join("") : `<li class="vazio">${vazio}</li>`);
  const partes = v.partes || {};
  const pesos = { cargo: 30, ferramentas: 20, salario: 15, modelo: 15, senioridade: 10, idioma: 10 };
  const nomes = { cargo: ["Cargo", "Role"], ferramentas: ["Ferramentas", "Tools"], salario: ["Salário", "Salary"], modelo: ["Modelo", "Work model"], senioridade: ["Senioridade", "Seniority"], idioma: ["Idioma", "Language"] };
  const ajuste = Math.max(-15, (a.penalidades || []).reduce((s, p) => s + Number(p[1] || 0), 0));
  const salva = v.status === "Salva";
  const atende = { sim: L("atende", "met"), parcial: L("atende em parte", "partly met"), nao: L("não aparece", "not shown") };
  return `<article class="vaga ${salva ? "salva" : ""}" data-id="${v.id}">
    <div class="medidor"><div class="pct">${v.indice}<small>%</small></div><div class="faixa">${L(...(FAIXA[v.faixa] || FAIXA.parcial))} ${dica("match")}</div><div class="trilho"><i style="width:${Math.max(4, v.indice)}%;background:${corMatch(v.indice)}"></i></div></div>
    <div class="vaga-corpo">
      <div class="vaga-topo"><div><h3>${url ? `<a href="${esc(url)}" target="_blank" rel="noopener">${esc(v.titulo)}</a>` : esc(v.titulo)}</h3><div class="empresa">${esc(v.empresa)}</div></div>
        <span class="chance" title="${esc(v.motivo_chance)}">${L("Chance de destaque", "Stand-out chance")} ${dica("chance")} <span class="bolas" role="img" aria-label="${v.chance} ${L("de", "of")} 5">${bolas}</span></span></div>
      <div class="metas">
        <span class="meta fonte">${esc(v.fonte)}</span>
        ${v.local || v.modelo ? `<span class="meta">${icone.local}${esc([nomeModelo(v.modelo), v.local].filter(Boolean).join(", "))}</span>` : ""}
        ${contrato ? `<span class="meta">${esc(contrato)} ${/CLT|PJ/.test(contrato) ? dica("clt") : ""}</span>` : ""}
        ${salario ? `<span class="meta">${icone.dinheiro}${esc(salario)}</span>` : ""}
        ${v.candidatos != null ? `<span class="meta">${icone.pessoas}${v.candidatos} ${L("candidatos", "applicants")}</span>` : ""}
        ${relTempo(v.publicado_em) ? `<span class="meta">${icone.relogio}${relTempo(v.publicado_em)}</span>` : ""}
        ${a.ia ? "" : `<span class="meta rapida">${L("Análise rápida", "Quick analysis")}</span>`}
        ${a.alerta ? `<span class="meta golpe">${L("Atenção", "Caution")}</span>` : ""}
      </div>
      ${a.alerta ? `<p class="alerta-golpe">${esc(a.alerta)} ${L("Nunca pague para se candidatar.", "Never pay to apply.")}</p>` : ""}
      ${a.resumo_vaga ? `<p class="resumo-vaga">${esc(a.resumo_vaga)}</p>` : ""}
      ${a.encaixe ? `<p class="encaixe">${esc(a.encaixe)}</p>` : ""}
      <div class="forca">
        <div class="forte"><h4>${L("Você é forte em", "You are strong in")}</h4><ul>${lista(a.pontos_fortes, L("Nada do currículo bate diretamente com o anúncio.", "Nothing in the résumé directly matches the ad."))}</ul></div>
        <div class="fraco"><h4>${L("Pontos de atenção", "Watch out for")}</h4><ul>${lista(a.pontos_fracos, L("Nenhuma lacuna importante.", "No important gaps."))}</ul></div>
      </div>
      <div class="vaga-acoes">
        ${salva ? `<button class="btn btn-sec" data-v="Encontrada">${L("Remover dos salvos", "Unsave")}</button>` : `<button class="btn btn-primario" data-v="Salva">${L("Salvar vaga", "Save job")}</button>`}
        <button class="btn btn-sec" data-carta>${L("Mensagem de candidatura", "Cover message")}</button>
        ${url ? `<a class="btn btn-sec" href="${esc(url)}" target="_blank" rel="noopener">${L("Abrir anúncio", "Open ad")} ${icone.externo}</a>` : ""}
        <span class="direita">
          ${!a.ia && S.me?.ia ? `<button class="btn btn-fantasma" data-reanalisar>${L("Analisar com IA", "Analyse with AI")}</button>` : ""}
          <button class="btn btn-fantasma" data-v="Candidatada">${L("Já me candidatei", "I applied")}</button>
          <button class="btn btn-fantasma" data-v="Descartada">${L("Descartar", "Dismiss")}</button></span>
      </div>
      <details class="detalhes"><summary>${L("Requisitos e como o match foi calculado", "Requirements and how the match was calculated")}</summary>
        <div class="det-grade">
          <div>${a.requisitos?.length ? `<p class="det-titulo">${L("Requisitos da vaga x seu currículo", "Job requirements vs. your résumé")}</p><table class="reqs"><tbody>${a.requisitos.map((r) =>
            `<tr><td><span class="st ${r.atende}" title="${atende[r.atende]}">${r.atende === "sim" ? "✓" : r.atende === "parcial" ? "~" : "×"}</span></td>
            <td>${esc(r.requisito)}<div class="ev">${esc(r.evidencia)}</div></td></tr>`).join("")}</tbody></table>` : ""}
            ${a.palavras_chave_faltando?.length ? `<p class="det-titulo">${L("Palavras-chave para o currículo, se forem verdade", "Keywords for your résumé, if true")}</p><div class="palavras">${a.palavras_chave_faltando.map((k) => `<span>${esc(k)}</span>`).join("")}</div>` : ""}
            ${a.dica ? `<p class="det-titulo">${L("Dica para a candidatura", "Application tip")}</p><p style="font-size:14px">${esc(a.dica)}</p>` : ""}</div>
          <div><p class="det-titulo">${L(`Como chegamos a ${v.indice}%`, `How we got to ${v.indice}%`)}</p><div class="conta-match">${Object.keys(pesos).map((k) =>
            `<div><span>${L(...nomes[k])}</span><span class="t"><i style="width:${Math.round((100 * (partes[k] || 0)) / pesos[k])}%"></i></span><b>${Math.round(partes[k] || 0)}/${pesos[k]}</b></div>`).join("")}
            <div><span>${L("Ajustes", "Adjustments")}</span><span></span><b>${ajuste}</b></div></div>
            <p class="nota-texto">${L("Ajustes descontam até 15 pontos pelos requisitos obrigatórios que o currículo não mostra.", "Adjustments take off up to 15 points for required items the résumé does not show.")}${a.salario_estimado ? L(" O salário foi estimado pela IA e vale 80% da nota.", " The salary was estimated by the AI and counts at 80%.") : ""}</p>
            <p class="det-titulo">${L(`Chance de destaque: ${v.chance} de 5`, `Stand-out chance: ${v.chance} of 5`)}</p><p class="nota-texto" style="margin-top:0">${esc(v.motivo_chance)}.</p>
            <p class="nota-texto">${a.ia ? L("Analisada pela IA", "Analysed by the AI") : L("Análise rápida por palavras-chave", "Quick keyword analysis")}</p></div>
        </div></details>
    </div></article>`;
}

document.addEventListener("click", async (e) => {
  const art = e.target.closest("article.vaga");
  if (!art) return;
  const id = Number(art.dataset.id);
  const v = S.vagas.find((x) => x.id === id);
  const bStatus = e.target.closest("[data-v]");
  if (bStatus) {
    bStatus.disabled = true;
    const novo = bStatus.dataset.v;
    try {
      const r = await api(`/api/vagas/${id}`, { metodo: "PATCH", corpo: { status: novo } });
      Object.assign(v, r);
      const msgs = { Salva: ["Vaga salva. Ela também aparece em Candidaturas.", "Job saved. It also shows up in Applications."], Candidatada: ["Marcada como candidatada.", "Marked as applied."],
        Descartada: ["Vaga descartada.", "Job dismissed."], Encontrada: ["Removida dos salvos.", "Removed from saved."] };
      toast(L(...msgs[novo]));
      await carregarVagas();
      desenharResultados();
    } catch (err) { toast(err.message, true); bStatus.disabled = false; }
  }
  if (e.target.closest("[data-carta]")) abrirCarta(v);
  const re = e.target.closest("[data-reanalisar]");
  if (re) {
    re.disabled = true; re.textContent = L("Analisando...", "Analysing...");
    try { Object.assign(v, await api(`/api/vagas/${id}/analisar`, { metodo: "POST" })); await carregarMe(); desenharResultados(); toast(L("Vaga analisada pela IA.", "Job analysed by the AI.")); }
    catch (err) { toast(err.message, true); re.disabled = false; re.textContent = L("Analisar com IA", "Analyse with AI"); }
  }
});

/* ---------------- diálogos */
function abrirDialogo(html) {
  $("#dlg-corpo").innerHTML = html;
  const d = $("#dlg");
  if (!d.open) d.showModal();
  $$("[data-fechar]", d).forEach((b) => (b.onclick = () => d.close()));
  return d;
}
$("#dlg").addEventListener("click", (e) => { if (e.target.id === "dlg") e.target.close(); });

async function abrirCarta(v) {
  const titulo = L("Mensagem de candidatura", "Cover message");
  abrirDialogo(`<div class="dlg-in"><h2>${titulo}</h2><p class="apoio">${esc(v.titulo)}, ${esc(v.empresa)}</p>
    ${htmlLendo(L("Escrevendo com base no seu currículo e no anúncio...", "Writing from your résumé and the job ad..."), 15)}</div>`);
  try {
    const r = await api(`/api/vagas/${v.id}/carta`, { metodo: "POST" });
    await carregarMe();
    const url = urlSegura(v.url);
    abrirDialogo(`<div class="dlg-in"><h2>${titulo}</h2><p class="apoio">${esc(v.titulo)}, ${esc(v.empresa)}. ${L("Revise antes de enviar.", "Review before sending.")}</p>
      <label class="campo"><span>${L("Assunto", "Subject")}</span><input class="entrada" id="carta-assunto" value="${esc(r.assunto)}"></label>
      <label class="campo"><span>${L("Mensagem", "Message")}</span><textarea class="entrada" id="carta-msg" style="min-height:260px">${esc(r.mensagem)}</textarea></label>
      <p class="nota-texto" style="margin:0">${r.ia ? L("Escrita pela IA", "Written by the AI") : L("Modelo pronto (sem IA)", "Template (no AI)")}</p>
      <div class="dlg-acoes"><button class="btn btn-fantasma" data-fechar>${L("Fechar", "Close")}</button>
        ${url ? `<a class="btn btn-sec" href="${esc(url)}" target="_blank" rel="noopener">${L("Abrir anúncio", "Open ad")} ${icone.externo}</a>` : ""}
        <button class="btn btn-primario" id="copiar">${L("Copiar mensagem", "Copy message")}</button></div></div>`);
    $("#copiar").onclick = async () => {
      const txt = `${$("#carta-assunto").value}\n\n${$("#carta-msg").value}`;
      try { await navigator.clipboard.writeText(txt); toast(L("Mensagem copiada.", "Message copied.")); }
      catch { $("#carta-msg").select(); toast(L("Selecionei o texto: copie com Ctrl+C.", "Text selected: copy it with Ctrl+C.")); }
    };
  } catch (e) {
    abrirDialogo(`<div class="dlg-in"><h2>${L("Não deu para escrever a mensagem", "Could not write the message")}</h2><p>${esc(e.message)}</p><div class="dlg-acoes"><button class="btn btn-primario" data-fechar>${L("Fechar", "Close")}</button></div></div>`);
  }
}

/* ---------------- candidaturas */
async function paginaCandidaturas() {
  const c = $("#conteudo");
  await carregarVagas();
  const doQuadro = S.vagas.filter((v) => STATUS_QUADRO.includes(v.status));
  c.innerHTML = `${topoMovel()}<div class="pagina" style="max-width:1320px">
    <div class="cabeca"><div><h1 class="vazado">${L("Candidaturas", "Applications")}</h1>
      <p>${L("Arraste os cartões conforme o processo avança. Vagas salvas na busca entram aqui automaticamente.", "Drag the cards as each process moves forward. Jobs you save in the search land here automatically.")}</p></div>
      <div class="acoes"><button class="btn btn-sec" id="btn-manual">${L("Adicionar vaga de outro site", "Add a job from another site")}</button>
      <button class="btn btn-primario" id="btn-excel">${icone.baixar}${L("Exportar para Excel", "Export to Excel")}</button></div></div>
    ${doQuadro.length ? "" : `<div class="vazio-grande" style="margin-bottom:20px"><h2>${L("Seu quadro está vazio", "Your board is empty")}</h2>
      <p>${L("Salve vagas em Vagas encontradas ou adicione uma vaga que você achou em outro lugar.", "Save jobs from Jobs found, or add a job you found somewhere else.")}</p><a class="btn btn-primario" href="#vagas">${L("Ver vagas encontradas", "See jobs found")}</a></div>`}
    <div class="quadro">${STATUS_QUADRO.map((s) => {
      const vs = doQuadro.filter((v) => v.status === s);
      return `<section class="coluna" data-status="${s}" aria-label="${nomeStatus(s)}"><h3>${nomeStatus(s)}<span>${vs.length}</span></h3>${vs.map(miniCartao).join("")}</section>`;
    }).join("")}</div></div>`;
  $("#btn-excel").onclick = baixarExcel;
  $("#btn-manual").onclick = dialogoManual;
  $$(".mini").forEach((m) => {
    m.addEventListener("dragstart", (e) => { e.dataTransfer.setData("text/plain", m.dataset.id); m.classList.add("arrastando"); });
    m.addEventListener("dragend", () => m.classList.remove("arrastando"));
  });
  $$(".coluna").forEach((col) => {
    col.addEventListener("dragover", (e) => { e.preventDefault(); col.classList.add("sobre"); });
    col.addEventListener("dragleave", () => col.classList.remove("sobre"));
    col.addEventListener("drop", (e) => { e.preventDefault(); col.classList.remove("sobre"); mover(Number(e.dataTransfer.getData("text/plain")), col.dataset.status); });
  });
  const achar = (el) => S.vagas.find((v) => v.id === Number(el.closest(".mini").dataset.id));
  $$(".mini select").forEach((s) => (s.onchange = () => mover(Number(s.closest(".mini").dataset.id), s.value)));
  $$(".mini [data-notas]").forEach((b) => (b.onclick = () => dialogoNotas(achar(b))));
  $$(".mini [data-carta-mini]").forEach((b) => (b.onclick = () => abrirCarta(achar(b))));
}

function miniCartao(v) {
  const url = urlSegura(v.url);
  return `<div class="mini" draggable="true" data-id="${v.id}">
    <div class="mini-topo"><b>${esc(v.titulo)}</b><span class="n" title="${L("Índice de match", "Match index")}">${v.indice}%</span></div>
    <div class="e">${esc(v.empresa)}, ${esc(v.fonte)}</div>
    ${v.observacoes ? `<div style="font-size:12.5px;color:var(--texto-2)">${esc(v.observacoes.slice(0, 90))}${v.observacoes.length > 90 ? "..." : ""}</div>` : ""}
    <select aria-label="${L("Mudar etapa", "Change stage")}">${STATUS_QUADRO.map((s) => `<option value="${s}" ${s === v.status ? "selected" : ""}>${nomeStatus(s)}</option>`).join("")}<option value="Descartada">${nomeStatus("Descartada")}</option></select>
    <div class="links">${url ? `<a href="${esc(url)}" target="_blank" rel="noopener">${L("Anúncio", "Ad")}</a>` : ""}<button data-carta-mini>${L("Mensagem", "Message")}</button><button data-notas>${L("Notas", "Notes")}</button></div></div>`;
}

async function mover(id, status) {
  try { await api(`/api/vagas/${id}`, { metodo: "PATCH", corpo: { status } }); await paginaCandidaturas(); finalizarPagina(); }
  catch (e) { toast(e.message, true); }
}

function dialogoNotas(v) {
  abrirDialogo(`<div class="dlg-in"><h2>${L("Notas da candidatura", "Application notes")}</h2><p class="apoio">${esc(v.titulo)}, ${esc(v.empresa)}</p>
    <textarea class="entrada" id="notas-txt" placeholder="${L("Ex.: falei com a recrutadora em 12/01; teste técnico até sexta", "E.g. spoke with the recruiter on Jan 12; technical test due Friday")}">${esc(v.observacoes || "")}</textarea>
    <div class="dlg-acoes"><button class="btn btn-fantasma" data-fechar>${L("Cancelar", "Cancel")}</button><button class="btn btn-primario" id="salvar-notas">${L("Salvar notas", "Save notes")}</button></div></div>`);
  $("#salvar-notas").onclick = async () => {
    try { await api(`/api/vagas/${v.id}`, { metodo: "PATCH", corpo: { observacoes: $("#notas-txt").value } }); $("#dlg").close(); toast(L("Notas salvas.", "Notes saved.")); await paginaCandidaturas(); finalizarPagina(); }
    catch (e) { toast(e.message, true); }
  };
}

function dialogoManual() {
  abrirDialogo(`<form class="dlg-in" id="form-manual"><h2>${L("Adicionar vaga de outro site", "Add a job from another site")}</h2>
    <p class="apoio">${L("Achou uma vaga fora da busca? Cole o anúncio: a IA analisa do mesmo jeito.", "Found a job outside the search? Paste the ad and the AI analyses it the same way.")}</p>
    <label class="campo"><span>${L("Cargo", "Job title")}</span><input class="entrada" name="titulo" required></label>
    <label class="campo"><span>${L("Empresa", "Company")}</span><input class="entrada" name="empresa" required></label>
    <label class="campo"><span>${L("Link do anúncio", "Ad link")}</span><input class="entrada" name="url" type="url" placeholder="https://"></label>
    <label class="campo"><span>${L("Modelo", "Work model")}</span><select class="entrada" name="modelo"><option value="">${L("Não sei", "Not sure")}</option>${Object.keys(MODELOS).map((k) => `<option value="${k}">${nomeModelo(k)}</option>`).join("")}</select></label>
    <label class="campo"><span>${L("Texto do anúncio", "Job ad text")}</span><textarea class="entrada" name="descricao" required minlength="40" style="min-height:160px"></textarea></label>
    <div class="dlg-acoes"><button type="button" class="btn btn-fantasma" data-fechar>${L("Cancelar", "Cancel")}</button><button class="btn btn-primario" type="submit">${L("Analisar e adicionar", "Analyse and add")}</button></div></form>`);
  $("#form-manual").onsubmit = async (e) => {
    e.preventDefault();
    const f = e.target, b = $("button[type=submit]", f);
    if (f.descricao.value.trim().length < 40) return toast(L("Cole o texto do anúncio (pelo menos algumas linhas).", "Paste the ad text (at least a few lines)."), true);
    b.disabled = true; b.textContent = L("Analisando...", "Analysing...");
    try {
      await api("/api/vagas/manual", { metodo: "POST", corpo: { titulo: f.titulo.value, empresa: f.empresa.value, url: f.url.value, modelo: f.modelo.value, descricao: f.descricao.value } });
      $("#dlg").close(); await carregarMe(); toast(L("Vaga analisada e adicionada às salvas.", "Job analysed and added to saved.")); await paginaCandidaturas(); finalizarPagina();
    } catch (err) { toast(err.message, true); b.disabled = false; b.textContent = L("Analisar e adicionar", "Analyse and add"); }
  };
}

async function baixarExcel() {
  try {
    const r = await api(`/api/vagas/exportar.xlsx?lingua=${EN() ? "en" : "pt"}`, { bruto: true });
    const blob = await r.blob();
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `job-hunter-${L("vagas", "jobs")}-${new Date().toISOString().slice(0, 10)}.xlsx`;
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 2000);
  } catch (e) { toast(e.message, true); }
}

/* ---------------- painel */
async function paginaPainel() {
  const c = $("#conteudo");
  const d = await api("/api/painel");
  const barras = (pares) => {
    const max = Math.max(1, ...pares.map((p) => p[1]));
    return `<div class="barras">${pares.map(([k, n]) => `<div><span>${esc(k)}</span><span class="t"><i style="width:${(100 * n) / max}%"></i></span><b>${n}</b></div>`).join("")}</div>`;
  };
  const funil = STATUS_QUADRO.map((s) => [nomeStatus(s), d.por_status[s] || 0]);
  const faixas = [[L("80 a 100", "80 to 100"), d.faixas["80 a 100"]], [L("65 a 79", "65 to 79"), d.faixas["65 a 79"]], [L("50 a 64", "50 to 64"), d.faixas["50 a 64"]], [L("abaixo de 50", "below 50"), d.faixas["abaixo de 50"]]];
  const kpi = (n, rot, inv = false) => `<div class="kpi ${inv ? "inv" : ""}"><span class="rotulo">${rot}</span><div class="num">${n}</div></div>`;
  c.innerHTML = `${topoMovel()}<div class="pagina">
    <div class="cabeca"><div><h1 class="vazado">${L("Painel", "Dashboard")}</h1><p>${L("Como está a sua busca de emprego até aqui.", "How your job search is going so far.")}</p></div>
      <div class="acoes"><button class="btn btn-sec" id="btn-excel2">${icone.baixar}${L("Exportar para Excel", "Export to Excel")}</button></div></div>
    <div class="numeros">
      ${kpi(d.encontradas, L("Vagas encontradas", "Jobs found"), true)}
      ${kpi(d.candidaturas, L("Candidaturas enviadas", "Applications sent"))}
      ${kpi(d.entrevistas, L("Entrevistas ou propostas", "Interviews or offers"))}
      ${kpi(d.taxa_resposta + "%", L("Taxa de resposta", "Response rate") + " " + dica("resposta"))}
      ${kpi(d.indice_medio + "%", L("Match médio", "Average match") + " " + dica("match"))}
      ${kpi(d.salvas, L("Salvas para candidatar", "Saved to apply"))}
    </div>
    <div class="graficos">
      <div class="card"><h2>${L("Etapas das candidaturas", "Application stages")}</h2>${barras(funil)}</div>
      <div class="card"><h2>${L("Vagas por match", "Jobs by match")}</h2>${barras(faixas)}</div>
      <div class="card"><h2>${L("De onde vieram as vagas", "Where the jobs came from")}</h2>${Object.keys(d.por_fonte).length ? barras(Object.entries(d.por_fonte)) : `<p class="apoio" style="margin-top:12px">${L("Faça uma busca para ver as fontes.", "Run a search to see the sources.")}</p>`}</div>
      <div class="card"><h2>${L("Melhores para candidatar agora", "Best to apply for now")}</h2><div class="top-lista">${d.top.length ? d.top.map((v) =>
        `<a href="#vagas"><span class="n">${v.indice}%</span><span><b>${esc(v.titulo)}</b><small>${esc(v.empresa)}, ${esc(v.fonte)}</small></span></a>`).join("") : `<p class="apoio">${L("Nenhuma vaga nova ou salva no momento.", "No new or saved jobs right now.")}</p>`}</div></div>
    </div></div>`;
  $("#btn-excel2").onclick = baixarExcel;
}

/* ---------------- teste ATS: o currículo passa na triagem automática? */
async function paginaAts() {
  const c = $("#conteudo");
  c.innerHTML = `${topoMovel()}<div class="pagina">
    <div class="cabeca"><div><h1 class="vazado">${L("Teste ATS", "ATS check")}</h1>
      <p>${L("Veja o currículo como os sistemas de triagem leem: Gupy, Indeed, InfoJobs, LinkedIn e os usados por empresas de fora (Workday, Greenhouse, Lever).", "See your résumé the way screening systems read it: Gupy, Indeed, InfoJobs, LinkedIn and the ones companies abroad use (Workday, Greenhouse, Lever).")} ${dica("ats")}</p></div></div>
    <div class="ats-entrada">
      <div class="card"><h2>${L("1. Currículo", "1. Résumé")}</h2>
        <label class="solta solta-ats" id="solta-ats" tabindex="0"><span class="ic-envio">${icone.upload}</span><span class="ic-ok" aria-hidden="true">✓</span><b id="ats-tit">${L("Arraste o currículo aqui ou clique", "Drop your résumé here or click")}</b><small id="ats-arq">${L("PDF, Word, Markdown ou texto. O arquivo é lido e descartado.", "PDF, Word, Markdown or text. The file is read and discarded.")}</small>
          <input type="file" id="ats-pdf" accept=".pdf,.docx,.md,.txt" class="sr"></label>
        ${S.me?.tem_curriculo ? `<label class="marcar"><input type="checkbox" id="ats-salvo"> ${L("Usar o currículo salvo no meu perfil (sem checar contato)", "Use the résumé saved in my profile (contact not checked)")}</label>` : ""}</div>
      <div class="card"><h2>${L("2. Vaga (opcional)", "2. Job ad (optional)")} ${dica("palavras")}</h2>
        <textarea class="entrada" id="ats-vaga" rows="7" placeholder="${L("Cole o texto da vaga para ver quais palavras-chave faltam.", "Paste the job ad to see which keywords are missing.")}"></textarea></div>
    </div>
    <div class="acoes" style="margin:18px 0"><button class="btn btn-primario" id="ats-ir">${L("Testar meu currículo", "Check my résumé")}</button></div>
    <div id="ats-resultado"></div>
    <div class="card ats-adaptar"><div><h2>${L("Adaptar o currículo para outro idioma", "Adapt the résumé to another language")}</h2>
      <p class="apoio">${L("A IA reescreve no padrão de recrutamento do idioma, pronto para ATS e sem inventar nada. Usa o mesmo arquivo e a vaga acima, se houver.", "The AI rewrites it to that language's hiring standard, ATS-ready and without inventing anything. Uses the same file and job ad above, if any.")}</p></div>
      <div class="acoes">${[["en", "🇺🇸 English"], ["es", "🇪🇸 Español"], ["pt", "🇧🇷 Português"]].map(([k, n]) => `<button class="btn btn-sec" data-adaptar="${k}">${n}</button>`).join("")}</div></div>
    <div class="card ats-voz"><h2>${L("Criar um currículo falando", "Create a résumé by talking")}</h2>
      <p class="apoio">${L("Conte sua trajetória em voz alta (cargos, empresas, datas, ferramentas e resultados). Revise o texto e a IA monta um currículo pronto para ATS, só com o que você disse.", "Tell your career story out loud (roles, companies, dates, tools and results). Review the text and the AI builds an ATS-ready résumé using only what you said.")}</p>
      <div class="voz-linha"><label>${L("Idioma da fala", "Speech language")} <select class="entrada" id="voz-lingua"><option value="pt">Português</option><option value="en">English</option><option value="es">Español</option></select></label>
        <button class="btn btn-sec" id="voz-gravar">${L("🎙️ Começar a falar", "🎙️ Start talking")}</button></div>
      <small class="apoio" id="voz-estado"></small>
      <textarea class="entrada" id="voz-texto" rows="6" placeholder="${L("Sua fala aparece aqui. Você também pode digitar ou corrigir.", "Your speech shows up here. You can also type or fix it.")}"></textarea>
      <div class="voz-linha"><label>${L("Currículo em", "Résumé in")} <select class="entrada" id="voz-saida"><option value="pt">Português</option><option value="en">English</option><option value="es">Español</option></select></label>
        <button class="btn btn-primario" id="voz-gerar">${L("Gerar currículo", "Build résumé")}</button></div></div>
    </div>`;
  let arquivo = null;
  const zona = $("#solta-ats"), inp = $("#ats-pdf");
  const pegar = (f) => {
    if (!f) return;
    if (f.size > 5 * 1024 * 1024) return toast(L("O arquivo passa de 5 MB.", "The file is over 5 MB."), true);
    arquivo = f;
    zona.classList.remove("carregada"); void zona.offsetWidth; zona.classList.add("carregada");
    $("#ats-tit").textContent = L("Currículo carregado", "Résumé loaded");
    $("#ats-arq").textContent = `${f.name} · ${L("clique para trocar", "click to replace")}`;
    const s = $("#ats-salvo"); if (s) s.checked = false;
  };
  zona.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); inp.click(); } });
  ["dragenter", "dragover"].forEach((ev) => zona.addEventListener(ev, (e) => { e.preventDefault(); zona.classList.add("sobre"); }));
  ["dragleave", "drop"].forEach((ev) => zona.addEventListener(ev, (e) => { e.preventDefault(); zona.classList.remove("sobre"); }));
  zona.addEventListener("drop", (e) => pegar(e.dataTransfer.files[0]));
  inp.addEventListener("change", () => pegar(inp.files[0]));
  const lerBase64 = (f) => new Promise((ok, falha) => { const fr = new FileReader(); fr.onload = () => ok(String(fr.result).split(",")[1]); fr.onerror = () => falha(new Error(L("Não consegui abrir o arquivo.", "Could not open the file."))); fr.readAsDataURL(f); });
  const montarCorpo = async () => {
    const salvo = $("#ats-salvo")?.checked;
    if (!arquivo && !salvo) { toast(L("Escolha o arquivo do currículo ou marque o currículo salvo.", "Choose your résumé file or tick the saved résumé."), true); return null; }
    const corpo = { vaga: $("#ats-vaga").value, usar_salvo: !!salvo };
    if (!salvo) {
      corpo.nome = arquivo.name;
      if (/\.(txt|md|markdown)$/i.test(arquivo.name)) corpo.texto = await arquivo.text();
      else corpo.pdf_base64 = await lerBase64(arquivo);
    }
    return corpo;
  };
  $$("[data-adaptar]").forEach((b) => b.onclick = async () => {
    const corpo = await montarCorpo(); if (!corpo) return;
    corpo.idioma = b.dataset.adaptar;
    const r = $("#ats-resultado"), solta = ocupar(b);
    r.innerHTML = htmlLendo(L("A IA está adaptando o currículo.", "The AI is adapting your résumé."), 25);
    r.scrollIntoView({ behavior: "smooth", block: "center" });
    try { desenharAdaptado(await api("/api/ats/adaptar", { metodo: "POST", corpo })); } catch (e) { r.innerHTML = ""; toast(e.message, true); } finally { solta(); }
  });
  $("#ats-ir").onclick = async () => {
    const corpo = await montarCorpo(); if (!corpo) return;
    const r = $("#ats-resultado"), solta = ocupar($("#ats-ir"));
    r.innerHTML = htmlLendo(L("Lendo como um ATS leria e calculando as notas por plataforma...", "Reading it the way an ATS would and scoring each platform..."), 10);
    r.scrollIntoView({ behavior: "smooth", block: "center" });
    try { desenharAts(await api("/api/ats", { metodo: "POST", corpo })); } catch (e) { r.innerHTML = ""; toast(e.message, true); } finally { solta(); }
  };
  ligarVoz();
}

/* ---------------- currículo por voz: fala, revisa o texto e a IA monta o currículo */
function ligarVoz() {
  const Rec = window.SpeechRecognition || window.webkitSpeechRecognition;
  const btn = $("#voz-gravar"), txt = $("#voz-texto"), est = $("#voz-estado");
  if (!btn) return;
  if (!Rec) { btn.disabled = true; est.textContent = L("Seu navegador não tem ditado por voz (use Chrome ou Edge). Você pode digitar no campo.", "Your browser has no voice dictation (use Chrome or Edge). You can type in the box."); }
  let rec = null, gravando = false, base = "";
  btn.onclick = () => {
    if (gravando) { rec.stop(); return; }
    rec = new Rec();
    rec.lang = { pt: "pt-BR", en: "en-US", es: "es-ES" }[$("#voz-lingua").value] || "pt-BR";
    rec.continuous = true; rec.interimResults = true;
    base = txt.value ? txt.value.trimEnd() + " " : "";
    rec.onresult = (e) => { let fala = ""; for (let i = 0; i < e.results.length; i++) fala += e.results[i][0].transcript + " "; txt.value = base + fala.trim(); };
    rec.onerror = (e) => { est.textContent = e.error === "not-allowed" ? L("Permita o uso do microfone para ditar.", "Allow microphone access to dictate.") : L("O ditado parou. Clique para continuar.", "Dictation stopped. Click to continue."); };
    rec.onend = () => { gravando = false; btn.classList.remove("gravando"); btn.textContent = L("🎙️ Continuar falando", "🎙️ Keep talking"); };
    rec.start(); gravando = true; btn.classList.add("gravando"); btn.textContent = L("⏹ Parar", "⏹ Stop");
    est.textContent = L("Ouvindo... fale seus cargos, empresas, datas, ferramentas e resultados.", "Listening... say your roles, companies, dates, tools and results.");
  };
  $("#voz-gerar").onclick = async () => {
    const texto = txt.value.trim();
    if (texto.length < 200) return toast(L("Fale ou escreva um pouco mais (pelo menos umas 4 frases sobre a sua experiência).", "Say or write a bit more (at least 4 sentences about your experience)."), true);
    const r = $("#ats-resultado"), solta = ocupar($("#voz-gerar"));
    r.innerHTML = htmlLendo(L("A IA está montando o seu currículo.", "The AI is building your résumé."), 25);
    r.scrollIntoView({ behavior: "smooth", block: "center" });
    try { desenharAdaptado(await api("/api/ats/adaptar", { metodo: "POST", corpo: { texto, idioma: $("#voz-saida").value } })); } catch (e) { r.innerHTML = ""; toast(e.message, true); } finally { solta(); }
  };
}
const ROT_CV = { en: ["Summary", "Experience", "Education", "Certifications", "Skills", "Languages"],
  es: ["Perfil", "Experiencia", "Formación", "Certificaciones", "Competencias", "Idiomas"],
  pt: ["Resumo", "Experiência", "Formação", "Certificações", "Competências", "Idiomas"] };
function htmlCurriculo(cv) {
  const r = ROT_CV[cv.idioma] || ROT_CV.en, c = cv.contatos || {};
  const contato = [cv.local, c.email, c.telefone, c.linkedin].filter(Boolean).map(esc).join(" · ");
  const sec = (t, h) => (h ? `<h2>${t}</h2>${h}` : "");
  return `<!doctype html><html lang="${cv.idioma}"><head><meta charset="utf-8"><title>${esc(cv.nome || "CV")}</title><style>
    @page{size:A4;margin:16mm}body{font:10.5pt/1.45 Arial,Helvetica,sans-serif;color:#2b2622;max-width:780px;margin:24px auto;padding:0 16px}
    h1{font-size:22pt;margin:0;letter-spacing:.02em;text-transform:uppercase}.t{color:#B4604D;font-weight:bold;font-size:12pt;margin:2px 0 6px}.c{font-size:9.5pt;color:#5d544c}
    h2{font-size:10pt;letter-spacing:.12em;text-transform:uppercase;color:#B4604D;border-bottom:1px solid #d9d2c8;padding-bottom:3px;margin:16px 0 6px}
    .j{display:flex;justify-content:space-between;font-weight:bold;margin-top:8px}.j span{font-weight:normal;color:#5d544c;font-size:9.5pt}.e{font-style:italic;color:#5d544c;font-size:9.5pt}
    ul{margin:3px 0 0;padding-left:16px}li{margin:2px 0}p{margin:0}</style></head><body>
    <h1>${esc(cv.nome)}</h1><div class="t">${esc(cv.titulo)}</div><div class="c">${contato}</div>
    ${sec(r[0], cv.resumo ? `<p>${esc(cv.resumo)}</p>` : "")}
    ${sec(r[1], cv.experiencias.map((e) => `<div class="j">${esc(e.cargo)} <span>${esc(e.periodo)}</span></div><div class="e">${esc([e.empresa, e.local].filter(Boolean).join(" · "))}</div><ul>${e.topicos.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>`).join(""))}
    ${sec(r[2], cv.formacao.map((x) => `<p>${esc(x)}</p>`).join(""))}
    ${sec(r[3], cv.certificacoes.length ? `<p>${cv.certificacoes.map(esc).join(" · ")}</p>` : "")}
    ${sec(r[4], cv.competencias.length ? `<p>${cv.competencias.map(esc).join(" · ")}</p>` : "")}
    ${sec(r[5], cv.idiomas.length ? `<p>${cv.idiomas.map(esc).join(" · ")}</p>` : "")}
    </body></html>`;
}
function desenharAdaptado(cv) {
  const html = htmlCurriculo(cv);
  const nome = (cv.nome || "Curriculo").normalize("NFKD").replace(/[^\w ]/g, "").trim().replace(/\s+/g, "_");
  $("#ats-resultado").innerHTML = `<div class="card"><div class="ats-plat-topo"><h2>${L("Currículo adaptado", "Adapted résumé")} · ${cv.idioma.toUpperCase()}</h2></div>
    <p class="apoio">${L("Confira cada linha antes de enviar: a IA só reescreveu o que estava no seu currículo. Ajuste o que quiser no Word.", "Check every line before sending: the AI only rewrote what was in your résumé. Edit anything in Word.")}</p>
    <div class="acoes" style="margin:12px 0"><button class="btn btn-primario" id="cv-pdf">${L("Baixar PDF", "Download PDF")}</button><button class="btn btn-sec" id="cv-doc">${L("Baixar Word (.docx)", "Download Word (.docx)")}</button></div>
    <iframe class="cv-previa" title="${L("Prévia do currículo", "Résumé preview")}"></iframe></div>`;
  const fr = $(".cv-previa"); fr.srcdoc = html;
  const baixar = async (formato) => {
    try {
      const r = await fetch("/api/ats/exportar", { method: "POST", headers: { "Content-Type": "application/json", Authorization: "Bearer " + S.token, "X-Lang": JH.lingua }, body: JSON.stringify({ cv, formato }) });
      if (!r.ok) throw new Error(L("Não consegui gerar o arquivo.", "Could not create the file."));
      const a = document.createElement("a"); a.href = URL.createObjectURL(await r.blob()); a.download = `${nome}_${cv.idioma.toUpperCase()}.${formato}`; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 5000);
    } catch (e) { toast(e.message, true); }
  };
  $("#cv-pdf").onclick = () => baixar("pdf");
  $("#cv-doc").onclick = () => baixar("docx");
}
function blocoComparacao(d) {
  const a = d.anterior;
  if (!a) return `<p class="apoio" style="margin:-4px 0 14px">${L("Este é o seu primeiro teste. No próximo, o app compara as notas com este.", "This is your first check. Next time, the app compares the scores with this one.")}</p>`;
  const delta = (n) => (n > 0 ? `<b class="sobe">▲ ${n}</b>` : n < 0 ? `<b class="desce">▼ ${Math.abs(n)}</b>` : `<b class="igual">=</b>`);
  const quando = new Date(a.quando).toLocaleDateString(JH.lingua === "en" ? "en-US" : "pt-BR");
  const mudou = d.regras.filter((x) => a.regras && x.regra in a.regras && a.regras[x.regra] !== x.ok && x.ok !== null && a.regras[x.regra] !== null);
  return `<div class="card ats-compara"><h2>${L("Comparado com o teste anterior", "Compared with your previous check")}</h2>
    <p class="apoio">${L(`Anterior: ${esc(a.arquivo)}, em ${quando}, nota ${a.nota}.`, `Previous: ${esc(a.arquivo)}, on ${quando}, score ${a.nota}.`)}</p>
    <div class="compara-linhas"><div><span>${L("Nota geral", "Overall score")}</span><span>${a.nota} → <b>${d.nota_geral}</b></span>${delta(d.nota_geral - a.nota)}</div>
    ${d.plataformas.map((p) => (p.chave in (a.plataformas || {})) ? `<div><span>${esc(p.nome)}</span><span>${a.plataformas[p.chave]} → <b>${p.nota}</b></span>${delta(p.nota - a.plataformas[p.chave])}</div>` : "").join("")}</div>
    ${mudou.length ? `<ul class="compara-regras">${mudou.map((x) => `<li class="${x.ok ? "ok" : "nao"}">${x.ok ? L("Corrigido", "Fixed") : L("Piorou", "Got worse")}: ${esc(x.rotulo)}</li>`).join("")}</ul>` : ""}</div>`;
}
function desenharAts(d) {
  const cor = (n) => (n >= 80 ? "var(--lavanda)" : n >= 60 ? "var(--areia)" : "var(--rose)");
  const veredito = (n) => (n >= 80 ? L("Pronto para o ATS", "ATS-ready") : n >= 60 ? L("Passa, mas dá para melhorar", "Passes, with room to improve") : L("Risco de ser filtrado", "At risk of being filtered out"));
  const kw = d.regras.find((x) => x.regra === "palavras");
  const ia = d.ia;
  $("#ats-resultado").innerHTML = `
    <div class="ats-topo card">
      <div class="ats-anel" style="--p:${d.nota_geral};--c:${cor(d.nota_geral)}"><b>${d.nota_geral}</b><small>/100</small></div>
      <div><h2>${veredito(d.nota_geral)}</h2><p class="apoio">${L(`${d.aprovadas} de ${d.avaliadas} regras atendidas. A nota é a média das plataformas abaixo.`, `${d.aprovadas} of ${d.avaliadas} rules met. The score is the average of the platforms below.`)}</p></div></div>
    ${blocoComparacao(d)}
    <div class="ats-plataformas">${d.plataformas.map((p) => `<div class="card ats-plat"><div class="ats-plat-topo"><h3>${esc(p.nome)}</h3><b style="color:${cor(p.nota)}">${p.nota}</b></div>
      <div class="trilho"><i style="width:${Math.max(4, p.nota)}%;background:${cor(p.nota)}"></i></div>
      <ul>${p.dicas.map((x) => `<li>${esc(x)}</li>`).join("")}</ul></div>`).join("")}</div>
    <div class="graficos">
      <div class="card"><h2>${L("Checklist", "Checklist")}</h2><ul class="ats-regras">${d.regras.map((x) => `<li class="${x.ok === true ? "ok" : x.ok === false ? "nao" : "na"}">
        <span class="ic">${x.ok === true ? "✓" : x.ok === false ? "!" : "–"}</span><div><b>${esc(x.rotulo)}</b> <small>${esc(x.detalhe)}</small>${x.ok === false ? `<p>${esc(x.dica)}</p>` : ""}</div></li>`).join("")}</ul></div>
      <div class="card"><h2>${L("O que o ATS leu", "What the ATS read")}</h2>
        ${ia ? `<p class="ats-impressao">${esc(ia.primeira_impressao)}</p>
          <p><b>${L("Cargo identificado", "Detected title")}:</b> ${esc(ia.cargo_lido)} · <b>${L("Anos de experiência", "Years of experience")}:</b> ${ia.anos_experiencia}</p>
          ${ia.experiencias_lidas.length ? `<ul class="ats-exp">${ia.experiencias_lidas.map((e) => `<li><b>${esc(e.cargo)}</b> · ${esc(e.empresa)} <small>${esc(e.periodo)}</small></li>`).join("")}</ul>` : ""}` : ""}
        <p class="det-titulo">${L("Competências reconhecidas", "Skills recognized")}</p>
        <div class="fichas-lidas">${(ia?.competencias_lidas?.length ? ia.competencias_lidas : d.leitura.competencias_lidas).map((k) => `<span class="ficha">${esc(k)}</span>`).join("") || `<span class="apoio">${L("Nenhuma", "None")}</span>`}</div>
        ${kw && kw.faltando ? `<p class="det-titulo">${L("Palavras-chave da vaga que faltam", "Job keywords missing")}</p><div class="fichas-lidas">${kw.faltando.map((k) => `<span class="ficha falta">${esc(k)}</span>`).join("") || `<span class="apoio">${L("Nenhuma: ótimo!", "None: great!")}</span>`}</div>` : ""}
      </div></div>
    ${ia ? `<div class="graficos">
      <div class="card"><h2>${L("O que melhorar primeiro", "Fix these first")}</h2><ol class="ats-melhorias">${ia.melhorias.map((x) => `<li>${esc(x)}</li>`).join("")}</ol>
        ${ia.cargos_que_combina.length ? `<p class="det-titulo">${L("Cargos para buscar", "Roles to search for")}</p><div class="fichas-lidas">${ia.cargos_que_combina.map((k) => `<span class="ficha">${esc(k)}</span>`).join("")}</div>` : ""}</div>
      <div class="card"><h2>${L("Reescritas sugeridas", "Suggested rewrites")}</h2>${ia.reescritas.map((x) => `<div class="ats-reesc"><small>${L("Antes", "Before")}</small><p>${esc(x.antes)}</p><small>${L("Depois", "After")}</small><p class="depois">${esc(x.depois)}</p></div>`).join("") || `<p class="apoio">${L("Os tópicos já estão fortes.", "Your bullets are already strong.")}</p>`}
        <p class="apoio" style="margin-top:10px">${L("Revise: use só o que for verdade.", "Review: keep only what is true.")}</p></div></div>` : `<p class="apoio">${L("A revisão por IA não está disponível agora; o checklist acima já mostra o principal.", "The AI review is not available right now; the checklist above already covers the essentials.")}</p>`}`;
}

/* ---------------- arranque */
(async function () {
  JH.aplicarTextos();
  JH.aplicarTema();
  await carregarProvedores();
  const h = location.hash.slice(1);
  if (h.startsWith("sessao=")) {
    S.token = decodeURIComponent(h.slice(7));
    guardar.set("jh_token", S.token);
    history.replaceState(null, "", "/app");
  } else if (h.startsWith("erro=")) {
    const erros = { cancelado: ["Login cancelado.", "Sign-in cancelled."], expirado: ["O login demorou demais. Tente de novo.", "Sign-in took too long. Try again."],
      email: ["Sua conta precisa ter um e-mail confirmado.", "Your account needs a confirmed email."], provedor: ["Não foi possível entrar com esse serviço agora.", "Could not sign in with that service right now."] };
    history.replaceState(null, "", "/app#entrar");
    setTimeout(() => toast(L(...(erros[h.slice(5)] || erros.provedor)), true), 300);
  } else if (h === "convidado" && !S.token) {
    history.replaceState(null, "", "/app");
    mostrarAuth("cadastro");
    await entrarComoConvidado();
    finalizarPagina();
    return;
  }
  if (S.token) await iniciarApp();
  else mostrarAuth(location.hash === "#entrar" ? "entrar" : "cadastro");
  finalizarPagina();
})();
