<p align="center">
  <picture>
    <source media="(max-width: 600px)" srcset="assets/banner-movil.svg">
    <img src="assets/banner.svg" alt="CORREOS — local map of emails and accounts, by 3spC0d3x" width="100%">
  </picture>
</p>

<p align="center">
  <img alt="author" src="https://img.shields.io/badge/BY-3spC0d3x-ffffff?style=for-the-badge&labelColor=000000">
  <img alt="version" src="https://img.shields.io/badge/VERSION-1.0.0-2b2b2b?style=for-the-badge&labelColor=000000">
  <img alt="python" src="https://img.shields.io/badge/PYTHON-STDLIB%20%2B%20SQLITE-2b2b2b?style=for-the-badge&labelColor=000000">
  <img alt="offline" src="https://img.shields.io/badge/100%25-OFFLINE-2b2b2b?style=for-the-badge&labelColor=000000">
  <a href="https://github.com/3spC0d3x/Correos/actions/workflows/ci.yml"><img alt="tests" src="https://img.shields.io/github/actions/workflow/status/3spC0d3x/Correos/ci.yml?branch=main&label=TESTS&style=for-the-badge&labelColor=000000&color=2b2b2b"></a>
  <a href="https://github.com/3spC0d3x/Correos/actions/workflows/codeql.yml"><img alt="codeql" src="https://img.shields.io/github/actions/workflow/status/3spC0d3x/Correos/codeql.yml?branch=main&label=CODEQL&style=for-the-badge&labelColor=000000&color=2b2b2b"></a>
  <img alt="license" src="https://img.shields.io/badge/LICENSE-MIT-2b2b2b?style=for-the-badge&labelColor=000000">
</p>

<p align="center"><b>English</b> · <a href="README.es.md">Español</a></p>

<p align="center"><code>// WHICH ACCOUNT GOES WITH WHICH EMAIL · ONE SEARCH · NOTHING LEAVES YOUR PC //</code></p>

---

## `01 /` What it is

**CORREOS//MAPA** ("emails map") is a local app to note down which accounts and services (Valorant,
Instagram, Steam…) are linked to each of your email addresses, and find them with a single search.

> It stores no passwords, connects to no service and sends nothing to the Internet.

<p align="center">
  <img src="assets/app.png" alt="CORREOS//MAPA with sample data" width="820"><br>
  <sub><code>SCREENSHOT WITH MADE-UP DATA (example.com)</code></sub>
</p>

<p align="center">
  <img src="assets/demo.gif" alt="Animated demo" width="820"><br>
  <sub><code>DEMO · MADE-UP DATA</code></sub>
</p>

> The interface is in Spanish.

## `02 /` How to use it

Requirement: **Python 3.9+** (no external dependencies: standard library and SQLite).

1. Download the zip from [**Releases**](../../releases) (or clone the repo).
2. Double-click **`ABRIR-CORREOS.cmd`**. The local server window opens, and your browser with the app.
3. To close it: the **Cerrar app** (close app) button, or close the black window.

```powershell
python app\servidor.py                  # same as the .cmd
python app\servidor.py --sin-navegador  # don't open the browser (copy the URL from the console)
```

**Want to try it with sample data?** (it does not touch your real database)

```powershell
$env:CORREOS_DB = "$env:TEMP\correos-demo.db"
python pruebas\datos_demo.py
python app\servidor.py
```

## `03 /` What it does

| | |
|---|---|
| `EMAILS` | Create, edit, archive and restore (alias, address, provider, notes). |
| `ACCOUNTS` | Service, username, display name, category, date and notes. One account can be linked to **several emails**. |
| `SEARCH` | One box for everything. Ignores case and accents, accepts partial words, all words must match ("fox valorant") and tolerates small typos (marked as approximate). |
| `FILTERS` | By category and by email; show or hide archived items. |
| `BACKUPS` | Dated backup, export/import `.json`, and "delete everything" (by typing BORRAR TODO). |

**What it does not do (on purpose):** it stores no passwords, codes, cookies, tokens or recovery keys (there
are no fields for them, and it warns you if a note looks like it contains one). It reads nothing from your browser or system.

## `04 /` Your data

Everything goes into a single SQLite file **on your computer**: `datos\correos.db` next to the app
(or the path in the `CORREOS_DB` variable). The `datos\` folder is in `.gitignore`.

- **Create a backup now** (under *Datos y copias*) → `datos\copias\correos-DATE.db`.
- **Export to .json** → readable and importable. ⚠️ It holds your information unencrypted: keep it somewhere safe.
- **Restore** → close the app and replace `datos\correos.db` with the backup.

## `05 /` Security

- The server only listens on `127.0.0.1` (not reachable from the network).
- Each start generates a **random token**; without it the API does not answer.
- It checks `Host`/`Origin` (protection against *DNS rebinding*).
- Strict CSP, and everything is rendered as text (no `innerHTML`): a `<script>` in a note is shown, not run.
- The console never logs searches, emails or notes.

## `06 /` Files and tests

```
ABRIR-CORREOS.cmd      launcher
app\servidor.py        local server (http.server) and API
app\datos.py           database, validation, search, export/import
app\web\               interface (index.html, estilo.css, app.js)
pruebas\test_app.py    automated tests with fake data and a temporary database
pruebas\datos_demo.py  fills a demo database
datos\                 your database and backups (never pushed to git)
```

```powershell
python pruebas\test_app.py     # temporary database with made-up data; never touches datos\
```

The tests run automatically on **GitHub Actions** (Windows and Linux, Python 3.9 and 3.13) on every change;
the **TESTS** badge above shows the result. **CodeQL** scans the code for security issues. Version history in [CHANGELOG.md](CHANGELOG.md).

---

<p align="center">
  <code>© 2026 3spC0d3x · MIT LICENSE</code><br>
  <sub>Use it, change it and share it freely, keeping the copyright notice. See <a href="LICENSE">LICENSE</a>.</sub>
</p>
