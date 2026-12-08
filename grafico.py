"""Costruzione della scena: calcolo di δ/N/M, figura Plotly e testo KaTeX.

Modulo puro (solo numpy + calcolo.py): restituisce dizionari pronti per
``Plotly.react`` e stringhe LaTeX. Non tocca il DOM, quindi si può testare
anche fuori dal browser.

Lo *stato* è un dizionario con le chiavi:
  tipo ("funz"|"succ"), punto ("x0"|"+inf"|"-inf"), x0, lato, limite
  ("finito"|"+inf"|"-inf"), L, L_tex, eps (ε oppure K), modo ("manuale"|"auto"),
  delta, N, M (valori manuali), n_max, zoom (bool), vista (tuple o None),
  vista_utente (tuple o None).
"""

from __future__ import annotations

import math

import numpy as np

import calcolo as c

DELTA_MAX = 2.0     # massimo δ cercato in automatico
N_CURVA = 1400      # campioni lineari della curva nel grafico
N_CURVA_LOG = 500   # campioni logaritmici per lato verso x0
MAX_PUNTI_VIOL = 300

# Palette unica (tema scuro). I colori di ε (azzurro) e di δ/N/M (arancio)
# sono gli stessi usati nel testo della spiegazione.
TEMI = {
    "scuro": dict(sfondo="rgba(0,0,0,0)", testo="#e8e9f5", griglia="rgba(148,155,214,0.16)",
                  curva="#c4b5fd", eps="rgba(56,189,248,0.17)", eps_linea="#38bdf8",
                  delta="rgba(251,191,36,0.20)", delta_linea="#fbbf24",
                  ok="#34d399", ko="#fb7185", grigio="#7c80a6",
                  rett_ok="rgba(52,211,153,0.14)", rett_ko="rgba(251,113,133,0.14)"),
}
TEMI["chiaro"] = TEMI["scuro"]   # compatibilità: il tema è sempre scuro


# ---------------------------------------------------------------------------
# Calcolo
# ---------------------------------------------------------------------------

def nome_param(stato) -> str:
    """Nome del parametro "di risposta": δ, N o M."""
    if stato["tipo"] == "succ":
        return "N"
    return "δ" if stato["punto"] == "x0" else "M"


def calcola(stato, f) -> dict:
    """Calcola il parametro (in automatica) e la verifica da disegnare.

    Restituisce un dict con: valore (float|None), risultato (Risultato|None),
    verifica (Verifica|None), usato (valore con cui è fatta la verifica),
    e per le successioni n, a.
    """
    eps, L, lim = stato["eps"], stato["L"], stato["limite"]
    auto = stato["modo"] == "auto"
    es = dict(risultato=None, valore=None, verifica=None, usato=None)
    if stato["tipo"] == "succ":
        n, a = c.termini(f, stato["n_max"])
        es.update(n=n, a=a)
        if auto:
            r = c.trova_N(a, L, eps, lim)
            es.update(risultato=r, valore=r.valore)
            usato = r.valore
        else:
            usato = int(stato["N"])
            es["valore"] = usato
        if usato is not None:
            es["verifica"] = c.verifica_N(a, L, eps, usato, lim)
        es["usato"] = usato
        return es

    if stato["punto"] == "x0":
        if auto:
            r = c.trova_delta(f, stato["x0"], L, eps, stato["lato"], lim, DELTA_MAX)
            es.update(risultato=r, valore=r.valore)
            # se nessun δ funziona, mostro comunque i punti che violano con il δ
            # dello slider: si vede che anche lì ci sono punti fuori
            usato = r.valore if r.valore is not None else stato["delta"]
        else:
            usato = stato["delta"]
            es["valore"] = usato
        es["verifica"] = c.verifica_delta(f, stato["x0"], L, eps, usato, stato["lato"], lim)
    else:
        segno = 1.0 if stato["punto"] == "+inf" else -1.0
        if auto:
            r = c.trova_M(f, L, eps, stato["punto"], lim)
            es.update(risultato=r, valore=r.valore)
            usato = r.valore if r.valore is not None else segno * stato["M"]
        else:
            usato = segno * stato["M"]
            es["valore"] = usato
        es["verifica"] = c.verifica_M(f, L, eps, usato, stato["punto"], lim,
                                      x_max=c.X_MAX)
    es["usato"] = usato
    return es


def esito_ok(stato, es) -> bool:
    """True se il parametro mostrato verifica la condizione (sui campioni)."""
    if stato["modo"] == "auto":
        return es["risultato"] is not None and es["risultato"].trovato
    v = es["verifica"]
    return v is not None and v.ok


# ---------------------------------------------------------------------------
# Viste e campionamento della curva
# ---------------------------------------------------------------------------

def _vista_default(stato) -> tuple[float, float]:
    if stato.get("vista"):
        return stato["vista"][0], stato["vista"][1]
    if stato["punto"] == "x0":
        return stato["x0"] - 2.0, stato["x0"] + 2.0
    if stato["punto"] == "+inf":
        return 0.0, 60.0
    return -60.0, 0.0


def vista_x(stato, es) -> tuple[float, float]:
    if stato.get("vista_utente"):
        return stato["vista_utente"][0], stato["vista_utente"][1]
    if stato["tipo"] == "succ":
        return 0.0, stato["n_max"] + 1.0
    xmin, xmax = _vista_default(stato)
    v = es["usato"]
    if stato["punto"] == "x0":
        x0 = stato["x0"]
        if stato["zoom"] and v:
            semi = min(max(x0 - xmin, xmax - x0), 2.5 * v)
            return x0 - semi, x0 + semi
        return xmin, xmax
    # x → ±∞: la vista deve contenere M
    if v is not None and math.isfinite(v):
        if stato["punto"] == "+inf":
            if stato["zoom"] and v > 0:
                return max(xmin, v - 1.5 * max(v, 1.0)), v + 2.5 * max(v, 1.0)
            if v > xmax * 0.8:
                xmax = 1.6 * v
            if v < xmin:
                xmin = v - 0.1 * (xmax - v)
        else:
            if stato["zoom"] and v < 0:
                return v - 2.5 * max(-v, 1.0), min(xmax, v + 1.5 * max(-v, 1.0))
            if v < xmin * 0.8:
                xmin = 1.6 * v
            if v > xmax:
                xmax = v + 0.1 * (v - xmin)
    return xmin, xmax


def campiona_curva(f, xmin: float, xmax: float, x0: float | None):
    """Campioni della curva per il disegno: lineari + addensati verso x0."""
    x = np.linspace(xmin, xmax, N_CURVA)
    if x0 is not None and xmin < x0 < xmax:
        larg = xmax - xmin
        d = np.geomspace(larg * 1e-7, larg, N_CURVA_LOG)
        x = np.concatenate([x, x0 + d, x0 - d])
        x = x[(x >= xmin) & (x <= xmax) & (x != x0)]
        x = np.unique(x)
    y = c.valuta(f, x)
    return x, y


def _spezza_salti(x, y, altezza):
    """Inserisce nan dove la curva fa salti enormi (asintoti verticali), così
    Plotly non disegna segmenti verticali spuri."""
    if y.size < 3 or not math.isfinite(altezza) or altezza <= 0:
        return x, y
    with np.errstate(invalid="ignore"):
        dy = np.abs(np.diff(y))
        salto = dy > 3.0 * altezza
        segno = np.sign(y[:-1]) != np.sign(y[1:])
        idx = np.flatnonzero(salto & (segno | (dy > 50 * altezza)))
    if idx.size == 0:
        return x, y
    x = np.insert(x, idx + 1, np.nan)
    y = np.insert(y, idx + 1, np.nan)
    return x, y


def vista_y(stato, y_vis, es) -> tuple[float, float]:
    if stato.get("vista_utente"):
        return stato["vista_utente"][2], stato["vista_utente"][3]
    L, eps, lim = stato["L"], stato["eps"], stato["limite"]
    if stato["zoom"] and lim == "finito" and stato.get("vista") is not None:
        vy0, vy1 = stato["vista"][2], stato["vista"][3]
        if 2.5 * eps < (vy1 - vy0) / 2:
            return L - 2.5 * eps, L + 2.5 * eps
    if stato.get("vista") is not None and stato["tipo"] == "funz" and not stato["zoom"]:
        lo, hi = stato["vista"][2], stato["vista"][3]
    else:
        fin = y_vis[np.isfinite(y_vis)]
        if fin.size:
            lo, hi = np.percentile(fin, [3, 97]) if fin.size > 50 else (fin.min(), fin.max())
            lo, hi = float(lo), float(hi)
        else:
            lo, hi = -1.0, 1.0
        if stato["zoom"] and lim == "finito":
            lo, hi = max(lo, L - 2.5 * eps), min(hi, L + 2.5 * eps)
    if lim == "finito":
        lo, hi = min(lo, L - eps), max(hi, L + eps)
    elif lim == "+inf":
        lo, hi = min(lo, 0.0), max(hi, 1.4 * eps)
    else:
        lo, hi = min(lo, -1.4 * eps), max(hi, 0.0)
    pad = 0.08 * (hi - lo if hi > lo else 1.0)
    return lo - pad, hi + pad


# ---------------------------------------------------------------------------
# Figura
# ---------------------------------------------------------------------------

def _lista(a):
    return [None if not math.isfinite(v) else v for v in np.asarray(a, dtype=float).tolist()]


def _rect(x0, x1, y0, y1, fill, xref="x", yref="y", linea=None, larg=0, strato="below"):
    return dict(type="rect", xref=xref, yref=yref, x0=x0, x1=x1, y0=y0, y1=y1,
                fillcolor=fill, line=dict(width=larg, color=linea or fill),
                layer=strato)


def _linea(x0, x1, y0, y1, col, xref="x", yref="y", dash="dash", larg=1.5):
    return dict(type="line", xref=xref, yref=yref, x0=x0, x1=x1, y0=y0, y1=y1,
                line=dict(color=col, width=larg, dash=dash), layer="above")


def _sottocampiona(x, y, k=MAX_PUNTI_VIOL):
    if x.size <= k:
        return x, y
    idx = np.linspace(0, x.size - 1, k).astype(int)
    return x[idx], y[idx]


def figura(stato, f, es, tema="chiaro", uirevision="0") -> tuple[list, dict]:
    T = TEMI[tema]
    if stato["tipo"] == "succ":
        dati, forme, (x0v, x1v), (y0v, y1v) = _figura_succ(stato, es, T)
    else:
        dati, forme, (x0v, x1v), (y0v, y1v) = _figura_funz(stato, f, es, T)
    asse = dict(gridcolor=T["griglia"], zerolinecolor=T["griglia"], color=T["testo"],
                showspikes=False)
    layout = dict(
        paper_bgcolor=T["sfondo"], plot_bgcolor=T["sfondo"],
        font=dict(color=T["testo"], size=13),
        margin=dict(l=48, r=12, t=10, b=40),
        xaxis=dict(asse, range=[x0v, x1v], title=dict(text="n" if stato["tipo"] == "succ" else "x")),
        yaxis=dict(asse, range=[y0v, y1v]),
        shapes=forme, showlegend=True,
        legend=dict(orientation="h", x=0, y=1.0, yanchor="bottom",
                    bgcolor="rgba(0,0,0,0)", font=dict(size=11)),
        hovermode="closest", uirevision=uirevision, dragmode="pan",
    )
    return dati, layout


def _forme_eps(stato, T, ymin, ymax):
    L, eps, lim = stato["L"], stato["eps"], stato["limite"]
    if lim == "finito":
        return [_rect(0, 1, L - eps, L + eps, T["eps"], xref="paper"),
                _linea(0, 1, L, L, T["eps_linea"], xref="paper", dash="dot", larg=1)]
    alto = abs(ymax) + abs(ymin) + 10 * abs(eps) + 1.0
    if lim == "+inf":
        return [_rect(0, 1, eps, eps + 1000 * alto, T["eps"], xref="paper"),
                _linea(0, 1, eps, eps, T["eps_linea"], xref="paper", larg=1.5)]
    return [_rect(0, 1, -eps - 1000 * alto, -eps, T["eps"], xref="paper"),
            _linea(0, 1, -eps, -eps, T["eps_linea"], xref="paper", larg=1.5)]


def _figura_funz(stato, f, es, T):
    x0 = stato["x0"] if stato["punto"] == "x0" else None
    xmin, xmax = vista_x(stato, es)
    x, y = campiona_curva(f, xmin, xmax, x0)
    ymin, ymax = vista_y(stato, y, es)
    xs, ys = _spezza_salti(x, y, ymax - ymin)
    v = es["usato"]
    ok_param = esito_ok(stato, es)
    L, eps, lim = stato["L"], stato["eps"], stato["limite"]

    dati = [dict(type="scatter", mode="lines", x=_lista(xs), y=_lista(ys),
                 name="f(x)", line=dict(color=T["curva"], width=2),
                 hovertemplate="x = %{x:.4g}<br>f(x) = %{y:.4g}<extra></extra>")]
    forme = _forme_eps(stato, T, ymin, ymax)

    # parte della curva nell'intorno: verde dove la condizione vale
    if v is not None and math.isfinite(v):
        if x0 is not None:
            d = xs - x0
            if stato["lato"] == "destro":
                dentro = (d > 0) & (d < v)
            elif stato["lato"] == "sinistro":
                dentro = (d < 0) & (-d < v)
            else:
                dentro = (np.abs(d) < v) & (d != 0)
            a = x0 - v if stato["lato"] != "destro" else x0
            b = x0 + v if stato["lato"] != "sinistro" else x0
        elif stato["punto"] == "+inf":
            dentro = xs > v
            a, b = v, v + 1000 * (abs(xmax) + abs(xmin) + abs(v) + 1)
        else:
            dentro = xs < v
            a, b = v - 1000 * (abs(xmax) + abs(xmin) + abs(v) + 1), v
        with np.errstate(invalid="ignore"):
            cond = c.condizione(ys, lim, L, eps)
        y_ok = np.where(dentro & cond, ys, np.nan)
        y_ko = np.where(dentro & ~cond, ys, np.nan)
        nome = nome_param(stato)
        dati.append(dict(type="scatter", mode="lines", x=_lista(xs), y=_lista(y_ok),
                         name="dentro la condizione", line=dict(color=T["ok"], width=3),
                         hoverinfo="skip"))
        if np.isfinite(y_ko).any():
            dati.append(dict(type="scatter", mode="lines", x=_lista(xs), y=_lista(y_ko),
                             name="fuori", line=dict(color=T["ko"], width=3),
                             hoverinfo="skip", showlegend=False))
        forme.append(_rect(a, b, 0, 1, T["delta"], yref="paper"))
        if x0 is not None:
            forme.append(_linea(x0, x0, 0, 1, T["delta_linea"], yref="paper", dash="dot", larg=1))
        else:
            forme.append(_linea(v, v, 0, 1, T["delta_linea"], yref="paper", dash="dash", larg=1.5))
        # rettangolo di intersezione (solo per limite finito)
        if lim == "finito":
            col = T["ok"] if ok_param else T["ko"]
            fill = T["rett_ok"] if ok_param else T["rett_ko"]
            forme.append(_rect(a, b, L - eps, L + eps, fill, linea=col, larg=2,
                               strato="above"))
        etichetta = f"{nome} = {c.fmt(v)}"
        dati.append(dict(type="scatter", mode="text", x=[v if x0 is None else x0 + (v if stato["lato"] != "sinistro" else -v)],
                         y=[ymax - 0.04 * (ymax - ymin)], text=[etichetta],
                         textposition="middle right" if (x0 is not None and stato["lato"] != "sinistro") or stato["punto"] == "+inf" else "middle left",
                         textfont=dict(color=T["delta_linea"], size=12),
                         hoverinfo="skip", showlegend=False))
    elif x0 is not None:
        forme.append(_linea(x0, x0, 0, 1, T["delta_linea"], yref="paper", dash="dot", larg=1))

    # punti campione che violano la condizione
    ver = es["verifica"]
    if ver is not None and ver.n_viol:
        xv, yv = _sottocampiona(ver.x_viol, ver.y_viol)
        dati.append(dict(type="scatter", mode="markers", x=_lista(xv), y=_lista(yv),
                         name=f"violano ({ver.n_viol})",
                         marker=dict(color=T["ko"], size=6, symbol="x-thin",
                                     line=dict(width=2, color=T["ko"])),
                         hovertemplate="x = %{x:.6g}<br>f(x) = %{y:.4g}<br>viola la condizione<extra></extra>"))

    # x0 escluso: cerchietto vuoto in (x0, L); f(x0), se esiste, non conta
    if x0 is not None:
        if lim == "finito":
            dati.append(dict(type="scatter", mode="markers", x=[x0], y=[L],
                             name="(x₀, L)", marker=dict(size=11, symbol="circle-open",
                                                         color=T["eps_linea"], line=dict(width=2)),
                             hovertemplate="x₀ = %{x:.4g}, L = %{y:.4g}<br>x₀ è escluso<extra></extra>"))
        fx0 = c.valuta(f, np.array([x0]))[0]
        if math.isfinite(fx0):
            dati.append(dict(type="scatter", mode="markers", x=[x0], y=[fx0],
                             name="f(x₀): non conta",
                             marker=dict(size=8, color=T["grigio"]),
                             hovertemplate="f(x₀) = %{y:.4g}<br>il valore in x₀ non conta<extra></extra>"))
    return dati, forme, (xmin, xmax), (ymin, ymax)


def _figura_succ(stato, es, T):
    n, a = es["n"], es["a"]
    L, eps, lim = stato["L"], stato["eps"], stato["limite"]
    N = es["usato"]
    xmin, xmax = vista_x(stato, es)
    ymin, ymax = vista_y(stato, a, es)
    cond = c.condizione(a, lim, L, eps)
    if N is None:
        prima = np.zeros(n.size, dtype=bool)
    else:
        prima = n <= N
    gruppi = [
        ("n ≤ N", prima, T["grigio"]),
        ("dentro", ~prima & cond, T["ok"]),
        ("fuori", ~prima & ~cond, T["ko"]),
    ]
    dati = []
    for nome, m, col in gruppi:
        if not m.any():
            continue
        dati.append(dict(type="scatter", mode="markers", x=_lista(n[m]), y=_lista(a[m]),
                         name=nome, marker=dict(color=col, size=6 if n.size <= 300 else 4),
                         hovertemplate="n = %{x}<br>aₙ = %{y:.6g}<extra></extra>"))
    forme = _forme_eps(stato, T, ymin, ymax)
    if N is not None:
        forme.append(_rect(N, xmax + 10 * (xmax - xmin + 1), 0, 1, T["delta"], yref="paper"))
        forme.append(_linea(N, N, 0, 1, T["delta_linea"], yref="paper", dash="dash", larg=1.5))
        dati.append(dict(type="scatter", mode="text", x=[N], y=[ymax - 0.04 * (ymax - ymin)],
                         text=[f" N = {N}"], textposition="middle right",
                         textfont=dict(color=T["delta_linea"], size=12),
                         hoverinfo="skip", showlegend=False))
    return dati, forme, (xmin, xmax), (ymin, ymax)


# ---------------------------------------------------------------------------
# Testo: definizione formale (KaTeX) e badge
# ---------------------------------------------------------------------------

def fmt_tex(v) -> str:
    s = c.fmt(v)
    if "·10^" in s:
        m, e = s.split("·10^")
        return f"{m}\\cdot 10^{{{e}}}"
    return s


def tex_L(stato) -> str:
    if stato.get("L_tex"):
        return stato["L_tex"]
    return fmt_tex(stato["L"])


def definizione_tex(stato) -> str:
    """La definizione formale, con i simboli (senza valori)."""
    lim = stato["limite"]
    Lt = tex_L(stato)
    if stato["tipo"] == "succ":
        testa = f"\\lim_{{n\\to\\infty}} a_n = {Lt}"
        var, ipotesi = "N", "n > N"
        q = "a_n"
    elif stato["punto"] == "x0":
        x0t = fmt_tex(stato["x0"])
        apice = {"entrambi": "", "destro": "^+", "sinistro": "^-"}[stato["lato"]]
        testa = f"\\lim_{{x\\to {x0t}{apice}}} f(x) = {Lt}"
        var = "\\delta"
        if stato["x0"] == 0:
            ipotesi = {"entrambi": "0<|x|<\\delta", "destro": "0<x<\\delta",
                       "sinistro": "-\\delta<x<0"}[stato["lato"]]
        else:
            ipotesi = {"entrambi": f"0<|x-{x0t}|<\\delta",
                       "destro": f"{x0t}<x<{x0t}+\\delta",
                       "sinistro": f"{x0t}-\\delta<x<{x0t}"}[stato["lato"]]
        q = "f(x)"
    else:
        segno = "+" if stato["punto"] == "+inf" else "-"
        testa = f"\\lim_{{x\\to {segno}\\infty}} f(x) = {Lt}"
        var = "M"
        ipotesi = "x > M" if segno == "+" else "x < M"
        q = "f(x)"
    if lim == "finito":
        par, tesi = "\\varepsilon", f"|{q} - {Lt}| < \\varepsilon"
    elif lim == "+inf":
        par, tesi = "K", f"{q} > K"
    else:
        par, tesi = "K", f"{q} < -K"
    return (f"{testa} \\iff \\forall {par} > 0\\ \\exists {var}"
            f"{' > 0' if var == chr(92) + 'delta' else ''}:\\ {ipotesi} \\Rightarrow {tesi}")


def valori_tex(stato, es) -> str:
    """Riga con i valori correnti sostituiti."""
    par = "\\varepsilon" if stato["limite"] == "finito" else "K"
    nome = {"δ": "\\delta", "N": "N", "M": "M"}[nome_param(stato)]
    eps_t = f"{par} = {fmt_tex(stato['eps'])}"
    if stato["modo"] == "auto":
        r = es["risultato"]
        if r is None or not r.trovato:
            return f"{eps_t} \\;\\Rightarrow\\; \\text{{nessun }} {nome} \\text{{ trovato}}"
        simb = "=" if nome == "N" else "\\approx"
        return f"{eps_t} \\;\\Rightarrow\\; {nome} {simb} {fmt_tex(r.valore)}"
    v = es["usato"]
    return f"{eps_t},\\quad {nome} = {fmt_tex(v)}"


def badge(stato, es) -> tuple[str, str]:
    """(classe css, testo) del badge di esito: breve e amichevole."""
    nome = nome_param(stato)
    ver = es["verifica"]
    piu = "più piccolo" if nome == "δ" else "più grande"
    if stato["modo"] == "auto":
        r = es["risultato"]
        if r is None:
            return "ko", "—"
        if r.trovato:
            return "ok", f"🤖 Il computer risponde: {r.messaggio}"
        if r.stato == "fuori_dominio":
            return "warn", f"⚠️ {r.messaggio}"
        return "ko", f"🚫 {r.messaggio[0].upper()}{r.messaggio[1:]}"
    if ver is None:
        return "ko", "—"
    if ver.n_dominio == 0:
        return "warn", f"⚠️ Con questo {nome} non c'è nessun punto del dominio da controllare"
    if ver.ok:
        return "ok", (f"🎉 Risposta vincente! {nome} = {c.fmt(es['usato'])} funziona "
                      f"(controllati {ver.n_dominio} punti)")
    return "ko", f"💥 Non basta: {ver.n_viol} punti escono (in rosso). Prova un {nome} {piu}."


def _h(v) -> str:
    """Numero formattato per l'HTML (con apice per le potenze di 10)."""
    s = c.fmt(v)
    if "·10^" in s:
        m, e = s.split("·10^")
        return f"{m}·10<sup>{e}</sup>"
    return s.replace("-", "−")


def spiegazione(stato, es) -> list[tuple[str, str]]:
    """Spiegazione passo per passo, con i valori correnti: lista di
    (icona, html). Contiene solo testo fisso e numeri (niente input utente)."""
    nome = nome_param(stato)
    succ = stato["tipo"] == "succ"
    q = "a<sub>n</sub>" if succ else "f(x)"
    lim, e, L = stato["limite"], stato["eps"], stato["L"]
    auto = stato["modo"] == "auto"
    r = es["risultato"]
    ver = es["verifica"]
    v = es["usato"]
    eps = '<span class="c-eps">'
    dl = '<span class="c-delta">'
    passi = []

    # 1. la sfida
    if lim == "finito":
        passi.append(("🎯", f"<b>La sfida.</b> Lo Scettico sceglie {eps}ε = {_h(e)}</span>: "
                      f"vuole {q} a distanza minore di {_h(e)} da L = {_h(L)}, cioè dentro la "
                      f"{eps}striscia azzurra</span> {_h(L - e)} &lt; {q} &lt; {_h(L + e)}."))
    else:
        verso = "più grande di" if lim == "+inf" else "più piccolo di"
        k = _h(e) if lim == "+inf" else _h(-e)
        passi.append(("🎯", f"<b>La sfida.</b> Lo Scettico sceglie {eps}K = {_h(e)}</span>: "
                      f"vuole {q} {verso} {k}, cioè nella {eps}zona azzurra</span> "
                      f"{'sopra' if lim == '+inf' else 'sotto'} la retta y = {k}."))

    # 2. la risposta
    chi = "Il computer risponde" if auto else "Tu rispondi"
    nessuno = auto and (r is None or not r.trovato)
    if nessuno and succ:
        risposta = (f"<b>La risposta.</b> Il computer controlla i termini fino a "
                    f"n<sub>max</sub> = {stato['n_max']}… ma dopo qualunque N candidato c'è "
                    f"ancora qualche termine che esce (in rosso).")
    elif nessuno:
        cerca = {"δ": "δ sempre più piccoli, fino a 10<sup>−10</sup>",
                 "M": "M sempre più grandi, fino a 10<sup>7</sup>"}[nome]
        risposta = (f"<b>La risposta.</b> Il computer prova {cerca} (con una bisezione)… "
                    f"ma non trova una risposta che funzioni. Nel grafico vedi il tentativo "
                    f"con {dl}{nome} = {_h(v)}</span>.")
    elif succ:
        risposta = (f"<b>La risposta.</b> {chi} con {dl}N = {v}</span>: contano solo i termini "
                    f"con n &gt; {v} ({dl}zona arancione</span>). I primi {v}, in grigio, "
                    f"non contano: a una successione si perdona qualunque inizio.")
    elif stato["punto"] == "x0":
        x0 = stato["x0"]
        zona = {"entrambi": (f"0 &lt; |x| &lt; {_h(v)}" if x0 == 0
                             else f"0 &lt; |x − {_h(x0)}| &lt; {_h(v)}"),
                "destro": f"{_h(x0)} &lt; x &lt; {_h(x0 + v)} (solo a destra)",
                "sinistro": f"{_h(x0 - v)} &lt; x &lt; {_h(x0)} (solo a sinistra)"}[stato["lato"]]
        risposta = (f"<b>La risposta.</b> {chi} con {dl}δ = {_h(v)}</span>: contano solo gli x "
                    f"con {zona}, la {dl}striscia arancione</span>. Il punto x₀ = {_h(x0)} "
                    f"è <i>escluso</i>: lì f può anche non esistere, e il suo valore non conta.")
    else:
        dis = "x &gt; M" if stato["punto"] == "+inf" else "x &lt; M"
        risposta = (f"<b>La risposta.</b> {chi} con {dl}M = {_h(v)}</span>: contano solo gli x "
                    f"con {dis}, la {dl}zona arancione</span>. Quello che succede prima di M "
                    f"non importa.")
    passi.append(("🙋" if not auto else "🤖", risposta))

    # 3. il verdetto
    piu = "più piccolo" if nome == "δ" else "più grande"
    if auto and r is not None and r.stato == "fuori_dominio":
        passi.append(("⚠️", f"<b>Il verdetto.</b> {r.messaggio[0].upper()}{r.messaggio[1:]}."))
    elif nessuno:
        passi.append(("❌", f"<b>Il verdetto.</b> Nessun {nome} funziona: per quanto si stringa la "
                      f"zona arancione, qualche punto esce sempre dalla zona azzurra. È il segno "
                      f"(numerico) che il limite non è quello scelto, o che non esiste."))
    elif auto:
        quale = {"δ": "il δ più grande che funziona è circa",
                 "N": "il più piccolo N che funziona è",
                 "M": "il più piccolo M che funziona è circa"}[nome]
        anche = "più piccolo" if nome == "δ" else "più grande"
        passi.append(("✅", f"<b>Il verdetto.</b> Sui campioni controllati {quale} "
                      f"{dl}{_h(r.valore)}</span>; va bene anche qualunque {nome} {anche}. "
                      + ("Tutti i termini verdi stanno nella zona azzurra." if succ
                         else "Tutta la parte verde della curva sta nella zona azzurra.")))
    elif ver is not None and ver.ok:
        passi.append(("✅", f"<b>Il verdetto.</b> Tutti i {ver.n_dominio} punti controllati nella "
                      f"zona arancione cadono nella zona azzurra: risposta vincente!"))
    elif ver is not None and ver.n_dominio == 0:
        passi.append(("⚠️", f"<b>Il verdetto.</b> Nella zona arancione non c'è nessun punto in "
                      f"cui {q} è definita: non c'è niente da controllare."))
    else:
        n = ver.n_viol if ver is not None else 0
        passi.append(("❌", f"<b>Il verdetto.</b> {n} punti (in rosso) cadono fuori dalla zona "
                      f"azzurra: questa risposta non basta. Prova un {nome} {piu}."))

    # 4. e adesso?
    stringi = "Rimpicciolisci ε" if lim == "finito" else "Aumenta K"
    if nessuno:
        dopo = ("Prova un altro L, oppure un ε più grande: a volte si vince qualche round, "
                "ma il limite chiede di vincere <i>per ogni</i> ε.")
    elif auto or (ver is not None and ver.ok):
        dopo = (f"Un round vinto non basta: la definizione chiede una risposta <i>per ogni</i> "
                f"{'ε &gt; 0' if lim == 'finito' else 'K &gt; 0'}. {stringi} (o premi 🎬 Anima) "
                f"e guarda come {nome} deve adattarsi.")
    else:
        dopo = (f"Muovi lo slider di {nome} finché il {'rettangolo diventa verde' if lim == 'finito' and not succ else 'badge diventa verde'}, "
                f"oppure passa a 🤖 per vedere la risposta del computer.")
    passi.append(("🔁", f"<b>E adesso?</b> {dopo}"))
    return passi
