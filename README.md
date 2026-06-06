# 🎴 Pokemon Restock Monitor

Automaticky sleduje eshopy a posiela notifikácie na Discord keď sa produkt objaví skladom.

**Podporované eshopy:** Alza.sk, Mall.sk, Martinus.sk + akýkoľvek iný eshop (generický parser)

---

## 🚀 Nastavenie (krok za krokom)

### 1. Získaj Discord Webhook URL

1. Otvor Discord server kde chceš dostávať notifikácie
2. Klikni pravým na kanál → **Edit Channel**
3. **Integrations** → **Webhooks** → **New Webhook**
4. Daj mu meno (napr. "Pokemon Monitor") a klikni **Copy Webhook URL**
5. Ulož si tú URL — budeš ju potrebovať

---

### 2. Nasaď na Render.com (zadarmo, 24/7)

**Render.com** má free tier pre Python — bot pobeží non-stop bez platenia.

1. Choď na [render.com](https://render.com) a vytvor účet (zadarmo)
2. Klikni **New +** → **Web Service**
3. Zvol **"Deploy from existing repository"** alebo **"Public Git repository"**
   - Ak nemáš GitHub: klikni **"Upload files"** a nahraj celý priečinok
4. Nastav:
   - **Name:** `pokemon-monitor`
   - **Runtime:** `Python 3`
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `python monitor.py`
5. V sekcii **Environment Variables** pridaj:
   - Key: `DISCORD_WEBHOOK`
   - Value: *tvoja webhook URL z kroku 1*
6. Klikni **Deploy** → hotovo! 🎉

---

### 3. Pridaj produkty ktoré chceš sledovať

Otvor súbor `produkty.json` a uprav ho:

```json
[
  {
    "url": "https://www.alza.sk/tvoj-produkt/d1234567.htm",
    "meno": "Môj Pokemon produkt"
  },
  {
    "url": "https://www.mall.sk/nejaky-produkt/",
    "meno": "Produkt na Malle"
  }
]
```

**Kde nájsť správnu URL?**
- Choď na stránku produktu v eshope
- Skopíruj URL z adresného riadku prehliadača
- Vlož ju do `produkty.json`

Môžeš pridať koľko produktov chceš — bot ich skontroluje všetky každých 5 minút.

---

## 💻 Lokálne spustenie (voliteľné, na testovanie)

```bash
# Inštalácia závislostí
pip install -r requirements.txt

# Nastavenie webhook URL (Windows)
set DISCORD_WEBHOOK=https://discord.com/api/webhooks/...

# Nastavenie webhook URL (Mac/Linux)
export DISCORD_WEBHOOK=https://discord.com/api/webhooks/...

# Spustenie
python monitor.py
```

---

## 📋 Ako to funguje

1. Každých 5 minút bot navštívi všetky URL z `produkty.json`
2. Prečíta stav skladu pre každý produkt
3. Porovná ho s predchádzajúcim stavom (uložený v `stav.json`)
4. Ak produkt **prešiel z "vypredané" na "skladom"** → pošle Discord notifikáciu
5. Notifikácia obsahuje: názov produktu, stav skladu, cenu, priamy link

---

## ➕ Pridanie nového eshopusku

Ak chceš sledovať eshop ktorý nie je v zozname (napr. Datart, Okay, iný):

1. Jednoducho pridaj URL do `produkty.json`
2. Bot použije **generický parser** ktorý skúsi nájsť stav skladu automaticky
3. Ak nefunguje správne, daj vedieť — vieme pridať špecifický parser

---

## ❓ Časté problémy

**Bot nič neposiela:**
- Skontroluj či je `DISCORD_WEBHOOK` správne nastavená
- Skontroluj logy v Render dashboarde

**"Nedá sa určiť" stav skladu:**
- Eshop možno blokuje scrapovanie, alebo má neštandardný HTML
- Skús URL otvoriť v prehliadači a skontroluj či stránka funguje

**Alza/Mall blokuje requesty:**
- Niektoré eshopy majú ochranu — v tom prípade treba pokročilejší setup (Playwright)
- Daj vedieť a upravíme skript
