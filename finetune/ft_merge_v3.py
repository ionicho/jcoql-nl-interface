"""
ft_merge_v3.py - unisce il training v2 (senza i vecchi join con alias casuali) e i dati nuovi v3

PERCHE': i join del v2 usavano alias scelti a caso. Nella v3 i join sono stati rigenerati (out_v3);
qui si TOLGONO dal v2 tutti gli esempi con JOIN OF COLLECTIONS e si aggiungono quelli nuovi,
tenendo invariato il resto del v2.

COME SI USA (da finetune\\):
    ..\\venv\\Scripts\\python.exe .\\ft_merge_v3.py

INPUT : out\\train_final.jsonl (v2)  e  out_v3\\train_final.jsonl (dati nuovi v3)
OUTPUT: out_v3\\train_final_v3.jsonl  (non tocca i file esistenti)
"""
# Cartella di questo script: i percorsi sono relativi ad essa, cosi' funziona da qualunque cartella.
import json, os, random
HERE = os.path.dirname(os.path.abspath(__file__))
# Dati nuovi della v3.
old = [json.loads(l) for l in open(os.path.join(HERE, "out", "train_final.jsonl"), encoding="utf-8")]
new = [json.loads(l) for l in open(os.path.join(HERE, "out_v3", "train_final.jsonl"), encoding="utf-8")]
# Del v2 si tengono solo gli esempi che NON contengono un join.
keep = [r for r in old if "JOIN OF COLLECTIONS" not in r["output"]]
# Riepilogo a video per controllare i conteggi prima di addestrare.
print(f"v2: {len(old)} esempi, di cui join (rimossi): {len(old) - len(keep)} | v3 nuovi: {len(new)} "
      f"(di cui join: {sum('JOIN OF COLLECTIONS' in r['output'] for r in new)})")
# Mescolamento con seme fisso (3): rigenerando il file l'ordine resta lo stesso.
allr = keep + new
random.Random(3).shuffle(allr)
# Un esempio per riga (formato JSON Lines); ensure_ascii=False mantiene le lettere accentate leggibili.
out = os.path.join(HERE, "out_v3", "train_final_v3.jsonl")
with open(out, "w", encoding="utf-8") as f:
    for r in allr:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")
# La lunghezza massima del prompt serve a controllare che entri nel limite di token del training.
print(f"scritto {out}: {len(allr)} esempi, lunghezza massima prompt (caratteri): {max(len(r['instruction']) for r in allr)}")
