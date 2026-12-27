# start_llama_server_v3.ps1 - avvia llama-server (build CUDA) con Llama 3.1 8B Q4_K_M (il file di Ollama) + LoRA v3 a runtime.
# Da lanciare da finetune\soup, prima di avviare il backend con LLAMACPP_URL=http://127.0.0.1:8081
# Ollama deve avere la GPU libera dagli altri modelli (ollama ps / ollama stop <nome>).
# COME FUNZIONA: llama-server (llama.cpp, versione con CUDA) carica il modello base di Ollama (Llama 3.1 8B Q4_K_M)
# e applica l'adattatore LoRA a runtime. Espone un'API HTTP sulla porta 8081, che il backend usa nella modalita' 'tuned'.
# NOTA: il percorso di llama-server e' quello del PC usato: su un'altra macchina va adattato.
$ErrorActionPreference = "Stop"
# Programma llama-server e file dell'adattatore (nella stessa cartella di questo script).
$Server = "C:\llama-cuda\llama-server.exe"
$Lora = Join-Path $PSScriptRoot "lora_v3.f16.gguf"
# Controlli iniziali: server e adattatore presenti.
if (-not (Test-Path $Server)) { throw "Non trovo $Server" }
if (-not (Test-Path $Lora)) { throw "Non trovo $Lora" }
# Il file del modello base e' quello gia' scaricato da Ollama: si legge il suo percorso dalla riga FROM del Modelfile,
# cosi' non serve una seconda copia del modello.
$from = ollama show llama3.1:8b-instruct-q4_K_M --modelfile | Select-String "^FROM " | Select-Object -First 1
if (-not $from) { throw "Non riesco a leggere il percorso del modello base da Ollama" }
$Base = ($from.Line -replace "^FROM\s+", "").Trim()
if (-not (Test-Path $Base)) { throw "Il file del modello base non esiste: $Base" }
# Se la porta 8081 e' gia' occupata il server e' probabilmente gia' avviato: si esce senza fare nulla.
if (Get-NetTCPConnection -LocalPort 8081 -State Listen -ErrorAction SilentlyContinue) { Write-Host "Porta 8081 gia' in uso: server gia' avviato?" -ForegroundColor Yellow; return }
# Parametri: -m modello base, --lora adattatore, -c dimensione del contesto in token, --parallel 1 una sola richiesta alla volta,
# --port porta HTTP, -ngl 99 tutti i livelli del modello sulla GPU. Parte in una finestra separata.
Start-Process $Server -ArgumentList '-m', $Base, '--lora', $Lora, '-c', '8192', '--parallel', '1', '--port', '8081', '-ngl', '99'
Write-Host "llama-server avviato in una nuova finestra (porta 8081). Attendi la riga 'listening'." -ForegroundColor Green
