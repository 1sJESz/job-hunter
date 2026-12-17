/* Tema (noturno/diurno) e idioma (pt/en), compartilhados pela página inicial e pelo aplicativo.
   Carregado no <head>, antes da pintura, para não piscar o tema errado. */
(function () {
  "use strict";
  const ler = (k) => { try { return localStorage.getItem(k); } catch { return null; } };
  const gravar = (k, v) => { try { localStorage.setItem(k, v); } catch { /* sem armazenamento */ } };
  const raiz = document.documentElement;
  const preferido = () => (window.matchMedia && matchMedia("(prefers-color-scheme: light)").matches ? "light" : "dark");
  const linguaNavegador = () => ((navigator.language || "pt").toLowerCase().startsWith("pt") ? "pt" : "en");

  const JH = {
    tema: ler("jh_tema") || preferido(),
    lingua: ler("jh_lingua") || linguaNavegador(),
    aplicarTema() {
      raiz.dataset.theme = JH.tema;
      document.querySelectorAll("[data-alternar=tema]").forEach((b) => {
        const escuro = JH.tema === "dark";
        b.innerHTML = escuro
          ? '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="4.5"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>'
          : '<svg viewBox="0 0 24 24"><path d="M20 14.5A8 8 0 019.5 4 8 8 0 1020 14.5z"/></svg>';
        const rot = JH.lingua === "en" ? (escuro ? "Switch to light mode" : "Switch to dark mode") : (escuro ? "Mudar para o modo diurno" : "Mudar para o modo noturno");
        b.setAttribute("aria-label", rot);
        b.title = rot;
      });
    },
    aplicarTextos(el) {
      const en = JH.lingua === "en";
      raiz.lang = en ? "en" : "pt-BR";
      (el || document).querySelectorAll("[data-en]").forEach((n) => {
        if (n.dataset.pt === undefined) n.dataset.pt = n.innerHTML;
        n.innerHTML = en ? n.dataset.en : n.dataset.pt;
      });
      (el || document).querySelectorAll("[data-en-placeholder]").forEach((n) => {
        if (n.dataset.ptPlaceholder === undefined) n.dataset.ptPlaceholder = n.placeholder;
        n.placeholder = en ? n.dataset.enPlaceholder : n.dataset.ptPlaceholder;
      });
      document.querySelectorAll("[data-alternar=lingua]").forEach((b) => {
        b.textContent = en ? "PT" : "EN";
        b.setAttribute("aria-label", en ? "Ver em português" : "View in English");
        b.title = b.getAttribute("aria-label");
      });
      if (document.body?.dataset.tituloPt) document.title = en ? document.body.dataset.tituloEn : document.body.dataset.tituloPt;
    },
    trocarTema() {
      JH.tema = JH.tema === "dark" ? "light" : "dark";
      gravar("jh_tema", JH.tema);
      JH.aplicarTema();
    },
    trocarLingua() {
      JH.lingua = JH.lingua === "en" ? "pt" : "en";
      gravar("jh_lingua", JH.lingua);
      JH.aplicarTextos();
      JH.aplicarTema();
      document.dispatchEvent(new CustomEvent("jh:lingua"));
    },
  };
  raiz.dataset.theme = JH.tema;
  raiz.lang = JH.lingua === "en" ? "en" : "pt-BR";
  window.JH = JH;
  document.addEventListener("click", (e) => {
    const b = e.target.closest("[data-alternar]");
    if (!b) return;
    if (b.dataset.alternar === "tema") JH.trocarTema();
    else JH.trocarLingua();
  });
  document.addEventListener("DOMContentLoaded", () => { JH.aplicarTextos(); JH.aplicarTema(); });
})();
