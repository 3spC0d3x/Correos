<p align="center">
  <picture>
    <source media="(max-width: 600px)" srcset="assets/banner-movil.es.svg">
    <img src="assets/banner.es.svg" alt="CORREOS — mapa local de correos y cuentas, by 3spC0d3x" width="100%">
  </picture>
</p>

<p align="center">
  <img alt="autor" src="https://img.shields.io/badge/BY-3spC0d3x-ffffff?style=for-the-badge&labelColor=000000">
  <img alt="versión" src="https://img.shields.io/badge/VERSION-1.0.0-2b2b2b?style=for-the-badge&labelColor=000000">
  <img alt="python" src="https://img.shields.io/badge/PYTHON-STDLIB%20%2B%20SQLITE-2b2b2b?style=for-the-badge&labelColor=000000">
  <img alt="offline" src="https://img.shields.io/badge/100%25-OFFLINE-2b2b2b?style=for-the-badge&labelColor=000000">
  <a href="https://github.com/3spC0d3x/Correos/actions/workflows/ci.yml"><img alt="tests" src="https://img.shields.io/github/actions/workflow/status/3spC0d3x/Correos/ci.yml?branch=main&label=TESTS&style=for-the-badge&labelColor=000000&color=2b2b2b"></a>
  <a href="https://github.com/3spC0d3x/Correos/actions/workflows/codeql.yml"><img alt="codeql" src="https://img.shields.io/github/actions/workflow/status/3spC0d3x/Correos/codeql.yml?branch=main&label=CODEQL&style=for-the-badge&labelColor=000000&color=2b2b2b"></a>
  <img alt="licencia" src="https://img.shields.io/badge/LICENCIA-MIT-2b2b2b?style=for-the-badge&labelColor=000000">
</p>

<p align="center"><a href="README.md">English</a> · <b>Español</b></p>

<p align="center"><code>// QUÉ CUENTA VA CON QUÉ CORREO · UNA SOLA BÚSQUEDA · NADA SALE DE TU PC //</code></p>

---

## `01 /` Qué es

**CORREOS//MAPA** es una app local para apuntar qué cuentas y servicios (Valorant, Instagram, Steam…)
están asociados a cada una de tus direcciones de correo, y encontrarlos con una sola búsqueda.

> No guarda contraseñas, no se conecta a ningún servicio y no envía nada a Internet.

<p align="center">
  <img src="assets/app.png" alt="CORREOS//MAPA con datos de ejemplo" width="820"><br>
  <sub><code>CAPTURA CON DATOS INVENTADOS (example.com)</code></sub>
</p>

<p align="center">
  <img src="assets/demo.gif" alt="Demo animada" width="820"><br>
  <sub><code>DEMO · DATOS INVENTADOS</code></sub>
</p>

## `02 /` Cómo se usa

Requisito: **Python 3.9+** (sin dependencias externas: biblioteca estándar y SQLite).

1. Descarga el zip desde [**Releases**](../../releases) (o clona el repo).
2. Doble clic en **`ABRIR-CORREOS.cmd`**. Se abre la ventana del servidor local y tu navegador con la app.
3. Para cerrarla: botón **Cerrar app** o cierra la ventana negra.

```powershell
python app\servidor.py                  # igual que el .cmd
python app\servidor.py --sin-navegador  # no abre el navegador (copia la URL de la consola)
```

**¿Quieres probarla con datos de ejemplo?** (no toca tu base real)

```powershell
$env:CORREOS_DB = "$env:TEMP\correos-demo.db"
python pruebas\datos_demo.py
python app\servidor.py
```

## `03 /` Qué hace

| | |
|---|---|
| `CORREOS` | Crear, editar, archivar y restaurar (alias, dirección, proveedor, notas). |
| `CUENTAS` | Servicio, usuario, nombre visible, categoría, fecha y notas. Una cuenta puede ir con **varios correos**. |
| `BÚSQUEDA` | Una sola caja para todo. Ignora mayúsculas y tildes, acepta palabras parciales, todas deben coincidir («zorro valorant») y tolera erratas leves (lo marca como aproximada). |
| `FILTROS` | Por categoría y por correo; ver u ocultar archivados. |
| `COPIAS` | Copia de seguridad con fecha, exportar/importar `.json` y «borrar todo» (escribiendo BORRAR TODO). |

**No hace (a propósito):** no guarda contraseñas, códigos, cookies, tokens ni claves de recuperación (no hay
campos para ello y avisa si una nota parece contener uno). No lee nada del navegador ni del sistema.

## `04 /` Tus datos

Todo va a un único archivo SQLite **en tu equipo**: `datos\correos.db` junto a la app
(o la ruta de la variable `CORREOS_DB`). La carpeta `datos\` está en `.gitignore`.

- **Crear copia de seguridad ahora** (en *Datos y copias*) → `datos\copias\correos-FECHA.db`.
- **Exportar a .json** → legible e importable. ⚠️ Lleva tu información sin cifrar: guárdalo en un sitio seguro.
- **Restaurar** → cierra la app y sustituye `datos\correos.db` por la copia.

## `05 /` Seguridad

- El servidor escucha solo en `127.0.0.1` (no es accesible desde la red).
- Cada arranque genera un **token aleatorio**; sin él la API no responde.
- Comprueba `Host`/`Origin` (protección contra *DNS rebinding*).
- CSP estricta y todo se pinta como texto (sin `innerHTML`): un `<script>` en una nota se muestra, no se ejecuta.
- La consola no registra búsquedas, correos ni notas.

## `06 /` Archivos y pruebas

```
ABRIR-CORREOS.cmd      lanzador
app\servidor.py        servidor local (http.server) y API
app\datos.py           base de datos, validación, búsqueda, exportar/importar
app\web\               interfaz (index.html, estilo.css, app.js)
pruebas\test_app.py    pruebas automáticas con datos falsos y base temporal
pruebas\datos_demo.py  rellena una base de demostración
datos\                 tu base de datos y copias (no se sube a git)
```

```powershell
python pruebas\test_app.py     # base temporal con datos inventados; nunca toca datos\
```

Las pruebas se ejecutan solas en **GitHub Actions** (Windows y Linux, Python 3.9 y 3.13) con cada cambio;
la insignia **TESTS** de arriba muestra el resultado. Historial de versiones en [CHANGELOG.md](CHANGELOG.md).

---

<p align="center">
  <code>© 2026 3spC0d3x · LICENCIA MIT</code><br>
  <sub>Úsalo, cámbialo y compártelo libremente manteniendo el aviso de copyright. Ver <a href="LICENSE">LICENSE</a>.</sub>
</p>
