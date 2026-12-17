/* Job Hunter — aplicativo (sem framework) */
"use strict";

const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const urlSegura = (u) => (/^https?:\/\//i.test(u || "") ? u : "");

const guardar = {
  get(k) { try { return localStorage.getItem(k); } catch { return null; } },
  set(k, v) { try { v == null ? localStorage.removeItem(k) : localStorage.setItem(k, v); } catch { /* sem armazenamento */ } },
};

const S = { token: guardar.get("jh_token"), me: null, perfil: null, vagas: [], busca: null, fontes: [], timer: null,
  filtros: { lista: "todas", fonte: "", minimo: 0, ordem: "prioridade" } };

const STATUS_QUADRO = ["Salva", "Candidatada", "Entrevista", "Proposta", "Encerrada"];
const MODELOS = { remoto: "Remoto", hibrido: "Híbrido", presencial: "Presencial" };
const NIVEIS = ["Estágio", "Júnior", "Pleno", "Sênior", "Especialista", "Gestão"];

/* ---------------- utilidades */
function toast(msg, erro = false) {
  const t = $("#toast");
  t.textContent = msg;
  t.className = erro ? "on erro" : "on";
  clearTimeout(toast._t);
  toast._t = setTimeout(() => (t.className = ""), 4200);
}

async function api(caminho, { metodo = "GET", corpo, bruto = false } = {}) {
  let r;
  try {
    r = await fetch(caminho, {
      method: metodo,
      headers: { "Content-Type": "application/json", ...(S.token ? { Authorization: "Bearer " + S.token } : {}) },
      body: corpo ? JSON.stringify(corpo) : undefined,
    });
  } catch {
    throw new Error("Não foi possível falar com o servidor. Verifique sua internet e tente de novo.");
  }
  if (r.status === 401 && S.token) {
    sairLocal();
    throw new Error("Sua sessão expirou. Entre de novo.");
  }
  if (!r.ok) {
    let msg = `Erro ${r.status}`;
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
  if (h < 1) return "publicada agora há pouco";
  if (h < 24) return `publicada há ${Math.round(h)} h`;
  const dias = Math.round(h / 24);
  return dias === 1 ? "publicada ontem" : `publicada há ${dias} dias`;
}

function corMatch(n) { return n >= 80 ? "var(--verde)" : n >= 65 ? "#C9A85A" : n >= 50 ? "var(--lavanda-forte)" : "var(--rose)"; }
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

const topoMovel = () => `<div class="topo-movel"><a class="marca" href="/"><img class="marca-icone" src="/static/img/icone.svg" alt="">Job Hunter</a>
  <button class="btn btn-fantasma" data-acao="sair">Sair</button></div>`;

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
  $("#auth-titulo").textContent = c ? "Crie sua conta" : "Entre na sua conta";
  $("#auth-sub").textContent = c ? "Depois você envia o currículo e a primeira busca começa." : "Suas vagas e o seu perfil continuam onde você deixou.";
  $("#btn-auth").textContent = c ? "Criar conta" : "Entrar";
  $("input[name=senha]").autocomplete = c ? "new-password" : "current-password";
  $("#erro-auth").textContent = "";
  document.title = (c ? "Criar conta" : "Entrar") + " | Job Hunter";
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
    if (!dados.nome) return (erro.textContent = "Informe seu nome.");
  }
  if (!dados.email.includes("@")) return (erro.textContent = "Informe um e-mail válido.");
  if ((dados.senha || "").length < 6) return (erro.textContent = "A senha precisa ter pelo menos 6 caracteres.");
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

function sairLocal() {
  S.token = null; S.me = null; S.perfil = null; S.vagas = [];
  clearInterval(S.timer);
  guardar.set("jh_token", null);
  history.replaceState(null, "", "#entrar");
  mostrarAuth("entrar");
}
async function sair() {
  try { await api("/api/auth/sair", { metodo: "POST" }); } catch { /* já saiu */ }
  sairLocal();
}
$("#btn-sair").onclick = sair;

/* ---------------- início */
async function carregarMe() {
  S.me = await api("/api/me");
  $("#quem-nome").textContent = S.me.nome;
  const u = $("#uso-ia");
  if (S.me.ia) {
    const pct = Math.round((100 * S.me.ia_restante_hoje) / S.me.limite_ia_dia);
    u.innerHTML = `Análises com IA hoje: <b style="color:#F1EEE8">${S.me.ia_restante_hoje} de ${S.me.limite_ia_dia}</b> disponíveis<div class="trilho"><i style="width:${pct}%"></i></div>`;
  } else {
    u.innerHTML = "IA não configurada neste servidor. As vagas recebem a análise rápida por palavras-chave.";
  }
}

async function iniciarApp(rotaInicial) {
  try {
    await carregarMe();
  } catch (e) {
    if (!S.token) return;
    toast(e.message, true);
    return;
  }
  $("#tela-auth").hidden = true;
  $("#tela-app").hidden = false;
  try { S.fontes = await api("/api/fontes"); } catch { S.fontes = []; }
  const destino = rotaInicial || (S.me.tem_curriculo ? (location.hash.slice(1) || "vagas") : "perfil");
  if (location.hash.slice(1) !== destino) history.replaceState(null, "", "#" + destino);
  await rotear();
}

const ROTAS = { perfil: paginaPerfil, vagas: paginaVagas, candidaturas: paginaCandidaturas, painel: paginaPainel };
async function rotear() {
  if (!S.token) return mostrarAuth(location.hash === "#entrar" ? "entrar" : "cadastro");
  let rota = location.hash.slice(1);
  if (!ROTAS[rota]) rota = S.me?.tem_curriculo ? "vagas" : "perfil";
  $$(".menu a").forEach((a) => a.classList.toggle("ativo", a.dataset.rota === rota));
  document.title = { perfil: "Meu perfil", vagas: "Vagas encontradas", candidaturas: "Candidaturas", painel: "Painel" }[rota] + " | Job Hunter";
  clearInterval(S.timer);
  await ROTAS[rota]();
  $("#conteudo").focus({ preventScroll: true });
}
window.addEventListener("hashchange", () => {
  const h = location.hash.slice(1);
  if (!S.token) return mostrarAuth(h === "entrar" ? "entrar" : "cadastro");
  rotear();
});
document.addEventListener("click", (e) => { if (e.target.closest("[data-acao=sair]")) sair(); });

/* ---------------- perfil */
function fichas(id, valores, classe = "", placeholder = "Digite e tecle Enter") {
  return `<div class="fichas ${classe}" data-fichas="${id}">${valores.map((v) => fichaHtml(v)).join("")}
    <input aria-label="Adicionar" placeholder="${esc(placeholder)}"></div>`;
}
const fichaHtml = (v) => `<span class="ficha" data-v="${esc(v)}">${esc(v)}<button type="button" aria-label="Remover ${esc(v)}">×</button></span>`;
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
      if (e.key === "Backspace" && !inp.value) box.querySelector(".ficha:last-of-type")?.remove();
    });
    inp.addEventListener("blur", add);
    box.addEventListener("click", (e) => { if (e.target.matches(".ficha button")) e.target.parentElement.remove(); else inp.focus(); });
  });
}
const lerFichas = (box) => $$(".ficha", box).map((f) => f.dataset.v);

function zonaCurriculo(titulo, texto) {
  return `<label class="solta" id="solta" tabindex="0">
    ${icone.upload}<h2>${esc(titulo)}</h2><p>${esc(texto)}</p>
    <span class="btn btn-primario">Escolher arquivo PDF</span>
    <input type="file" id="arquivo-cv" accept=".pdf,.txt,application/pdf,text/plain" class="sr">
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
  if (arq.size > 5 * 1024 * 1024) return toast("O arquivo passa de 5 MB. Envie uma versão menor do PDF.", true);
  const ehTexto = arq.type === "text/plain" || /\.txt$/i.test(arq.name);
  const area = $("#area-cv");
  area.innerHTML = `<div class="lendo"><span class="giro"></span><div>A IA está lendo ${esc(arq.name)} e montando o seu perfil. Leva alguns segundos.</div></div>`;
  try {
    const corpo = { nome: arq.name };
    if (ehTexto) corpo.texto = await arq.text();
    else corpo.pdf_base64 = await new Promise((ok, falha) => {
      const fr = new FileReader();
      fr.onload = () => ok(String(fr.result).split(",")[1]);
      fr.onerror = () => falha(new Error("Não consegui abrir o arquivo."));
      fr.readAsDataURL(arq);
    });
    const novo = !S.me.tem_curriculo;
    S.perfil = await api("/api/curriculo", { metodo: "POST", corpo });
    await carregarMe();
    S.perfilNovo = novo;
    toast("Perfil montado a partir do seu currículo.");
    paginaPerfil(true);
  } catch (e) {
    toast(e.message, true);
    paginaPerfil();
  }
}

async function paginaPerfil(usarCache = false) {
  const c = $("#conteudo");
  if (!usarCache || !S.perfil) S.perfil = await api("/api/perfil");
  const p = S.perfil;
  if (!S.me.tem_curriculo) {
    c.innerHTML = `${topoMovel()}<div class="pagina"><div class="boas-vindas">
      <div><h1>Comece pelo seu currículo, ${esc((S.me.nome || "").split(" ")[0])}</h1>
        <p>A IA lê sua experiência, monta o perfil e define os cargos que combinam com você. Depois disso, a busca de vagas roda com um clique.</p></div>
      <div id="area-cv">${zonaCurriculo("Arraste o currículo aqui", "PDF com texto (não escaneado), até 5 MB.")}</div>
    </div></div>`;
    ligarCurriculo();
    return;
  }
  const ia = (p.perfil_motor || "").startsWith("IA");
  const fontesHtml = S.fontes.map((f) => `<label class="opcao"><input type="checkbox" name="fonte" value="${f.id}" ${p.fontes.includes(f.id) && f.ativa ? "checked" : ""} ${f.ativa ? "" : "disabled"}>
      <span>${esc(f.nome)}${f.ativa ? "" : " (precisa de chave)"}</span></label>`).join("");
  c.innerHTML = `${topoMovel()}<div class="pagina">
    <div class="cabeca"><div><h1>Meu perfil</h1><p>Montado a partir do currículo. A busca usa os cargos-alvo e as preferências daqui; ajuste o que quiser.</p></div>
      <span class="motor ${ia ? "" : "local"}"><i></i>${ia ? "Lido pela IA" : "Lido pela análise rápida"}</span></div>
    ${S.perfilNovo ? `<div class="chamada" style="margin-bottom:24px"><div><h2>Seu perfil está pronto</h2><p>Confira os cargos-alvo abaixo. Quando estiver tudo certo, comece a primeira busca.</p></div>
      <button class="btn btn-primario btn-grande" data-acao="salvar-buscar">${icone.busca}Buscar vagas agora</button></div>` : ""}
    <div class="painel-branco secao"><div class="arquivo"><div><b>${esc(p.curriculo_nome || "Currículo")}</b><br><span>${p.curriculo_caracteres.toLocaleString("pt-BR")} caracteres lidos${p.atualizado_em ? ", atualizado em " + new Date(p.atualizado_em).toLocaleDateString("pt-BR") : ""}</span></div>
      <label class="btn btn-claro">Trocar currículo<input type="file" id="arquivo-cv" accept=".pdf,.txt,application/pdf,text/plain" class="sr"></label></div>
      <div id="area-cv"></div></div>

    <form id="form-perfil">
    <div class="painel-branco secao"><h2>Como a IA leu você</h2><p class="apoio">Tudo aqui veio do currículo. Nada foi inventado; se algo estiver errado, corrija.</p>
      <div class="perfil-grade">
        <label class="campo">Nome<input class="entrada" name="nome" value="${esc(p.nome)}"></label>
        <label class="campo">Título profissional<input class="entrada" name="titulo" value="${esc(p.titulo)}"></label>
        <label class="campo">Senioridade<select class="entrada" name="senioridade">${NIVEIS.map((n) => `<option ${n === p.senioridade ? "selected" : ""}>${n}</option>`).join("")}</select></label>
        <label class="campo">Anos de experiência<input class="entrada" name="anos_experiencia" type="number" min="0" max="60" value="${p.anos_experiencia}"></label>
        <label class="campo inteiro">Resumo<textarea class="entrada" name="resumo">${esc(p.resumo)}</textarea></label>
        <div class="campo inteiro"><span>Cargos-alvo <small>os termos que a busca digita nos sites de vagas</small></span>${fichas("cargos_alvo", p.cargos_alvo, "alvo", "Adicionar cargo")}</div>
        <div class="campo"><span>Competências</span>${fichas("competencias", p.competencias)}</div>
        <div class="campo"><span>Ferramentas</span>${fichas("ferramentas", p.ferramentas)}</div>
        <div class="campo"><span>Combinação rara <small>o que, junto, poucas pessoas têm</small></span>${fichas("combinacao_rara", p.combinacao_rara, "rara")}</div>
        <div class="campo"><span>Idiomas <small>no formato Inglês: Avançado</small></span>${fichas("idiomas", p.idiomas.map((i) => i.idioma + (i.nivel ? ": " + i.nivel : "")))}</div>
        ${p.destaques.length ? `<div class="campo inteiro"><span>Resultados que a IA destacou</span><ul class="destaques">${p.destaques.map((d) => `<li>${esc(d)}</li>`).join("")}</ul></div>` : ""}
      </div></div>

    <div class="painel-branco secao"><h2>Preferências de busca</h2><p class="apoio">Vagas fora destas preferências não entram nos resultados.</p>
      <div class="perfil-grade">
        <div class="campo inteiro"><span>Modelos de trabalho</span><div class="opcoes">${Object.entries(MODELOS).map(([k, n]) =>
          `<label class="opcao"><input type="checkbox" name="modelo" value="${k}" ${p.modelos.includes(k) ? "checked" : ""}><span>${n}</span></label>`).join("")}</div></div>
        <div class="campo"><span>Cidades para vagas híbridas ou presenciais</span>${fichas("cidades", p.cidades, "", "Ex.: Fortaleza")}</div>
        <label class="campo">Pretensão mínima mensal (R$)<small>em CLT; vagas PJ são comparadas com desconto de 30%</small><input class="entrada" name="pretensao_minima" type="number" min="0" step="100" value="${p.pretensao_minima || ""}" placeholder="Ex.: 3500"></label>
        <div class="campo inteiro"><span>Vagas remotas de empresas de fora</span><div class="opcoes"><label class="opcao"><input type="checkbox" name="aceita_internacional" ${p.aceita_internacional ? "checked" : ""}><span>Incluir vagas internacionais que aceitam quem mora no Brasil</span></label></div></div>
        <div class="campo inteiro"><span>Onde buscar</span><div class="opcoes">${fontesHtml}</div></div>
      </div></div>

    <div class="salvar-barra"><button class="btn btn-claro" type="submit">Salvar perfil</button>
      <button class="btn btn-primario" type="button" data-acao="salvar-buscar">${icone.busca}Salvar e buscar vagas</button></div>
    </form></div>`;
  ligarFichas(c);
  $("#arquivo-cv").addEventListener("change", (e) => { if (e.target.files[0]) enviarCurriculo(e.target.files[0]); });
  $("#form-perfil").onsubmit = async (e) => { e.preventDefault(); if (await salvarPerfil()) toast("Perfil salvo."); };
  $$("[data-acao=salvar-buscar]", c).forEach((b) => (b.onclick = async () => {
    if (await salvarPerfil()) { S.perfilNovo = false; location.hash = "#vagas"; setTimeout(iniciarBusca, 50); }
  }));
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
    fontes: $$("input[name=fonte]:checked", f).map((i) => i.value),
  };
  if (!corpo.cargos_alvo.length) { toast("Inclua pelo menos um cargo-alvo: é o que a busca digita nos sites.", true); return false; }
  if (!corpo.modelos.length) { toast("Escolha pelo menos um modelo de trabalho.", true); return false; }
  if (!corpo.fontes.length) { toast("Escolha pelo menos um lugar para buscar.", true); return false; }
  try { S.perfil = await api("/api/perfil", { metodo: "PUT", corpo }); return true; }
  catch (e) { toast(e.message, true); return false; }
}

/* ---------------- busca e vagas encontradas */
function htmlChamada() {
  const b = S.busca, rodando = b && b.status === "rodando";
  const termos = (S.perfil?.cargos_alvo || []).map((t) => `<span>${esc(t)}</span>`).join("");
  if (!rodando) {
    const ultima = b ? `Última busca em ${new Date(b.criado_em).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" })}.` : "Você ainda não fez nenhuma busca.";
    return `<div class="chamada"><div><h2>Buscar novas vagas</h2><p>${ultima} A busca usa os cargos-alvo do seu perfil:</p><div class="termos">${termos}</div>
      ${b?.mensagem ? `<p class="aviso-fim">${esc(b.mensagem)}</p>` : ""}</div>
      <button class="btn btn-primario btn-grande" data-acao="buscar">${icone.busca}Buscar vagas</button></div>`;
  }
  const fontes = Object.values(b.fontes || {});
  const etapa = { preparando: "Preparando a busca", buscando: "Procurando nos sites de vagas", detalhando: "Abrindo os anúncios",
    analisando: "A IA está lendo as vagas e comparando com o seu currículo" }[b.etapa] || "Buscando";
  const pct = b.total_ia ? Math.round((100 * b.analisadas_ia) / b.total_ia) : b.etapa === "analisando" ? 5 : 0;
  return `<div class="chamada" aria-live="polite"><div style="grid-column:1/-1"><h2>${etapa}</h2>
    <p>${b.encontradas || 0} anúncios encontrados até agora${b.novas ? `, ${b.novas} novos para o seu perfil` : ""}.</p>
    <div class="progresso"><div class="etapas">${fontes.map((f) => `<div class="etapa-fonte"><b><span class="ponto ${f.status}"></span>${esc(f.nome)}</b>
      <small>${f.status === "buscando" ? "procurando" : f.status === "erro" ? esc(f.erro || "sem resposta") : `${f.n} anúncios`}</small></div>`).join("")}</div>
      ${b.etapa === "analisando" ? `<div><p style="margin:0 0 8px">${b.analisadas_ia} de ${b.total_ia} vagas analisadas pela IA</p><div class="barra-ia"><i style="width:${pct}%"></i></div></div>` : ""}
    </div></div></div>`;
}

async function iniciarBusca() {
  try {
    const r = await api("/api/buscas", { metodo: "POST" });
    S.busca = await api(`/api/buscas/${r.id}`);
    desenharChamada();
    acompanharBusca();
  } catch (e) { toast(e.message, true); }
}

function acompanharBusca() {
  clearInterval(S.timer);
  if (!S.busca || S.busca.status !== "rodando") return;
  S.timer = setInterval(async () => {
    try {
      S.busca = await api(`/api/buscas/${S.busca.id}`);
    } catch { return; }
    if (location.hash.slice(1) === "vagas") desenharChamada();
    if (S.busca.status !== "rodando") {
      clearInterval(S.timer);
      await carregarMe();
      if (location.hash.slice(1) === "vagas") { await carregarVagas(); desenharResultados(); }
      toast(S.busca.status === "erro" ? (S.busca.mensagem || "A busca parou.") : (S.busca.mensagem || "Busca concluída."), S.busca.status === "erro");
    }
  }, 1500);
}

function desenharChamada() {
  const z = $("#zona-busca");
  if (!z) return;
  z.innerHTML = htmlChamada();
  const b = $("[data-acao=buscar]", z);
  if (b) b.onclick = () => { b.disabled = true; iniciarBusca(); };
}

async function carregarVagas() {
  S.vagas = await api("/api/vagas");
  const n = S.vagas.filter((v) => v.status === "Encontrada").length;
  $("#cont-vagas").textContent = n ? String(n) : "";
}

async function paginaVagas() {
  const c = $("#conteudo");
  if (!S.me.tem_curriculo) { location.hash = "#perfil"; return; }
  [S.perfil, S.busca] = await Promise.all([S.perfil ? S.perfil : api("/api/perfil"), api("/api/buscas/ultima")]);
  await carregarVagas();
  c.innerHTML = `${topoMovel()}<div class="pagina">
    <div class="cabeca"><div><h1>Vagas encontradas</h1><p>Vagas reais, ordenadas pelo que vale mais a pena: o índice de match vezes a chance de você se destacar.</p></div></div>
    <div id="zona-busca"></div>
    <div class="filtros" role="group" aria-label="Filtros">
      <select class="entrada" id="f-lista" aria-label="Quais vagas"><option value="todas">Novas e salvas</option><option value="Encontrada">Só as novas</option><option value="Salva">Só as salvas</option></select>
      <select class="entrada" id="f-fonte" aria-label="Fonte"><option value="">Todas as fontes</option></select>
      <select class="entrada" id="f-minimo" aria-label="Match mínimo"><option value="0">Qualquer match</option><option value="50">Match a partir de 50%</option><option value="65">A partir de 65%</option><option value="80">A partir de 80%</option></select>
      <select class="entrada" id="f-ordem" aria-label="Ordenar"><option value="prioridade">Mais vale a pena</option><option value="indice">Maior match</option><option value="recentes">Mais recentes</option></select>
      <span class="conta" id="f-conta"></span>
    </div>
    <div class="resultados" id="resultados"></div></div>`;
  desenharChamada();
  const fontes = [...new Set(S.vagas.map((v) => v.fonte))].sort();
  $("#f-fonte").insertAdjacentHTML("beforeend", fontes.map((f) => `<option>${esc(f)}</option>`).join(""));
  const F = S.filtros;
  $("#f-lista").value = F.lista; $("#f-fonte").value = F.fonte; $("#f-minimo").value = String(F.minimo); $("#f-ordem").value = F.ordem;
  ["lista", "fonte", "minimo", "ordem"].forEach((k) => ($(`#f-${k}`).onchange = (e) => { F[k] = k === "minimo" ? Number(e.target.value) : e.target.value; desenharResultados(); }));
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
  if (F.ordem === "indice") lista.sort((a, b) => b.indice - a.indice);
  if (F.ordem === "recentes") lista.sort((a, b) => (b.publicado_em || b.criado_em).localeCompare(a.publicado_em || a.criado_em));
  $("#f-conta").textContent = lista.length ? `${lista.length} ${lista.length === 1 ? "vaga" : "vagas"}` : "";
  if (!lista.length) {
    const nunca = !S.vagas.length;
    caixa.innerHTML = `<div class="vazio-grande"><h2>${nunca ? "Nenhuma vaga ainda" : "Nenhuma vaga com esses filtros"}</h2>
      <p>${nunca ? "Clique em Buscar vagas. A IA procura nos sites, lê cada anúncio e compara com o seu currículo." : "Mude os filtros ou faça uma nova busca."}</p></div>`;
    return;
  }
  caixa.innerHTML = lista.map(cartaoVaga).join("");
}

function cartaoVaga(v) {
  const a = v.analise || {};
  const url = urlSegura(v.url);
  const modelo = MODELOS[v.modelo] || "";
  const salario = v.salario_texto || (a.salario_min || a.salario_max ? `R$ ${Math.round(a.salario_min || a.salario_max).toLocaleString("pt-BR")}${a.salario_max && a.salario_min && a.salario_max !== a.salario_min ? " a " + Math.round(a.salario_max).toLocaleString("pt-BR") : ""}${a.salario_estimado ? " (estimado)" : ""}` : "");
  const bolas = [1, 2, 3, 4, 5].map((i) => `<i class="${i <= v.chance ? "on" : ""}"></i>`).join("");
  const lista = (xs, vazio) => (xs?.length ? xs.map((x) => `<li>${esc(x)}</li>`).join("") : `<li class="vazio">${vazio}</li>`);
  const partes = v.partes || {};
  const pesos = { cargo: 30, ferramentas: 20, salario: 15, modelo: 15, senioridade: 10, idioma: 10 };
  const nomes = { cargo: "Cargo", ferramentas: "Ferramentas", salario: "Salário", modelo: "Modelo", senioridade: "Senioridade", idioma: "Idioma" };
  const ajuste = Math.max(-15, (a.penalidades || []).reduce((s, p) => s + Number(p[1] || 0), 0));
  const salva = v.status === "Salva";
  return `<article class="vaga ${salva ? "salva" : ""}" data-id="${v.id}">
    <div class="medidor"><div class="pct">${v.indice}<small>%</small></div><div class="faixa">${esc(v.faixa)}</div><div class="trilho"><i style="width:${Math.max(4, v.indice)}%;background:${corMatch(v.indice)}"></i></div></div>
    <div class="vaga-corpo">
      <div class="vaga-topo"><div><h3>${url ? `<a href="${esc(url)}" target="_blank" rel="noopener">${esc(v.titulo)}</a>` : esc(v.titulo)}</h3><div class="empresa">${esc(v.empresa)}</div></div>
        <span class="chance" title="${esc(v.motivo_chance)}">Chance de destaque <span class="bolas" aria-label="${v.chance} de 5">${bolas}</span></span></div>
      <div class="metas">
        <span class="meta fonte">${esc(v.fonte)}</span>
        ${v.local || modelo ? `<span class="meta">${icone.local}${esc([modelo, v.local].filter(Boolean).join(", "))}</span>` : ""}
        ${a.contrato && a.contrato !== "Não informado" ? `<span class="meta">${esc(a.contrato)}</span>` : ""}
        ${salario ? `<span class="meta">${icone.dinheiro}${esc(salario)}</span>` : ""}
        ${v.candidatos != null ? `<span class="meta">${icone.pessoas}${v.candidatos} candidatos</span>` : ""}
        ${relTempo(v.publicado_em) ? `<span class="meta">${icone.relogio}${relTempo(v.publicado_em)}</span>` : ""}
        ${a.ia ? "" : `<span class="meta rapida" title="${esc(a.motor)}">Análise rápida</span>`}
      </div>
      ${a.resumo_vaga ? `<p class="resumo-vaga">${esc(a.resumo_vaga)}</p>` : ""}
      ${a.encaixe ? `<p class="encaixe">${esc(a.encaixe)}</p>` : ""}
      <div class="forca">
        <div class="forte"><h4>Você é forte em</h4><ul>${lista(a.pontos_fortes, "Nada do currículo bate diretamente com o anúncio.")}</ul></div>
        <div class="fraco"><h4>Pontos de atenção</h4><ul>${lista(a.pontos_fracos, "Nenhuma lacuna importante.")}</ul></div>
      </div>
      <div class="vaga-acoes">
        ${salva ? `<button class="btn btn-claro" data-v="Encontrada">Remover dos salvos</button>` : `<button class="btn btn-primario" data-v="Salva">Salvar vaga</button>`}
        <button class="btn btn-claro" data-carta>Mensagem de candidatura</button>
        ${url ? `<a class="btn btn-claro" href="${esc(url)}" target="_blank" rel="noopener">Abrir anúncio ${icone.externo}</a>` : ""}
        <span class="direita">
          ${!a.ia && S.me?.ia ? `<button class="btn btn-fantasma" data-reanalisar>Analisar com IA</button>` : ""}
          <button class="btn btn-fantasma" data-v="Candidatada">Já me candidatei</button>
          <button class="btn btn-fantasma" data-v="Descartada">Descartar</button></span>
      </div>
      <details class="detalhes"><summary>Requisitos e como o match foi calculado</summary>
        <div class="det-grade">
          <div>${a.requisitos?.length ? `<p class="det-titulo">Requisitos da vaga x seu currículo</p><table class="reqs"><tbody>${a.requisitos.map((r) =>
            `<tr><td><span class="st ${r.atende}" title="${r.atende === "sim" ? "atende" : r.atende === "parcial" ? "atende em parte" : "não aparece"}">${r.atende === "sim" ? "✓" : r.atende === "parcial" ? "~" : "×"}</span></td>
            <td>${esc(r.requisito)}<div class="ev">${esc(r.evidencia)}</div></td></tr>`).join("")}</tbody></table>` : ""}
            ${a.palavras_chave_faltando?.length ? `<p class="det-titulo">Palavras-chave para incluir no currículo, se forem verdade</p><div class="palavras">${a.palavras_chave_faltando.map((k) => `<span>${esc(k)}</span>`).join("")}</div>` : ""}
            ${a.dica ? `<p class="det-titulo">Dica para a candidatura</p><p style="font-size:14px">${esc(a.dica)}</p>` : ""}</div>
          <div><p class="det-titulo">Como chegamos a ${v.indice}%</p><div class="conta-match">${Object.keys(pesos).map((k) =>
            `<div><span>${nomes[k]}</span><span class="t"><i style="width:${Math.round((100 * (partes[k] || 0)) / pesos[k])}%"></i></span><b>${Math.round(partes[k] || 0)}/${pesos[k]}</b></div>`).join("")}
            <div><span>Ajustes</span><span></span><b>${ajuste}</b></div></div>
            <p class="nota-texto">Ajustes descontam até 15 pontos pelos requisitos obrigatórios que o currículo não mostra.${a.salario_estimado ? " O salário foi estimado pela IA e vale 80% da nota." : ""}</p>
            <p class="det-titulo">Chance de destaque: ${v.chance} de 5</p><p class="nota-texto" style="margin-top:0">${esc(v.motivo_chance)}.</p>
            <p class="nota-texto">${esc(a.motor || "")}</p></div>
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
      toast({ Salva: "Vaga salva. Ela também aparece em Candidaturas.", Candidatada: "Marcada como candidatada.", Descartada: "Vaga descartada.", Encontrada: "Removida dos salvos." }[novo]);
      await carregarVagas();
      desenharResultados();
    } catch (err) { toast(err.message, true); bStatus.disabled = false; }
  }
  if (e.target.closest("[data-carta]")) abrirCarta(v);
  const re = e.target.closest("[data-reanalisar]");
  if (re) {
    re.disabled = true; re.textContent = "Analisando...";
    try { Object.assign(v, await api(`/api/vagas/${id}/analisar`, { metodo: "POST" })); await carregarMe(); desenharResultados(); toast("Vaga analisada pela IA."); }
    catch (err) { toast(err.message, true); re.disabled = false; re.textContent = "Analisar com IA"; }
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
  abrirDialogo(`<div class="dlg-in"><h2>Mensagem de candidatura</h2><p class="apoio">${esc(v.titulo)}, ${esc(v.empresa)}</p>
    <div class="lendo"><span class="giro"></span>Escrevendo com base no seu currículo e no anúncio...</div></div>`);
  try {
    const r = await api(`/api/vagas/${v.id}/carta`, { metodo: "POST" });
    await carregarMe();
    const url = urlSegura(v.url);
    abrirDialogo(`<div class="dlg-in"><h2>Mensagem de candidatura</h2><p class="apoio">${esc(v.titulo)}, ${esc(v.empresa)}. Revise antes de enviar.</p>
      <label class="campo">Assunto<input class="entrada" id="carta-assunto" value="${esc(r.assunto)}"></label>
      <label class="campo">Mensagem<textarea class="entrada" id="carta-msg" style="min-height:260px">${esc(r.mensagem)}</textarea></label>
      <p class="nota-texto" style="margin:0">${esc(r.motor)}</p>
      <div class="dlg-acoes"><button class="btn btn-fantasma" data-fechar>Fechar</button>
        ${url ? `<a class="btn btn-claro" href="${esc(url)}" target="_blank" rel="noopener">Abrir anúncio ${icone.externo}</a>` : ""}
        <button class="btn btn-primario" id="copiar">Copiar mensagem</button></div></div>`);
    $("#copiar").onclick = async () => {
      const txt = `${$("#carta-assunto").value}\n\n${$("#carta-msg").value}`;
      try { await navigator.clipboard.writeText(txt); toast("Mensagem copiada."); }
      catch { $("#carta-msg").select(); toast("Selecionei o texto: copie com Ctrl+C."); }
    };
  } catch (e) {
    abrirDialogo(`<div class="dlg-in"><h2>Não deu para escrever a mensagem</h2><p>${esc(e.message)}</p><div class="dlg-acoes"><button class="btn btn-primario" data-fechar>Fechar</button></div></div>`);
  }
}

/* ---------------- candidaturas */
async function paginaCandidaturas() {
  const c = $("#conteudo");
  await carregarVagas();
  const doQuadro = S.vagas.filter((v) => STATUS_QUADRO.includes(v.status));
  c.innerHTML = `${topoMovel()}<div class="pagina" style="max-width:1280px">
    <div class="cabeca"><div><h1>Candidaturas</h1><p>Arraste os cartões conforme o processo avança. Vagas salvas na busca entram aqui automaticamente.</p></div>
      <div class="acoes"><button class="btn btn-claro" id="btn-manual">Adicionar vaga de outro site</button>
      <button class="btn btn-primario" id="btn-excel">${icone.baixar}Exportar para Excel</button></div></div>
    ${doQuadro.length ? "" : `<div class="vazio-grande" style="margin-bottom:20px"><h2>Seu quadro está vazio</h2><p>Salve vagas em Vagas encontradas ou adicione uma vaga que você achou em outro lugar.</p><a class="btn btn-primario" href="#vagas">Ver vagas encontradas</a></div>`}
    <div class="quadro">${STATUS_QUADRO.map((s) => {
      const vs = doQuadro.filter((v) => v.status === s);
      return `<section class="coluna" data-status="${s}" aria-label="${s}"><h3>${s === "Salva" ? "Salvas" : s === "Candidatada" ? "Candidatadas" : s === "Entrevista" ? "Em entrevista" : s === "Proposta" ? "Proposta" : "Encerradas"}<span>${vs.length}</span></h3>
        ${vs.map(miniCartao).join("")}</section>`;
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
  $$(".mini select").forEach((s) => (s.onchange = () => mover(Number(s.closest(".mini").dataset.id), s.value)));
  $$(".mini [data-notas]").forEach((b) => (b.onclick = () => dialogoNotas(S.vagas.find((v) => v.id === Number(b.closest(".mini").dataset.id)))));
  $$(".mini [data-carta-mini]").forEach((b) => (b.onclick = () => abrirCarta(S.vagas.find((v) => v.id === Number(b.closest(".mini").dataset.id)))));
}

function miniCartao(v) {
  const url = urlSegura(v.url);
  return `<div class="mini" draggable="true" data-id="${v.id}">
    <div class="mini-topo"><b>${esc(v.titulo)}</b><span class="n" title="Índice de match">${v.indice}%</span></div>
    <div class="e">${esc(v.empresa)}, ${esc(v.fonte)}</div>
    ${v.observacoes ? `<div style="font-size:12.5px;color:var(--tinta-2)">${esc(v.observacoes.slice(0, 90))}${v.observacoes.length > 90 ? "..." : ""}</div>` : ""}
    <select aria-label="Mudar etapa">${STATUS_QUADRO.map((s) => `<option ${s === v.status ? "selected" : ""}>${s}</option>`).join("")}<option value="Descartada">Remover do quadro</option></select>
    <div class="links">${url ? `<a href="${esc(url)}" target="_blank" rel="noopener">Anúncio</a>` : ""}<button data-carta-mini>Mensagem</button><button data-notas>Notas</button></div></div>`;
}

async function mover(id, status) {
  try { await api(`/api/vagas/${id}`, { metodo: "PATCH", corpo: { status } }); await paginaCandidaturas(); }
  catch (e) { toast(e.message, true); }
}

function dialogoNotas(v) {
  abrirDialogo(`<div class="dlg-in"><h2>Notas da candidatura</h2><p class="apoio">${esc(v.titulo)}, ${esc(v.empresa)}</p>
    <textarea class="entrada" id="notas-txt" placeholder="Ex.: falei com a recrutadora em 12/01; teste técnico até sexta">${esc(v.observacoes || "")}</textarea>
    <div class="dlg-acoes"><button class="btn btn-fantasma" data-fechar>Cancelar</button><button class="btn btn-primario" id="salvar-notas">Salvar notas</button></div></div>`);
  $("#salvar-notas").onclick = async () => {
    try { await api(`/api/vagas/${v.id}`, { metodo: "PATCH", corpo: { observacoes: $("#notas-txt").value } }); $("#dlg").close(); toast("Notas salvas."); paginaCandidaturas(); }
    catch (e) { toast(e.message, true); }
  };
}

function dialogoManual() {
  abrirDialogo(`<form class="dlg-in" id="form-manual"><h2>Adicionar vaga de outro site</h2>
    <p class="apoio">Achou uma vaga fora da busca? Cole o anúncio: a IA analisa do mesmo jeito.</p>
    <label class="campo">Cargo<input class="entrada" name="titulo" required></label>
    <label class="campo">Empresa<input class="entrada" name="empresa" required></label>
    <label class="campo">Link do anúncio<input class="entrada" name="url" type="url" placeholder="https://"></label>
    <label class="campo">Modelo<select class="entrada" name="modelo"><option value="">Não sei</option><option value="remoto">Remoto</option><option value="hibrido">Híbrido</option><option value="presencial">Presencial</option></select></label>
    <label class="campo">Texto do anúncio<textarea class="entrada" name="descricao" required minlength="40" style="min-height:160px"></textarea></label>
    <div class="dlg-acoes"><button type="button" class="btn btn-fantasma" data-fechar>Cancelar</button><button class="btn btn-primario" type="submit">Analisar e adicionar</button></div></form>`);
  $("#form-manual").onsubmit = async (e) => {
    e.preventDefault();
    const f = e.target, b = $("button[type=submit]", f);
    if (f.descricao.value.trim().length < 40) return toast("Cole o texto do anúncio (pelo menos algumas linhas).", true);
    b.disabled = true; b.textContent = "Analisando...";
    try {
      await api("/api/vagas/manual", { metodo: "POST", corpo: { titulo: f.titulo.value, empresa: f.empresa.value, url: f.url.value, modelo: f.modelo.value, descricao: f.descricao.value } });
      $("#dlg").close(); await carregarMe(); toast("Vaga analisada e adicionada às salvas."); paginaCandidaturas();
    } catch (err) { toast(err.message, true); b.disabled = false; b.textContent = "Analisar e adicionar"; }
  };
}

async function baixarExcel() {
  try {
    const r = await api("/api/vagas/exportar.xlsx", { bruto: true });
    const blob = await r.blob();
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `job-hunter-vagas-${new Date().toISOString().slice(0, 10)}.xlsx`;
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 2000);
  } catch (e) { toast(e.message, true); }
}

/* ---------------- painel */
async function paginaPainel() {
  const c = $("#conteudo");
  const d = await api("/api/painel");
  const barras = (obj) => {
    const max = Math.max(1, ...Object.values(obj));
    return `<div class="barras">${Object.entries(obj).map(([k, n]) => `<div><span>${esc(k)}</span><span class="t"><i style="width:${(100 * n) / max}%"></i></span><b>${n}</b></div>`).join("")}</div>`;
  };
  const funil = Object.fromEntries(["Salva", "Candidatada", "Entrevista", "Proposta", "Encerrada"].map((s) => [s, d.por_status[s] || 0]));
  c.innerHTML = `${topoMovel()}<div class="pagina">
    <div class="cabeca"><div><h1>Painel</h1><p>Como está a sua busca de emprego até aqui.</p></div>
      <div class="acoes"><button class="btn btn-claro" id="btn-excel2">${icone.baixar}Exportar para Excel</button></div></div>
    <div class="numeros">
      <div class="numero-k"><b>${d.encontradas}</b><span>vagas encontradas</span></div>
      <div class="numero-k"><b>${d.candidaturas}</b><span>candidaturas enviadas</span></div>
      <div class="numero-k"><b>${d.entrevistas}</b><span>em entrevista ou proposta</span></div>
      <div class="numero-k"><b>${d.taxa_resposta}%</b><span>taxa de resposta</span></div>
      <div class="numero-k"><b>${d.indice_medio}%</b><span>match médio</span></div>
      <div class="numero-k"><b>${d.salvas}</b><span>salvas para candidatar</span></div>
    </div>
    <div class="graficos">
      <div class="painel-branco"><h2 style="font-size:16px">Etapas das candidaturas</h2>${barras(funil)}</div>
      <div class="painel-branco"><h2 style="font-size:16px">Vagas por match</h2>${barras(d.faixas)}</div>
      <div class="painel-branco"><h2 style="font-size:16px">De onde vieram as vagas</h2>${Object.keys(d.por_fonte).length ? barras(d.por_fonte) : '<p class="apoio" style="margin-top:12px">Faça uma busca para ver as fontes.</p>'}</div>
      <div class="painel-branco"><h2 style="font-size:16px">Melhores para candidatar agora</h2><div class="top-lista">${d.top.length ? d.top.map((v) =>
        `<a href="#vagas"><span class="n">${v.indice}%</span><span><b>${esc(v.titulo)}</b><small>${esc(v.empresa)}, ${esc(v.fonte)}</small></span></a>`).join("") : '<p class="apoio">Nenhuma vaga nova ou salva no momento.</p>'}</div></div>
    </div></div>`;
  $("#btn-excel2").onclick = baixarExcel;
}

/* ---------------- arranque */
(async function () {
  if (S.token) await iniciarApp();
  else mostrarAuth(location.hash === "#entrar" ? "entrar" : "cadastro");
})();
