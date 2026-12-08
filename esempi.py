"""Esempi predefiniti: funzionano solo con numpy (senza sympy).

Ogni esempio ha l'espressione testuale (per la casella di testo e per sympy) e
la corrispondente funzione numpy già scritta a mano.

Campi:
- ``tipo``: "funz" o "succ"
- ``punto``: "x0", "+inf", "-inf" (per le successioni sempre "+inf")
- ``lato``: "entrambi", "destro", "sinistro"
- ``limite``: "finito", "+inf", "-inf"
- ``L``: valore del limite (se finito); ``L_tex``: come mostrarlo in KaTeX
- ``eps``: ε (o K) iniziale
- ``vista``: (xmin, xmax, ymin, ymax) iniziali del grafico
"""

import numpy as np


def _sinc(x):
    return np.sin(x) / x


ESEMPI = [
    dict(id="sinx_x", nome="sin(x)/x, x → 0 (L = 1)",
         testo="sin(x)/x", f=_sinc, tipo="funz", punto="x0", x0=0.0,
         lato="entrambi", limite="finito", L=1.0, L_tex="1", eps=0.1,
         vista=(-4.0, 4.0, -0.4, 1.4),
         nota="💡 f non è nemmeno definita in x₀ = 0, eppure il limite esiste: conta solo cosa succede vicino a 0. Prova a portare ε a 0.001: δ si stringe, ma una risposta c'è sempre."),
    dict(id="xsin1x", nome="x·sin(1/x), x → 0 (L = 0)",
         testo="x*sin(1/x)", f=lambda x: x * np.sin(1 / x), tipo="funz",
         punto="x0", x0=0.0, lato="entrambi", limite="finito", L=0.0, L_tex="0",
         eps=0.1, vista=(-0.5, 0.5, -0.5, 0.5),
         nota="💡 Oscilla all'impazzata vicino a 0, ma |f(x)| ≤ |x|: le oscillazioni si schiacciano. Infatti δ = ε funziona sempre (verificalo in modalità 🎮)."),
    dict(id="sin1x", nome="sin(1/x), x → 0 — controesempio",
         testo="sin(1/x)", f=lambda x: np.sin(1 / x), tipo="funz", punto="x0",
         x0=0.0, lato="entrambi", limite="finito", L=0.0, L_tex="0", eps=0.5,
         vista=(-0.5, 0.5, -1.5, 1.5),
         nota="🕵️ Controesempio: vicino a 0 la funzione passa infinite volte da −1 a 1. "
              "Con ε < 1 nessun δ funziona, qualunque L tu scelga: provalo cambiando L!"),
    dict(id="inv_x2", nome="1/x², x → 0 (+∞)",
         testo="1/x^2", f=lambda x: 1 / x**2, tipo="funz", punto="x0", x0=0.0,
         lato="entrambi", limite="+inf", L=0.0, L_tex="+\\infty", eps=10.0,
         vista=(-2.0, 2.0, -5.0, 60.0),
         nota="💡 Limite infinito: lo Scettico sceglie una soglia K e tu devi garantire f(x) > K. Più K è alto, più δ deve essere piccolo (qui δ = 1/√K)."),
    dict(id="inv_x_dx", nome="1/x, x → 0⁺ (+∞)",
         testo="1/x", f=lambda x: 1 / x, tipo="funz", punto="x0", x0=0.0,
         lato="destro", limite="+inf", L=0.0, L_tex="+\\infty", eps=10.0,
         vista=(-2.0, 2.0, -40.0, 40.0),
         nota="💡 Limite destro: si guarda solo a destra di 0. Da destra 1/x → +∞, da sinistra → −∞: per questo il limite bilaterale non esiste (prova a mettere «bilaterale»)."),
    dict(id="inv_x_sx", nome="1/x, x → 0⁻ (−∞)",
         testo="1/x", f=lambda x: 1 / x, tipo="funz", punto="x0", x0=0.0,
         lato="sinistro", limite="-inf", L=0.0, L_tex="-\\infty", eps=10.0,
         vista=(-2.0, 2.0, -40.0, 40.0),
         nota="💡 Limite sinistro: si guarda solo a sinistra di 0, dove 1/x → −∞. Confrontalo con l'esempio da destra."),
    dict(id="razionale", nome="(2x+1)/(x−3), x → +∞ (L = 2)",
         testo="(2*x+1)/(x-3)", f=lambda x: (2 * x + 1) / (x - 3), tipo="funz",
         punto="+inf", x0=0.0, lato="entrambi", limite="finito", L=2.0,
         L_tex="2", eps=0.5, vista=(0.0, 60.0, -2.0, 6.0),
         nota="💡 Per x → +∞ al posto di δ c'è M: «da M in poi» f(x) resta vicino a 2. Qui |f(x) − 2| = 7/|x − 3|, quindi M ≈ 3 + 7/ε."),
    dict(id="nepero", nome="(1 + 1/n)ⁿ → e",
         testo="(1+1/n)^n", f=lambda n: (1 + 1 / n) ** n, tipo="succ",
         punto="+inf", x0=0.0, lato="entrambi", limite="finito", L=float(np.e),
         L_tex="e", eps=0.05, vista=None, n_max=200,
         nota="💡 Il numero di Nepero: la successione sale piano piano verso e ≈ 2.718. Con ε piccoli servono N grandi: prova ε = 0.005."),
    dict(id="inv_n", nome="1/n → 0",
         testo="1/n", f=lambda n: 1 / n, tipo="succ", punto="+inf", x0=0.0,
         lato="entrambi", limite="finito", L=0.0, L_tex="0", eps=0.05,
         vista=None, n_max=200,
         nota="💡 Il caso più semplice: 1/n < ε appena n > 1/ε. Controlla che il computer trovi proprio N ≈ 1/ε."),
    dict(id="alterna", nome="(−1)ⁿ — controesempio",
         testo="(-1)^n", f=lambda n: (-1.0) ** n, tipo="succ", punto="+inf",
         x0=0.0, lato="entrambi", limite="finito", L=1.0, L_tex="1", eps=0.5,
         vista=None, n_max=60,
         nota="🕵️ Controesempio: i termini saltano tra −1 e 1 per sempre. Con ε < 1 "
              "nessun N funziona, qualunque L tu scelga (prova L = 0, L = 1, L = −1)."),
    dict(id="n2", nome="n² → +∞",
         testo="n^2", f=lambda n: n**2, tipo="succ", punto="+inf", x0=0.0,
         lato="entrambi", limite="+inf", L=0.0, L_tex="+\\infty", eps=100.0,
         vista=None, n_max=40,
         nota="💡 Divergenza a +∞: per ogni soglia K, da un certo N in poi n² > K. Qui N = ⌊√K⌋."),
]

PER_ID = {e["id"]: e for e in ESEMPI}


def trova_esempio(testo: str, tipo: str):
    """Restituisce un esempio con la stessa espressione (spazi ignorati), se c'è:
    così le funzioni degli esempi non richiedono sympy."""
    chiave = (testo or "").replace(" ", "")
    for e in ESEMPI:
        if e["tipo"] == tipo and e["testo"].replace(" ", "") == chiave:
            return e
    return None
