"""
ft_train_recall_raw.py - come ft_train_recall.py, con l'opzione --raw: il prompt e' costruito con il template di chat del tokenizer.

Il modello riproduce gli esempi FILTER+GROUP che ha visto in addestramento? (solo testo, niente esecuzione)
Con --raw il prompt e' preparato con lo STESSO template di chat dell'addestramento e inviato a Ollama in modo raw
(senza che Ollama applichi il suo template): serve a escludere che la differenza di template spieghi gli errori.

Uso, da finetune\\soup:  python ft_train_recall_raw.py --model llama3.1-jcoql-v2 --n 30 [--raw]
"""
import argparse, json, random, re, requests
# Parametri: nome del modello Ollama, numero di esempi, indirizzo di Ollama e modalita' --raw.
ap = argparse.ArgumentParser()
ap.add_argument("--model", default="llama3.1-jcoql-v2")
ap.add_argument("--n", type=int, default=30)
ap.add_argument("--ollama", default="http://localhost:11434")
ap.add_argument("--raw", action="store_true", help="prompt costruito col template chat del tokenizer (come in addestramento), Ollama in modo raw")
a = ap.parse_args()
# Esempi del training con un FILTER seguito da GROUP PARTITION; campione con seme fisso (7), riproducibile.
rows = [json.loads(l) for l in open('../out/train_final.jsonl', encoding='utf-8')]
fg = [x for x in rows if re.search(r'FILTER.*GROUP PARTITION', x['output'], re.S)]
random.seed(7); sample = random.sample(fg, min(a.n, len(fg)))
# Con --raw si usa il tokenizer di Llama 3.1 per applicare il template di chat.
tok = None
if a.raw:
    from transformers import AutoTokenizer
    tok = AutoTokenizer.from_pretrained("meta-llama/Llama-3.1-8B-Instruct")
    ex = tok.apply_chat_template([{"role": "user", "content": "X"}], tokenize=False, add_generation_prompt=True)
    print("TEMPLATE usato:", repr(ex))
# Confronto testuale: spazi ripetuti e ';' finale non contano.
norm = lambda q: re.sub(r"\s+", " ", q).strip().rstrip(";").strip()
ident = true_ok = 0
for k, x in enumerate(sample, 1):
    # Richiesta a Ollama: temperatura 0 (ripetibile), al massimo 600 token, contesto 4096.
    body = {"model": a.model, "prompt": x["instruction"], "stream": False,
            "options": {"temperature": 0, "num_predict": 600, "num_ctx": 4096}}
    # Modo raw: il prompt e' gia' formattato, si ferma al token di fine turno.
    if a.raw:
        p = tok.apply_chat_template([{"role": "user", "content": x["instruction"]}], tokenize=False, add_generation_prompt=True)
        body["prompt"] = p.replace("<|begin_of_text|>", "", 1)   # Ollama aggiunge gia' il BOS
        body["raw"] = True
        body["options"]["stop"] = ["<|eot_id|>"]
    g = requests.post(f"{a.ollama}/api/generate", json=body, timeout=600).json()["response"].strip()
    # identica = uguale al riferimento; t = contiene la forma corretta 'GROUP PARTITION TRUE BY'.
    same = norm(g) == norm(x["output"]); t = "GROUP PARTITION TRUE BY" in g
    ident += same; true_ok += t
    if not t: print("SBAGLIATA:", g)
    print(f"[{k}/{len(sample)}] identica={same} PARTITION TRUE BY={t}")
print(f"\nidentiche {ident}/{len(sample)}  |  con 'GROUP PARTITION TRUE BY' {true_ok}/{len(sample)}")
