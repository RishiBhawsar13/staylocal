# StayLocal – personalised travel packages from local businesses (demo)

Django, SQLite and scikit-learn. The India-wide catalogue uses fictional providers, sample prices and demo availability.

## Site map
Home → Explore (`/explore/`) → Plan a Trip (`/plan/`) → Results (same URL, query string keeps your values)
→ Edit package (`/packages/edit/`, operator login) → Quote (`/quotes/<id>/`, print to PDF). Admin: `/admin/`.

## Architecture
```
Browser (templates + CSS + small JS)
   │  GET /plan/?...        POST /packages/recalculate/ (JSON)     POST /packages/edit/ (save)
   ▼
views.py ──► forms.py (validation) ──► services/packages.py (filter → shortlist → validate → rank)
                                          ├─ services/pricing.py   (4 price units, Decimal)
                                          ├─ services/recommend.py (scikit-learn cosine similarity)
                                          └─ services/quotes.py    (snapshot quote + permissions)
models.py ◄──► SQLite
```
Rule of thumb: business rules live in `travel/services/` (no request objects), so tests call them directly.

## Setup on Windows with Python 3.15

For the quickest setup, extract the project and double-click `start-staylocal.cmd` in the same
folder as `manage.py`. It creates the virtual environment, installs dependencies, migrates the
database and loads the India-wide demo catalogue. When the terminal reports that
the server has started, open [StayLocal](http://127.0.0.1:8000/).

To run the setup commands yourself, follow these steps.

1. Extract the ZIP and open the inner `staylocal` folder in VS Code. This is the folder containing `manage.py`.
2. Open **Terminal → New Terminal** and select PowerShell. Check Python and the project folder.

   ```powershell
   py -3.15 --version
   Test-Path .\manage.py
   ```

   Expect `Python 3.15.x` and `True`. If `py` is unavailable but `python --version` reports 3.15.x, use
   `python` in place of `py -3.15` in the next step.

3. Create the virtual environment and install dependencies. These commands use its Python directly, so
   PowerShell activation and execution policy changes are unnecessary.

   ```powershell
   py -3.15 -m venv .venv
   .\.venv\Scripts\python.exe -m pip install --only-binary=:all: -r requirements.txt
   .\.venv\Scripts\python.exe -m django --version
   ```

   Expect Django `6.1.4`. If a different Python version was used in an existing `.venv`, create the
   new environment in a freshly extracted project folder.

4. Create the SQLite tables and load the fictional travel catalogue.

   ```powershell
   .\.venv\Scripts\python.exe manage.py migrate
   $env:DEMO_OPERATOR_PASSWORD = 'staylocal-demo-315'
   .\.venv\Scripts\python.exe manage.py seed_demo --if-empty
   .\.venv\Scripts\python.exe manage.py seed_india
   ```

   The first command seeds Indore only if its catalogue is empty. The second adds destinations
   across India and extends their demo availability without replacing existing listings.
   To change a previously seeded password, run `manage.py changepassword operator` using the same virtual
   environment Python.

5. Check the project and start the local server.

   ```powershell
   .\.venv\Scripts\python.exe manage.py check
   .\.venv\Scripts\python.exe manage.py test
   .\.venv\Scripts\python.exe manage.py runserver
   ```

6. Open [StayLocal](http://127.0.0.1:8000/) and choose **Plan a Trip**. Use Indore, tomorrow and the following
   day, 2 travellers, a total budget of ₹6,000, and Food + Heritage. Compare the packages, then use
   `operator` / `staylocal-demo-315` to edit one and save a quote. The demo catalogue covers the first
   90 days from when it was seeded. Stop the server with Ctrl+C.
7. For the Django admin, run `.\.venv\Scripts\python.exe manage.py createsuperuser` and sign in with
   that account at [Admin](http://127.0.0.1:8000/admin/).

## Setup on macOS / Linux with Python 3.15

Run these commands from the folder containing `manage.py`.

```bash
python3.15 --version
python3.15 -m venv .venv
.venv/bin/python -m pip install --only-binary=:all: -r requirements.txt
.venv/bin/python manage.py migrate
DEMO_OPERATOR_PASSWORD='staylocal-demo-315' .venv/bin/python manage.py seed_demo --if-empty
.venv/bin/python manage.py seed_india
.venv/bin/python manage.py check
.venv/bin/python manage.py test
.venv/bin/python manage.py runserver
```

## Android same-Wi-Fi demo

Keep StayLocal running on your computer. Connect the phone to the same trusted Wi-Fi network.
Find the computer's IPv4 address using `ipconfig` on Windows. Stop the local server with Ctrl+C,
then run the following in PowerShell, substituting your computer's IPv4 address for `192.168.1.20`.

```powershell
$env:DJANGO_ALLOWED_HOSTS = 'localhost,127.0.0.1,192.168.1.20'
.\.venv\Scripts\python.exe manage.py runserver 0.0.0.0:8000
```

On macOS or Linux use
`DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1,192.168.1.20 .venv/bin/python manage.py runserver 0.0.0.0:8000`.
Open `http://192.168.1.20:8000/` in Chrome on Android, using the same address you entered above.
Stop the network demo with Ctrl+C when you finish.

## Vercel deployment

Vercel uses Python 3.14 and Django's WSGI entry point. The Windows launcher explicitly uses Python 3.15.
Set `DATABASE_URL`, `DJANGO_SECRET_KEY` and `DEMO_OPERATOR_PASSWORD` as sensitive production environment
variables. Use an isolated PostgreSQL database or schema for this deployment and a separate one if you
enable database-backed previews. For a custom host, add its hostname to `DJANGO_ALLOWED_HOSTS`.

The build applies migrations, loads the fictional India-wide catalogue and lets Vercel collect static
assets. The hosted operator uses the password provided through Vercel settings when first created.
Keep credentials in the hosting dashboard.

## Milestone checks
1. Models/auth/seed: `migrate`, `seed_demo`, sign in at `/operator/login/`, browse `/admin/`.
2. Pages: open Home, Explore, Plan; submit a bad date and see field errors.
3. Packages: plan 2 travellers, 1 night, ₹6,000, food + heritage; open Option 1; swap the stay.
4. Print: save a quote, press "Print or save as PDF".
5. Not built yet: see below.

## Demo script (5 minutes)
Home hero → Explore "food" filter → Plan (2 people, 1 night, ₹6,000, food + heritage) → compare table → open best
package → swap standard stay for a premium one (watch total and "over budget" warning, Save disabled) → swap back →
Save → print view → admin: show the quote status and the operator-only quote filter.

## Status
Verified by running: migrations, seed (43 listings), 14 automated tests (pricing units, the ₹5,500 / ₹500 scenario,
nature-vs-food ranking, ₹6,300 / ₹300 over budget and save blocking, invalid dates, zero travellers, day trip,
capacity, unavailable dates, overlaps, exact budget, no feasible package, quote permissions, price-change snapshot).
**Not verified / not built:** browser rendering and keyboard/reduced-motion checks, mobile and print-to-PDF on real
devices, GSAP/ScrollTrigger (CSS/JS animation used instead), the step-by-step planner transition, rights-cleared photos
(gradient placeholders, labelled), Playfair/DM Sans font files (fallback stacks used), PWA, demo travel buffers,
and the trained relevance model (needs human labels; the cosine baseline stays active).
