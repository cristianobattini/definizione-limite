"""La scena (figura, definizione, spiegazione) si costruisce per ogni esempio
e in ogni modalità, senza browser."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import esempi  # noqa: E402
import grafico as g  # noqa: E402


def stato_da(e, modo, zoom):
    return dict(tipo=e["tipo"], punto=e["punto"], x0=e["x0"], lato=e["lato"],
                limite=e["limite"], L=e["L"], L_tex=e["L_tex"], eps=e["eps"],
                modo=modo, delta=0.2, N=5, M=10.0, n_max=e.get("n_max", 200),
                zoom=zoom, vista=e["vista"], vista_utente=None)


@pytest.mark.parametrize("zoom", [False, True])
@pytest.mark.parametrize("modo", ["auto", "manuale"])
@pytest.mark.parametrize("es", esempi.ESEMPI, ids=lambda e: e["id"])
def test_scena(es, modo, zoom):
    s = stato_da(es, modo, zoom)
    r = g.calcola(s, es["f"])
    dati, layout = g.figura(s, es["f"], r)
    assert dati and layout["xaxis"]["range"][0] < layout["xaxis"]["range"][1]
    assert layout["yaxis"]["range"][0] < layout["yaxis"]["range"][1]
    assert "\\forall" in g.definizione_tex(s)
    classe, testo = g.badge(s, r)
    assert classe in ("ok", "ko", "warn") and testo
    passi = g.spiegazione(s, r)
    assert len(passi) == 4
    if modo == "auto":
        assert (classe == "ok") != ("controesempio" in es["nome"])
