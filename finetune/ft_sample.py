"""
ft_sample.py - mostra a campione le coppie richiesta -> query del dataset di training

A COSA SERVE: controllo a occhio della qualita' di un dataset (train_final*.jsonl):
estrae N esempi casuali e stampa, per ciascuno, la richiesta in linguaggio naturale
e la query J-CO-QL+ attesa su una riga sola (le righe della query separate da " | ").
Non modifica nessun file.

COME SI USA (da finetune\\):
    ..\\venv\\Scripts\\python.exe .\\ft_sample.py [--file out\\train_final.jsonl] [--n 30] [--seed 1]

FORMATO DEL FILE: una riga JSON per esempio, con i campi "instruction" (il prompt breve
costruito da ft_prompt.py, che contiene la riga RICHIESTA: "...") e "output" (la query).
Con lo stesso --seed si ottiene lo stesso campione (riproducibile).
"""
import argparse, json, random, re

# Argomenti da riga di comando: file da leggere, quanti esempi, seme del campione casuale.
ap = argparse.ArgumentParser()
ap.add_argument("--file", default="out/train_final.jsonl")
ap.add_argument("--n", type=int, default=30)
ap.add_argument("--seed", type=int, default=1)
a = ap.parse_args()

# Legge tutto il dataset in memoria (una riga JSON = un esempio).
rows = [json.loads(l) for l in open(a.file, encoding="utf-8")]
# Seme fisso: lo stesso --seed da' sempre lo stesso campione.
# sample() non ripete mai lo stesso esempio; min() evita l'errore se il file ha meno di N righe.
random.seed(a.seed)
for k, x in enumerate(random.sample(rows, min(a.n, len(rows))), 1):
    # Estrae dal prompt solo il testo della richiesta (la riga RICHIESTA: "..."), senza schema e istruzioni.
    m = re.search(r'RICHIESTA: "(.*)"', x["instruction"])
    print(f"{k}. {m.group(1) if m else '?'}")
    # La query su una riga sola: i ritorni a capo diventano " | " per leggerla piu' in fretta.
    print("   -> " + x["output"].replace("\n", " | "))
    print()
