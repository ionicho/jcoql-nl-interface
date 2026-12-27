"""
ft_hf_recall.py - interroga DIRETTAMENTE l'adattatore (base 4 bit + LoRA output_v2), senza fusione/GGUF/Ollama.

PERCHE': e' una prova di diagnosi. Se il modello convertito (GGUF/Ollama) sbaglia, bisogna capire se l'errore e' nell'adattatore
appena addestrato o nella conversione. Qui si carica il modello base in 4 bit esattamente come in addestramento, ci si applica
l'adattatore e lo si prova sugli stessi 30 esempi FILTER+GROUP di ft_train_recall (seed 7): se qui risponde bene,
l'adattatore e' a posto e il problema sta nei passi di conversione.

Da finetune\\soup, ambiente Soup.
PRIMA libera la GPU:  ollama stop llama3.1-jcoql-v2  (e gli altri modelli caricati; controlla con 'ollama ps').
Uso:  python ft_hf_recall.py --adapter output_v2 --n 30
"""
import argparse, json, random, re, torch
from transformers import AutoTokenizer, AutoModelForCausalLM, BitsAndBytesConfig
from peft import PeftModel
# Parametri: cartella dell'adattatore e numero di esempi da provare.
ap = argparse.ArgumentParser()
ap.add_argument("--adapter", default="output_v2")
ap.add_argument("--n", type=int, default=30)
a = ap.parse_args()
# Modello base di Hugging Face.
BASE = "meta-llama/Llama-3.1-8B-Instruct"
tok = AutoTokenizer.from_pretrained(BASE)
# Quantizzazione NF4 a 4 bit, la stessa dell'addestramento (QLoRA).
bnb = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_compute_dtype=torch.bfloat16, bnb_4bit_use_double_quant=True)
# Modello base in 4 bit sulla GPU, poi l'adattatore LoRA sopra; model.eval() = modalita' di uso (non di addestramento).
model = AutoModelForCausalLM.from_pretrained(BASE, quantization_config=bnb, device_map={"": 0})
model = PeftModel.from_pretrained(model, a.adapter); model.eval()
# Esempi del training con un FILTER seguito da GROUP PARTITION; campione di 30 con seme fisso (7), lo stesso di ft_train_recall.
rows = [json.loads(l) for l in open('../out/train_final.jsonl', encoding='utf-8')]
fg = [x for x in rows if re.search(r'FILTER.*GROUP PARTITION', x['output'], re.S)]
random.seed(7); sample = random.sample(fg, min(a.n, len(fg)))
# Confronto testuale: spazi ripetuti e ';' finale non contano.
norm = lambda q: re.sub(r"\s+", " ", q).strip().rstrip(";").strip()
ident = true_ok = 0
for k, x in enumerate(sample, 1):
    # Template di chat di Llama 3.1 applicato al prompt, come in addestramento.
    ids = tok.apply_chat_template([{"role": "user", "content": x["instruction"]}], add_generation_prompt=True, return_tensors="pt", return_dict=True).to(0)
    with torch.no_grad():
        # Generazione senza campionamento (risultato ripetibile).
        out = model.generate(**ids, max_new_tokens=300, do_sample=False, eos_token_id=[tok.eos_token_id, tok.convert_tokens_to_ids("<|eot_id|>")])
    g = tok.decode(out[0][ids["input_ids"].shape[1]:], skip_special_tokens=True).strip()
    # identica = uguale alla query di riferimento; t = contiene la forma corretta 'GROUP PARTITION TRUE BY'.
    same = norm(g) == norm(x["output"]); t = "GROUP PARTITION TRUE BY" in g
    ident += same; true_ok += t
    if not t: print("SBAGLIATA:", g)
    print(f"[{k}/{len(sample)}] identica={same} PARTITION TRUE BY={t}")
print(f"\nidentiche {ident}/{len(sample)}  |  con 'GROUP PARTITION TRUE BY' {true_ok}/{len(sample)}")
