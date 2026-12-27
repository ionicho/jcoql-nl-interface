# ft_after.ps1 - dopo l'addestramento: fusione LoRA -> GGUF -> quantizzazione -> modello Ollama.
# Si lancia da finetune\soup con l'ambiente di Soup attivo:   .\ft_after.ps1
# Ogni passo si ferma se fallisce. Se un passo e' gia' stato fatto (file presenti), viene saltato.
# COSA FA, IN 4 PASSI (ognuno si salta se il suo file esiste gia'):
#   1. 'soup merge' fonde l'adattatore LoRA nel modello base e produce un modello completo (cartella merged, circa 15 GB);
#   2. llama.cpp converte il modello fuso nel formato GGUF f16 (jcoql.f16.gguf), il formato letto da llama.cpp e da Ollama;
#   3. llama-quantize lo riduce a Q4_K_M (jcoql.q4_k_m.gguf): file molto piu' piccolo, qualita' quasi invariata;
#   4. si crea il modello Ollama copiando il Modelfile del modello base (TEMPLATE e parametri di stop) e sostituendo la riga FROM.
# NOTA: questo e' il percorso della prima versione (modello FUSO). Dalla v3 l'adattatore non si fonde piu': vedi ft_lora_gguf_v4.ps1.
# NOTA: llama.cpp si cerca in $env:USERPROFILE\.soup\llama.cpp (la cartella creata da Soup); llama-quantize e' in C:\llama-bin: se e' altrove va adattato.
# Si ferma al primo errore (Stop): cosi' un passo fallito non viene nascosto da quelli dopo.
$ErrorActionPreference = "Stop"
# Nome del modello Ollama creato.
$ModelName = "llama3.1-jcoql"                       # il nome inizia con "Llama" come richiede la licenza di Llama 3.1
$BaseOllama = "llama3.1:8b-instruct-q4_K_M"          # da cui si copia TEMPLATE e parametri di stop
# Script di conversione di llama.cpp (installato da Soup) e programma di quantizzazione.
$Convert = "$env:USERPROFILE\.soup\llama.cpp\convert_hf_to_gguf.py"
$Quant = "C:\llama-bin\llama-quantize.exe"

# Controlla l'esito dell'ultimo programma esterno: se il codice di uscita non e' 0 si ferma con il nome del passo.
function Check($what) { if ($LASTEXITCODE -ne 0) { throw "Errore nel passo: $what (codice $LASTEXITCODE)" } }

# Controlli iniziali: adattatore addestrato presente e strumenti trovati, con messaggi chiari se manca qualcosa.
if (-not (Test-Path ".\output\adapter_model.safetensors")) { throw "Manca .\output\adapter_model.safetensors: l'addestramento e' finito? Sei in finetune\soup?" }
if (-not (Test-Path $Convert)) { throw "Non trovo $Convert" }
if (-not (Test-Path $Quant)) { throw "Non trovo $Quant" }

# Passo 1: fusione dell'adattatore nel modello base.
if (-not (Test-Path ".\merged\config.json")) {
    Write-Host "`n[1/4] Fusione dell'adattatore LoRA nel modello (circa 15 GB, qualche minuto)..." -ForegroundColor Cyan
    soup merge --adapter output --output .\merged ; Check "soup merge"
} else { Write-Host "[1/4] merged\ gia' presente, salto." }

# Passo 2: conversione in GGUF a 16 bit (PYTHONUTF8 evita errori di codifica sui caratteri non ASCII).
if (-not (Test-Path ".\jcoql.f16.gguf")) {
    Write-Host "`n[2/4] Conversione in GGUF f16..." -ForegroundColor Cyan
    $env:PYTHONUTF8 = "1"
    python $Convert .\merged --outfile .\jcoql.f16.gguf --outtype f16 ; Check "convert_hf_to_gguf"
} else { Write-Host "[2/4] jcoql.f16.gguf gia' presente, salto." }

# Passo 3: quantizzazione a 4 bit (Q4_K_M).
if (-not (Test-Path ".\jcoql.q4_k_m.gguf")) {
    Write-Host "`n[3/4] Quantizzazione Q4_K_M..." -ForegroundColor Cyan
    & $Quant .\jcoql.f16.gguf .\jcoql.q4_k_m.gguf Q4_K_M ; Check "llama-quantize"
} else { Write-Host "[3/4] jcoql.q4_k_m.gguf gia' presente, salto." }

# Passo 4: modello Ollama. Si parte dal Modelfile del modello base e si cambia solo la riga FROM:
# cosi' restano il formato del dialogo (TEMPLATE) e i parametri di stop del modello originale.
Write-Host "`n[4/4] Creazione del modello Ollama '$ModelName'..." -ForegroundColor Cyan
$lines = ollama show $BaseOllama --modelfile ; Check "ollama show"
$done = $false
$out = foreach ($l in $lines) {
    if (-not $done -and $l -match '^FROM ') { $done = $true; "FROM ./jcoql.q4_k_m.gguf" } else { $l }
}
if (-not $done) { throw "Nessuna riga FROM nel Modelfile di $BaseOllama" }
# Scrittura del Modelfile in UTF-8 senza BOM (con il BOM Ollama potrebbe non leggerlo bene).
[System.IO.File]::WriteAllLines("$PWD\Modelfile", [string[]]$out, (New-Object System.Text.UTF8Encoding $false))
ollama create $ModelName -f Modelfile ; Check "ollama create"

Write-Host "`nFatto. Modelli Ollama:" -ForegroundColor Green
ollama list
# Il modello fuso e il GGUF f16 non servono piu' dopo la quantizzazione e occupano molto spazio.
Write-Host "`nSe tutto e' a posto puoi liberare circa 30 GB cancellando: .\merged  e  .\jcoql.f16.gguf  (tieni jcoql.q4_k_m.gguf e output\)."
