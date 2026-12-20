#!/usr/bin/env python3
"""Scarica l'XML ufficiale LaMMA per Bientina, senza alterarne il contenuto.

Finché il tracciato XML non viene verificato, NON genera previsioni interpretate.
Il frontend continua a mostrare le previsioni Open-Meteo.
"""
from pathlib import Path
from urllib.request import Request, urlopen
import json
import re
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import datetime, timezone

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / "data"
OUT.mkdir(exist_ok=True)
URL = "https://www.lamma.toscana.it/previ/ita/xml/comuni_web/dati/bientina.xml"
req = Request(URL, headers={"User-Agent": "MeteoBientina/1.0 (LaMMA Open Data)", "Accept": "application/xml, text/xml"})
with urlopen(req, timeout=30) as response:
    raw = response.read(500_001)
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
