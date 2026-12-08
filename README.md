# 🎯 Il gioco del limite

Visualizzatore interattivo della **definizione formale di limite** (ε-δ, ε-N, ε-M) per
successioni e funzioni, con x → x₀ (anche unilaterale) e x → ±∞, e con limiti finiti e infiniti.

Il limite è presentato come un gioco a due: lo **Scettico** sceglie una tolleranza ε, tu
rispondi con un δ (oppure N, o M). Se hai una risposta per *ogni* ε, il limite è dimostrato.
Puoi rispondere tu (🎮 modalità manuale) o lasciar rispondere il computer (🤖 modalità automatica).

**Demo:** <https://cristianobattini.github.io/definizione-limite/>

Tutta la logica è in **Python** e gira nel browser con [PyScript](https://pyscript.net/) (Pyodide).
Il grafico usa [Plotly.js](https://plotly.com/javascript/), la definizione è resa con
[KaTeX](https://katex.org/). Non serve nessun server: sono solo file statici.

## Cosa fa

| # | Modalità | Definizione |
|---|----------|-------------|
| 1 | successione → L | ∀ε ∃N : n > N ⇒ \|aₙ − L\| < ε |
| 2 | successione → ±∞ | ∀K ∃N : n > N ⇒ aₙ > K (o < −K) |
| 3 | f(x), x → x₀, L finito (anche x₀⁺ / x₀⁻) | ∀ε ∃δ : 0 < \|x − x₀\| < δ ⇒ \|f(x) − L\| < ε |
| 4 | f(x), x → x₀, limite ±∞ | ∀K ∃δ : 0 < \|x − x₀\| < δ ⇒ f(x) > K (o < −K) |
| 5 | f(x), x → ±∞, L finito | ∀ε ∃M : x > M (o x < M) ⇒ \|f(x) − L\| < ε |
| 6 | f(x), x → ±∞, limite ±∞ | ∀K ∃M : x > M ⇒ f(x) > K |

- **Manuale:** muovi ε (o K) e la tua risposta δ / N / M. Un badge dice se la condizione è
  verificata, e i punti che la violano diventano rossi.
- **Automatica:** muovi solo ε e il programma stima δ / N / M e lo disegna.
- Il riquadro **«Passo per passo»** spiega ogni round con i valori correnti: sfida, risposta,
  verdetto e cosa provare dopo.
- Lo slider di ε è logaritmico (da 10⁻³ a 10). Ci sono anche lo **zoom automatico** sul
  rettangolo ε-δ, il pulsante **🎬 Anima** (ε scende con continuità e δ lo segue) e il link
  **🔗 Condividi**, che salva nell'URL modalità, funzione, x₀, ε e il resto.
- Puoi scrivere una funzione tua (`sin(x)/x`, `(1+1/n)^n`, `x^2 sin(1/x)`…): viene interpretata
  con sympy (`parse_expr` con un elenco chiuso di nomi ammessi, niente `eval` libero). Il limite
  L può essere calcolato con `sympy.limit`, ma lo puoi sempre sovrascrivere a mano.
- Gli esempi predefiniti, inclusi i controesempi sin(1/x) e (−1)ⁿ, usano solo numpy e
  funzionano appena Python è pronto. Sympy viene scaricato solo quando serve.

## Struttura

```
index.html            layout, controlli, area grafico, definizione, guida
style.css             tema scuro, responsive
pyscript.toml         config PyScript: numpy all'avvio + moduli locali
main.py               glue PyScript: eventi, DOM, Plotly.react, sympy lazy
calcolo.py            logica pura: trova_delta, trova_M, trova_N, verifiche, parsing
grafico.py            logica pura: figura Plotly, testo KaTeX, spiegazione
esempi.py             esempi predefiniti (solo numpy)
tests/                test pytest di calcolo.py e grafico.py
```

`calcolo.py`, `grafico.py` ed `esempi.py` non dipendono da PyScript né dal DOM: si testano in
locale con pytest.

### Come si stima δ

Il predicato «δ funziona» è monotono (se vale per δ, vale per ogni δ' < δ), quindi si fa una
**bisezione geometrica su δ** in (0, δ_max]. Per verificare un δ, f viene valutata con numpy su
qualche migliaio di punti di (x₀ − δ, x₀ + δ) \ {x₀}. I punti sono presi da una griglia lineare,
da una griglia logaritmica che si addensa verso x₀ e da una griglia fitta vicino al bordo δ.
I punti fuori dominio (nan / inf) sono esclusi; se nell'intorno non c'è nessun punto del dominio,
viene segnalato. M si cerca allo stesso modo su [M, 10⁸], con una bisezione sulla variabile
asinh(M). N è semplicemente l'ultimo indice n ≤ n_max che viola la condizione.

## Eseguirlo in locale

Serve solo un server statico (PyScript non funziona aprendo il file con `file://`):

```bash
python -m http.server 8000
```

Poi apri <http://localhost:8000/>.

## Test

```bash
pip install -r requirements-dev.txt
```

```bash
python -m pytest -q
```

I test girano anche su GitHub Actions a ogni push (`.github/workflows/test.yml`).

## Pubblicazione su GitHub Pages

Il sito usa solo percorsi relativi, quindi funziona anche da una sottocartella
(`https://<utente>.github.io/<repo>/`). Il file `.nojekyll` evita che Jekyll elabori i file.

1. Unisci il lavoro nel branch `main`.
2. Su GitHub: **Settings → Pages → Build and deployment → Source: «Deploy from a branch»**,
   poi **Branch: `main`** e cartella **`/ (root)`** → **Save**.
3. Dopo un minuto circa il sito è online su `https://<utente>.github.io/<repo>/`.

## Versioni

- PyScript `@pyscript/core` 0.7.31, con Pyodide 314.0.2 (Python 3.14)
- Plotly.js (`plotly.js-dist-min`) 4.3.1
- KaTeX 0.19.1

Sono tutte caricate da jsDelivr, con la versione fissata in `index.html`.

## Limiti noti

- **È una stima numerica, non una dimostrazione.** La condizione viene controllata su un numero
  finito di campioni, quindi può non vedere picchi molto stretti tra un campione e l'altro. Per
  questo l'interfaccia dice sempre «δ stimato».
- **Virgola mobile.** I campioni non si avvicinano a x₀ più di 10⁻¹¹ · max(1, |x₀|): più vicino,
  la virgola mobile dà risultati falsi (ad esempio (eˣ − 1)/x vale 0 per x ≈ 10⁻²⁰). Per lo
  stesso motivo non si cercano δ più piccoli di 10⁻¹⁰ · max(1, |x₀|).
- Per x → ±∞ si controlla fino a |x| = 10⁸; per le successioni fino a n_max (massimo 2000). N
  viene rifiutato se dopo di lui restano troppo pochi termini verificati.
- Le potenze con esponente frazionario e base negativa (es. `x^(1/3)` per x < 0) sono fuori
  dominio, come in numpy.
- **Primo caricamento:** la prima volta il browser scarica Pyodide e numpy (qualche MB, alcuni
  secondi); poi restano in cache. Sympy si scarica solo se scrivi una funzione tua o chiedi il
  calcolo di L, e richiede qualche secondo in più.
- `sympy.limit` può non riuscire a calcolare alcuni limiti, o metterci molto: in quel caso
  inserisci L a mano.
