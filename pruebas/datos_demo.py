"""Crea una base de datos de DEMOSTRACION con correos y cuentas inventados.

Uso (no toca tus datos reales):
    set CORREOS_DB=%TEMP%\\correos-demo.db
    python pruebas\\datos_demo.py
    python app\\servidor.py

Todas las direcciones usan dominios reservados para ejemplos (example.com / example.org).
"""
import os
import sys

if not os.environ.get("CORREOS_DB"):
    sys.exit("Define antes CORREOS_DB con una ruta de prueba: la demo nunca escribe en datos\\correos.db.")

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app"))
import datos  # noqa: E402

CORREOS = [
    ("Principal", "zorro.nocturno@example.com", "Gmail", "El de siempre"),
    ("Juegos", "pixel.ghost@example.org", "Outlook", "Solo para juegos y tiendas"),
    ("Trabajo", "ana.demo@example.com", "Proton", ""),
    ("Spam", "basura.total@example.org", "Gmail", "Registros de un solo uso"),
]
CUENTAS = [
    ("Valorant", "ZorroNocturno#EUW", "Juegos", [0, 1]),
    ("Steam", "pixel_ghost", "Juegos", [1]),
    ("Instagram", "@zorro.demo", "Redes", [0]),
    ("GitHub", "zorro-dev", "Desarrollo", [0, 2]),
    ("Discord", "zorro#0001", "Redes", [1]),
    ("Spotify", "zorro.nocturno", "Música", [0]),
    ("Epic Games", "PixelGhost", "Juegos", [1]),
    ("Newsletter tienda", "", "Compras", [3]),
]

con = datos.conectar()
datos.borrar_todo(con)
ids = [datos.crear_correo(con, {"alias": a, "direccion": d, "proveedor": p, "notas": n})["id"]
       for a, d, p, n in CORREOS]
for servicio, usuario, categoria, vinc in CUENTAS:
    datos.crear_cuenta(con, {"servicio": servicio, "usuario": usuario, "categoria": categoria,
                             "correos": [ids[i] for i in vinc]})
con.close()
print(f"Demo creada en {datos.RUTA_DB}: {len(CORREOS)} correos, {len(CUENTAS)} cuentas.")
