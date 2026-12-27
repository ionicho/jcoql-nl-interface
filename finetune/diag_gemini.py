"""
diag_gemini.py - diagnostica della quota e dei modelli Gemini

A COSA SERVE: gli script di fine-tuning che usano Gemini (ft_paraphrase*.py,
ft_translate_*.py, ft_vocab_expand.py) possono fermarsi con errori di quota
(piano gratuito) o di nome del modello. Questo script prova alcuni modelli con
UNA sola chiamata ciascuno e stampa l'errore COMPLETO, per capire se il problema
e' la chiave, la quota giornaliera o il nome del modello.

COME SI USA (da finetune\\):
    ..\\venv\\Scripts\\python.exe .\\diag_gemini.py

REQUISITI: la variabile GEMINI_API_KEY nel file .env della cartella principale
del progetto (il .env non e' nel repository, vedi .env.example). Per sicurezza lo
script NON stampa mai la chiave: mostra solo se c'e', la lunghezza e le ultime 4 cifre.
"""
import os, sys, warnings
# Nasconde gli avvisi (FutureWarning ecc.) della libreria Gemini, che coprirebbero l'output utile.
warnings.filterwarnings("ignore")
# Cartella di questo script; il .env sta una cartella sopra (radice del progetto).
HERE = os.path.dirname(os.path.abspath(__file__))
# Carica la chiave dal .env. Se python-dotenv manca non e' un errore fatale:
# se la variabile e' gia' nell'ambiente, la chiave viene trovata lo stesso.
try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(os.path.dirname(HERE), ".env")); load_dotenv()
except Exception as e:
    print("dotenv:", e)
# Importazione fatta dopo il caricamento del .env, cosi' la chiave e' gia' disponibile.
import google.generativeai as genai
# Mostra solo informazioni NON sensibili sulla chiave (presenza, lunghezza, ultime 4 cifre).
key = os.environ.get("GEMINI_API_KEY", "")
print("chiave trovata:", bool(key), "| lunghezza:", len(key), "| ultime 4:", key[-4:])
genai.configure(api_key=key)
# Modelli da provare: quelli usati negli script del progetto, piu' un alias 'latest'.
models = ["gemini-3.1-flash-lite-preview", "gemini-2.5-flash-lite", "gemini-2.5-flash", "gemini-flash-lite-latest"]
# Una chiamata minima per modello: se funziona il modello e' raggiungibile e la quota non e' esaurita;
# se fallisce si stampa il tipo di errore e il messaggio completo (troncato a 2500 caratteri).
for name in models:
    print("\n=== ", name)
    try:
        r = genai.GenerativeModel(name).generate_content("Reply with the word ok")
        print("FUNZIONA:", r.text.strip()[:40])
    except Exception as ex:
        print("ERRORE:", type(ex).__name__)
        print(str(ex)[:2500])
