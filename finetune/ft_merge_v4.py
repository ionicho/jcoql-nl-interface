"""
ft_merge_v4.py - unisce il training v3 e i dati nuovi v4 (non tocca i file esistenti)

COME SI USA (da finetune\\):
    ..\\venv\\Scripts\\python.exe .\\ft_merge_v4.py              # con le parafrasi (out_v4\\train_final.jsonl)
    ..\\venv\\Scripts\\python.exe .\\ft_merge_v4.py --no-paraphrase  # solo richieste originali (out_v4\\dataset_train.jsonl)

INPUT : out_v3\\train_final_v3.jsonl  e  i dati nuovi v4 (con o senza parafrasi)
OUTPUT: out_v4\\train_final_v4.jsonl

A differenza della v3 qui non si toglie nulla dal training precedente: la v4 e' la v3
COMPLETA piu' gli esempi nuovi (richieste in piu' lingue, famiglie di query aggiunte).
"""
import json, os, random, sys
# Cartella di questo script: i percorsi sono relativi ad essa.
HERE = os.path.dirname(os.path.abspath(__file__))
# Con --no-paraphrase si usano le sole richieste originali, senza le riscritture di Gemini
# (utile per confrontare l'effetto delle parafrasi sul modello).
src_new = "dataset_train.jsonl" if "--no-paraphrase" in sys.argv else "train_final.jsonl"
old = [json.loads(l) for l in open(os.path.join(HERE, "out_v3", "train_final_v3.jsonl"), encoding="utf-8")]
new = [json.loads(l) for l in open(os.path.join(HERE, "out_v4", src_new), encoding="utf-8")]
# Unione senza rimozioni: v3 completo + v4 nuovo.
allr = old + new
# Mescolamento con seme fisso (4): risultato riproducibile.
random.Random(4).shuffle(allr)
out = os.path.join(HERE, "out_v4", "train_final_v4.jsonl")
# Un esempio per riga (JSON Lines).
with open(out, "w", encoding="utf-8") as f:
    for r in allr:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")
# Controlli a video: i conteggi e la lunghezza massima del prompt, che deve restare nel limite di token del training.
print(f"v3: {len(old)} esempi | v4 nuovi ({src_new}): {len(new)} | totale: {len(allr)}")
print(f"scritto {out}; lunghezza massima prompt (caratteri): {max(len(r['instruction']) for r in allr)} (limite del training: max_length 1280 token)")
