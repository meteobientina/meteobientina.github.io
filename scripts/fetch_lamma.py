#!/usr/bin/env python3
"""Scarica l'XML ufficiale LaMMA per Bientina, senza alterarne il contenuto.

Finché il tracciato XML non viene verificato, NON genera previsioni interpretate.
Il frontend continua a mostrare le previsioni Open-Meteo.
"""
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
import time
import json
import re
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import datetime, timezone

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / "data"
OUT.mkdir(exist_ok=True)
URL = "https://www.lamma.toscana.it/previ/ita/xml/comuni_web/dati/bientina.xml"
def scarica_lamma(request, limite, timeout=30):
    """Riprova solo il GET della fonte; mai un invio Telegram."""
    for tentativo in range(1, 4):
        try:
            with urlopen(request, timeout=timeout) as response:
                raw = response.read(limite + 1)
            if len(raw) > limite:
                raise ValueError("Risposta LaMMA troppo grande")
            return raw
        except HTTPError as errore:
            if errore.code not in (408, 429, 500, 502, 503, 504) or tentativo == 3:
                raise
            print(f"LaMMA HTTP {errore.code}: tentativo {tentativo}/3 fallito", flush=True)
        except (URLError, TimeoutError, OSError):
            if tentativo == 3:
                raise
            print(f"LaMMA non raggiungibile: tentativo {tentativo}/3 fallito", flush=True)
        time.sleep(10 * tentativo)

req = Request(URL, headers={"User-Agent": "MeteoBientina/1.0 (LaMMA Open Data)", "Accept": "application/xml, text/xml"})
raw = scarica_lamma(req, 500_000)
if len(raw) > 500_000:
    raise ValueError("Il file XML supera la dimensione prevista")
if not raw.strip().startswith((b"<?xml", b"<")):
    raise ValueError("LaMMA non ha restituito XML")
if b"<!DOCTYPE" in raw.upper() or b"<!ENTITY" in raw.upper():
    raise ValueError("DTD o entità XML non ammesse")
root = ET.fromstring(raw)
tags = Counter(el.tag.rsplit("}", 1)[-1] for el in root.iter())
# Nessun dato viene inventato o convertito prima di conoscere il tracciato ufficiale.
OUT.joinpath("lamma-bientina.xml").write_bytes(raw)
report = {
    "source": URL,
    "retrieved_at": datetime.now(timezone.utc).isoformat(),
    "root_tag": root.tag.rsplit("}", 1)[-1],
    "tags": dict(tags.most_common(100)),
    "top_level_tags": [el.tag.rsplit("}", 1)[-1] for el in list(root)[:30]],
    "size_bytes": len(raw)
}
OUT.joinpath("lamma-structure.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print("XML LaMMA Bientina recuperato e validato; struttura salvata, previsioni non modificate.")
