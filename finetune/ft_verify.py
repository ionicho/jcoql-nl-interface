"""
ft_verify.py - verifica per ESECUZIONE del dataset sintetico

PERCHE': controllare solo che le query del dataset siano scritte bene (sintassi) non basta:
potrebbero girare e dare un risultato sbagliato. Qui ogni famiglia di query viene ESEGUITA davvero
e il risultato viene confrontato con quello calcolato da Python al momento della generazione.

COSA FA: per ogni famiglia di query prende un campione di esempi, carica i database sintetici in
MongoDB, esegue la query tramite il backend (POST /api/execute) e confronta il numero di risultati
con quello atteso (campo 'expected' del file dataset_meta). Se tutte le famiglie tornano, le etichette
del dataset sono corrette per esecuzione, non solo per sintassi.

ESITI: ESATTO (conteggio uguale), DIVERSO (conteggio diverso), ERRORE (la query o la richiesta fallisce).

COME SI USA (backend gia' avviato su localhost:8000, MongoDB su localhost:27017), da finetune\\:
    ..\\venv\\Scripts\\python.exe .\\ft_verify.py --per-family 10
    ..\\venv\\Scripts\\python.exe .\\ft_verify.py --per-family 10 --dry      # solo il piano, senza eseguire

OUTPUT: un CSV (out\\verify_results.csv) con una riga per esempio, piu' un riepilogo a video per famiglia.
ATTENZIONE: i database sintetici vengono CANCELLATI e ricaricati in MongoDB a ogni esecuzione.
"""
# Solo librerie standard in cima: requests e pymongo si importano piu' sotto, cosi' --dry funziona anche senza.
#
import argparse, collections, json, os, random, re, time


# Funzione che restituisce il documento senza modificarlo (i documenti sintetici sono gia' JSON semplice).
# Non e' richiamata da nessuna parte: resta solo come segnaposto.
def bson_ready(doc):
    return doc


def main():
    # Parametri: file con i metadati del dataset, database sintetici, indirizzi di backend e MongoDB,
    # quanti esempi per famiglia, seme del campione, tempo massimo per query, CSV di uscita.
    ap = argparse.ArgumentParser()
    ap.add_argument("--meta", default="out/dataset_meta.jsonl")
    ap.add_argument("--dbs", default="out/databases.json")
    ap.add_argument("--backend", default="http://localhost:8000")
    ap.add_argument("--mongo", default="mongodb://localhost:27017")
    ap.add_argument("--per-family", type=int, default=10)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--timeout", type=int, default=120)
    ap.add_argument("--out", default="out/verify_results.csv")
    ap.add_argument("--dry", action="store_true")
    # --from-index serve quando il dataset e' stato esteso: permette di verificare solo gli esempi aggiunti.
    ap.add_argument("--from-index", type=int, default=0, help="usa solo le righe di dataset_meta da questo indice (v2: 1600 = solo gli esempi nuovi)")
    a = ap.parse_args()

    # Metadati del dataset: una riga per esempio, con la query ('output') e le informazioni di controllo ('meta').
    rows = [json.loads(l) for l in open(a.meta, encoding="utf-8")]
    rows = rows[a.from_index:]
    # Raggruppa gli esempi per famiglia (filtro, join, raggruppamento, ...).
    by = collections.defaultdict(list)
    for r in rows:
        by[r["meta"]["family"]].append(r)
    # Campione casuale riproducibile: stesso numero di esempi per ogni famiglia, cosi' anche
    # le famiglie piccole vengono controllate.
    rng = random.Random(a.seed)
    sample = []
    for fam, xs in sorted(by.items()):
        sample += rng.sample(xs, min(a.per_family, len(xs)))
    print(f"{len(rows)} esempi, {len(by)} famiglie, campione di {len(sample)}")
    for fam, xs in sorted(by.items()):
        print(f"   {fam:18} {len(xs):5} esempi")
    # Con --dry si mostra solo il piano (quante famiglie e quanti esempi) e ci si ferma.
    if a.dry:
        return

    # Da qui servono i servizi attivi: si importano solo se si esegue davvero.
    import requests
    from pymongo import MongoClient
    mongo = MongoClient(a.mongo, serverSelectionTimeoutMS=4000)
    mongo.admin.command("ping")
    # Dizionario nome del database -> contenuto (collezioni e documenti).
    dbs = {d["name"]: d for d in json.load(open(a.dbs, encoding="utf-8"))}
    # Solo i database usati dal campione.
    need = sorted({r["meta"]["db"] for r in sample})
    for name in need:                                   # database sintetici: ricaricati puliti
        mongo.drop_database(name)
        for coll, docs in dbs[name]["collections"].items():
            if docs:
                mongo[name][coll].insert_many([dict(d) for d in docs])
    # Controllo del collegamento a MongoDB: fallisce subito se il server non e' acceso.
    print(f"caricati {len(need)} database sintetici in MongoDB")

    # tally: per ogni famiglia quanti esiti ESATTO / DIVERSO / ERRORE.
    res, tally = [], collections.defaultdict(lambda: collections.Counter())
    for k, r in enumerate(sample, 1):
        m, q, dbn = r["meta"], r["output"], r["meta"]["db"]
        # Le query con SAVE AS creano collezioni: si cancellano prima, cosi' un esempio non influenza il successivo.
        for coll in re.findall(r"SAVE AS\s+(\w+)@", q):        # i SAVE AS non devono accumularsi tra un giro e l'altro
            mongo[dbn].drop_collection(coll)
        t0 = time.time()
        # Esecuzione della query tramite il backend, con il tempo massimo indicato.
        try:
            j = requests.post(f"{a.backend}/api/execute",
                              json={"jcoql_query": q, "database_name": dbn, "timeout_seconds": a.timeout},
                              timeout=a.timeout + 30).json()
        # Errori di rete o timeout: contano come ERRORE ma non fermano la verifica.
        except Exception as ex:
            esito, det, n = "ERRORE", f"richiesta fallita: {ex}", ""
        else:
            # Il backend ha risposto ma la query e' fallita (errore del parser o dell'esecuzione).
            if not j.get("success"):
                esito, det, n = "ERRORE", str(j.get("error") or j.get("detail"))[:200], ""
            else:
                # Confronto con il valore calcolato da Python alla generazione del dataset.
                n = j.get("count", len(j.get("results") or []))
                esito, det = ("ESATTO", f"{n} risultati") if n == m["expected"] else ("DIVERSO", f"attesi {m['expected']}, ottenuti {n}")
        # Aggiorna il conteggio della famiglia e salva una riga del CSV con tutti i dettagli.
        tally[m["family"]][esito] += 1
        res.append(dict(famiglia=m["family"], db=dbn, esito=esito, dettaglio=det, atteso=m["expected"], ottenuti=n,
                        richiesta=m["nl"], query=q, secondi=round(time.time() - t0, 2)))
        print(f"[{k}/{len(sample)}] {m['family']:16} {esito:8} {det[:70]}")

    import csv
    # Scrittura del CSV con BOM (utf-8-sig): cosi' Excel apre le lettere accentate correttamente.
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    with open(a.out, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(res[0].keys())); w.writeheader(); w.writerows(res)
    # Riepilogo finale: una riga per famiglia.
    print("\nRIEPILOGO per famiglia (ESATTO / DIVERSO / ERRORE)")
    for fam, c in sorted(tally.items()):
        print(f"   {fam:18} {c['ESATTO']:3} / {c['DIVERSO']:3} / {c['ERRORE']:3}")
    # Mostra i primi casi non esatti per capire subito dove sta il problema.
    bad = [x for x in res if x["esito"] != "ESATTO"]
    for x in bad[:12]:
        print(f"\n[{x['famiglia']}] {x['esito']}: {x['dettaglio']}\n   {x["richiesta"]}\n   {x['query'][:260]}")
    print(f"\nscritto {a.out}  ({len(res) - len(bad)}/{len(res)} esatti)")


if __name__ == "__main__":
    main()
