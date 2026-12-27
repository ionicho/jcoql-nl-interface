# ft_lora_gguf_v4.ps1 - converte l'adattatore LoRA v4 (output_v4) in GGUF f16, senza fusione e senza Ollama.
# Da finetune\soup, con soup-env attivo. Produce lora_v4.f16.gguf (serve a start_llama_server_v4.ps1).
# E' il passo che segue l'addestramento v4 (soup train --config soup_v4.yaml): l'adattatore LoRA di output_v4 diventa un file GGUF
# che llama-server applica a runtime sopra il modello base (vedi start_llama_server_v4.ps1). Nessuna fusione, nessun Ollama.
# NOTA: lo script di conversione di llama.cpp si cerca in $env:USERPROFILE\.soup\llama.cpp (la cartella creata da Soup): se llama.cpp e' altrove va adattato.
$ErrorActionPreference = "Stop"
$LoraConv = "$env:USERPROFILE\.soup\llama.cpp\convert_lora_to_gguf.py"
# Controlli iniziali: script di conversione, adattatore addestrato e modello di riferimento (serve solo per config e tokenizer).
if (-not (Test-Path $LoraConv)) { throw "Non trovo $LoraConv" }
if (-not (Test-Path ".\output_v4\adapter_model.safetensors")) { throw "Manca output_v4\adapter_model.safetensors (l'addestramento e' finito?)" }
if (-not (Test-Path ".\merged_v2n\config.json")) { throw "Manca .\merged_v2n\config.json (serve solo per config e tokenizer del base)" }
# Conversione LoRA -> GGUF a 16 bit; --base indica la cartella da cui leggere configurazione e tokenizer del modello base.
$env:PYTHONUTF8 = "1"
python $LoraConv .\output_v4 --base .\merged_v2n --outfile .\lora_v4.f16.gguf --outtype f16
# Se la conversione fallisce si ferma con il codice di uscita.
if ($LASTEXITCODE -ne 0) { throw "convert_lora_to_gguf fallito (codice $LASTEXITCODE)" }
# Mostra nome e dimensione in MB del file prodotto.
Get-Item .\lora_v4.f16.gguf | Select-Object Name, @{n='MB';e={[int]($_.Length/1MB)}}
