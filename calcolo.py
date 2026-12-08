"""Logica matematica pura per il visualizzatore della definizione di limite.

Questo modulo non dipende da PyScript né dal DOM: usa solo numpy (e sympy,
importato in modo lazy solo per il parsing delle espressioni e per il calcolo
simbolico del limite). Si può quindi testare con pytest in locale.

Convenzioni
-----------
- ``lato``: ``"entrambi"`` (x → x₀), ``"destro"`` (x → x₀⁺), ``"sinistro"`` (x → x₀⁻).
- ``limite``: ``"finito"`` (|f − L| < ε), ``"+inf"`` (f > K), ``"-inf"`` (f < −K).
  Per i limiti infiniti il parametro ``soglia`` è K > 0.
- ``verso``: ``"+inf"`` oppure ``"-inf"`` per x → ±∞.

Tutte le verifiche sono **numeriche**: si controlla la condizione su un numero
finito di campioni (griglia lineare + griglia logaritmica che si addensa verso
il punto). Non sono dimostrazioni e possono non vedere picchi molto stretti.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

import numpy as np

# ---------------------------------------------------------------------------
# Parametri di campionamento
# ---------------------------------------------------------------------------

N_LIN = 1500          # punti della griglia lineare (per lato)
N_LOG = 700           # punti della griglia logaritmica (per lato)
N_BORDO = 200         # punti extra vicino al bordo esterno dell'intorno
REL_MIN = 1e-10       # distanza minima relativa (a δ) dal punto x₀
D_PAVIMENTO = 1e-11   # ... ma mai sotto questa · max(1, |x₀|) (arrotondamento)
DELTA_MIN = 1e-10     # · max(1, |x₀|): sotto questa soglia "nessun δ trovato"
TOL_REL = 1e-3        # precisione relativa della bisezione geometrica
X_MAX = 1e8           # orizzonte per x → ±∞
CODA_MIN = 5          # successioni: termini minimi dopo N per accettare N
CODA_FRAZ = 0.05      # ... e frazione minima di n_max


# ---------------------------------------------------------------------------
# Strutture dati
# ---------------------------------------------------------------------------

@dataclass
class Verifica:
    """Esito della verifica di un δ (o M, o N) fissato."""

    ok: bool
    n_dominio: int                     # campioni nel dominio (f finita)
    x_viol: np.ndarray = field(default_factory=lambda: np.empty(0))
    y_viol: np.ndarray = field(default_factory=lambda: np.empty(0))

    @property
    def n_viol(self) -> int:
        return int(self.x_viol.size)


@dataclass
class Risultato:
    """Esito di una ricerca automatica (δ, N o M)."""

    valore: float | None
    stato: str          # "ok" | "nessuno" | "fuori_dominio"
    messaggio: str

    @property
    def trovato(self) -> bool:
        return self.valore is not None


class ErroreEspressione(ValueError):
    """Errore di sintassi o di variabile in un'espressione scritta dall'utente."""


# ---------------------------------------------------------------------------
# Valutazione e condizioni
# ---------------------------------------------------------------------------

def valuta(f, x: np.ndarray) -> np.ndarray:
    """Valuta f su x restituendo un array float; fuori dominio → nan.

    inf viene trattato come fuori dominio (es. 1/x valutata esattamente in 0).
    """
    x = np.asarray(x, dtype=float)
    with np.errstate(all="ignore"):
        try:
            y = f(x)
        except (ZeroDivisionError, OverflowError, ValueError):
            y = np.array([_valuta_scalare(f, xi) for xi in x])
        y = np.asarray(y)
        if np.iscomplexobj(y):
            reale = np.abs(y.imag) <= 1e-12 * np.maximum(1.0, np.abs(y.real))
            y = np.where(reale, y.real, np.nan)
        y = np.broadcast_to(y.astype(float, copy=False), x.shape).copy()
    y[~np.isfinite(y)] = np.nan
    return y


def _valuta_scalare(f, xi):
    try:
        return float(f(xi))
    except Exception:  # noqa: BLE001 - qualunque errore = fuori dominio
        return math.nan


def condizione(y: np.ndarray, limite: str, L: float, soglia: float) -> np.ndarray:
    """Maschera booleana dei campioni che *soddisfano* la condizione.

    I campioni fuori dominio (nan) sono considerati soddisfatti: la definizione
    si applica solo ai punti del dominio.
    """
    with np.errstate(invalid="ignore"):
        if limite == "finito":
            ok = np.abs(y - L) < soglia
        elif limite == "+inf":
            ok = y > soglia
        elif limite == "-inf":
            ok = y < -soglia
        else:
            raise ValueError(f"limite sconosciuto: {limite!r}")
    return ok | np.isnan(y)


# ---------------------------------------------------------------------------
# Campionamento
# ---------------------------------------------------------------------------

def pavimento(x0: float) -> float:
    """Distanza minima da x0 dei campioni: più vicino, l'aritmetica in virgola
    mobile non è più affidabile."""
    return D_PAVIMENTO * max(1.0, abs(x0))


def campioni_intorno(x0: float, delta: float, lato: str = "entrambi",
                     n_lin: int = N_LIN, n_log: int = N_LOG) -> np.ndarray:
    """Campioni di (x0 − δ, x0 + δ) \\ {x0} (o di un solo lato).

    Unisce una griglia lineare e una griglia logaritmica che si addensa verso
    x0, così da cogliere sia il comportamento "lontano" sia quello vicinissimo
    al punto.
    """
    # distanze dal punto, in (0, δ): estremo δ escluso (intorno aperto)
    lin = np.linspace(0.0, delta, n_lin + 1, endpoint=False)[1:]
    # distanza minima da x0: abbastanza piccola da vedere le oscillazioni, ma
    # non tanto da cadere negli errori di arrotondamento (es. (e^x − 1)/x per
    # x ≈ 1e-20 vale 0 in virgola mobile, per cancellazione numerica)
    pav = pavimento(x0)
    d_min = max(delta * REL_MIN, pav)
    if d_min < delta:
        log = np.geomspace(d_min, delta, n_log, endpoint=False)
    else:
        log = np.empty(0)
    # bordo esterno: la bisezione si ferma dove il predicato cambia, cioè
    # proprio vicino a δ; una griglia fitta qui evita di sovrastimare δ
    bordo = delta * (1.0 - np.geomspace(1e-7, 4.0 / n_lin, N_BORDO))
    d = np.concatenate([lin, log, bordo])
    d = d[d >= pav]
    parti = []
    if lato in ("entrambi", "destro"):
        parti.append(x0 + d)
    if lato in ("entrambi", "sinistro"):
        parti.append(x0 - d)
    if not parti:
        raise ValueError(f"lato sconosciuto: {lato!r}")
    x = np.concatenate(parti)
    return x[x != x0]


def campioni_coda(M: float, x_max: float = X_MAX,
                  n_lin: int = N_LIN, n_log: int = N_LOG) -> np.ndarray:
    """Campioni di (M, x_max]: griglia lineare + logaritmica addensata verso M
    + griglia geometrica in valore assoluto (copre bene le grandi scale)."""
    span = x_max - M
    if span <= 0:
        return np.empty(0)
    t_lin = np.linspace(0.0, 1.0, n_lin + 1)[1:]
    t_log = np.geomspace(1e-12, 1.0, n_log)
    x = M + span * np.concatenate([t_lin, t_log])
    if M > 0:
        x = np.concatenate([x, np.geomspace(M, x_max, n_log)[1:]])
    return x[x > M]


# ---------------------------------------------------------------------------
# Funzioni: x → x₀
# ---------------------------------------------------------------------------

def verifica_delta(f, x0: float, L: float, soglia: float, delta: float,
                   lato: str = "entrambi", limite: str = "finito") -> Verifica:
    """Verifica (sui campioni) che 0 < |x − x0| < δ ⇒ condizione."""
    x = campioni_intorno(x0, delta, lato)
    y = valuta(f, x)
    ok = condizione(y, limite, L, soglia)
    n_dom = int(np.count_nonzero(~np.isnan(y)))
    viol = ~ok
    return Verifica(ok=bool(n_dom > 0 and not viol.any()), n_dominio=n_dom,
                    x_viol=x[viol], y_viol=y[viol])


def _bisezione_geometrica(funziona, lo: float, hi: float) -> float:
    """lo funziona, hi no: restringe [lo, hi] in scala log e restituisce lo."""
    while hi / lo > 1.0 + TOL_REL:
        mid = math.sqrt(lo * hi)
        if funziona(mid):
            lo = mid
        else:
            hi = mid
    return lo


def trova_delta(f, x0: float, L: float, soglia: float, lato: str = "entrambi",
                limite: str = "finito", delta_max: float = 1.0,
                delta_min: float | None = None) -> Risultato:
    """Stima il più grande δ ∈ (0, δ_max] che verifica la definizione.

    Il predicato "δ funziona" è monotono (se vale per δ vale per ogni δ' < δ),
    quindi si usa una bisezione (geometrica) su δ.
    """
    if delta_min is None:
        delta_min = DELTA_MIN * max(1.0, abs(x0))

    def funziona(d):
        return verifica_delta(f, x0, L, soglia, d, lato, limite).ok

    v_max = verifica_delta(f, x0, L, soglia, delta_max, lato, limite)
    if v_max.n_dominio == 0:
        return Risultato(None, "fuori_dominio",
                         "nessun punto del dominio nell'intorno di x₀: "
                         "la definizione non si può applicare")
    if v_max.ok:
        return Risultato(delta_max, "ok", f"δ stimato ≈ {fmt(delta_max)} (valore massimo cercato)")
    v_min = verifica_delta(f, x0, L, soglia, delta_min, lato, limite)
    if v_min.n_dominio == 0:
        return Risultato(None, "fuori_dominio",
                         "x₀ non è di accumulazione per il dominio: "
                         "vicino a x₀ non ci sono punti in cui f è definita")
    if not v_min.ok:
        return Risultato(None, "nessuno", MSG_NESSUN_DELTA)
    d = _bisezione_geometrica(funziona, delta_min, delta_max)
    return Risultato(d, "ok", f"δ stimato ≈ {fmt(d)}")


MSG_NESSUN_DELTA = "nessun δ trovato: il limite potrebbe non essere L, o non esistere"


# ---------------------------------------------------------------------------
# Funzioni: x → ±∞
# ---------------------------------------------------------------------------

def _riflessa(f, verso: str):
    if verso == "+inf":
        return f
    if verso == "-inf":
        return lambda x: f(-np.asarray(x, dtype=float))
    raise ValueError(f"verso sconosciuto: {verso!r}")


def verifica_M(f, L: float, soglia: float, M: float, verso: str = "+inf",
               limite: str = "finito", x_max: float = X_MAX) -> Verifica:
    """Verifica che x > M ⇒ condizione (o x < M per x → −∞).

    Per x → −∞, ``M`` è il valore vero (negativo di solito): si controlla x < M.
    """
    g = _riflessa(f, verso)
    m = M if verso == "+inf" else -M
    t = campioni_coda(m, x_max)
    y = valuta(g, t)
    ok = condizione(y, limite, L, soglia)
    viol = ~ok
    x = t if verso == "+inf" else -t
    n_dom = int(np.count_nonzero(~np.isnan(y)))
    return Verifica(ok=bool(n_dom > 0 and not viol.any()), n_dominio=n_dom,
                    x_viol=x[viol], y_viol=y[viol])


def trova_M(f, L: float, soglia: float, verso: str = "+inf",
            limite: str = "finito", M_min: float = 0.0,
            x_max: float = X_MAX) -> Risultato:
    """Stima il più piccolo M (in [M_min, x_max)) tale che x > M ⇒ condizione.

    Per x → −∞ cerca il più grande M ≤ −M_min tale che x < M ⇒ condizione.
    Il predicato è monotono in M, quindi si usa una bisezione (sulla variabile
    asinh(M), che tratta bene sia valori piccoli sia molto grandi).
    """
    segno = 1.0 if verso == "+inf" else -1.0

    def funziona(m):  # m: soglia sul semiasse "positivo" (dopo la riflessione)
        return verifica_M(f, L, soglia, segno * m, verso, limite, x_max).ok

    m_lo, m_hi = M_min, x_max / 10.0
    if not funziona(m_hi):
        return Risultato(None, "nessuno",
                         f"nessun M trovato fino a |x| ≈ {fmt(m_hi)}: "
                         "il limite potrebbe non essere L, o non esistere")
    if funziona(m_lo):
        return Risultato(segno * m_lo, "ok",
                         f"M stimato = {fmt(segno * m_lo)} (valore minimo cercato)")
    a, b = math.asinh(m_lo), math.asinh(m_hi)   # a non funziona, b sì
    for _ in range(60):
        mid = 0.5 * (a + b)
        if funziona(math.sinh(mid)):
            b = mid
        else:
            a = mid
        if math.sinh(b) - math.sinh(a) <= TOL_REL * max(1.0, abs(math.sinh(b))):
            break
    M = segno * math.sinh(b)
    return Risultato(M, "ok", f"M stimato ≈ {fmt(M)}")


# ---------------------------------------------------------------------------
# Successioni: n → ∞
# ---------------------------------------------------------------------------

def termini(a, n_max: int) -> tuple[np.ndarray, np.ndarray]:
    """Restituisce (n, aₙ) per n = 1..n_max."""
    n = np.arange(1, int(n_max) + 1, dtype=float)
    return n, valuta(a, n)


def verifica_N(valori: np.ndarray, L: float, soglia: float, N: int,
               limite: str = "finito") -> Verifica:
    """Verifica che n > N ⇒ condizione, per n ≤ n_max (valori[k] = a_{k+1})."""
    valori = np.asarray(valori, dtype=float)
    n = np.arange(1, valori.size + 1, dtype=float)
    dopo = n > N
    ok = condizione(valori, limite, L, soglia)
    viol = dopo & ~ok
    n_dom = int(np.count_nonzero(dopo & ~np.isnan(valori)))
    return Verifica(ok=bool(n_dom > 0 and not viol.any()), n_dominio=n_dom,
                    x_viol=n[viol], y_viol=valori[viol])


def trova_N(valori: np.ndarray, L: float, soglia: float,
            limite: str = "finito") -> Risultato:
    """Il più piccolo N tale che n > N ⇒ condizione (per n ≤ n_max).

    N = ultimo indice che viola la condizione (0 se nessuno la viola): è il
    più piccolo N valido con la convenzione n > N.
    Se l'ultimo termine calcolato viola, nessun N funziona entro n_max. Per
    prudenza N viene rifiutato anche se dopo di esso restano troppo pochi
    termini verificati (meno di CODA_MIN o del CODA_FRAZ · n_max).
    """
    valori = np.asarray(valori, dtype=float)
    ok = condizione(valori, limite, L, soglia)
    viol = np.flatnonzero(~ok)
    n_max = valori.size
    if viol.size == 0:
        return Risultato(0, "ok", "N stimato = 0: tutti i termini calcolati verificano la condizione")
    ultimo = int(viol[-1]) + 1          # indice n (1-based)
    if ultimo >= n_max:
        return Risultato(None, "nessuno",
                         f"nessun N trovato entro n_max = {n_max}: "
                         "la successione potrebbe non tendere a L, o servono più termini")
    if n_max - ultimo < max(CODA_MIN, CODA_FRAZ * n_max):
        # la condizione vale solo per gli ultimi pochissimi termini calcolati:
        # non è un indizio sufficiente (es. (−1)ⁿ con n_max pari)
        return Risultato(None, "nessuno",
                         f"nessun N trovato entro n_max = {n_max}: la condizione vale "
                         f"solo per {_ultimi(n_max - ultimo)} "
                         "(il limite potrebbe non essere L; prova ad aumentare n_max)")
    return Risultato(ultimo, "ok", f"N stimato = {ultimo}")


def _ultimi(k: int) -> str:
    return "l'ultimo termine calcolato" if k == 1 else f"gli ultimi {k} termini calcolati"


# ---------------------------------------------------------------------------
# Parsing delle espressioni (sympy, lazy)
# ---------------------------------------------------------------------------

_NOMI_FUNZIONI = {
    # nome scritto dall'utente -> nome dell'attributo sympy
    "sin": "sin", "cos": "cos", "tan": "tan", "cot": "cot",
    "sec": "sec", "csc": "csc",
    "asin": "asin", "acos": "acos", "atan": "atan",
    "arcsin": "asin", "arccos": "acos", "arctan": "atan",
    "sinh": "sinh", "cosh": "cosh", "tanh": "tanh",
    "asinh": "asinh", "acosh": "acosh", "atanh": "atanh",
    "exp": "exp", "log": "log", "ln": "log", "sqrt": "sqrt",
    "abs": "Abs", "Abs": "Abs", "sign": "sign", "sgn": "sign",
    "floor": "floor", "ceil": "ceiling", "ceiling": "ceiling",
    "cbrt": "cbrt", "max": "Max", "min": "Min",
}
_NOMI_COSTANTI = {"pi": "pi", "E": "E", "e": "E", "oo": "oo", "inf": "oo"}

NOMI_AMMESSI = sorted(set(_NOMI_FUNZIONI) | set(_NOMI_COSTANTI))

_RE_TOKEN = re.compile(r"\s*(?:(\d+\.?\d*(?:[eE][+-]?\d+)?|\.\d+(?:[eE][+-]?\d+)?)"
                       r"|([A-Za-z_][A-Za-z_0-9]*)|(\*\*|[-+*/^(),!]))")


def _controlla_token(testo: str, var: str) -> None:
    """Analisi lessicale con whitelist: solo numeri, operatori, la variabile
    e i nomi ammessi. Niente attributi, niente nomi arbitrari."""
    pos = 0
    testo = testo.rstrip()
    while pos < len(testo):
        m = _RE_TOKEN.match(testo, pos)
        if not m or m.end() == pos:
            car = testo[pos:].lstrip()[:1]
            raise ErroreEspressione(f"carattere non ammesso: «{car}»")
        nome = m.group(2)
        if nome is not None and nome != var and nome not in _NOMI_FUNZIONI \
                and nome not in _NOMI_COSTANTI:
            altra = "n" if var == "x" else "x"
            if nome == altra:
                raise ErroreEspressione(
                    f"variabile sbagliata: qui la variabile è «{var}», non «{nome}»")
            raise ErroreEspressione(
                f"nome non riconosciuto: «{nome}». Usa «{var}» e le funzioni "
                f"ammesse (sin, cos, exp, log, sqrt, abs, …); "
                f"per moltiplicare scrivi «*»")
        pos = m.end()


def parse_espressione(testo: str, var: str = "x"):
    """Converte una stringa (es. ``sin(x)/x``, ``(1+1/n)^n``) in un'espressione
    sympy e in una funzione numpy vettorizzata.

    Restituisce ``(espressione_sympy, funzione_numpy)``.
    Solleva ``ErroreEspressione`` con un messaggio in italiano.
    """
    import sympy as sp
    from sympy.parsing.sympy_parser import (
        convert_xor, implicit_multiplication_application, parse_expr,
        standard_transformations)

    if var not in ("x", "n"):
        raise ValueError("var deve essere 'x' oppure 'n'")
    testo = (testo or "").strip()
    if not testo:
        raise ErroreEspressione("scrivi un'espressione")
    if len(testo) > 300:
        raise ErroreEspressione("espressione troppo lunga")
    testo = testo.replace("·", "*").replace("×", "*").replace("−", "-")
    testo = testo.replace("²", "^2").replace("³", "^3")
    if "__" in testo:
        raise ErroreEspressione("sequenza non ammessa: «__»")
    _controlla_token(testo, var)
    if testo.count("(") != testo.count(")"):
        raise ErroreEspressione("parentesi non bilanciate")

    simbolo = sp.Symbol(var, real=True)
    locali = {nome: getattr(sp, attr) for nome, attr in _NOMI_FUNZIONI.items()}
    locali.update({nome: getattr(sp, attr) for nome, attr in _NOMI_COSTANTI.items()})
    locali[var] = simbolo
    globali = {"__builtins__": {}, "Integer": sp.Integer, "Float": sp.Float,
               "Rational": sp.Rational, "Symbol": sp.Symbol,
               "factorial": sp.factorial}
    trasf = standard_transformations + (implicit_multiplication_application, convert_xor)
    try:
        expr = parse_expr(testo, local_dict=locali, global_dict=globali,
                          transformations=trasf, evaluate=True)
    except ErroreEspressione:
        raise
    except Exception as exc:  # noqa: BLE001
        raise ErroreEspressione(f"sintassi non valida ({type(exc).__name__})") from None
    if not isinstance(expr, sp.Expr):
        raise ErroreEspressione("l'espressione non è un'espressione numerica")
    extra = expr.free_symbols - {simbolo}
    if extra:
        raise ErroreEspressione("variabili non ammesse: " + ", ".join(map(str, extra)))
    if expr.has(sp.oo, -sp.oo, sp.zoo, sp.nan):
        raise ErroreEspressione("l'espressione contiene ∞ o un valore indefinito")

    fnum = sp.lambdify(simbolo, expr, modules="numpy")

    def f(x):
        return fnum(np.asarray(x, dtype=float))

    return expr, f


def calcola_limite(espressione, var: str, punto: str, x0: float = 0.0,
                   lato: str = "entrambi") -> tuple[str, float | None, str]:
    """Calcola il limite simbolicamente con ``sympy.limit``.

    ``punto``: ``"x0"``, ``"+inf"`` o ``"-inf"`` (per le successioni ``"+inf"``).
    Restituisce ``(tipo, valore, messaggio)`` con tipo in
    ``"finito" | "+inf" | "-inf" | "non_esiste" | "sconosciuto"``.
    """
    import sympy as sp

    if isinstance(espressione, str):
        espressione, _ = parse_espressione(espressione, var)
    simbolo = sp.Symbol(var, real=True)
    if var == "n":
        simbolo_n = sp.Symbol("n", integer=True, positive=True)
        espressione = espressione.subs(simbolo, simbolo_n)
        simbolo = simbolo_n
        punto = "+inf"
    if punto == "+inf":
        dove, direzione = sp.oo, "-"
    elif punto == "-inf":
        dove, direzione = -sp.oo, "+"
    else:
        dove = sp.nsimplify(x0, rational=True)
        direzione = {"entrambi": "+-", "destro": "+", "sinistro": "-"}[lato]
    try:
        if var == "n":
            ris = sp.limit_seq(espressione, simbolo)
            if ris is None:
                ris = sp.limit(espressione, simbolo, sp.oo)
        else:
            ris = sp.limit(espressione, simbolo, dove, dir=direzione)
    except ValueError:
        return ("non_esiste", None,
                "il limite non esiste: i limiti destro e sinistro sono diversi")
    except (NotImplementedError, RecursionError, TypeError, AttributeError):
        return ("sconosciuto", None,
                "sympy non riesce a calcolare questo limite: inserisci L a mano")
    if ris is None:
        return ("sconosciuto", None,
                "sympy non riesce a calcolare questo limite: inserisci L a mano")
    if ris == sp.oo:
        return ("+inf", None, "il limite è +∞")
    if ris == -sp.oo:
        return ("-inf", None, "il limite è −∞")
    if isinstance(ris, sp.AccumBounds) or ris.has(sp.AccumBounds):
        return ("non_esiste", None,
                "il limite non esiste: la funzione oscilla (sympy trova un intervallo di valori)")
    if ris == sp.zoo or ris.has(sp.zoo, sp.nan):
        return ("non_esiste", None, "il limite non esiste (∞ senza segno: i lati divergono in versi opposti)")
    if ris.free_symbols or ris.has(sp.Limit):
        return ("sconosciuto", None,
                "sympy non riesce a calcolare questo limite: inserisci L a mano")
    try:
        val = complex(sp.N(ris))
    except (TypeError, ValueError):
        return ("sconosciuto", None,
                "sympy non riesce a calcolare questo limite: inserisci L a mano")
    if abs(val.imag) > 1e-12:
        return ("non_esiste", None, "il limite non è un numero reale")
    testo = sp.latex(ris)
    return ("finito", val.real, f"L = {testo}")


# ---------------------------------------------------------------------------
# Utilità
# ---------------------------------------------------------------------------

def fmt(v: float | None, cifre: int = 3) -> str:
    """Formatta un numero in modo compatto (notazione scientifica se serve)."""
    if v is None:
        return "—"
    if isinstance(v, (int, np.integer)) or (float(v).is_integer() and abs(v) < 1e7):
        return str(int(v))
    a = abs(v)
    if a != 0 and (a < 1e-3 or a >= 1e6):
        mant, esp = f"{v:.{cifre - 1}e}".split("e")
        return f"{mant}·10^{int(esp)}"
    return f"{v:.{cifre}g}" if a < 1 else f"{v:.{max(cifre, len(str(int(a))) + 2)}g}"
