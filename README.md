# MeteoBientina

Portale meteo dedicato alla stazione personale Weather Underground **IBIENT6**.

## Pubblicazione sito

Nel repository apri **Settings → Pages**, imposta **Deploy from a branch**, ramo **main**, cartella **/(root)** e salva.

Il sito sarà consultabile a https://meteobientina.github.io

## Collegare Weather Underground

Apri **Settings → Secrets and variables → Actions → New repository secret** e crea un segreto chiamato esattamente **WU_API_KEY** con il valore della tua chiave personale. Non inserire mai la chiave in un file pubblico.

Poi apri **Actions → Aggiorna dati meteo IBIENT6 → Run workflow** per una prima esecuzione. Il workflow tenta di aggiornare automaticamente ogni 15 minuti (gli avvii programmati di GitHub possono ritardare).

Il sito mostra chiaramente quando i dati non sono disponibili o non sono recenti. I dati dei grafici vengono accumulati a partire dalla prima sincronizzazione riuscita.

## Tecnologie

HTML/CSS/JS statico, Python standard library e GitHub Actions. Nessuna credenziale nel codice; dati pubblicati in `data.json`.

Webcam e allerte sono collegamenti a siti terzi; non sono immagini in diretta ospitate da MeteoBientina.
