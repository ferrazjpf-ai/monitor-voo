#!/usr/bin/env python3
# Monitor S4 174 PDL->OPO 23/12/2026
import asyncio, json, os, random, re, sys, urllib.request
from datetime import date, datetime, timezone
from pathlib import Path
from playwright.async_api import async_playwright

TOPICO = os.environ.get("NTFY_TOPIC", "")
ORIGEM, DESTINO = "PDL", "OPO"
DATA = date(2026, 12, 23)
VOORE = re.compile(r"S4\s*[·•\-]?\s*174", re.I)
ESTADO = Path(__file__).with_name("estado.json")
URL = ("https://www.google.com/travel/flights?hl=pt-PT&gl=PT&curr=EUR&q="
       f"Flights%20from%20{ORIGEM}%20to%20{DESTINO}%20on%20{DATA}")

def avisar(titulo, msg):
    if not TOPICO:
        print("Sem TOPICO configurado"); return
    req = urllib.request.Request(
        f"https://ntfy.sh/{TOPICO}", data=msg.encode("utf-8"),
        headers={"Title": titulo.encode("ascii", "ignore").decode(),
                 "Priority": "high", "Tags": "airplane"})
    try:
        urllib.request.urlopen(req, timeout=15)
    except Exception as e:
        print("Falha a notificar:", e, file=sys.stderr)

async def verificar():
    async with async_playwright() as p:
        nav = await p.chromium.launch(headless=True,
              args=["--disable-blink-features=AutomationControlled"])
        ctx = await nav.new_context(locale="pt-PT", viewport={"width":1440,"height":1000},
              user_agent="Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"
                         " (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
        pg = await ctx.new_page()
        try:
            await pg.goto(URL, wait_until="domcontentloaded", timeout=60000)
            for sel in ['button:has-text("Aceitar tudo")', 'button:has-text("Accept all")', "#L2AGLb"]:
                try:
                    b = pg.locator(sel).first
                    if await b.is_visible(timeout=1200):
                        await b.click(); await pg.wait_for_timeout(1500); break
                except Exception:
                    pass
            await pg.wait_for_timeout(6000)
            texto = await pg.inner_text("body")
            if VOORE.search(texto):
                precos = re.findall(r"(\d{1,4})\s?€", texto)
                return "available", (f"desde {min(int(x) for x in precos)} EUR" if precos else "")
            if len(texto) < 800:
                return "error", "página não carregou"
            return "unavailable", ""
        except Exception as e:
            return "error", str(e)[:120]
        finally:
            await ctx.close(); await nav.close()

async def main():
    await asyncio.sleep(random.uniform(0, 25))
    estado = json.loads(ESTADO.read_text()) if ESTADO.exists() else {}
    antes = estado.get("estado")
    atual, extra = await verificar()
    ESTADO.write_text(json.dumps({"estado": atual,
        "visto": datetime.now(timezone.utc).isoformat()}, indent=2))
    print(datetime.now().isoformat(timespec="seconds"), atual, extra)
    if atual == "available" and antes != "available":
        avisar("VOO DISPONIVEL", f"S4 174 PDL-OPO 23/12 esta a venda {extra}")
    elif atual == "error" and antes != "error":
        avisar("Erro no monitor", "A verificacao falhou. Confirma no site da SATA.")

asyncio.run(main())
