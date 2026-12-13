"""Capa de datos: SQLite local, validación, búsqueda, exportar/importar.

Nunca guarda contraseñas, códigos ni tokens: el esquema no tiene campos para
ello y la importación descarta cualquier campo desconocido.
"""
import os
import re
import sqlite3
import unicodedata
from datetime import datetime
from difflib import SequenceMatcher

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUTA_DB = os.environ.get("CORREOS_DB") or os.path.join(RAIZ, "datos", "correos.db")
VERSION_EXPORT = 1

LIMITES = {
    "alias": 80, "direccion": 254, "proveedor": 80, "notas": 2000,
    "servicio": 80, "nombre_visible": 120, "usuario": 160, "categoria": 60,
}
RE_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
RE_FECHA = re.compile(r"^\d{4}-\d{2}-\d{2}$")

ESQUEMA = """
CREATE TABLE IF NOT EXISTS correos (
    id INTEGER PRIMARY KEY,
    alias TEXT NOT NULL,
    direccion TEXT NOT NULL,
    proveedor TEXT NOT NULL DEFAULT '',
    notas TEXT NOT NULL DEFAULT '',
    estado TEXT NOT NULL DEFAULT 'activo' CHECK (estado IN ('activo','archivado')),
    creado TEXT NOT NULL,
    actualizado TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS ux_correos_dir ON correos (lower(direccion));
CREATE TABLE IF NOT EXISTS cuentas (
    id INTEGER PRIMARY KEY,
    servicio TEXT NOT NULL,
    nombre_visible TEXT NOT NULL DEFAULT '',
    usuario TEXT NOT NULL DEFAULT '',
    categoria TEXT NOT NULL DEFAULT '',
    notas TEXT NOT NULL DEFAULT '',
    fecha TEXT NOT NULL DEFAULT '',
    creado TEXT NOT NULL,
    actualizado TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS cuenta_correo (
    cuenta_id INTEGER NOT NULL REFERENCES cuentas(id) ON DELETE CASCADE,
    correo_id INTEGER NOT NULL REFERENCES correos(id) ON DELETE CASCADE,
    PRIMARY KEY (cuenta_id, correo_id)
);
"""


class ErrorValidacion(ValueError):
    """Error con mensaje en español apto para mostrar al usuario."""


def ahora():
    return datetime.now().isoformat(timespec="seconds")


def conectar(ruta=None):
    ruta = ruta or RUTA_DB
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    con = sqlite3.connect(ruta)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    con.executescript(ESQUEMA)
    return con


# ---------- validación ----------

def _texto(datos, campo, obligatorio=False, nombre=None):
    valor = datos.get(campo, "")
    if valor is None:
        valor = ""
    if not isinstance(valor, str):
        raise ErrorValidacion(f"El campo «{nombre or campo}» debe ser texto.")
    valor = valor.strip()
    if obligatorio and not valor:
        raise ErrorValidacion(f"El campo «{nombre or campo}» es obligatorio.")
    limite = LIMITES.get(campo)
    if limite and len(valor) > limite:
        raise ErrorValidacion(f"«{nombre or campo}» es demasiado largo (máx. {limite} caracteres).")
    return valor


def validar_correo(datos):
    if not isinstance(datos, dict):
        raise ErrorValidacion("Datos de correo no válidos.")
    c = {
        "alias": _texto(datos, "alias", True, "Alias"),
        "direccion": _texto(datos, "direccion", True, "Dirección"),
        "proveedor": _texto(datos, "proveedor", nombre="Proveedor"),
        "notas": _texto(datos, "notas", nombre="Notas"),
        "estado": datos.get("estado") or "activo",
    }
    if not RE_EMAIL.match(c["direccion"]):
        raise ErrorValidacion("La dirección no parece un correo válido (ejemplo: nombre@dominio.com).")
    if c["estado"] not in ("activo", "archivado"):
        raise ErrorValidacion("El estado debe ser «activo» o «archivado».")
    return c


def validar_cuenta(datos, exigir_correo=True):
    if not isinstance(datos, dict):
        raise ErrorValidacion("Datos de cuenta no válidos.")
    c = {
        "servicio": _texto(datos, "servicio", True, "Servicio"),
        "nombre_visible": _texto(datos, "nombre_visible", nombre="Nombre visible"),
        "usuario": _texto(datos, "usuario", nombre="Usuario / identificador"),
        "categoria": _texto(datos, "categoria", nombre="Categoría"),
        "notas": _texto(datos, "notas", nombre="Notas"),
        "fecha": datos.get("fecha") or "",
    }
    if not isinstance(c["fecha"], str) or (c["fecha"].strip() and not RE_FECHA.match(c["fecha"].strip())):
        raise ErrorValidacion("La fecha debe tener el formato AAAA-MM-DD.")
    c["fecha"] = c["fecha"].strip()
    ids = datos.get("correos", [])
    if not isinstance(ids, list) or not all(isinstance(i, int) and not isinstance(i, bool) for i in ids):
        raise ErrorValidacion("La lista de correos asociados no es válida.")
    c["correos"] = sorted(set(ids))
    if exigir_correo and not c["correos"]:
        raise ErrorValidacion("Vincula la cuenta al menos a un correo.")
    return c


# ---------- correos ----------

def listar_correos(con):
    filas = con.execute(
        """SELECT c.*, (SELECT count(*) FROM cuenta_correo cc WHERE cc.correo_id = c.id) AS num_cuentas
           FROM correos c ORDER BY c.estado = 'archivado', lower(c.alias), lower(c.direccion)"""
    ).fetchall()
    return [dict(f) for f in filas]


def obtener_correo(con, correo_id):
    f = con.execute("SELECT * FROM correos WHERE id = ?", (correo_id,)).fetchone()
    if not f:
        raise LookupError("Ese correo no existe (puede que se haya borrado).")
    return dict(f)


def _comprobar_unico(con, direccion, excluir_id=None):
    f = con.execute(
        "SELECT id FROM correos WHERE lower(direccion) = lower(?) AND id IS NOT ?",
        (direccion, excluir_id),
    ).fetchone()
    if f:
        raise ErrorValidacion("Ya tienes registrada esa dirección de correo.")


def crear_correo(con, datos):
    c = validar_correo(datos)
    _comprobar_unico(con, c["direccion"])
    t = ahora()
    cur = con.execute(
        "INSERT INTO correos (alias, direccion, proveedor, notas, estado, creado, actualizado) VALUES (?,?,?,?,?,?,?)",
        (c["alias"], c["direccion"], c["proveedor"], c["notas"], c["estado"], t, t),
    )
    con.commit()
    return obtener_correo(con, cur.lastrowid)


def editar_correo(con, correo_id, datos):
    obtener_correo(con, correo_id)
    c = validar_correo(datos)
    _comprobar_unico(con, c["direccion"], correo_id)
    con.execute(
        "UPDATE correos SET alias=?, direccion=?, proveedor=?, notas=?, estado=?, actualizado=? WHERE id=?",
        (c["alias"], c["direccion"], c["proveedor"], c["notas"], c["estado"], ahora(), correo_id),
    )
    con.commit()
    return obtener_correo(con, correo_id)


def cambiar_estado_correo(con, correo_id, estado):
    if estado not in ("activo", "archivado"):
        raise ErrorValidacion("Estado no válido.")
    obtener_correo(con, correo_id)
    con.execute("UPDATE correos SET estado=?, actualizado=? WHERE id=?", (estado, ahora(), correo_id))
    con.commit()
    return obtener_correo(con, correo_id)


# ---------- cuentas ----------

def _correos_de(con, cuenta_ids):
    if not cuenta_ids:
        return {}
    marcas = ",".join("?" * len(cuenta_ids))
    filas = con.execute(
        f"""SELECT cc.cuenta_id, c.id, c.alias, c.direccion, c.estado
            FROM cuenta_correo cc JOIN correos c ON c.id = cc.correo_id
            WHERE cc.cuenta_id IN ({marcas}) ORDER BY lower(c.alias)""",
        list(cuenta_ids),
    ).fetchall()
    res = {}
    for f in filas:
        res.setdefault(f["cuenta_id"], []).append(
            {"id": f["id"], "alias": f["alias"], "direccion": f["direccion"], "estado": f["estado"]}
        )
    return res


def listar_cuentas(con):
    filas = [dict(f) for f in con.execute(
        "SELECT * FROM cuentas ORDER BY lower(servicio), lower(usuario)").fetchall()]
    vinc = _correos_de(con, [f["id"] for f in filas])
    for f in filas:
        f["correos"] = vinc.get(f["id"], [])
    return filas


def obtener_cuenta(con, cuenta_id):
    f = con.execute("SELECT * FROM cuentas WHERE id = ?", (cuenta_id,)).fetchone()
    if not f:
        raise LookupError("Esa cuenta no existe (puede que se haya borrado).")
    d = dict(f)
    d["correos"] = _correos_de(con, [cuenta_id]).get(cuenta_id, [])
    return d


def _guardar_vinculos(con, cuenta_id, correo_ids):
    for cid in correo_ids:
        if not con.execute("SELECT 1 FROM correos WHERE id = ?", (cid,)).fetchone():
            raise ErrorValidacion("Uno de los correos seleccionados ya no existe. Recarga la página.")
    con.execute("DELETE FROM cuenta_correo WHERE cuenta_id = ?", (cuenta_id,))
    con.executemany("INSERT INTO cuenta_correo (cuenta_id, correo_id) VALUES (?, ?)",
                    [(cuenta_id, cid) for cid in correo_ids])


def crear_cuenta(con, datos):
    c = validar_cuenta(datos)
    t = ahora()
    try:
        cur = con.execute(
            "INSERT INTO cuentas (servicio, nombre_visible, usuario, categoria, notas, fecha, creado, actualizado) VALUES (?,?,?,?,?,?,?,?)",
            (c["servicio"], c["nombre_visible"], c["usuario"], c["categoria"], c["notas"], c["fecha"], t, t),
        )
        _guardar_vinculos(con, cur.lastrowid, c["correos"])
        con.commit()
    except Exception:
        con.rollback()
        raise
    return obtener_cuenta(con, cur.lastrowid)


def editar_cuenta(con, cuenta_id, datos):
    obtener_cuenta(con, cuenta_id)
    c = validar_cuenta(datos)
    try:
        con.execute(
            "UPDATE cuentas SET servicio=?, nombre_visible=?, usuario=?, categoria=?, notas=?, fecha=?, actualizado=? WHERE id=?",
            (c["servicio"], c["nombre_visible"], c["usuario"], c["categoria"], c["notas"], c["fecha"], ahora(), cuenta_id),
        )
        _guardar_vinculos(con, cuenta_id, c["correos"])
        con.commit()
    except Exception:
        con.rollback()
        raise
    return obtener_cuenta(con, cuenta_id)


def borrar_cuenta(con, cuenta_id):
    obtener_cuenta(con, cuenta_id)
    con.execute("DELETE FROM cuentas WHERE id = ?", (cuenta_id,))
    con.commit()


def categorias(con):
    return [f[0] for f in con.execute(
        "SELECT DISTINCT categoria FROM cuentas WHERE categoria <> '' ORDER BY lower(categoria)")]


# ---------- búsqueda ----------

def normalizar(texto):
    """Minúsculas y sin tildes, para comparar «Línea» con «linea»."""
    texto = unicodedata.normalize("NFKD", texto or "").lower()
    return "".join(ch for ch in texto if not unicodedata.combining(ch))


_RE_PALABRA = re.compile(r"[a-z0-9]+")


def _coincide(token, pajar, palabras, aprox):
    """0 = no coincide, 2 = coincidencia parcial exacta, 1 = aproximada (erratas)."""
    if token in pajar:
        return 2
    if aprox and len(token) >= 4:
        for p in palabras:
            if abs(len(p) - len(token)) <= 3 and SequenceMatcher(None, token, p).ratio() >= 0.8:
                return 1
    return 0


def _puntuar(tokens, pajar, aprox):
    palabras = set(_RE_PALABRA.findall(pajar)) if aprox else ()
    total, aproximada = 0, False
    for t in tokens:
        p = _coincide(t, pajar, palabras, aprox)
        if not p:
            return None
        total += p
        aproximada = aproximada or p == 1
    return total, aproximada


def buscar(con, consulta="", categoria="", correo_id=None, incluir_archivados=False):
    """Devuelve cuentas y correos que contienen TODAS las palabras de la consulta.

    Primero busca coincidencias parciales exactas; solo si no hay ninguna,
    repite tolerando erratas leves (p. ej. una letra de menos en un usuario).
    """
    res = _buscar(con, consulta, categoria, correo_id, incluir_archivados, aprox=False)
    if consulta.strip() and not res["cuentas"] and not res["correos"]:
        res = _buscar(con, consulta, categoria, correo_id, incluir_archivados, aprox=True)
    return res


def _buscar(con, consulta, categoria, correo_id, incluir_archivados, aprox):
    tokens = [t for t in normalizar(consulta).split() if t]
    correos = listar_correos(con)
    visibles = {c["id"] for c in correos if incluir_archivados or c["estado"] == "activo"}

    res_cuentas = []
    for cu in listar_cuentas(con):
        if categoria and normalizar(cu["categoria"]) != normalizar(categoria):
            continue
        ids = {c["id"] for c in cu["correos"]}
        if correo_id is not None and correo_id not in ids:
            continue
        if correo_id is None and ids and not (ids & visibles):
            continue  # solo vinculada a correos archivados
        if tokens:
            pajar = normalizar(" ".join([
                cu["servicio"], cu["nombre_visible"], cu["usuario"], cu["categoria"], cu["notas"], cu["fecha"],
                *[f'{c["alias"]} {c["direccion"]}' for c in cu["correos"]],
            ]))
            p = _puntuar(tokens, pajar, aprox)
            if not p:
                continue
            cu["puntos"], cu["aproximada"] = p
        else:
            cu["puntos"], cu["aproximada"] = 0, False
        res_cuentas.append(cu)
    res_cuentas.sort(key=lambda c: (-c["puntos"], normalizar(c["servicio"]), normalizar(c["usuario"])))

    res_correos = []
    if tokens and not categoria:
        for c in correos:
            if c["id"] not in visibles or (correo_id is not None and c["id"] != correo_id):
                continue
            pajar = normalizar(" ".join([c["alias"], c["direccion"], c["proveedor"], c["notas"]]))
            p = _puntuar(tokens, pajar, aprox)
            if p:
                c["puntos"], c["aproximada"] = p
                res_correos.append(c)
        res_correos.sort(key=lambda c: -c["puntos"])
    return {"cuentas": res_cuentas, "correos": res_correos}


# ---------- exportar / importar / borrar / copia ----------

def exportar(con):
    correos = [dict(f) for f in con.execute("SELECT * FROM correos ORDER BY id")]
    cuentas = listar_cuentas(con)
    for cu in cuentas:
        cu["correos"] = [c["id"] for c in cu["correos"]]
    return {
        "app": "correos-locales",
        "version": VERSION_EXPORT,
        "exportado": ahora(),
        "aviso": "Este archivo contiene información personal. Guárdalo en un lugar seguro.",
        "correos": correos,
        "cuentas": cuentas,
    }


def importar(con, datos, modo="anadir"):
    """modo: 'anadir' (omite duplicados) o 'reemplazar' (borra todo antes)."""
    if not isinstance(datos, dict) or datos.get("app") != "correos-locales":
        raise ErrorValidacion("El archivo no es una exportación de esta aplicación.")
    if datos.get("version") != VERSION_EXPORT:
        raise ErrorValidacion("Versión de archivo no compatible.")
    if modo not in ("anadir", "reemplazar"):
        raise ErrorValidacion("Modo de importación no válido.")
    lista_correos, lista_cuentas = datos.get("correos"), datos.get("cuentas")
    if not isinstance(lista_correos, list) or not isinstance(lista_cuentas, list):
        raise ErrorValidacion("El archivo está incompleto o dañado.")

    # Validar todo antes de tocar la base de datos.
    correos_ok = []
    for i, c in enumerate(lista_correos, 1):
        try:
            v = validar_correo(c)
        except ErrorValidacion as e:
            raise ErrorValidacion(f"Correo n.º {i} del archivo: {e}")
        if not isinstance(c.get("id"), int):
            raise ErrorValidacion(f"Correo n.º {i} del archivo: falta el identificador.")
        correos_ok.append((c["id"], v))
    cuentas_ok = []
    for i, cu in enumerate(lista_cuentas, 1):
        try:
            cuentas_ok.append(validar_cuenta(cu, exigir_correo=False))
        except ErrorValidacion as e:
            raise ErrorValidacion(f"Cuenta n.º {i} del archivo: {e}")

    resumen = {"correos_nuevos": 0, "correos_omitidos": 0, "cuentas_nuevas": 0, "cuentas_omitidas": 0}
    try:
        if modo == "reemplazar":
            con.execute("DELETE FROM cuenta_correo")
            con.execute("DELETE FROM cuentas")
            con.execute("DELETE FROM correos")
        mapa = {}
        t = ahora()
        for viejo_id, v in correos_ok:
            f = con.execute("SELECT id FROM correos WHERE lower(direccion) = lower(?)", (v["direccion"],)).fetchone()
            if f:
                mapa[viejo_id] = f["id"]
                resumen["correos_omitidos"] += 1
                continue
            cur = con.execute(
                "INSERT INTO correos (alias, direccion, proveedor, notas, estado, creado, actualizado) VALUES (?,?,?,?,?,?,?)",
                (v["alias"], v["direccion"], v["proveedor"], v["notas"], v["estado"], t, t),
            )
            mapa[viejo_id] = cur.lastrowid
            resumen["correos_nuevos"] += 1
        for v in cuentas_ok:
            nuevos = sorted({mapa[i] for i in v["correos"] if i in mapa})
            dup = con.execute(
                """SELECT id FROM cuentas WHERE lower(servicio)=lower(?) AND lower(usuario)=lower(?)
                   AND lower(nombre_visible)=lower(?)""",
                (v["servicio"], v["usuario"], v["nombre_visible"]),
            ).fetchone()
            if dup:
                resumen["cuentas_omitidas"] += 1
                continue
            cur = con.execute(
                "INSERT INTO cuentas (servicio, nombre_visible, usuario, categoria, notas, fecha, creado, actualizado) VALUES (?,?,?,?,?,?,?,?)",
                (v["servicio"], v["nombre_visible"], v["usuario"], v["categoria"], v["notas"], v["fecha"], t, t),
            )
            _guardar_vinculos(con, cur.lastrowid, nuevos)
            resumen["cuentas_nuevas"] += 1
        con.commit()
    except Exception:
        con.rollback()
        raise
    return resumen


def borrar_todo(con):
    con.execute("DELETE FROM cuenta_correo")
    con.execute("DELETE FROM cuentas")
    con.execute("DELETE FROM correos")
    con.commit()
    con.execute("VACUUM")  # que no queden restos en el archivo


def copia_seguridad(con):
    carpeta = os.path.join(os.path.dirname(RUTA_DB), "copias")
    os.makedirs(carpeta, exist_ok=True)
    destino = os.path.join(carpeta, "correos-" + datetime.now().strftime("%Y%m%d-%H%M%S") + ".db")
    dst = sqlite3.connect(destino)
    try:
        con.backup(dst)
    finally:
        dst.close()
    return destino
