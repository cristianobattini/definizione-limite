"""Test della logica pura (calcolo.py). Esegui con:  python -m pytest"""

import math
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import calcolo as c  # noqa: E402
import esempi  # noqa: E402


def griglia_fitta(x0, delta, lato="entrambi", n=400_001):
    """Griglia indipendente (diversa da quella di calcolo.py)."""
    d = np.linspace(0, delta, n, endpoint=False)[1:]
    d = np.concatenate([d, delta * np.logspace(-14, 0, 20_000, endpoint=False)])
    parti = []
    if lato in ("entrambi", "destro"):
        parti.append(x0 + d)
    if lato in ("entrambi", "sinistro"):
        parti.append(x0 - d)
    return np.concatenate(parti)


# --- trova_delta -------------------------------------------------------------

def test_delta_sinx_su_x():
    f = lambda x: np.sin(x) / x  # noqa: E731
    r = c.trova_delta(f, 0.0, 1.0, 0.01)
    assert r.trovato and r.valore > 0
    x = griglia_fitta(0.0, r.valore)
    with np.errstate(all="ignore"):
        assert np.all(np.abs(f(x) - 1.0) < 0.01)
    # valore atteso: x²/6 < ε  ⇒  δ ≈ √(6ε) ≈ 0.245 (stima per difetto)
    assert 0.2 < r.valore <= math.sqrt(6 * 0.01) * 1.01


def test_sin_1_su_x_nessun_delta():
    r = c.trova_delta(lambda x: np.sin(1 / x), 0.0, 0.0, 0.5)
    assert not r.trovato
    assert r.stato == "nessuno"
    assert "nessun δ" in r.messaggio


def test_x_sin_1_su_x():
    r = c.trova_delta(lambda x: x * np.sin(1 / x), 0.0, 0.0, 0.01)
    assert r.trovato and r.valore >= 0.0099


def test_delta_monotono_e_verifica_manuale():
    f = lambda x: x**2  # noqa: E731
    r = c.trova_delta(f, 1.0, 1.0, 0.1)
    assert r.trovato
    assert c.verifica_delta(f, 1.0, 1.0, 0.1, r.valore * 0.5).ok
    v = c.verifica_delta(f, 1.0, 1.0, 0.1, r.valore * 3)
    assert not v.ok and v.n_viol > 0


def test_cancellazione_numerica():
    # (e^x − 1)/x: vicinissimo a 0 la virgola mobile dà 0, non 1
    r = c.trova_delta(lambda x: (np.exp(x) - 1) / x, 0.0, 1.0, 0.1)
    assert r.trovato and r.valore > 0.15


def test_limite_sbagliato():
    r = c.trova_delta(lambda x: np.sin(x) / x, 0.0, 1.5, 0.1)
    assert not r.trovato


def test_limiti_infiniti_e_unilaterali():
    r = c.trova_delta(lambda x: 1 / x**2, 0.0, 0.0, 100.0, limite="+inf")
    assert r.trovato and abs(r.valore - 0.1) < 1e-3
    inv = lambda x: 1 / x  # noqa: E731
    assert not c.trova_delta(inv, 0.0, 0.0, 10.0, limite="+inf").trovato
    assert c.trova_delta(inv, 0.0, 0.0, 10.0, lato="destro", limite="+inf").trovato
    assert c.trova_delta(inv, 0.0, 0.0, 10.0, lato="sinistro", limite="-inf").trovato
    assert not c.trova_delta(inv, 0.0, 0.0, 10.0, lato="destro", limite="-inf").trovato


def test_fuori_dominio():
    r = c.trova_delta(lambda x: np.sqrt(x), -1.0, 0.0, 0.1)
    assert r.stato == "fuori_dominio"
    # sqrt in 0 da destra: i punti a sinistra sono esclusi (fuori dominio)
    r = c.trova_delta(lambda x: np.sqrt(x), 0.0, 0.0, 0.1)
    assert r.trovato and abs(r.valore - 0.01) < 1e-4


# --- trova_N ------------------------------------------------------------------

def test_N_uno_su_n():
    _, a = c.termini(lambda n: 1 / n, 500)
    r = c.trova_N(a, 0.0, 0.01)
    assert r.trovato and abs(r.valore - 100) <= 1
    assert c.verifica_N(a, 0.0, 0.01, r.valore).ok
    assert not c.verifica_N(a, 0.0, 0.01, r.valore - 2).ok


@pytest.mark.parametrize("n_max", [60, 61, 200])
@pytest.mark.parametrize("L", [1.0, -1.0, 0.0])
def test_N_meno_uno_alla_n(n_max, L):
    _, a = c.termini(lambda n: (-1.0) ** n, n_max)
    r = c.trova_N(a, L, 0.5)
    assert not r.trovato
    assert "nessun N" in r.messaggio


def test_N_infinito():
    _, a = c.termini(lambda n: n**2, 50)
    r = c.trova_N(a, 0.0, 100.0, limite="+inf")
    assert r.valore == 10


# --- trova_M ------------------------------------------------------------------

def test_M_razionale():
    f = lambda x: (2 * x + 1) / (x - 3)  # noqa: E731
    r = c.trova_M(f, 2.0, 0.01)
    assert r.trovato and math.isfinite(r.valore)
    # |7/(x−3)| < 0.01  ⇔  x > 703
    assert 700 < r.valore < 710
    r = c.trova_M(f, 2.0, 0.01, verso="-inf")
    assert r.trovato and -700 < r.valore < -690


def test_M_non_converge():
    assert not c.trova_M(np.sin, 0.0, 0.5).trovato


def test_M_infinito():
    r = c.trova_M(lambda x: x, 0.0, 100.0, limite="+inf")
    assert r.trovato and abs(r.valore - 100) < 1


# --- esempi (solo numpy) ------------------------------------------------------

@pytest.mark.parametrize("es", esempi.ESEMPI, ids=lambda e: e["id"])
def test_esempi(es):
    controesempio = "controesempio" in es["nome"]
    if es["tipo"] == "succ":
        _, a = c.termini(es["f"], es["n_max"])
        r = c.trova_N(a, es["L"], es["eps"], es["limite"])
    elif es["punto"] == "x0":
        r = c.trova_delta(es["f"], es["x0"], es["L"], es["eps"], es["lato"], es["limite"])
    else:
        r = c.trova_M(es["f"], es["L"], es["eps"], es["punto"], es["limite"])
    assert r.trovato != controesempio


# --- parsing e sympy ------------------------------------------------------------

sympy = pytest.importorskip("sympy")


@pytest.mark.parametrize("testo, var, x, atteso", [
    ("sin(x)/x", "x", 0.5, math.sin(0.5) / 0.5),
    ("x^2 + 2x", "x", 3.0, 15.0),
    ("(1+1/n)^n", "n", 10.0, (1.1) ** 10),
    ("abs(x) + sqrt(4) + ln(E)", "x", -1.0, 4.0),
    ("2 pi", "x", 1.0, 2 * math.pi),
    ("(-1)**n", "n", 3.0, -1.0),
])
def test_parse(testo, var, x, atteso):
    _, f = c.parse_espressione(testo, var)
    y = c.valuta(f, np.array([x, x]))
    assert np.allclose(y, atteso)


@pytest.mark.parametrize("testo, var, frammento", [
    ("sin(x", "x", "parentesi"),
    ("y + 1", "x", "nome non riconosciuto"),
    ("n + 1", "x", "variabile sbagliata"),
    ("x + 1", "n", "variabile sbagliata"),
    ("__import__('os')", "x", "non ammess"),
    ("x.real", "x", "non ammesso"),
    ("open(x)", "x", "nome non riconosciuto"),
    ("x +* 2", "x", "sintassi"),
    ("", "x", "scrivi"),
])
def test_parse_errori(testo, var, frammento):
    with pytest.raises(c.ErroreEspressione) as exc:
        c.parse_espressione(testo, var)
    assert frammento in str(exc.value)


@pytest.mark.parametrize("testo, var, punto, x0, lato, tipo, valore", [
    ("sin(x)/x", "x", "x0", 0, "entrambi", "finito", 1.0),
    ("sin(1/x)", "x", "x0", 0, "entrambi", "non_esiste", None),
    ("1/x", "x", "x0", 0, "destro", "+inf", None),
    ("1/x", "x", "x0", 0, "sinistro", "-inf", None),
    ("1/x", "x", "x0", 0, "entrambi", "non_esiste", None),
    ("(2x+1)/(x-3)", "x", "+inf", 0, "entrambi", "finito", 2.0),
    ("exp(x)", "x", "-inf", 0, "entrambi", "finito", 0.0),
    ("(1+1/n)^n", "n", "+inf", 0, "entrambi", "finito", math.e),
    ("(-1)^n", "n", "+inf", 0, "entrambi", "non_esiste", None),
    ("n^2", "n", "+inf", 0, "entrambi", "+inf", None),
])
def test_calcola_limite(testo, var, punto, x0, lato, tipo, valore):
    t, v, _ = c.calcola_limite(testo, var, punto, x0, lato)
    assert t == tipo
    if valore is not None:
        assert v == pytest.approx(valore)
