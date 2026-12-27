"""
ft_translate_train_v4.py - traduce in INGLESE la richiesta di ogni esempio del training v4 (out_v4\\train_final_v4.jsonl), cosi' il modello
si addestra su italiano E inglese. Cambia solo il testo tra le virgolette di RICHIESTA: schema, template del prompt (italiano), query di
riferimento restano identici. Quindi l'etichetta (la query) resta quella verificata per esecuzione: la traduzione della richiesta non puo'
renderla sbagliata, puo' al piu' tradire il significato della richiesta; per questo ogni traduzione e' controllata.

Controlli (gli stessi di ft_translate_eval.py, piu' un giudice in batch):
  1. numeri identici;  2. valori d'esempio dello schema e valori testuali della query di riferimento, presenti nella richiesta italiana,
  identici nella traduzione;  3. Gemini (temperatura 0) conferma che le due frasi chiedono la stessa cosa.
Riprendibile: ogni risultato e' scritto subito in out_v4\\train_en_cache.jsonl; se si ferma (quota, rete) basta rilanciare.
Una traduzione scartata viene ritentata nei lanci successivi (fino a 3 volte), poi esclusa.

Uso (da finetune\\, GEMINI_API_KEY nel .env):
    ..\\venv\\Scripts\\python.exe .\\ft_translate_train_v4.py --probe          # prova la quota con una chiamata
    ..\\venv\\Scripts\\python.exe .\\ft_translate_train_v4.py --limit 45        # prova su 45 esempi, poi guarda il cache
    ..\\venv\\Scripts\\python.exe .\\ft_translate_train_v4.py                   # tutto (circa 800 chiamate)
    ..\\venv\\Scripts\\python.exe .\\ft_translate_train_v4.py --build           # scrive out_v4\\train_final_v4_bi.jsonl (italiano + inglese)
"""
# MAPPA DEL FILE: leftover_italian() trova le parole italiane rimaste in una traduzione; gem() chiama Gemini con i tentativi
# e le pause necessari per la quota; main() traduce a blocchi, controlla ogni traduzione (check di ft_translate_eval, parole
# italiane rimaste, giudice in batch) e salva subito ogni risultato nel file cache; build() unisce italiano e inglese
# nel dataset finale. Il numero di chiamate a Gemini e' alto: per questo il lavoro e' riprendibile.
import argparse, json, os, random, re, sys, time

# Cartella di questo script; si importa ft_translate_eval (T) con le sue regole di controllo e il prompt di traduzione.
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ft_translate_eval as T

# File di ingresso (training v4 in italiano), cache delle traduzioni (una riga per esempio, scritta subito) e file finale bilingue.
IN = os.path.join(HERE, "out_v4", "train_final_v4.jsonl")
CACHE = os.path.join(HERE, "out_v4", "train_en_cache.jsonl")
OUT = os.path.join(HERE, "out_v4", "train_final_v4_bi.jsonl")

# Giudice in batch: un'unica chiamata valuta molte coppie italiano/inglese e restituisce gli identificativi di quelle NON equivalenti.
BATCH_JUDGE = """For each numbered pair, decide whether the Italian and the English request ask a database for exactly the same thing: same conditions, same comparison operators and directions (more than / at least / less than / between / different from), same logical connectors (and / or / not), same collections and fields. Ignore language and wording.
Return ONLY JSON: {{"different": [<ids of the pairs that are NOT equivalent>]}}  (empty list if all are equivalent).

{items}
"""


# Regole in piu' aggiunte al prompt di traduzione: tutto in inglese, anche i nomi di collezioni e campi,
# tranne i valori dei dati e i nomi con il trattino basso.
EXTRA = """
STRICT: the output must be entirely English except for the data values (kept as written). Every other Italian word, including the names of collections and fields (e.g. "previsioni" -> "forecasts", "alberi" -> "trees", "livello confidenza" -> "confidence level", "atmosfera falso" -> "atmosphere false"), must be translated into the natural English word, even when it looks like an identifier. Names written with underscores (new_field_name) stay as written.
Examples: "Elenca le previsioni con livello confidenza inferiore a 3" -> "List the forecasts with a confidence level below 3"; "Collega i campi agli abbonamenti" -> "Link the fields to the subscriptions".
"""

# parole che restano uguali in italiano e inglese (o nomi propri/sigle): non sono errori
# Parole identiche in italiano e in inglese (o nomi propri e sigle): se restano uguali nella traduzione non sono errori.
SAME_OK = {"database", "query", "totale", "tipo", "area", "area", "video", "audio", "menu", "data", "radio", "email", "mail", "hotel",
           "club", "sport", "team", "film", "bar", "originale", "normale", "locale", "personale", "manual", "manuale", "finale", "digitale",
           "capitale", "minimo", "massimo", "media", "medio", "totali", "stazione", "gas", "pizza", "software", "hardware", "online", "offline",
           "volume", "firewall", "items", "false", "lorawan", "protocol", "sensor", "robot", "motor", "separate", "badge", "budget", "fragile", "credit", "ratio", "tablet", "extra", "manager", "premium", "server", "classic", "timestamp"}


# Testo tra apici singoli o doppi (valori dei dati).
_QUOTED = re.compile(r"'([^']+)'|\"([^\"]+)\"")


def _quoted_words(ctx):
    """parole (>=5 lettere) che compaiono tra virgolette nello schema/query dell'esempio: sono valori dei dati e restano come scritti."""
    out = set()
    for a, b in _QUOTED.findall(ctx or ""):
        out |= {w.lower() for w in re.findall(r"[^\W\d_]{5,}", a or b)}
    return out


# Controllo 'parole italiane rimaste': confronta le parole della richiesta italiana con quelle della traduzione,
# escludendo valori tra virgolette, identificatori con '_', parole uguali nelle due lingue e valori con la maiuscola.
# Torna la lista delle parole sospette (vuota se la traduzione e' pulita).
def leftover_italian(it, en, ctx=""):
    """parole italiane rimaste nella traduzione: tokens della richiesta italiana (>=5 lettere) ricomparsi identici fuori da virgolette e identificatori."""
    # Si tolgono prima i valori tra virgolette e gli identificatori, che possono restare invariati.
    en_clean = re.sub(r"(?<!\w)'[^']+'(?!\w)|\"[^\"]+\"|\b\w+_\w+\b", " ", en)
    it_clean = re.sub(r"(?<!\w)'[^']+'(?!\w)|\"[^\"]+\"|\b\w+_\w+\b", " ", it)
    # Insiemi di parole di almeno 5 lettere nelle due frasi.
    it_w = {w.lower() for w in re.findall(r"[^\W\d_]{5,}", it_clean)}
    en_w = {w.lower() for w in re.findall(r"[^\W\d_]{5,}", en_clean)}
    # un valore di dato scritto senza virgolette (es. Parcheggio, La vita) e' lecito: lo accetto solo se maiuscolo nell'originale
    caps = {w.lower() for w in re.findall(r"(?<![\.\"] )(?<!^)\b[A-Z][a-zà-ù]{4,}", it)}
    return sorted((it_w & en_w) - SAME_OK - caps - _quoted_words(ctx))


# Segnala che la quota GIORNALIERA di Gemini e' finita: inutile riprovare oggi, il lavoro riprendera' al prossimo lancio.
class DailyQuota(Exception):
    pass


# Chiamata a Gemini con tentativi: JSON non valido -> breve pausa e nuovo tentativo; limite al minuto -> attesa di 70 s;
# limite giornaliero -> eccezione DailyQuota; altri errori -> pausa di 5 s. Dopo 6 tentativi falliti solleva un errore.
def gem(prompt, temperature, retries=6):
    for k in range(retries):
        try:
            return T.gem(prompt, temperature)
        except json.JSONDecodeError:
            time.sleep(2)
        except Exception as ex:
            msg = str(ex)
            if "429" in msg or "quota" in msg.lower():
                if "PerDay" in msg or "per day" in msg.lower():
                    raise DailyQuota(msg[:200])
                print(f"   limite al minuto: attendo 70 s ({k + 1}/{retries})", flush=True)
                time.sleep(70)
            else:
                print("   errore Gemini:", msg[:120], flush=True)
                time.sleep(5)
    raise RuntimeError("Gemini non risponde")


# Legge le traduzioni gia' fatte (una riga per esempio), indicizzate dal numero dell'esempio.
def load_cache():
    c = {}
    if os.path.exists(CACHE):
        for l in open(CACHE, encoding="utf-8"):
            r = json.loads(l)
            c[r["i"]] = r
    return c


# Scrive una riga nel file cache e la forza su disco subito (flush): nulla si perde se lo script si ferma.
def save(f, rec):
    f.write(json.dumps(rec, ensure_ascii=False) + "\n"); f.flush()


# Opzioni: --limit (solo i primi N esempi, per prova), --batch (richieste per chiamata), --max-tries (tentativi per richiesta),
# --probe (prova la quota), --build (costruisce il dataset finale dalla cache).
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--batch", type=int, default=15)
    ap.add_argument("--max-tries", type=int, default=3)
    ap.add_argument("--probe", action="store_true")
    ap.add_argument("--build", action="store_true")
    a = ap.parse_args()

    # --probe: una sola chiamata per sapere se la quota e' disponibile.
    if a.probe:
        try:
            print(gem('Return ONLY JSON: {"ok": true}', 0.0)); print("quota disponibile")
        except DailyQuota as q:
            print("quota giornaliera esaurita:", q)
        return

    # Carica il training v4 e per ogni esempio estrae la richiesta italiana.
    rows = [json.loads(l) for l in open(IN, encoding="utf-8")]
    for i, r in enumerate(rows):
        r["_it"] = T.REQ.search(r["instruction"]).group(1)
    cache = load_cache()
    # Controllo retroattivo: le traduzioni gia' in cache con parole italiane rimaste vengono eliminate e rifatte.
    stale = [i for i, c in cache.items() if c.get("en") and leftover_italian(rows[i]["_it"], c["en"], rows[i]["instruction"] + " " + rows[i]["output"])]
    for i in stale:                                    # vecchie traduzioni con parole italiane rimaste: da rifare
        del cache[i]
    if stale:
        print(f"{len(stale)} traduzioni gia' in cache hanno parole italiane rimaste: le rifaccio", flush=True)

    # --build: non si traduce nulla, si costruisce il file finale con quello che c'e' in cache.
    if a.build:
        return build(rows, cache)

    # Da fare: gli esempi senza traduzione e senza aver esaurito i tentativi.
    todo = [i for i in range(len(rows)) if not (i in cache and (cache[i].get("en") or cache[i].get("tries", 0) >= a.max_tries))]
    if a.limit:
        todo = todo[:a.limit]
    print(f"{len(rows)} esempi | gia' tradotti: {sum(1 for c in cache.values() if c.get('en'))} | da fare in questo lancio: {len(todo)}", flush=True)
    f = open(CACHE, "a", encoding="utf-8")
    t0 = time.time(); done = 0
    # Ciclo a blocchi. Il file cache e' in aggiunta (append): ogni lancio riprende da dove si era fermato.
    try:
        for s in range(0, len(todo), a.batch):
            chunk = todo[s:s + a.batch]
            # Temperatura bassa (0.2) al primo tentativo, piu' alta (0.6) quando si ritraducono richieste gia' scartate.
            temp = 0.2 if all(cache.get(i, {}).get("tries", 0) == 0 for i in chunk) else 0.6
            items = "\n".join(f'{i}: {rows[i]["_it"]}' for i in chunk)
            out = gem(T.TR_PROMPT.format(items=items) + EXTRA, temp)
            got = {int(o["id"]): (o.get("en") or "").strip() for o in out if isinstance(o, dict) and "id" in o}
            # cand: traduzioni che hanno superato i controlli; why: motivo di scarto delle altre.
            cand, why = {}, {}
            for i in chunk:
                en = got.get(i, "")
                # Controlli fissi (numeri, valori, lunghezza) di ft_translate_eval.check, poi le parole italiane rimaste.
                w = T.check(rows[i]["_it"], en, rows[i]["instruction"], rows[i]["output"])
                if w is None and (left := leftover_italian(rows[i]["_it"], en, rows[i]["instruction"] + " " + rows[i]["output"])):
                    w = "parole italiane rimaste: " + ", ".join(left)
                if w is None:
                    cand[i] = en
                else:
                    why[i] = w
            if cand:                                   # giudice in batch sulle candidate
                items = "\n".join(f'{i}) Italian: {rows[i]["_it"]}\n   English: {en}' for i, en in cand.items())
                j = gem(BATCH_JUDGE.format(items=items), 0.0)
                bad = {int(x) for x in (j.get("different") or [])}
                for i in list(cand):
                    if i in bad:
                        why[i] = "giudice: significato diverso"; cand.pop(i)
            # Registra ogni esito: traduzione accettata, oppure numero di tentativi e motivo dell'ultimo scarto.
            for i in chunk:
                tries = cache.get(i, {}).get("tries", 0) + 1
                rec = {"i": i, "en": cand[i]} if i in cand else {"i": i, "tries": tries, "why": why.get(i, "mai tradotta")}
                cache[i] = rec; save(f, rec)
            done += len(chunk)
            ok = sum(1 for c in cache.values() if c.get("en"))
            el = time.time() - t0
            print(f"   {done}/{len(todo)}   tradotti in totale {ok}/{len(rows)}   ({el / 60:.1f} min, resto ~{el / done * (len(todo) - done) / 60:.0f} min)", flush=True)
    # Quota giornaliera finita: si salva tutto e si rilancia lo stesso comando il giorno dopo.
    except DailyQuota as q:
        print("\nQUOTA GIORNALIERA ESAURITA:", q, "\nI risultati sono salvati: rilancia domani lo stesso comando, riprende da qui.")
    finally:
        f.close()
    ok = sum(1 for c in cache.values() if c.get("en"))
    fail = sum(1 for c in cache.values() if not c.get("en") and c.get("tries", 0) >= a.max_tries)
    print(f"\nrichieste tradotte e controllate: {ok}/{len(rows)}   scartate definitivamente: {fail}")


# Costruisce il dataset bilingue: tutti gli esempi italiani piu' una copia in inglese per ogni traduzione approvata
# (stesso schema, stessa query, cambia solo il testo della richiesta). Mescolato con seme fisso.
def build(rows, cache):
    out = [{k: r[k] for k in ("instruction", "input", "output")} for r in rows]
    n = 0
    for i, r in enumerate(rows):
        c = cache.get(i)
        if c and c.get("en"):
            new = dict(instruction=r["instruction"].replace(f'RICHIESTA: "{r["_it"]}"', f'RICHIESTA: "{c["en"]}"'), input=r["input"], output=r["output"])
            if new["instruction"] != r["instruction"]:
                out.append(new); n += 1
    random.Random(5).shuffle(out)
    with open(OUT, "w", encoding="utf-8") as f:
        for o in out:
            f.write(json.dumps(o, ensure_ascii=False) + "\n")
    print(f"italiano: {len(rows)} | inglese aggiunti: {n} | totale: {len(out)}   -> {OUT}")
    print(f"lunghezza massima prompt (caratteri): {max(len(o['instruction']) for o in out)} (limite del training: max_length 1280 token)")
    # Numero indicativo di passi di addestramento (1 epoca, batch effettivo 8, 5% di validazione).
    print(f"passi di addestramento a 1 epoca, batch effettivo 8, dopo il 5% di validazione: circa {int(len(out) * 0.95 / 8)}")


if __name__ == "__main__":
    main()
