# ft_q8.ps1 - stessi pesi di v2, quantizzazione Q8_0 invece di Q4_K_M, come modello Ollama separato (llama3.1-jcoql-v2-q8).
# Serve .\jcoql_v2.f16.gguf (se l'hai gia' cancellato dillo: si rigenera da .\merged_v2 o da output_v2). Da finetune\soup.
# PERCHE': il Q4_K_M e' la versione piu' piccola; il Q8_0 occupa di piu' ma perde meno qualita'. Si crea un secondo modello Ollama
# con la stessa procedura, per confrontare le due quantizzazioni a parita' di pesi.
# NOTA: il percorso di llama-quantize e' quello del PC usato: su un'altra macchina va adattato.
$ErrorActionPreference = "Stop"
$ModelName = "llama3.1-jcoql-v2-q8"
$BaseOllama = "llama3.1:8b-instruct-q4_K_M"
$Quant = "C:\llama-bin\llama-quantize.exe"
# Controlla l'esito dell'ultimo programma esterno: se il codice di uscita non e' 0 si ferma con il nome del passo.
function Check($what) { if ($LASTEXITCODE -ne 0) { throw "Errore nel passo: $what (codice $LASTEXITCODE)" } }
# Controlli iniziali: GGUF f16 e programma di quantizzazione presenti.
if (-not (Test-Path ".\jcoql_v2.f16.gguf")) { throw "Manca .\jcoql_v2.f16.gguf (l'hai cancellato?)" }
if (-not (Test-Path $Quant)) { throw "Non trovo $Quant" }
# Quantizzazione a 8 bit (solo se il file manca).
if (-not (Test-Path ".\jcoql_v2.q8_0.gguf")) {
    Write-Host "Quantizzazione Q8_0..." -ForegroundColor Cyan
    & $Quant .\jcoql_v2.f16.gguf .\jcoql_v2.q8_0.gguf Q8_0 ; Check "llama-quantize"
} else { Write-Host "q8_0 gia' presente, salto." }
# Modello Ollama: Modelfile del modello base con la sola riga FROM cambiata.
$lines = ollama show $BaseOllama --modelfile ; Check "ollama show"
$done = $false
$out = foreach ($l in $lines) {
    if (-not $done -and $l -match '^FROM ') { $done = $true; "FROM ./jcoql_v2.q8_0.gguf" } else { $l }
}
if (-not $done) { throw "Nessuna riga FROM" }
# Modelfile scritto in UTF-8 senza BOM.
[System.IO.File]::WriteAllLines("$PWD\Modelfile_v2_q8", [string[]]$out, (New-Object System.Text.UTF8Encoding $false))
ollama create $ModelName -f Modelfile_v2_q8 ; Check "ollama create"
Write-Host "Fatto: $ModelName" -ForegroundColor Green
ollama list
