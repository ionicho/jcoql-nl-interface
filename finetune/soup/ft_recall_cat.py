"""
ft_recall_cat.py - il modello (llama-server + LoRA) riproduce gli esempi di training di una categoria? Solo testo (identica al riferimento).

PERCHE': e' una prova di "memoria" (recall). Si danno al modello esempi che ha GIA' visto in addestramento: se non riesce a
riprodurli, il problema e' nell'addestramento o nella conversione, non nella capacita' di generalizzare. Se li riproduce
ma sbaglia sugli schemi mai visti, il problema e' la generalizzazione.
Si confronta solo il testo della query (uguale al riferimento a meno di spazi), senza eseguirla.

Uso, da finetune\\soup, con llama-server attivo:  python ft_recall_cat.py --cat joindirect --n 30
Categorie: joindirect (solo JOIN), joinarray (con EXPAND e JOIN), filtergroup, group, expand, setop, altro
"""
import argparse, json, random, re, time, requests
from transformers import AutoTokenizer
# Parametri: indirizzo di llama-server, numero di esempi e categoria da provare.
ap = argparse.ArgumentParser()
ap.add_argument("--url", default="http://localhost:8081"); ap.add_argument("--n", type=int, default=30)
ap.add_argument("--cat", default="joindirect")
a = ap.parse_args()
# Categoria di una query, dalla forma della risposta.
def cat(o):
    if "JOIN OF" in o: return "joinarray" if "EXPAND" in o else "joindirect"
    if "EXPAND" in o: return "expand"
    if re.search(r"FILTER.*GROUP PARTITION", o, re.S): return "filtergroup"
    if "GROUP PARTITION" in o: return "group"
    if re.search(r"MERGE|SUBTRACT|INTERSECT", o): return "setop"
    return "altro"
# Tokenizer di Llama 3.1: serve ad applicare il template di chat usato in addestramento.
tok = AutoTokenizer.from_pretrained("meta-llama/Llama-3.1-8B-Instruct")
# Attende fino a 2 minuti che llama-server sia pronto (richiesta /health), poi rinuncia.
for _ in range(60):
    try:
        if requests.get(a.url + "/health", timeout=3).json().get("status") == "ok": break
    except Exception: pass
    time.sleep(2)
else: raise SystemExit("server non pronto")
# Esempi di training della categoria scelta; campione con seme fisso (7), riproducibile.
rows = [json.loads(l) for l in open('../out/train_final.jsonl', encoding='utf-8')]
pool = [x for x in rows if cat(x['output']) == a.cat]
random.seed(7); sample = random.sample(pool, min(a.n, len(pool)))
print(f"categoria {a.cat}: {len(pool)} esempi nel training, provo {len(sample)}")
# Confronto testuale: spazi ripetuti e ';' finale non contano.
norm = lambda q: re.sub(r"\s+", " ", q).strip().rstrip(";").strip()
ident = 0
for k, x in enumerate(sample, 1):
    # Template di chat applicato al prompt; si toglie <|begin_of_text|> perche' llama-server lo aggiunge da solo.
    p = tok.apply_chat_template([{"role": "user", "content": x["instruction"]}], tokenize=False, add_generation_prompt=True).replace("<|begin_of_text|>", "", 1)
    # Generazione con temperatura 0 (ripetibile) e senza cache del prompt; si ferma al token di fine turno.
    g = requests.post(a.url + "/completion", json={"prompt": p, "n_predict": 400, "temperature": 0, "stop": ["<|eot_id|>"], "cache_prompt": False}, timeout=900).json()["content"].strip()
    same = norm(g) == norm(x["output"]); ident += same
    # Mostra i primi casi sbagliati: generata (GEN) e di riferimento (REF).
    if not same and k <= 40: print("GEN:", g, "\nREF:", x["output"], "\n")
print(f"identiche al riferimento: {ident}/{len(sample)}")
