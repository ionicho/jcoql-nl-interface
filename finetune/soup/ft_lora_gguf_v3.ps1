# ft_lora_gguf_v3.ps1 - converte l'adattatore LoRA v3 (output_v3) in GGUF f16, senza fusione e senza Ollama.
# Da finetune\soup, con soup-env attivo. Produce lora_v3.f16.gguf (serve a start_llama_server_v3.ps1).
# Dalla v3 l'adattatore non passa piu' da Ollama: lo applica llama-server a runtime sopra il modello base (vedi start_llama_server_v3.ps1).
# Ogni controllo qui sotto serve a dare un messaggio chiaro invece di un errore di Python.
# NOTA: lo script di conversione di llama.cpp si cerca in $env:USERPROFILE\.soup\llama.cpp (la cartella creata da Soup): se llama.cpp e' altrove va adattato.
$ErrorActionPreference = "Stop"
$LoraConv = "$env:USERPROFILE\.soup\llama.cpp\convert_lora_to_gguf.py"
# Controlli iniziali: script di conversione, adattatore addestrato e modello di riferimento (per config e tokenizer).
if (-not (Test-Path $LoraConv)) { throw "Non trovo $LoraConv" }
if (-not (Test-Path ".\output_v3\adapter_model.safetensors")) { throw "Manca output_v3\adapter_model.safetensors (l'addestramento e' finito?)" }
if (-not (Test-Path ".\merged_v2n\config.json")) { throw "Manca .\merged_v2n\config.json (serve solo per config e tokenizer del base)" }
# Conversione LoRA -> GGUF a 16 bit. Il modello base (--base) serve solo per leggere configurazione e tokenizer.
$env:PYTHONUTF8 = "1"
python $LoraConv .\output_v3 --base .\merged_v2n --outfile .\lora_v3.f16.gguf --outtype f16
# Se la conversione fallisce si ferma con il codice di uscita.
if ($LASTEXITCODE -ne 0) { throw "convert_lora_to_gguf fallito (codice $LASTEXITCODE)" }
# Mostra nome e dimensione in MB del file prodotto.
Get-Item .\lora_v3.f16.gguf | Select-Object Name, @{n='MB';e={[int]($_.Length/1MB)}}
