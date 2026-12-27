"""
ft_check_group.py - controllo del dataset: come sono scritte le richieste con FILTER + GROUP PARTITION nel training?

Script di diagnosi usato durante la messa a punto (non fa parte della pipeline). Per le query che hanno un FILTER seguito
da un GROUP PARTITION mostra le prime due parole delle richieste piu' frequenti e quante richieste contengono "ordin"
(il linguaggio non ha un ordinamento: una richiesta che parla di ordinare un raggruppamento sarebbe fuorviante).

Uso (da finetune\\soup):  python ft_check_group.py
"""
import json, re, collections
# c: conteggio delle prime due parole delle richieste; n: richieste che contengono 'ordin'; tot: esempi FILTER+GROUP.
c = collections.Counter(); n = 0; tot = 0
for l in open('../out/train_final.jsonl', encoding='utf-8'):
    x = json.loads(l)
    # Solo le query con un FILTER prima di un GROUP PARTITION.
    if re.search(r'FILTER.*GROUP PARTITION', x['output'], re.S):
        # Estrae il testo della richiesta dal prompt (la riga RICHIESTA: "...").
        q = re.search(r'RICHIESTA: "(.*)"', x['instruction']).group(1)
        c[' '.join(q.split()[:2])] += 1
        n += ('ordin' in q.lower()); tot += 1
print('esempi FILTER+GROUP:', tot)
for k, v in c.most_common(12):
    print(f'{v:4}  {k}')
print('richieste con "ordin":', n)
