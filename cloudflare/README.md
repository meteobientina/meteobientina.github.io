# MeteoBientina — alternativa Cloudflare Workers

Questa integrazione è **facoltativa**: finché non viene completata la configurazione, il sito continua a usare `data.json` aggiornato da GitHub Actions.

## Cosa fa

Il Worker legge la stazione IBIENT6 dall'API Weather Underground ogni 5 minuti, mantiene le osservazioni delle ultime 48 ore in Workers KV e pubblica il JSON su `https://<worker>.workers.dev/data` senza esporre la chiave API.

## Prima configurazione (Cloudflare Dashboard)

1. Apri https://dash.cloudflare.com/ e crea un account con piano **Workers Free** se necessario.
2. In **Workers & Pages → Create → Worker**, crea un Worker chiamato `meteobientina-live`. Puoi usare l'editor online e incollare il contenuto di `cloudflare/worker.js`. Premi **Deploy**.
3. In **Workers KV**, crea un namespace chiamato `meteobientina-data`. Nelle impostazioni del Worker, aggiungi un binding **KV namespace**, seleziona il namespace e assegna il nome della variabile **WEATHER_KV**.
4. In **Settings → Variables and Secrets**, aggiungi un **Secret** chiamato **WU_API_KEY** con il valore della tua chiave Weather Underground. Non incollarla mai in un commit o in chat.
5. In **Settings → Triggers → Cron Triggers** aggiungi la schedule **`*/5 * * * *`**. Cloudflare usa UTC. Verifica che il trigger risulti attivo.
6. Dopo la prima esecuzione programmata controlla l'endpoint `https://<worker>.workers.dev/data`; deve mostrare un JSON con `station`, `current` e `history`. Se ricevi 503, controlla il binding KV e le esecuzioni nei log del Worker.

## Collegare il frontend

**Non cambiare nulla finché l'endpoint Worker non restituisce dati reali.** A quel punto si modifica il caricamento nel file `index.html` per utilizzare `https://<worker>.workers.dev/data` come fonte primaria, mantenendo `data.json` come ripiego. La vecchia automazione GitHub resta attiva fino a verifica completa.

## Limiti

Sul piano Free, 288 esecuzioni al giorno e fino a 288 scritture KV teoriche rientrano normalmente nel limite di **1.000 scritture/giorno**. La lettura del dato da parte dei visitatori usa un'operazione KV per richiesta; resta soggetta ai limiti del piano e all'eventuale cache. I Cron Trigger, come tutti i sistemi di scheduling, possono subire variazioni o ritardi: non è una garanzia in tempo reale.

Documentazione: https://developers.cloudflare.com/workers/configuration/cron-triggers/ ; https://developers.cloudflare.com/kv/platform/limits/ ; https://developers.cloudflare.com/workers/configuration/secrets/
