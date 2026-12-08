"""Glue PyScript: legge i controlli, chiama calcolo.py / grafico.py e disegna
con Plotly.js. Tutta la matematica sta nei moduli puri."""

import asyncio
import math
from urllib.parse import parse_qsl, urlencode

from pyscript import document, window
from pyscript.ffi import create_proxy, to_js

import calcolo as c
import esempi as E
import grafico as g

# ---------------------------------------------------------------------------
# Stato
# ---------------------------------------------------------------------------

STATO = dict(tipo="funz", punto="x0", x0=0.0, lato="entrambi", limite="finito",
             L=1.0, L_tex="1", eps=0.1, modo="auto", delta=0.1, N=10, M=10.0,
             n_max=200, zoom=False, vista=None, vista_utente=None)
APP = dict(f=None, testo="", esempio=None, sympy=False, L_auto=False,
           disegno_in_coda=False, uirev=0, anima=False, anima_t0=0.0,
           ignora_relayout=False)

# scale (logaritmiche) degli slider: valore = lo · (hi/lo)^(s/1000)
SCALE = {"eps": (1e-3, 10.0), "K": (0.1, 1e5), "delta": (1e-4, 2.0), "M": (1e-2, 1e6)}


def el(id_):
    return document.getElementById(id_)


def da_slider(s, scala):
    lo, hi = SCALE[scala]
    return lo * (hi / lo) ** (float(s) / 1000.0)


def a_slider(v, scala):
    lo, hi = SCALE[scala]
    v = min(max(v, lo), hi)
    return round(1000.0 * math.log(v / lo) / math.log(hi / lo))


def scala_eps():
    return "eps" if STATO["limite"] == "finito" else "K"


def scala_par():
    return "delta" if STATO["punto"] == "x0" else "M"


def tema():
    return "scuro"  # tema unico


def opzioni(**kw):
    return to_js(kw)


# ---------------------------------------------------------------------------
# Sympy (caricamento lazy)
# ---------------------------------------------------------------------------

async def assicura_sympy():
    """Carica sympy solo la prima volta che serve (funzione personalizzata o
    calcolo automatico di L). Mostra lo stato del caricamento."""
    if APP["sympy"]:
        return
    imposta_stato("caricamento", "Carico sympy per leggere la tua funzione…")
    import pyodide_js  # API JS di Pyodide

    await pyodide_js.loadPackage(to_js(["sympy"]))
    import sympy  # noqa: F401

    APP["sympy"] = True
    imposta_stato("pronto", "🐍 Python pronto · sympy caricato")


def imposta_stato(classe, testo):
    s = el("stato-py")
    s.className = f"stato {classe}"
    spinner = '<span class="spinner" aria-hidden="true"></span> ' if classe == "caricamento" else ""
    s.innerHTML = spinner + testo


# ---------------------------------------------------------------------------
# Lettura / scrittura dei controlli
# ---------------------------------------------------------------------------

def radio(nome):
    for r in document.querySelectorAll(f'input[name="{nome}"]'):
        if r.checked:
            return r.value
    return None


def set_radio(nome, valore):
    for r in document.querySelectorAll(f'input[name="{nome}"]'):
        r.checked = r.value == valore


def numero(id_, predefinito):
    try:
        v = float(el(id_).value)
        return v if math.isfinite(v) else predefinito
    except (TypeError, ValueError):
        return predefinito


def scrivi_controlli():
    """Allinea i controlli allo STATO (dopo esempio, link, animazione…)."""
    s = STATO
    set_radio("tipo", s["tipo"])
    set_radio("modo", s["modo"])
    el("inp-expr").value = APP["testo"]
    el("sel-punto").value = s["punto"]
    el("inp-x0").value = repr_num(s["x0"])
    el("sel-lato").value = s["lato"]
    el("sel-limite").value = s["limite"]
    el("inp-L").value = repr_num(s["L"])
    el("chk-zoom").checked = s["zoom"]
    el("chk-Lauto").checked = APP["L_auto"]
    el("rng-eps").value = a_slider(s["eps"], scala_eps())
    el("rng-nmax").value = s["n_max"]
    el("out-eps").value = c.fmt(s["eps"])
    el("out-nmax").value = str(s["n_max"])
    aggiorna_slider_par()
    el("sel-esempio").value = APP["esempio"] or ""
    aggiorna_visibilita()


def repr_num(v):
    return f"{v:.12g}"


def aggiorna_slider_par():
    r = el("rng-par")
    if STATO["tipo"] == "succ":
        r.min, r.max, r.step = 0, STATO["n_max"], 1
        STATO["N"] = min(int(STATO["N"]), STATO["n_max"])
        r.value = STATO["N"]
    else:
        r.min, r.max, r.step = 0, 1000, 1
        sc = scala_par()
        r.value = a_slider(STATO["delta"] if sc == "delta" else STATO["M"], sc)


def aggiorna_visibilita():
    s = STATO
    succ = s["tipo"] == "succ"
    el("lbl-expr").textContent = "aₙ =" if succ else "f(x) ="
    el("inp-expr").placeholder = "es. (1+1/n)^n" if succ else "es. sin(x)/x"
    el("riga-punto").hidden = succ
    el("campo-x0").hidden = s["punto"] != "x0"
    el("campo-lato").hidden = s["punto"] != "x0"
    el("campo-L").hidden = s["limite"] != "finito"
    el("campo-nmax").hidden = not succ
    el("campo-par").hidden = s["modo"] == "auto"
    el("lbl-eps").textContent = "ε" if s["limite"] == "finito" else "K"
    el("lbl-par").textContent = g.nome_param(s)
    # la voce "personalizzata" del menu esiste solo quando serve
    el("opt-personalizzata").hidden = APP["esempio"] is not None


# ---------------------------------------------------------------------------
# Disegno
# ---------------------------------------------------------------------------

def programma_disegno(*_):
    """Coalescenza degli eventi: al massimo un disegno per frame."""
    if not APP["disegno_in_coda"]:
        APP["disegno_in_coda"] = True
        window.requestAnimationFrame(_proxy_frame)


def _frame(_t=None):
    APP["disegno_in_coda"] = False
    disegna()


_proxy_frame = create_proxy(_frame)


def disegna():
    f = APP["f"]
    if f is None:
        return
    t0 = window.performance.now()
    s = STATO
    try:
        es = g.calcola(s, f)
        dati, layout = g.figura(s, f, es, tema(), uirevision=str(APP["uirev"]))
    except Exception as exc:  # noqa: BLE001
        mostra_badge("warn", f"⚠️ errore nel calcolo: {exc}")
        return
    t1 = window.performance.now()
    APP["ignora_relayout"] = True
    window.Plotly.react(el("grafico"), to_js(dati), to_js(layout), CONFIG_PLOTLY)
    APP["ignora_relayout"] = False
    katex(el("def-tex"), g.definizione_tex(s))
    katex(el("val-tex"), g.valori_tex(s, es))
    classe, testo = g.badge(s, es)
    mostra_badge(classe, testo)
    mostra_spiegazione(g.spiegazione(s, es))
    # in manuale: valore del parametro accanto allo slider
    if s["modo"] == "manuale":
        el("out-par").value = c.fmt(es["usato"])
    t2 = window.performance.now()
    el("tempo").textContent = f"calcolo {t1 - t0:.0f} ms · disegno {t2 - t1:.0f} ms"


def katex(nodo, tex):
    try:
        window.katex.render(tex, nodo, opzioni(throwOnError=False, displayMode=True))
    except Exception:  # noqa: BLE001  (KaTeX non ancora caricato)
        nodo.textContent = tex


def mostra_badge(classe, testo):
    b = el("badge")
    # piccola "festa" quando si passa da sconfitta a vittoria
    festa = classe == "ok" and APP.get("ultimo_badge") not in (None, "ok") and not APP["anima"]
    APP["ultimo_badge"] = classe
    b.className = f"badge {classe}" + (" festa" if festa else "")
    b.textContent = testo


def mostra_spiegazione(passi):
    """Passi generati da grafico.spiegazione: solo testo fisso e numeri."""
    html = "".join(f'<li><span class="icona" aria-hidden="true">{i}</span><span>{t}</span></li>'
                   for i, t in passi)
    if html != APP.get("ultima_spiegazione"):
        APP["ultima_spiegazione"] = html
        el("spiegazione").innerHTML = html


CONFIG_PLOTLY = None  # inizializzato in avvio()


# ---------------------------------------------------------------------------
# Esempi ed espressioni
# ---------------------------------------------------------------------------

def carica_esempio(id_, disegna_subito=True):
    e = E.PER_ID[id_]
    APP.update(f=e["f"], testo=e["testo"], esempio=id_, L_auto=False)
    STATO.update(tipo=e["tipo"], punto=e["punto"], x0=e["x0"], lato=e["lato"],
                 limite=e["limite"], L=e["L"], L_tex=e["L_tex"], eps=e["eps"],
                 vista=e["vista"], vista_utente=None,
                 n_max=e.get("n_max", STATO["n_max"]))
    if e["tipo"] == "succ":
        STATO["N"] = max(1, STATO["n_max"] // 10)
    elif e["punto"] == "x0":
        STATO["delta"] = 0.3 if e["limite"] == "finito" else 0.1
    else:
        STATO["M"] = 20.0
    el("nota-esempio").textContent = e["nota"]
    el("err-expr").textContent = ""
    el("inp-expr").classList.remove("invalido")
    el("msg-L").textContent = ""
    APP["uirev"] += 1
    scrivi_controlli()
    if disegna_subito:
        programma_disegno()


async def applica_espressione(testo, calcola_L=True):
    """Usa l'espressione scritta dall'utente. Se coincide con un esempio usa la
    funzione numpy dell'esempio; altrimenti carica sympy e la interpreta."""
    var = "n" if STATO["tipo"] == "succ" else "x"
    es = E.trova_esempio(testo, STATO["tipo"])
    err = el("err-expr")
    if es is not None:
        APP.update(f=es["f"], testo=testo)
        err.textContent = ""
        el("inp-expr").classList.remove("invalido")
        programma_disegno()
        return
    await assicura_sympy()
    try:
        _, f = c.parse_espressione(testo, var)
    except c.ErroreEspressione as exc:
        err.textContent = f"Errore: {exc}"
        el("inp-expr").classList.add("invalido")
        return
    err.textContent = ""
    el("inp-expr").classList.remove("invalido")
    APP.update(f=f, testo=testo, esempio=None)
    el("sel-esempio").value = ""
    el("nota-esempio").textContent = ""
    if STATO["tipo"] == "funz":
        STATO["vista"] = None
    STATO["vista_utente"] = None
    APP["uirev"] += 1
    aggiorna_visibilita()
    if calcola_L:
        APP["L_auto"] = True
        el("chk-Lauto").checked = True
    if APP["L_auto"]:
        await aggiorna_L()
    programma_disegno()


async def aggiorna_L():
    """L automatico con sympy.limit (sempre sovrascrivibile a mano)."""
    await assicura_sympy()
    msg = el("msg-L")
    msg.textContent = "🧮 Calcolo il limite con sympy…"
    await asyncio.sleep(0)  # lascia aggiornare l'interfaccia
    var = "n" if STATO["tipo"] == "succ" else "x"
    try:
        tipo, val, testo = c.calcola_limite(APP["testo"], var, STATO["punto"],
                                            STATO["x0"], STATO["lato"])
    except c.ErroreEspressione as exc:
        msg.textContent = f"Errore: {exc}"
        return
    except Exception as exc:  # noqa: BLE001
        msg.textContent = f"sympy non riesce a calcolare il limite ({type(exc).__name__}): inserisci L a mano"
        return
    if tipo == "finito":
        STATO.update(limite="finito", L=val, L_tex=testo[4:] if testo.startswith("L = ") else None)
        msg.textContent = f"sympy: {testo} ≈ {val:.10g}"
    elif tipo in ("+inf", "-inf"):
        cambio = STATO["limite"] != tipo
        STATO.update(limite=tipo, L_tex="+\\infty" if tipo == "+inf" else "-\\infty")
        if cambio:
            STATO["eps"] = 10.0
        msg.textContent = f"sympy: {testo}"
    else:
        msg.textContent = f"sympy: {testo}. Puoi comunque inserire L a mano per esplorare."
    scrivi_controlli()
    programma_disegno()


def avvia(coro):
    """Esegue una coroutine dal gestore di un evento, mostrando gli errori."""
    async def protetta():
        try:
            await coro
        except Exception as exc:  # noqa: BLE001
            imposta_stato("errore", f"Errore: {exc}")
            raise
    asyncio.ensure_future(protetta())


# ---------------------------------------------------------------------------
# Gestori degli eventi
# ---------------------------------------------------------------------------

_timer_expr = [None]


def on_expr_input(_ev):
    if _timer_expr[0] is not None:
        window.clearTimeout(_timer_expr[0])
    _timer_expr[0] = window.setTimeout(_proxy_expr_commit, 600)


def on_expr_commit(*_):
    if _timer_expr[0] is not None:
        window.clearTimeout(_timer_expr[0])
        _timer_expr[0] = None
    testo = el("inp-expr").value
    if testo.strip() == APP["testo"].strip() and APP["f"] is not None:
        return
    avvia(applica_espressione(testo))


_proxy_expr_commit = create_proxy(on_expr_commit)


def on_esempio(_ev):
    v = el("sel-esempio").value
    if v:
        ferma_animazione()
        carica_esempio(v)


def on_tipo(_ev):
    t = radio("tipo")
    if t == STATO["tipo"]:
        return
    ferma_animazione()
    carica_esempio("inv_n" if t == "succ" else "sinx_x")


def on_punto(_ev):
    STATO["punto"] = el("sel-punto").value
    STATO["vista"] = None
    STATO["vista_utente"] = None
    STATO["L_tex"] = None
    APP["uirev"] += 1
    dopo_cambio_problema()


def on_x0(_ev):
    STATO["x0"] = numero("inp-x0", STATO["x0"])
    STATO["vista"] = None
    STATO["vista_utente"] = None
    dopo_cambio_problema()


def on_lato(_ev):
    STATO["lato"] = el("sel-lato").value
    dopo_cambio_problema()


def dopo_cambio_problema():
    APP["esempio"] = None if APP["esempio"] and not _coerente_esempio() else APP["esempio"]
    if APP["esempio"] is None:
        el("nota-esempio").textContent = ""
    scrivi_controlli()
    if APP["L_auto"]:
        avvia(aggiorna_L())
    else:
        programma_disegno()


def _coerente_esempio():
    e = E.PER_ID[APP["esempio"]]
    return all(STATO[k] == e[k] for k in ("punto", "x0", "lato", "limite"))


def on_limite(_ev):
    vecchio = STATO["limite"]
    STATO["limite"] = el("sel-limite").value
    STATO["L_tex"] = None
    if (vecchio == "finito") != (STATO["limite"] == "finito"):
        STATO["eps"] = 0.1 if STATO["limite"] == "finito" else 10.0
    APP["L_auto"] = False
    el("msg-L").textContent = ""
    APP["esempio"] = None
    el("nota-esempio").textContent = ""
    scrivi_controlli()
    programma_disegno()


def on_L(_ev):
    STATO["L"] = numero("inp-L", STATO["L"])
    STATO["L_tex"] = None
    APP["L_auto"] = False
    el("chk-Lauto").checked = False
    el("msg-L").textContent = "✍️ L scelto da te: vediamo se regge."
    programma_disegno()


def on_Lauto(_ev):
    APP["L_auto"] = bool(el("chk-Lauto").checked)
    if APP["L_auto"]:
        avvia(aggiorna_L())
    else:
        el("msg-L").textContent = ""


def on_modo(_ev):
    STATO["modo"] = radio("modo")
    ferma_animazione()
    aggiorna_visibilita()
    programma_disegno()


def on_eps(_ev):
    STATO["eps"] = da_slider(el("rng-eps").value, scala_eps())
    el("out-eps").value = c.fmt(STATO["eps"])
    programma_disegno()


def on_par(_ev):
    v = el("rng-par").value
    if STATO["tipo"] == "succ":
        STATO["N"] = int(float(v))
    elif scala_par() == "delta":
        STATO["delta"] = da_slider(v, "delta")
    else:
        STATO["M"] = da_slider(v, "M")
    programma_disegno()


def on_nmax(_ev):
    STATO["n_max"] = int(float(el("rng-nmax").value))
    el("out-nmax").value = str(STATO["n_max"])
    aggiorna_slider_par()
    programma_disegno()


def on_zoom(_ev):
    STATO["zoom"] = bool(el("chk-zoom").checked)
    STATO["vista_utente"] = None
    APP["uirev"] += 1
    programma_disegno()


def on_vista(_ev):
    STATO["vista_utente"] = None
    APP["uirev"] += 1
    programma_disegno()


def on_relayout(ev):
    """Zoom/pan dell'utente sul grafico: ricampiona la curva nella nuova vista."""
    if APP["ignora_relayout"]:
        return
    d = ev.to_py() if hasattr(ev, "to_py") else dict(ev)
    if d.get("xaxis.autorange") or d.get("autosize"):
        if STATO["vista_utente"] is not None:
            STATO["vista_utente"] = None
            programma_disegno()
        return
    chiavi = ("xaxis.range[0]", "xaxis.range[1]", "yaxis.range[0]", "yaxis.range[1]")
    if not any(k in d for k in chiavi):
        return
    lay = el("grafico").layout
    xr, yr = list(lay.xaxis.range), list(lay.yaxis.range)
    STATO["vista_utente"] = (float(xr[0]), float(xr[1]), float(yr[0]), float(yr[1]))
    programma_disegno()


# --- animazione ---------------------------------------------------------------

DURATA_ANIMAZIONE = 7000.0  # ms


def on_anima(_ev):
    if APP["anima"]:
        ferma_animazione()
        return
    if STATO["modo"] != "auto":
        STATO["modo"] = "auto"
        set_radio("modo", "auto")
        aggiorna_visibilita()
    APP["anima"] = True
    sc = scala_eps()
    # riparte dal valore corrente, se non è già in fondo alla scala
    lo, hi = (1.0, 1e-3) if sc == "eps" else (1.0, 1e4)
    frac = math.log(STATO["eps"] / lo) / math.log(hi / lo)
    frac = 0.0 if not (0.0 <= frac < 0.98) else frac
    APP["anima_t0"] = window.performance.now() - frac * DURATA_ANIMAZIONE
    APP["anima_estremi"] = (lo, hi)
    b = el("btn-anima")
    b.textContent = "⏸ Pausa"
    b.classList.add("attivo")
    window.requestAnimationFrame(_proxy_passo)


def _passo(t):
    if not APP["anima"]:
        return
    lo, hi = APP["anima_estremi"]
    frac = min((t - APP["anima_t0"]) / DURATA_ANIMAZIONE, 1.0)
    STATO["eps"] = lo * (hi / lo) ** frac
    el("rng-eps").value = a_slider(STATO["eps"], scala_eps())
    el("out-eps").value = c.fmt(STATO["eps"])
    disegna()
    if frac >= 1.0:
        ferma_animazione()
    else:
        window.requestAnimationFrame(_proxy_passo)


_proxy_passo = create_proxy(_passo)


def ferma_animazione():
    APP["anima"] = False
    b = el("btn-anima")
    b.textContent = "🎬 Anima ε"
    b.classList.remove("attivo")


# --- link di condivisione -------------------------------------------------------

def stato_in_url():
    s = STATO
    p = dict(t=s["tipo"], f=APP["testo"], lim=s["limite"], e=f"{s['eps']:.6g}",
             m=s["modo"])
    if APP["esempio"]:
        p["es"] = APP["esempio"]
    if s["limite"] == "finito":
        p["L"] = f"{s['L']:.15g}"
    if s["tipo"] == "succ":
        p.update(nm=s["n_max"], N=s["N"])
    else:
        p["p"] = s["punto"]
        if s["punto"] == "x0":
            p.update(x0=f"{s['x0']:.15g}", s=s["lato"], d=f"{s['delta']:.6g}")
        else:
            p["M"] = f"{s['M']:.6g}"
    if s["zoom"]:
        p["z"] = 1
    return urlencode(p)


def on_link(_ev):
    url = str(window.location.href).split("#")[0] + "#" + stato_in_url()
    window.history.replaceState(None, "", url)
    avvia(_copia_link(url))


async def _copia_link(url):
    msg = el("msg-link")
    try:
        await window.navigator.clipboard.writeText(url)
        msg.textContent = "📋 Link copiato! Mandalo a chi vuoi: si aprirà proprio su questo esempio."
    except Exception:  # noqa: BLE001  (permesso negato o contesto non sicuro)
        msg.textContent = f"Copia questo link: {url}"


async def stato_da_url():
    """Ripristina lo stato dal frammento dell'URL (#t=…&f=…). True se c'era."""
    h = str(window.location.hash or "")[1:]
    if not h:
        return False
    p = dict(parse_qsl(h, keep_blank_values=True))

    def num(k, dflt):
        try:
            v = float(p.get(k, dflt))
            return v if math.isfinite(v) else dflt
        except ValueError:
            return dflt

    es = p.get("es")
    if es in E.PER_ID:
        carica_esempio(es, disegna_subito=False)
    s = STATO
    s["tipo"] = "succ" if p.get("t") == "succ" else "funz"
    if p.get("lim") in ("finito", "+inf", "-inf"):
        s["limite"] = p["lim"]
    s["eps"] = max(num("e", s["eps"]), 1e-12)
    s["modo"] = "manuale" if p.get("m") == "manuale" else "auto"
    s["zoom"] = p.get("z") == "1"
    if "L" in p and num("L", s["L"]) != s["L"]:
        s["L"], s["L_tex"] = num("L", s["L"]), None
    if s["tipo"] == "succ":
        s["punto"] = "+inf"
        s["n_max"] = int(min(max(num("nm", s["n_max"]), 10), 2000))
        s["N"] = int(max(num("N", s["N"]), 0))
    else:
        if p.get("p") in ("x0", "+inf", "-inf"):
            s["punto"] = p["p"]
        x0 = num("x0", s["x0"])
        if x0 != s["x0"]:
            s["x0"], s["vista"] = x0, None
        if p.get("s") in ("entrambi", "destro", "sinistro"):
            s["lato"] = p["s"]
        s["delta"] = max(num("d", s["delta"]), 1e-6)
        s["M"] = max(num("M", s["M"]), 1e-2)
    testo = p.get("f", "")
    if APP["esempio"] and not _coerente_esempio():
        APP["esempio"] = None
    if APP["esempio"] is None or testo.replace(" ", "") != APP["testo"].replace(" ", ""):
        APP["esempio"] = None
        APP["testo"] = testo
        scrivi_controlli()
        await applica_espressione(testo, calcola_L=False)
    scrivi_controlli()
    el("out-eps").value = c.fmt(s["eps"])
    el("out-nmax").value = str(s["n_max"])
    programma_disegno()
    return True


# ---------------------------------------------------------------------------
# Avvio
# ---------------------------------------------------------------------------

def collega(id_, evento, fn):
    el(id_).addEventListener(evento, create_proxy(fn))


async def avvio():
    global CONFIG_PLOTLY
    # attende Plotly e KaTeX (caricati con defer: di solito sono già pronti)
    for _ in range(200):
        if hasattr(window, "Plotly") and hasattr(window, "katex"):
            break
        await asyncio.sleep(0.05)
    CONFIG_PLOTLY = to_js(dict(responsive=True, displaylogo=False, scrollZoom=True,
                               # su telefono la barra degli strumenti copre la legenda
                               displayModeBar=window.innerWidth >= 760,
                               modeBarButtonsToRemove=["select2d", "lasso2d",
                                                       "autoScale2d"]))
    sel = el("sel-esempio")
    opt = document.createElement("option")
    opt.value, opt.textContent, opt.id = "", "— funzione personalizzata —", "opt-personalizzata"
    sel.appendChild(opt)
    for gruppo, tipo in (("Funzioni", "funz"), ("Successioni", "succ")):
        og = document.createElement("optgroup")
        og.label = gruppo
        for e in E.ESEMPI:
            if e["tipo"] == tipo:
                o = document.createElement("option")
                o.value, o.textContent = e["id"], e["nome"]
                og.appendChild(o)
        sel.appendChild(og)

    collega("sel-esempio", "change", on_esempio)
    for r in document.querySelectorAll('input[name="tipo"]'):
        r.addEventListener("change", create_proxy(on_tipo))
    for r in document.querySelectorAll('input[name="modo"]'):
        r.addEventListener("change", create_proxy(on_modo))
    collega("inp-expr", "input", on_expr_input)
    collega("inp-expr", "change", on_expr_commit)
    collega("sel-punto", "change", on_punto)
    collega("inp-x0", "change", on_x0)
    collega("sel-lato", "change", on_lato)
    collega("sel-limite", "change", on_limite)
    collega("inp-L", "change", on_L)
    collega("chk-Lauto", "change", on_Lauto)
    collega("rng-eps", "input", on_eps)
    collega("rng-par", "input", on_par)
    collega("rng-nmax", "input", on_nmax)
    collega("chk-zoom", "change", on_zoom)
    collega("btn-anima", "click", on_anima)
    collega("btn-vista", "click", on_vista)
    collega("btn-link", "click", on_link)

    graf = el("grafico")
    window.Plotly.newPlot(graf, to_js([]), to_js({}), CONFIG_PLOTLY)
    graf.on("plotly_relayout", create_proxy(on_relayout))

    el("fs-controlli").disabled = False
    el("attesa").hidden = True
    imposta_stato("pronto", "🐍 Python pronto")

    try:
        ripristinato = await stato_da_url()
    except Exception as exc:  # noqa: BLE001
        ripristinato = False
        el("msg-link").textContent = f"Link non valido: {exc}"
    if not ripristinato:
        carica_esempio("sinx_x")
    el("out-eps").value = c.fmt(STATO["eps"])
    el("out-nmax").value = str(STATO["n_max"])


avvia(avvio())
