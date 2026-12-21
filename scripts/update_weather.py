#!/usr/bin/env python3
"""Aggiorna dati pubblici MeteoBientina da Weather Underground PWS API.

Non stampare mai la chiave API; non aggiungerla al repository.
"""
import json
import os
import pathlib
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timezone, timedelta

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "data.json"
KEY = os.environ.get("WU_API_KEY", "").strip()
STATION = "IBIENT6"

def get(url_path):
    query = urllib.parse.urlencode({
        "stationId": STATION, "format": "json", "units": "m", "numericPrecision": "decimal",
        "apiKey": KEY
    })
    url = f"https://api.weather.com/v2/pws/{url_path}?{query}"
    req = urllib.request.Request(url, headers={"User-Agent": "MeteoBientina/1.0"})
    with urllib.request.urlopen(req, timeout=25) as resp:
        return json.load(resp)

def numeric(value):
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None

def main():
    if not KEY:
        print("ERRORE CONFIGURAZIONE: WU_API_KEY non disponibile in questa esecuzione.")
        return 1
    try:
        payload = get("observations/current")
        observations = payload.get("observations") or []
        if not observations:
            print("ERRORE API: nessuna osservazione attuale restituita. I vecchi dati non sono stati sovrascritti.")
            return 1
        row = observations[0]
        metric = row.get("metric") or {}
        time = row.get("obsTimeUtc")
        if not time:
            print("ERRORE API: osservazione priva di timestamp; nessuna modifica.")
            return 1
        try:
            observation_dt = datetime.fromisoformat(time.replace("Z", "+00:00"))
            observation_age = (datetime.now(timezone.utc) - observation_dt).total_seconds() / 60
            print(f"Ultima osservazione API: {time}, età: {observation_age:.0f} minuti")
            if observation_age > 30:
                print("ERRORE: API Weather Underground restituisce dati vecchi di oltre 30 minuti. Il file pubblico resta invariato.")
                return 1
        except (ValueError, AttributeError):
            print("Impossibile leggere l'orario dell'osservazione.")
        current = {
            "time": time,
            "temp": numeric(metric.get("temp")),
            "humidity": numeric(row.get("humidity")),
            "pressure": numeric(metric.get("pressure")),
            "wind": numeric(metric.get("windSpeed")),
            "gust": numeric(metric.get("windGust")),
            "winddir": numeric(row.get("winddir")),
            "rain": numeric(metric.get("precipTotal")),
            "rainrate": numeric(metric.get("precipRate")),
            "solar": numeric(row.get("solarRadiation")),
            "uv": numeric(row.get("uv"))
        }
        try:
            old = json.loads(OUT.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            old = {}
        # Storico delle ultime 48 ore: serve a mostrare le ultime 24 ore
        # e statistiche parziali della giornata in fuso Europe/Rome.
        cutoff = datetime.now(timezone.utc) - timedelta(hours=48)
        history = {}
        fields = ("temp", "humidity", "pressure", "wind", "gust", "rain", "rainrate", "solar", "uv")
        for record in old.get("history", []):
            try:
                dt = datetime.fromisoformat(record["time"].replace("Z", "+00:00"))
                if dt >= cutoff:
                    history[record["time"]] = {
                        "time": record["time"],
                        **{field: numeric(record.get(field)) for field in fields}
                    }
            except (TypeError, ValueError, KeyError, AttributeError):
                continue
        history[time] = {"time": time, **{field: current[field] for field in fields}}
        # Tenta di recuperare una volta ogni 6 ore lo storico rapido WU (ultime 24h).
        # Alcune chiavi non abilitano l'endpoint: il fallimento NON blocca l'aggiornamento.
        last_sync = old.get("history_fetched_at")
        try:
            last_sync_dt = datetime.fromisoformat(last_sync.replace("Z", "+00:00")) if last_sync else None
        except (ValueError, AttributeError):
            last_sync_dt = None
        should_fetch = last_sync_dt is None or datetime.now(timezone.utc) - last_sync_dt > timedelta(hours=6)
        fetched_at = last_sync
        if should_fetch:
            try:
                rapid = get("observations/all/1day")
                added = 0
                for item in (rapid.get("observations") or []):
                    stamp = item.get("obsTimeUtc")
                    if not stamp:
                        continue
                    instant = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
                    if instant < cutoff:
                        continue
                    metrics = item.get("metric") or {}
                    sample = {
                        "time": stamp,
                        "temp": numeric(metrics.get("temp")),
                        "humidity": numeric(item.get("humidity")),
                        "pressure": numeric(metrics.get("pressure")),
                        "wind": numeric(metrics.get("windSpeed")),
                        "gust": numeric(metrics.get("windGust")),
                        "rain": numeric(metrics.get("precipTotal")),
                        "rainrate": numeric(metrics.get("precipRate")),
                        "solar": numeric(item.get("solarRadiationHigh")),
                        "uv": numeric(item.get("uvHigh"))
                    }
                    existing = history.get(stamp, {})
                    # Mantieni eventuali dati già validi se la risposta rapida è incompleta.
                    history[stamp] = {"time": stamp, **{
                        field: sample[field] if sample[field] is not None else existing.get(field)
                        for field in fields
                    }}
                    added += 1
                fetched_at = datetime.now(timezone.utc).isoformat()
                print("Storico rapido importato:", added, "campioni.")
            except Exception as exc:
                print("Storico rapido non disponibile:", type(exc).__name__)
        # La rilevazione corrente ha priorità rispetto a qualunque dato storico.
        history[time] = {"time": time, **{field: current[field] for field in fields}}
        result = {
            "station": STATION, "current": current,
            "history": sorted(history.values(), key=lambda p:p["time"]),
            "history_fetched_at": fetched_at
        }
        # JSON non include dati sensibili o API key
        content = json.dumps(result, indent=2, ensure_ascii=False) + "\n"
        if OUT.exists() and OUT.read_text(encoding="utf-8") == content:
            print("Nessuna variazione dei dati.")
            return 0
        OUT.write_text(content, encoding="utf-8")
        print("Dati aggiornati correttamente.")
        return 0
    except Exception as exc:
        # Non includere URL o dettagli potenzialmente sensibili negli output
        print("Aggiornamento Weather Underground fallito:", type(exc).__name__)
        return 1

if __name__ == "__main__":
    sys.exit(main())
