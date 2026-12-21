#!/usr/bin/env python3
"""Recupera mappe e dati editoriali dal bollettino ufficiale CFR Toscana.

Non interpreta colori o determina autonomamente livelli di allerta.
In caso di errore mantiene l'ultima copia: il sito segnala sempre l'eventuale anzianità.
"""
import json
import re
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit
from urllib.request import Request, urlopen
from datetime import datetime, timezone
from pathlib import Path

SOURCE = "https://cfr.toscana.it/index.php/supports/scripts/bollettini/gprs/monitoraggio/index.php?IDS=20&IDSS=76"
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "allerte.json"
MAP_DIR = ROOT / "assets" / "allerte"

class Parser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.images=[]
        self.text=[]
    def handle_starttag(self, tag, attrs):
        if tag.lower()=="img":
            a=dict(attrs)
            if a.get("src"):
                self.images.append(urljoin(SOURCE, a["src"]))
    def handle_data(self, data):
        if data.strip():
            self.text.append(data.strip())

def main():
    req=Request(SOURCE, headers={"User-Agent":"MeteoBientina/1.0 (+public weather information)"})
    with urlopen(req,timeout=30) as resp:
        html=resp.read(3_000_000).decode("utf-8","replace")
    p=Parser();p.feed(html)
    raw=" ".join(p.text)
    emission=re.search(r"Emissione di\s+(.{4,110}?)\s*(?=AVVISO DI CRITICIT|BOLLETTINO|Valido fino|Domenica|Lunedì|Martedì|Mercoledì|Giovedì|Venerdì|Sabato)",raw,re.I)
    # Il formato del testo varia: se il rilevamento fallisce, nessuna data viene inventata.
    header=re.search(r"Emissione di\s+([^\n]{5,90}?ore\s*\d{1,2}[.:]\d{2})", raw,re.I)
    emitted=(header.group(1).strip() if header else None)
    if not emitted:
        raise ValueError("Data emissione CFR non rilevata")
    # Le prime due immagini della mappa Toscana sono PNG in tmp_cfr.
    images=[]
    for src in p.images:
        if "/tmp_cfr/" not in src or not src.lower().split("?")[0].endswith(".png"):
            continue
        if urlsplit(src).hostname not in ("cfr.toscana.it","www.cfr.toscana.it"):
            continue
        if src in images:
            continue
        try:
            with urlopen(Request(src,headers={"User-Agent":"MeteoBientina/1.0"}),timeout=15) as resp:
                image_bytes=resp.read(2_000_001)
            if not (24<=len(image_bytes)<=2_000_000):continue
            header=image_bytes[:24]
            if header[:8]!=b"\x89PNG\r\n\x1a\n":continue
            w=int.from_bytes(header[16:20],"big")
            h=int.from_bytes(header[20:24],"big")
            if not (180<=w<=1500 and 160<=h<=1500):continue
        except Exception:
            continue
        images.append(image_bytes)
        if len(images)==2: break
    if len(images)!=2:
        raise ValueError("Impossibile identificare entrambe le mappe ufficiali")
    # Salva le mappe come file statici sullo stesso dominio GitHub Pages:
    # gli URL temporanei /tmp_cfr/ vengono rimossi dal server di origine.
    MAP_DIR.mkdir(parents=True,exist_ok=True)
    filenames=["mappa-1.png","mappa-2.png"]
    for filename, image_bytes in zip(filenames, images):
        (MAP_DIR / filename).write_bytes(image_bytes)
    data={"source":SOURCE,"retrieved_at":datetime.now(timezone.utc).isoformat(),"emission":emitted,"maps":["assets/allerte/"+name for name in filenames],"zone":"A4","zone_name":"Valdarno Inferiore"}
    encoded=json.dumps(data,ensure_ascii=False,indent=2)+"\n"
    if not OUT.exists() or OUT.read_text(encoding="utf-8")!=encoded:
        OUT.write_text(encoded,encoding="utf-8")
    print("Bollettino CFR aggiornato: mappe ufficiali disponibili.")
if __name__=="__main__":
    main()
