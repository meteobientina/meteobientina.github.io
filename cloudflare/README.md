# MeteoBientina — alternativa Cloudflare Workers

Questa integrazione è **facoltativa**: finché non viene completata la configurazione, il sito continua a usare `data.json` aggiornato da GitHub Actions.

## Cosa fa

Il Worker legge la stazione IBIENT6 dall'API Weather Underground ogni 5 minuti, mantiene le osservazioni degli ultimi 30 giorni (ultime 48 ore dettagliate, precedenti campionate ogni ora) in Workers KV e pubblica il JSON su `https://<worker>.workers.dev/data` senza esporre la chiave API.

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


## Aggiornamento grafici 7/30 giorni (20 dicembre 2026)

Il sito GitHub ora permette di selezionare **24 ore**, **7 giorni** e **30 giorni**, con minimi/massimi e lettura dei punti. Il Worker effettivamente pubblicato su Cloudflare NON viene aggiornato automaticamente quando si modifica questo repository GitHub.

Per conservare lo storico di 30 giorni:

1. Apri **Cloudflare → Workers & Pages → meteobientina-live → Edit code**.
2. Copia il contenuto aggiornato di **cloudflare/worker.js** e sostituisci tutto il codice del Worker.
3. Pubblica con **Deploy**. Non modificare la chiave API segreta, il binding WEATHER_KV o il Cron Trigger.
4. Verifica **/data** e le successive esecuzioni scheduled. Lo storico passato non è recuperabile se non era stato conservato. Le serie dei 7 e 30 giorni si popoleranno progressivamente.

Il Worker conserva in KV i campioni degli ultimi 30 giorni: a 5 minuti per le ultime 48 ore, poi uno per ora per limitare peso e costi. I grafici usano il medesimo endpoint **/data**. I dati precedenti alle ultime 48 ore, che erano già stati eliminati, non possono essere ricostruiti con questo cambio.
