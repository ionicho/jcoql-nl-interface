"""
ft_check_forms.py - controllo del dataset: che forme di GROUP ci sono davvero nel training, con e senza FILTER prima?

Script di diagnosi usato durante la messa a punto (non fa parte della pipeline). Conta, nelle query di
out/train_final.jsonl, le forme dopo la parola GROUP, distinguendo se prima c'e' un FILTER o no, e stampa le 15 piu' frequenti.
Serve a vedere se il training contiene abbastanza esempi di raggruppamento dopo un filtro.

Uso (da finetune\\soup):  python ft_check_forms.py
"""
import json, re, collections
# Conteggio per (contesto, forma del GROUP).
c = collections.Counter()
# Si legge solo la risposta attesa (la query) di ogni esempio.
for l in open("../out/train_final.jsonl", encoding="utf-8"):
    o = json.loads(l)["output"]
    # Cerca ogni GROUP e prende le sue prime parole (la forma, es. 'GROUP PARTITION TRUE').
    for m in re.finditer(r"GROUP\s+(\S+(?:\s+\S+)?(?:\s+\S+)?)", o):
        pre = o[:m.start()]
        # Il contesto e' 'dopo FILTER' se prima del GROUP nella query c'e' la parola FILTER.
        c[("dopo FILTER" if "FILTER" in pre else "senza FILTER", "GROUP " + " ".join(m.group(1).split()[:3]).split(".")[0].strip())] += 1
# Le 15 forme piu' frequenti, con il numero di esempi.
for (ctx, forma), n in sorted(c.items(), key=lambda t: -t[1])[:15]:
    print(f"{n:5}  {ctx:13} {forma}")
