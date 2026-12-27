"""
ft_toklen.py - lunghezza ESATTA in token (tokenizer Llama 3.1) degli esempi di addestramento.

Serve a scegliere max_length nei file soup*.yaml: mostra media, percentili (p50, p95, p99), massimo e quanti esempi superano
512, 640, 768 e 1024 token, piu' il totale di token per epoca (da cui si stima la durata dell'addestramento).
A differenza di ft_check_len.py (stima per categoria) conta i token del solo prompt + risposta con il tokenizer vero.

Uso (con l'ambiente di Soup attivo):  python ft_toklen.py ..\\out\\train_final.jsonl
"""
import json, sys
from transformers import AutoTokenizer

# File da misurare: primo argomento, altrimenti il training di base.
path = sys.argv[1] if len(sys.argv) > 1 else "../out/train_final.jsonl"
tok = AutoTokenizer.from_pretrained("meta-llama/Llama-3.1-8B-Instruct")
rows = [json.loads(l) for l in open(path, encoding="utf-8")]
# Token di prompt + risposta per ogni esempio (+12 per i token speciali del template), in ordine crescente.
n = sorted(len(tok(r["instruction"] + "\n" + r["output"])["input_ids"]) + 12 for r in rows)   # +12: token speciali del template
# Valore al percentile p (0-1) della lista ordinata.
q = lambda p: n[min(len(n) - 1, int(len(n) * p))]
print(f"{len(n)} esempi | media {sum(n)//len(n)} | p50 {q(.5)} | p95 {q(.95)} | p99 {q(.99)} | max {n[-1]}")
# Quanti esempi supererebbero ciascun limite possibile di max_length.
for lim in (512, 640, 768, 1024):
    print(f"   oltre {lim:4}: {sum(x > lim for x in n)} esempi")
print(f"token totali per epoca: {sum(n)}")
