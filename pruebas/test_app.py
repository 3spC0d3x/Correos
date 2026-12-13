"""Pruebas de extremo a extremo contra el servidor real, con datos FALSOS y una
base de datos temporal (nunca toca datos/correos.db).

Ejecutar:  python pruebas\\test_app.py
"""
import json
import shutil
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request

TMP = tempfile.mkdtemp(prefix="correos-test-")
os.environ["CORREOS_DB"] = os.path.join(TMP, "prueba.db")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app"))

import datos  # noqa: E402
import servidor  # noqa: E402
from http.server import HTTPServer  # noqa: E402


class PruebasApp(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        assert datos.RUTA_DB.startswith(TMP), "¡Las pruebas deben usar una base temporal!"
        cls.srv = HTTPServer(("127.0.0.1", 0), servidor.Manejador)
        servidor.Manejador.token = "token-de-prueba"
        servidor.Manejador.puerto = cls.srv.server_address[1]
        cls.base = f"http://127.0.0.1:{cls.srv.server_address[1]}"
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()
        shutil.rmtree(TMP, ignore_errors=True)

    def pedir(self, metodo, ruta, cuerpo=None, token="token-de-prueba", cabeceras=None):
        datos_b = json.dumps(cuerpo).encode() if cuerpo is not None else None
        req = urllib.request.Request(self.base + ruta, data=datos_b, method=metodo)
        req.add_header("Content-Type", "application/json")
        if token is not None:
            req.add_header("X-Token", token)
        for k, v in (cabeceras or {}).items():
            req.add_header(k, v)
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, json.loads(r.read() or b"{}"), dict(r.headers)
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"{}"), dict(e.headers)

    def test_flujo_completo(self):
        p = self.pedir
        # Borrar todo exige confirmación literal
        self.assertEqual(p("POST", "/api/borrar-todo", {"confirmacion": "si"})[0], 400)
        self.assertEqual(p("POST", "/api/borrar-todo", {"confirmacion": "BORRAR TODO"})[0], 200)

        # 1. Crear correos (datos inventados)
        s, c1, _ = p("POST", "/api/correos", {"alias": "Correo 1", "direccion": "jugador.falso@example.com",
                                             "proveedor": "Gmail", "notas": "cuenta principal"})
        self.assertEqual(s, 201, c1)
        s, c2, _ = p("POST", "/api/correos", {"alias": "Correo 2", "direccion": "otro.falso@example.org",
                                             "notas": "creada desde el PC antiguo"})
        self.assertEqual(s, 201)
        # Validaciones
        self.assertEqual(p("POST", "/api/correos", {"alias": "X", "direccion": "JUGADOR.FALSO@example.com"})[0], 400)
        self.assertEqual(p("POST", "/api/correos", {"alias": "X", "direccion": "no-es-correo"})[0], 400)
        self.assertEqual(p("POST", "/api/correos", {"alias": "", "direccion": "a@b.co"})[0], 400)

        # 2. Añadir cuentas
        s, v, _ = p("POST", "/api/cuentas", {"servicio": "Valorant", "usuario": "ZorroFalso#EUW", "categoria": "Juegos",
                                            "notas": "cuenta principal", "correos": [c1["id"]], "fecha": "2021-03-04"})
        self.assertEqual(s, 201, v)
        s, ig, _ = p("POST", "/api/cuentas", {"servicio": "Instagram", "usuario": "@prueba_xyz",
                                             "categoria": "Redes sociales", "notas": "XYZ",
                                             "correos": [c1["id"], c2["id"]]})
        self.assertEqual(s, 201)
        s, st, _ = p("POST", "/api/cuentas", {"servicio": "Steam", "usuario": "lobo_inventado",
                                             "categoria": "Juegos", "correos": [c2["id"]]})
        self.assertEqual(s, 201)
        self.assertEqual(p("POST", "/api/cuentas", {"servicio": "Sin correo", "correos": []})[0], 400)
        self.assertEqual(p("POST", "/api/cuentas", {"servicio": "X", "correos": [9999]})[0], 400)
        self.assertEqual(p("POST", "/api/cuentas", {"servicio": "X", "correos": [c1["id"]], "fecha": "ayer"})[0], 400)
        # No existe ningún campo de contraseña: se ignora
        s, sin_pw, _ = p("POST", "/api/cuentas", {"servicio": "Discord", "password": "secreta", "correos": [c1["id"]]})
        self.assertNotIn("password", sin_pw)

        # 3. Buscar por usuario y servicio
        def buscar(q, **extra):
            from urllib.parse import urlencode
            return p("GET", "/api/buscar?" + urlencode({"q": q, **extra}))[1]

        r = buscar("zorrofalso valorant")
        self.assertEqual([c["servicio"] for c in r["cuentas"]], ["Valorant"])
        self.assertEqual(r["cuentas"][0]["correos"][0]["direccion"], "jugador.falso@example.com")
        self.assertEqual([c["servicio"] for c in buscar("INSTAGRAM xyz")["cuentas"]], ["Instagram"])
        self.assertEqual([c["servicio"] for c in buscar("ste")["cuentas"]], ["Steam"])  # parcial
        self.assertEqual(len(buscar("Instagram")["cuentas"][0]["correos"]), 2)  # varios vínculos
        # Errata leve (falta una letra) -> coincidencia aproximada
        r = buscar("zorofalso Valorant")
        self.assertEqual([c["servicio"] for c in r["cuentas"]], ["Valorant"])
        self.assertTrue(r["cuentas"][0]["aproximada"])
        # Por correo, alias y notas
        self.assertEqual({c["servicio"] for c in buscar("otro.falso")["cuentas"]}, {"Instagram", "Steam"})
        self.assertEqual(buscar("pc antiguo")["correos"][0]["alias"], "Correo 2")
        self.assertEqual(buscar("nada-parecido-xyz")["cuentas"], [])
        # Filtros
        self.assertEqual({c["servicio"] for c in buscar("", categoria="Juegos")["cuentas"]}, {"Valorant", "Steam"})
        self.assertEqual({c["servicio"] for c in buscar("", correo=str(c2["id"]))["cuentas"]}, {"Instagram", "Steam"})

        # 4. Editar
        s, v2, _ = p("PUT", f"/api/cuentas/{v['id']}", {"servicio": "Valorant", "usuario": "ZorroFalso#EUW",
                                                      "nombre_visible": "Zorro", "categoria": "Juegos",
                                                      "notas": "editada", "correos": [c1["id"], c2["id"]]})
        self.assertEqual(s, 200)
        self.assertEqual(len(v2["correos"]), 2)
        s, c1e, _ = p("PUT", f"/api/correos/{c1['id']}", {**c1, "alias": "Principal"})
        self.assertEqual((s, c1e["alias"]), (200, "Principal"))

        # 5. Archivar: el correo y las cuentas que solo dependen de él desaparecen de la búsqueda
        self.assertEqual(p("POST", f"/api/correos/{c2['id']}/estado", {"estado": "archivado"})[0], 200)
        self.assertEqual(buscar("steam")["cuentas"], [])
        self.assertEqual(len(buscar("steam", archivados="1")["cuentas"]), 1)
        self.assertEqual(buscar("pc antiguo")["correos"], [])
        self.assertEqual(p("POST", f"/api/correos/{c2['id']}/estado", {"estado": "activo"})[0], 200)

        # 6. Exportar, borrar todo, importar
        s, exp, _ = p("GET", "/api/exportar")
        self.assertEqual((len(exp["correos"]), len(exp["cuentas"])), (2, 4))
        self.assertIn("información personal", exp["aviso"])
        self.assertEqual(p("POST", "/api/borrar-todo", {"confirmacion": "BORRAR TODO"})[0], 200)
        self.assertEqual(buscar("")["cuentas"], [])
        s, res, _ = p("POST", "/api/importar", {"modo": "anadir", "datos": exp})
        self.assertEqual((s, res["correos_nuevos"], res["cuentas_nuevas"]), (200, 2, 4), res)
        r = buscar("zorrofalso")
        self.assertEqual(len(r["cuentas"][0]["correos"]), 2)  # vínculos preservados
        # Importar de nuevo en modo añadir: todo repetido
        s, res, _ = p("POST", "/api/importar", {"modo": "anadir", "datos": exp})
        self.assertEqual((res["correos_nuevos"], res["cuentas_nuevas"], res["cuentas_omitidas"]), (0, 0, 4))
        s, res, _ = p("POST", "/api/importar", {"modo": "reemplazar", "datos": exp})
        self.assertEqual(res["cuentas_nuevas"], 4)
        # Archivos no válidos no tocan nada
        self.assertEqual(p("POST", "/api/importar", {"modo": "anadir", "datos": {"app": "otra"}})[0], 400)
        roto = json.loads(json.dumps(exp))
        roto["correos"][0]["direccion"] = "mal"
        self.assertEqual(p("POST", "/api/importar", {"modo": "reemplazar", "datos": roto})[0], 400)
        self.assertEqual(len(buscar("")["cuentas"]), 4)

        # 7. Eliminar cuenta y copia de seguridad
        self.assertEqual(p("DELETE", f"/api/cuentas/{buscar('discord')['cuentas'][0]['id']}")[0], 200)
        self.assertEqual(buscar("discord")["cuentas"], [])
        s, copia, _ = p("POST", "/api/copia")
        self.assertTrue(os.path.exists(copia["ruta"]) and copia["ruta"].startswith(TMP))

    def test_seguridad(self):
        # Sin token / token incorrecto
        self.assertEqual(self.pedir("GET", "/api/estado", token=None)[0], 401)
        self.assertEqual(self.pedir("GET", "/api/estado", token="malo")[0], 401)
        # Host ajeno (DNS rebinding) y Origin ajeno
        self.assertEqual(self.pedir("GET", "/api/estado", cabeceras={"Host": "evil.example"})[0], 403)
        self.assertEqual(self.pedir("POST", "/api/borrar-todo", {"confirmacion": "BORRAR TODO"},
                                    cabeceras={"Origin": "http://evil.example"})[0], 403)
        # Cabeceras de seguridad en la página
        with urllib.request.urlopen(self.base + "/") as r:
            self.assertIn("script-src 'self'", r.headers["Content-Security-Policy"])
            self.assertEqual(r.headers["X-Content-Type-Options"], "nosniff")
        # Rutas fuera de la lista blanca
        self.assertEqual(self.pedir("GET", "/../datos/correos.db")[0], 404)
        # El HTML malicioso se guarda como texto (se escapa al pintarlo en el navegador)
        s, c, _ = self.pedir("POST", "/api/correos", {"alias": "<img src=x onerror=alert(1)>",
                                                     "direccion": "xss.falso@example.com"})
        self.assertEqual(c["alias"], "<img src=x onerror=alert(1)>")


if __name__ == "__main__":
    unittest.main(verbosity=2)
