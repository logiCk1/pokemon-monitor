import requests
from bs4 import BeautifulSoup
import json
import os
import time
import schedule
import logging
from datetime import datetime

# ─── KONFIGURÁCIA ────────────────────────────────────────────────────────────
DISCORD_WEBHOOK_URL = os.environ.get("DISCORD_WEBHOOK", "YOUR_WEBHOOK_URL_HERE")
CHECK_INTERVAL_MINUTES = 5
STATE_FILE = "stav.json"
PRODUCTS_FILE = "produkty.json"
# ─────────────────────────────────────────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler()]
)
log = logging.getLogger(__name__)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) "
                  "Chrome/124.0.0.0 Safari/537.36",
    "Accept-Language": "sk-SK,sk;q=0.9,en;q=0.8",
}

# ─── PARSERY PRE JEDNOTLIVÉ ESHOPY ───────────────────────────────────────────

def parse_alza(soup, url):
    """Alza.sk - sklad a cena"""
    name_el = soup.select_one("h1.name-ext, h1[itemprop='name']")
    name = name_el.get_text(strip=True) if name_el else url

    stock_el = soup.select_one(".avail-title, [data-testid='avail-title'], .avail span")
    stock = stock_el.get_text(strip=True) if stock_el else "neznáme"
    in_stock = any(w in stock.lower() for w in ["skladom", "ihneď", "dostupné", "odosielame"])

    price_el = soup.select_one(".price-box__price, [itemprop='price']")
    price = price_el.get_text(strip=True) if price_el else None

    return {"name": name, "stock_text": stock, "in_stock": in_stock, "price": price}


def parse_mall(soup, url):
    """Mall.sk"""
    name_el = soup.select_one("h1.product-title, h1[class*='title']")
    name = name_el.get_text(strip=True) if name_el else url

    stock_el = soup.select_one(".availability, [class*='availability'], [class*='stock']")
    stock = stock_el.get_text(strip=True) if stock_el else "neznáme"
    in_stock = any(w in stock.lower() for w in ["skladom", "ihneď", "dostupné", "available"])

    price_el = soup.select_one("[class*='price'] .price, [itemprop='price']")
    price = price_el.get_text(strip=True) if price_el else None

    return {"name": name, "stock_text": stock, "in_stock": in_stock, "price": price}


def parse_martinus(soup, url):
    """Martinus.sk"""
    name_el = soup.select_one("h1.product-detail__title, h1[class*='title']")
    name = name_el.get_text(strip=True) if name_el else url

    stock_el = soup.select_one(".availability-label, [class*='availability'], .badge--available")
    stock = stock_el.get_text(strip=True) if stock_el else "neznáme"
    in_stock = any(w in stock.lower() for w in ["skladom", "ihneď", "dostupné", "available"])

    price_el = soup.select_one(".product-price, [itemprop='price']")
    price = price_el.get_text(strip=True) if price_el else None

    return {"name": name, "stock_text": stock, "in_stock": in_stock, "price": price}


def parse_generic(soup, url):
    """Generický parser pre neznáme eshopy — hľadá bežné patterny"""
    name_el = (soup.select_one("h1[itemprop='name']")
               or soup.select_one("h1.product-title")
               or soup.select_one("h1"))
    name = name_el.get_text(strip=True) if name_el else url

    # Hľadáme bežné indikátory skladovosti
    stock_keywords_in = ["skladom", "in stock", "available", "na sklade", "ihneď", "dostupné"]
    stock_keywords_out = ["vypredané", "out of stock", "nedostupné", "nie je", "momentálne"]

    page_text = soup.get_text().lower()
    if any(w in page_text for w in stock_keywords_in):
        in_stock = True
        stock = "Skladom (detekované)"
    elif any(w in page_text for w in stock_keywords_out):
        in_stock = False
        stock = "Vypredané (detekované)"
    else:
        in_stock = None
        stock = "Nedá sa určiť"

    price_el = (soup.select_one("[itemprop='price']")
                or soup.select_one(".price")
                or soup.select_one("[class*='price']"))
    price = price_el.get_text(strip=True) if price_el else None

    return {"name": name, "stock_text": stock, "in_stock": in_stock, "price": price}


PARSERS = {
    "alza.sk": parse_alza,
    "www.alza.sk": parse_alza,
    "mall.sk": parse_mall,
    "www.mall.sk": parse_mall,
    "martinus.sk": parse_martinus,
    "www.martinus.sk": parse_martinus,
}

# ─── NAČÍTANIE / UKLADANIE STAVU ─────────────────────────────────────────────

def load_state():
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE) as f:
            return json.load(f)
    return {}


def save_state(state):
    with open(STATE_FILE, "w") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


def load_products():
    if not os.path.exists(PRODUCTS_FILE):
        log.warning(f"Súbor {PRODUCTS_FILE} neexistuje! Vytváram ukážkový...")
        sample = [
            {
                "url": "https://www.alza.sk/pokemon-scarlet-violet-booster-box/d7654321.htm",
                "meno": "Pokemon SV Booster Box - Alza"
            }
        ]
        with open(PRODUCTS_FILE, "w") as f:
            json.dump(sample, f, ensure_ascii=False, indent=2)
        return sample
    with open(PRODUCTS_FILE) as f:
        return json.load(f)

# ─── DISCORD NOTIFIKÁCIA ──────────────────────────────────────────────────────

def send_discord(produkt, info, predosly_stav):
    """Pošle embed notifikáciu na Discord"""
    emoji = "🟢" if info["in_stock"] else "🔴"
    farba = 0x57F287 if info["in_stock"] else 0xED4245  # zelená / červená

    embed = {
        "title": f"{emoji} RESTOCK DETEKOVANÝ!",
        "description": f"**{info['name']}**",
        "color": farba,
        "fields": [
            {"name": "📦 Stav skladu", "value": info["stock_text"], "inline": True},
            {"name": "💰 Cena", "value": info["price"] or "N/A", "inline": True},
            {"name": "🔗 Link", "value": produkt["url"], "inline": False},
            {"name": "⏰ Čas detekcie", "value": datetime.now().strftime("%d.%m.%Y %H:%M:%S"), "inline": False},
        ],
        "footer": {"text": "Pokemon Restock Monitor 🎴"},
        "thumbnail": {"url": "https://upload.wikimedia.org/wikipedia/commons/thumb/9/98/International_Pok%C3%A9mon_logo.svg/320px-International_Pok%C3%A9mon_logo.svg.png"}
    }

    payload = {
        "content": "@everyone 🚨 **POKEMON RESTOCK!** 🚨",
        "embeds": [embed]
    }

    try:
        r = requests.post(DISCORD_WEBHOOK_URL, json=payload, timeout=10)
        if r.status_code in (200, 204):
            log.info(f"✅ Discord notifikácia odoslaná pre: {info['name']}")
        else:
            log.error(f"❌ Discord chyba {r.status_code}: {r.text}")
    except Exception as e:
        log.error(f"❌ Discord send failed: {e}")


def send_discord_status(sprava):
    """Jednoduchá textová správa (napr. pri spustení)"""
    try:
        requests.post(DISCORD_WEBHOOK_URL, json={"content": sprava}, timeout=10)
    except Exception:
        pass

# ─── HLAVNÁ LOGIKA ────────────────────────────────────────────────────────────

def get_parser(url):
    from urllib.parse import urlparse
    domain = urlparse(url).netloc
    return PARSERS.get(domain, parse_generic)


def skontroluj_produkt(produkt, state):
    url = produkt["url"]
    meno = produkt.get("meno", url)

    try:
        r = requests.get(url, headers=HEADERS, timeout=15)
        r.raise_for_status()
    except Exception as e:
        log.warning(f"⚠️  Chyba pri načítaní {meno}: {e}")
        return state

    soup = BeautifulSoup(r.text, "html.parser")
    parser = get_parser(url)
    info = parser(soup, url)

    predosly = state.get(url, {})
    predosly_in_stock = predosly.get("in_stock")

    log.info(f"[{meno}] Stav: {info['stock_text']} | in_stock={info['in_stock']}")

    # Restock: predtým NEBOL skladom, teraz JE
    if predosly_in_stock is False and info["in_stock"] is True:
        log.info(f"🎉 RESTOCK! {meno}")
        send_discord(produkt, info, predosly)

    # Prvá kontrola a je skladom — tiež notifikuj
    elif predosly_in_stock is None and info["in_stock"] is True:
        log.info(f"🎉 Prvá kontrola — skladom: {meno}")
        send_discord(produkt, info, predosly)

    state[url] = {
        "in_stock": info["in_stock"],
        "stock_text": info["stock_text"],
        "price": info["price"],
        "name": info["name"],
        "last_check": datetime.now().isoformat()
    }

    return state


def check_all():
    log.info("─── Spúšťam kontrolu ───────────────────────────────")
    produkty = load_products()
    state = load_state()

    for produkt in produkty:
        state = skontroluj_produkt(produkt, state)
        time.sleep(2)  # malá pauza medzi requestmi (slušné správanie)

    save_state(state)
    log.info(f"─── Hotovo. Ďalšia kontrola o {CHECK_INTERVAL_MINUTES} min ──")


# ─── SPUSTENIE ────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    log.info("🎴 Pokemon Restock Monitor štartuje...")
    send_discord_status("🎴 **Pokemon Monitor spustený!** Sledujem produkty každých 5 minút.")

    check_all()  # hneď pri štarte

    schedule.every(CHECK_INTERVAL_MINUTES).minutes.do(check_all)

    while True:
        schedule.run_pending()
        time.sleep(30)
