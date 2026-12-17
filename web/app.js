// Site local (etapa 7). Lê /api/progresso e /api/i18n; nenhum texto fixo aqui além de ids.
"use strict";

const estado = { i18n: null, progresso: null, saves: [] };
const $ = (id) => document.getElementById(id);
const fmtNum = (n, casas = 1) =>
  n.toLocaleString("pt-BR", { minimumFractionDigits: casas, maximumFractionDigits: casas });

function t(chave) {
  return (estado.i18n && estado.i18n.interface[chave]) || chave;
}
function nome(id) {
  if (!id) return "";
  const i = estado.i18n;
  return (i && (i.nomes[id] || i.categorias[id])) || id;
}
function el(tag, classe, texto) {
  const e = document.createElement(tag);
  if (classe) e.className = classe;
  if (texto !== undefined && texto !== null) e.textContent = texto;
  return e;
}

async function api(caminho, opcoes) {
  const r = await fetch(caminho, opcoes);
  const corpo = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(corpo.detail || `HTTP ${r.status}`);
  return corpo;
}

function status(texto, erro = false) {
  const s = $("status");
  s.textContent = texto || "";
  s.classList.toggle("erro", erro);
}

// --- topo ---------------------------------------------------------------------------

function formatarData(iso) {
  if (!iso) return "—";
  const d = new Date(iso);
  return isNaN(d) ? iso : d.toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" });
}

function preencherSeletor(atual) {
  const sel = $("seletor");
  sel.replaceChildren();
  for (const s of estado.saves) {
    const pct = s.percentual === null ? "?" : fmtNum(s.percentual) + "%";
    const auto = s.autosave ? " · auto" : "";
    const slot = s.nome.replace(/^.*_(SRDR3\w+)$/, "$1");
    const op = el("option", null, `${formatarData(s.data)} — ${s.missao || s.titulo} (${pct})${auto} · ${slot}`);
    op.value = s.nome;
    op.selected = s.nome === atual;
    sel.append(op);
  }
}

function desenharResumo(p) {
  const cab = p.cabecalho;
  $("resumo").hidden = false;
  const pct = cab.percentual;
  $("percentual").textContent = pct === null ? t("nao_lido") : fmtNum(pct) + "%";
  $("barra-total").style.width = (pct || 0) + "%";
  $("missao").textContent = cab.missao || cab.titulo;
  $("data").textContent = formatarData(cab.data);
  $("autosave").textContent = cab.autosave === null ? "—" : t(cab.autosave ? "sim" : "nao");
  const din = p.geral.dinheiro_centavos;
  const eDin = $("dinheiro");
  eDin.textContent = din === null ? t("nao_lido") : "$" + fmtNum(din / 100, 2);
  eDin.classList.toggle("nulo-texto", din === null);
  const corpo = p.leitura.corpo;
  $("corpo").textContent = t("corpo_" + corpo);
  $("corpo").classList.toggle("nulo-texto", corpo !== "lido");
  $("arquivo").textContent = `· ${t("arquivo")}: ${p.fonte.arquivo}`;
}

// --- categorias -----------------------------------------------------------------------

function barra(concluidos, total) {
  const b = el("div", "barra");
  const f = el("div");
  if (concluidos === null || !total) b.classList.add("nula");
  else f.style.width = (100 * concluidos) / total + "%";
  b.append(f);
  return b;
}

function contagem(concluidos, total) {
  if (total === null) return t("sem_catalogo");
  if (concluidos === null) return `${t("nao_lido")} · ${total}`;
  return `${concluidos}/${total}`;
}

function textoMinimo(g) {
  if (g.minimo_100 === 0) return t("nao_conta_100");
  if (g.minimo_100 === null) return t("minimo_nao_conferido");
  if (g.id === "cartas_de_cigarro") return `${t("minimo_100")}: ${t("conjunto_completo")}`;
  return `${t("minimo_100")}: ${g.minimo_100}`;
}

function itemLi(it) {
  const cls = it.concluido === true ? "ok" : it.concluido === false ? "pend" : "nulo";
  const li = el("li", "item " + cls);
  li.append(el("span", "marca " + cls));
  li.append(el("span", "nome", nome(it.id)));
  li.title = it.concluido === true ? t("concluido") : it.concluido === false ? t("pendente") : t("nao_lido");
  return li;
}

function listaItens(itens) {
  const ul = el("ul", "itens");
  itens.forEach((it) => ul.append(itemLi(it)));
  return ul;
}

function desenharGrupo(g) {
  const d = el("details", "grupo");
  d.open = g.lido;
  const s = el("summary");
  s.append(el("span", "nome-grupo", nome(g.id)));
  s.append(el("span", "contagem" + (g.lido ? "" : " nulo-texto"), contagem(g.concluidos, g.total)));
  s.append(barra(g.concluidos, g.total));
  d.append(s);

  const info = el("p", "info", textoMinimo(g));
  if (g.registros_no_save != null) {
    info.textContent += ` · save: ${g.registrados_no_save}/${g.registros_no_save} ${t("registrados")}`;
  }
  d.append(info);

  if (!g.itens.length) return d;
  if (g.itens.some((i) => i.conjunto)) {
    const porConjunto = new Map();
    for (const it of g.itens) {
      if (!porConjunto.has(it.conjunto)) porConjunto.set(it.conjunto, []);
      porConjunto.get(it.conjunto).push(it);
    }
    for (const [conj, itens] of porConjunto) {
      const lidos = itens.filter((i) => i.concluido !== null);
      const feitos = lidos.filter((i) => i.concluido).length;
      const sub = el("div", "conjunto" + (lidos.length && feitos === itens.length ? " completo" : ""));
      sub.append(el("h4", null, `${nome(conj)} — ${lidos.length ? feitos : "?"}/${itens.length}`));
      sub.append(listaItens(itens));
      d.append(sub);
    }
  } else {
    d.append(listaItens(g.itens));
  }
  return d;
}

function desenharCategoria(c) {
  const sec = el("section", "categoria");
  // a contagem da categoria só soma os grupos lidos, para não misturar "não lido" com pendente
  const lidos = c.grupos.filter((g) => g.lido && g.total !== null);
  const conc = lidos.length ? lidos.reduce((a, g) => a + (g.concluidos || 0), 0) : null;
  const tot = lidos.length ? lidos.reduce((a, g) => a + g.total, 0) : c.total;
  const cab = el("div", "cab-categoria");
  cab.append(el("h2", null, nome(c.id)));
  cab.append(el("span", "contagem" + (lidos.length ? "" : " nulo-texto"), contagem(conc, tot)));
  cab.append(barra(conc, tot));
  sec.append(cab);
  const naoLidos = c.grupos.length - lidos.length;
  if (lidos.length && naoLidos) {
    sec.append(el("p", "info", `${naoLidos} ${t("grupos_nao_lidos")}`));
  }
  if (!lidos.length) sec.classList.add("sem-leitura");
  c.grupos.forEach((g) => sec.append(desenharGrupo(g)));
  return sec;
}

function desenhar() {
  const p = estado.progresso;
  desenharResumo(p);
  $("filtros").hidden = false;
  const raiz = $("categorias");
  raiz.replaceChildren(...p.categorias.map(desenharCategoria));
  raiz.classList.toggle("so-pendentes", $("so-pendentes").checked);
}

// --- ações -----------------------------------------------------------------------------

async function carregar(save) {
  status(t("recarregando"));
  try {
    const q = save ? "?save=" + encodeURIComponent(save) : "";
    estado.progresso = await api("/api/progresso" + q);
    preencherSeletor(estado.progresso.fonte.arquivo);
    desenhar();
    status("");
  } catch (e) {
    status(`${t("erro")}: ${e.message}`, true);
  }
}

async function recarregar() {
  const botao = $("recarregar");
  botao.disabled = true;
  status(t("recarregando"));
  try {
    const atual = $("seletor").value;
    const q = atual ? "?save=" + encodeURIComponent(atual) : "";
    const p = await api("/api/recarregar" + q, { method: "POST" });
    estado.saves = await api("/api/saves");
    estado.progresso = p;
    preencherSeletor(p.fonte.arquivo);
    desenhar();
    const r = p.recarga || {};
    status(r.copiado ? `${(r.arquivos || []).length} ${t("copiados")}` : t(r.motivo || "sem_config"));
  } catch (e) {
    status(`${t("erro")}: ${e.message}`, true);
  } finally {
    botao.disabled = false;
  }
}

async function iniciar() {
  try {
    estado.i18n = await api("/api/i18n");
  } catch (e) {
    status(`i18n: ${e.message}`, true);
    return;
  }
  document.documentElement.lang = estado.i18n.idioma || "pt-BR";
  document.querySelectorAll("[data-t]").forEach((e) => (e.textContent = t(e.dataset.t)));
  document.title = t("titulo");
  $("seletor").addEventListener("change", (e) => carregar(e.target.value));
  $("recarregar").addEventListener("click", recarregar);
  $("so-pendentes").addEventListener("change", (e) =>
    $("categorias").classList.toggle("so-pendentes", e.target.checked));
  estado.saves = await api("/api/saves").catch(() => []);
  if (!estado.saves.length) {
    status(t("nenhum_save"), true);
    return;
  }
  await carregar(null);
}

iniciar();
