"""
ft_check_len.py - quanti esempi di training superano max_length (768 token) e dove cade il taglio?

PERCHE': in addestramento un esempio piu' lungo di max_length viene TAGLIATO; se il taglio cade nella query il modello impara
una risposta incompleta. Questo script, per categoria di query (join, expand, filter+group, ...), mostra la lunghezza
mediana e massima in token e quanti esempi sforano il limite (utile per scegliere max_length nei file soup*.yaml).

Uso, da finetune\\soup con l'ambiente di Soup:  python ft_check_len.py
"""
# Limite di lunghezza (in token) che si vuole verificare.
import json, re, collections, statistics
MAXLEN = 768
# Si usa il tokenizer di Llama 3.1 per contare i token; se non e' disponibile si stima 1 token ogni 3 caratteri.
try:
    from transformers import AutoTokenizer
    tok = AutoTokenizer.from_pretrained("meta-llama/Llama-3.1-8B-Instruct")
    ntok = lambda s: len(tok(s)["input_ids"])
    print("tokenizer Llama 3.1 caricato")
except Exception as ex:
    print("tokenizer non disponibile (", str(ex)[:80], ") -> stima caratteri/3")
    ntok = lambda s: len(s) // 3
# Categoria di una query, dalla forma della risposta: serve a vedere quali tipi di esempio sono i piu' lunghi.
def cat(o):
    if "JOIN OF" in o: return "join"
    if "EXPAND" in o: return "expand"
    if re.search(r"FILTER.*GROUP PARTITION", o, re.S): return "filter+group"
    if "GROUP PARTITION" in o: return "group"
    if "MERGE" in o or "SUBTRACT" in o or "INTERSECT" in o: return "setop"
    return "altro"
# L: lunghezze per categoria; over: esempi oltre il limite; cut_out: esempi in cui verrebbe tagliata TUTTA la risposta.
L = collections.defaultdict(list); over = collections.Counter(); cut_out = collections.Counter()
for l in open("../out/train_final.jsonl", encoding="utf-8"):
    x = json.loads(l); c = cat(x["output"])
    tp, to = ntok(x["instruction"]), ntok(x["output"])
    # Lunghezza totale = prompt + risposta + circa 40 token del template di chat.
    tot = tp + to + 40   # ~ template alpaca/chat
    L[c].append(tot)
    if tot > MAXLEN:
        over[c] += 1
        # Se gia' il solo prompt supera il limite, la risposta intera verrebbe tagliata.
        if tp + 40 >= MAXLEN: cut_out[c] += 1   # tutto l'output tagliato
# Tabella per categoria: numero di esempi, mediana, massimo, quanti oltre il limite e percentuale.
print(f"\n{'categoria':14} {'n':>5} {'mediana':>8} {'max':>6} {'>768':>6} {'%':>6}")
for c, v in sorted(L.items()):
    print(f"{c:14} {len(v):5} {int(statistics.median(v)):8} {max(v):6} {over[c]:6} {100*over[c]/len(v):5.0f}%")
print("\ntotale oltre il limite:", sum(over.values()), "su", sum(len(v) for v in L.values()))
