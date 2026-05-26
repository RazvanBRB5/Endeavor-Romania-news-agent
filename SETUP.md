# Endeavor Romania — Founder Pipeline Dashboard
## Ghid de setup complet (15 minute)

---

## Ce vei obține

Un site web gratuit, actualizat automat în fiecare luni, care arată pe o hartă interactivă toți fondatorii români identificați — cu filtre, tabel sortabil și detalii complete per companie.

---

## Pasul 1 — Creează un cont GitHub (dacă nu ai)

1. Mergi la [github.com](https://github.com) → Sign up
2. Alege un username (ex: `endeavor-romania`)
3. Alege planul **Free** (suficient pentru ce avem nevoie)

---

## Pasul 2 — Creează un nou repository

1. În GitHub, click pe **+** (dreapta sus) → **New repository**
2. Repository name: `founder-pipeline` (sau orice altceva)
3. Vizibilitate: **Public** (necesar pentru GitHub Pages gratuit)
4. Click **Create repository**

---

## Pasul 3 — Încarcă fișierele

**Varianta simplă (drag & drop):**

1. În repository, click **uploading an existing file**
2. Drag & drop toate fișierele din folderul `endeavor-pipeline/` pe care l-ai primit
3. Păstrează structura de foldere exact cum este:
   ```
   index.html
   data/
     founders.json
   scraper/
     collect.py
     requirements.txt
   .github/
     workflows/
       weekly_scrape.yml
   SETUP.md
   ```
4. Scroll jos → **Commit changes** → **Commit directly to main**

> ⚠️ **Important**: fișierul `.github/workflows/weekly_scrape.yml` poate fi ascuns pe Mac (fișiere care încep cu `.`). Apasă `Cmd+Shift+.` pentru a-l face vizibil, sau creează-l manual în GitHub.

**Varianta pentru fișierul `.github/workflows/`:**
1. În GitHub repo → **Add file** → **Create new file**
2. În câmpul de nume scrie exact: `.github/workflows/weekly_scrape.yml`
3. Copiază conținutul din fișierul `weekly_scrape.yml` primit
4. Commit

---

## Pasul 4 — Activează GitHub Pages

1. În repository → **Settings** (tab sus)
2. Scroll la secțiunea **Pages** (meniu stânga)
3. La **Source** selectează: **Deploy from a branch**
4. La **Branch** selectează: **main** → folder **/ (root)**
5. Click **Save**
6. Așteptă 1-2 minute → vei vedea linkul site-ului:
   ```
   https://[username].github.io/founder-pipeline/
   ```

---

## Pasul 5 — Verifică că funcționează

1. Deschide linkul de mai sus în browser
2. Ar trebui să vezi harta cu bule pe orașele din România
3. Click pe o bulă → sidebar-ul arată companiile din acel oraș
4. Scroll jos → tabelul cu toate companiile

**Dacă primești eroare "404":** Așteptă 5 minute și încearcă din nou — GitHub Pages poate dura puțin la prima publicare.

---

## Pasul 6 — Testează scraper-ul manual

1. În GitHub repo → tab **Actions**
2. Click pe **Weekly Founder Pipeline Scrape** (stânga)
3. Click **Run workflow** → **Run workflow** (verde)
4. Așteptă ~2 minute → click pe rularea completată
5. Verifică log-urile — vei vedea câte articole noi s-au găsit

---

## Cum funcționează fluxul săptămânal

```
Fiecare LUNI la 07:00 (ora RO):
  GitHub Actions rulează collect.py
        ↓
  Caută în 6 surse RSS (The Recursive, EU-Startups, StartupCafe, Google News)
        ↓
  Articolele relevante noi → adăugate în "pending_review" din founders.json
        ↓
  Commit automat în GitHub
        ↓
  Site-ul se actualizează automat
        ↓
  Tu verifici pending_review și muți companiile validate în "companies"
```

---

## Cum adaugi o companie manual

Deschide `data/founders.json` în GitHub (click pe fișier → Edit ✏️) și adaugă un obiect nou în lista `"companies"`:

```json
{
  "id": "companie-noua-001",
  "company": "Numele Companiei",
  "founder": "Nume Fondator",
  "city": "Cluj-Napoca",
  "country": "Romania",
  "lat": 46.7712,
  "lng": 23.6236,
  "sector": "SaaS / B2B",
  "stage": "Seed",
  "funding_total_usd": 500000,
  "last_round_amount_usd": 500000,
  "last_round_date": "2026-03",
  "last_round_type": "Seed",
  "investors": ["Early Game Ventures"],
  "traction": "medium",
  "international": false,
  "website": "https://example.com",
  "source_url": "https://articol-sursa.com",
  "source_name": "The Recursive",
  "description": "Scurtă descriere a companiei.",
  "added_date": "2026-05-25",
  "status": "prospect",
  "tags": ["saas", "b2b"],
  "needs_verification": false
}
```

**Coordonate pentru orașe:**
| Oraș | lat | lng |
|------|-----|-----|
| București | 44.4268 | 26.1025 |
| Cluj-Napoca | 46.7712 | 23.6236 |
| Iași | 47.1585 | 27.6014 |
| Timișoara | 45.7489 | 21.2087 |
| Brașov | 45.6579 | 25.6012 |
| Sibiu | 45.7983 | 24.1256 |
| Oradea | 47.0722 | 21.9218 |
| Constanța | 44.1598 | 28.6348 |

---

## Cum validez intrările din pending_review

1. Deschide `data/founders.json` → secțiunea `"pending_review"`
2. Pentru fiecare intrare:
   - Verifică articolul sursă (câmpul `source_url`)
   - Completează câmpurile lipsă: `founder`, `sector`, `city`, `traction`
   - Schimbă `"needs_verification": true` → `false`
   - Mută obiectul din `"pending_review"` în `"companies"`
3. Commit → site-ul se actualizează automat

---

## Surse de date acoperite

| Sursă | Tip | Frecvență |
|-------|-----|-----------|
| The Recursive | RSS | Săptămânal |
| EU-Startups | RSS (filtrat RO) | Săptămânal |
| StartupCafe.ro | RSS | Săptămânal |
| Google News: "Romania startup funding" | RSS | Săptămânal |
| Google News: "Romanian founder" | RSS | Săptămânal |
| Google News: "startup Romania" (RO) | RSS | Săptămânal |

---

## Limitări cunoscute

- **Crunchbase / Dealroom**: Nu sunt incluse (necesită abonament). Când vei face trial-ul gratuit, poți exporta CSV și importa manual în `founders.json`.
- **Extracția numelui de companie**: Bazată pe heuristici simple — ~70% acuratețe. Toate intrările noi vin cu `needs_verification: true`.
- **LinkedIn**: Nu este scrapabil din motive tehnice și de ToS. Căutările manuale rămân cea mai bună sursă pentru fondatori individuali.

---

## Suport

Pentru întrebări despre acest tool: contactează echipa pe Slack `#endeavor-one`
sau scrie la `platform.support@endeavor.org`

> **Notă AI**: Acest sistem a fost creat cu ajutorul Claude (Anthropic).
> Conform politicii Endeavor AI, toate datele generate necesită validare umană
> înainte de a fi folosite în decizii de selecție.
