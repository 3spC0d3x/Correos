"""Servidor local de la app de correos (solo biblioteca estándar de Python).

- Escucha únicamente en 127.0.0.1 (nunca en la red).
- Cada arranque genera un token aleatorio; la API lo exige en cada petición.
- Comprueba la cabecera Host/Origin para evitar ataques de "DNS rebinding".
- No registra rutas, búsquedas ni datos en ningún log.
"""
import hmac
import json
import os
import secrets
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import datos  # noqa: E402

CARPETA_WEB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web")
ESTATICOS = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/estilo.css": ("estilo.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
}
MAX_CUERPO = 10 * 1024 * 1024  # 10 MB, de sobra para importar
CSP = ("default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; "
       "img-src 'self' data:; form-action 'none'; frame-ancestors 'none'; base-uri 'none'")


class ErrorHTTP(Exception):
    def __init__(self, estado, mensaje):
        super().__init__(mensaje)
        self.estado, self.mensaje = estado, mensaje


class Manejador(BaseHTTPRequestHandler):
    server_version = "Correos"
    sys_version = ""
    token = ""
    puerto = 0

    # Silencio total: nada de rutas ni consultas en la consola.
    def log_message(self, *args):
        pass

    # ---------- utilidades ----------
    def _cabeceras_seguridad(self):
        self.send_header("Content-Security-Policy", CSP)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cache-Control", "no-store")

    def _enviar(self, estado, cuerpo, tipo="application/json; charset=utf-8"):
        if not isinstance(cuerpo, bytes):
            cuerpo = json.dumps(cuerpo, ensure_ascii=False).encode("utf-8")
        self.send_response(estado)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(cuerpo)))
        self._cabeceras_seguridad()
        self.end_headers()
        self.wfile.write(cuerpo)

    def _host_valido(self):
        permitidos = {f"127.0.0.1:{self.puerto}", f"localhost:{self.puerto}"}
        if self.headers.get("Host", "") not in permitidos:
            return False
        origen = self.headers.get("Origin")
        return origen is None or origen in {f"http://{h}" for h in permitidos}

    def _leer_json(self):
        try:
            largo = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            raise ErrorHTTP(400, "Petición no válida.")
        if largo > MAX_CUERPO:
            raise ErrorHTTP(413, "El archivo es demasiado grande (máx. 10 MB).")
        crudo = self.rfile.read(largo) if largo else b"{}"
        try:
            return json.loads(crudo.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise ErrorHTTP(400, "El contenido enviado no es JSON válido.")

    # ---------- despacho ----------
    def do_GET(self):
        self._atender("GET")

    def do_POST(self):
        self._atender("POST")

    def do_PUT(self):
        self._atender("PUT")

    def do_DELETE(self):
        self._atender("DELETE")

    def _atender(self, metodo):
        try:
            if not self._host_valido():
                raise ErrorHTTP(403, "Acceso denegado.")
            url = urlparse(self.path)
            if metodo == "GET" and url.path in ESTATICOS:
                nombre, tipo = ESTATICOS[url.path]
                with open(os.path.join(CARPETA_WEB, nombre), "rb") as f:
                    return self._enviar(200, f.read(), tipo)
            if not url.path.startswith("/api/"):
                raise ErrorHTTP(404, "No encontrado.")
            if not hmac.compare_digest(self.headers.get("X-Token", ""), self.token):
                raise ErrorHTTP(401, "Sesión no válida. Cierra esta pestaña y abre la app con ABRIR-CORREOS.cmd.")
            con = datos.conectar()
            try:
                estado, cuerpo = self._api(metodo, url, con)
            finally:
                con.close()
            self._enviar(estado, cuerpo)
        except ErrorHTTP as e:
            self._enviar(e.estado, {"error": e.mensaje})
        except datos.ErrorValidacion as e:
            self._enviar(400, {"error": str(e)})
        except LookupError as e:
            self._enviar(404, {"error": str(e)})
        except Exception as e:  # sin datos personales: solo el tipo de error
            sys.stderr.write(f"[error interno] {type(e).__name__}\n")
            self._enviar(500, {"error": "Error interno. Vuelve a intentarlo; si se repite, reinicia la app."})

    def _api(self, metodo, url, con):
        partes = [p for p in url.path.split("/") if p][1:]  # sin "api"
        q = parse_qs(url.query)

        def ident(texto):
            if not texto.isdigit():
                raise ErrorHTTP(404, "No encontrado.")
            return int(texto)

        if partes == ["estado"] and metodo == "GET":
            return 200, {"correos": datos.listar_correos(con), "categorias": datos.categorias(con),
                         "ruta_db": datos.RUTA_DB}

        if partes == ["buscar"] and metodo == "GET":
            correo = (q.get("correo") or [""])[0]
            return 200, datos.buscar(
                con,
                consulta=(q.get("q") or [""])[0][:300],
                categoria=(q.get("categoria") or [""])[0][:60],
                correo_id=ident(correo) if correo else None,
                incluir_archivados=(q.get("archivados") or ["0"])[0] == "1",
            )

        if partes and partes[0] == "correos":
            if len(partes) == 1 and metodo == "POST":
                return 201, datos.crear_correo(con, self._leer_json())
            if len(partes) == 2 and metodo == "PUT":
                return 200, datos.editar_correo(con, ident(partes[1]), self._leer_json())
            if len(partes) == 3 and partes[2] == "estado" and metodo == "POST":
                return 200, datos.cambiar_estado_correo(con, ident(partes[1]), self._leer_json().get("estado"))

        if partes and partes[0] == "cuentas":
            if len(partes) == 1 and metodo == "POST":
                return 201, datos.crear_cuenta(con, self._leer_json())
            if len(partes) == 2:
                cid = ident(partes[1])
                if metodo == "GET":
                    return 200, datos.obtener_cuenta(con, cid)
                if metodo == "PUT":
                    return 200, datos.editar_cuenta(con, cid, self._leer_json())
                if metodo == "DELETE":
                    datos.borrar_cuenta(con, cid)
                    return 200, {"ok": True}

        if partes == ["exportar"] and metodo == "GET":
            return 200, datos.exportar(con)

        if partes == ["importar"] and metodo == "POST":
            cuerpo = self._leer_json()
            return 200, datos.importar(con, cuerpo.get("datos"), cuerpo.get("modo", "anadir"))

        if partes == ["borrar-todo"] and metodo == "POST":
            if self._leer_json().get("confirmacion") != "BORRAR TODO":
                raise datos.ErrorValidacion("Falta la confirmación. Escribe exactamente BORRAR TODO.")
            datos.borrar_todo(con)
            return 200, {"ok": True}

        if partes == ["copia"] and metodo == "POST":
            return 200, {"ruta": datos.copia_seguridad(con)}

        if partes == ["apagar"] and metodo == "POST":
            threading.Thread(target=self.server.shutdown, daemon=True).start()
            return 200, {"ok": True}

        raise ErrorHTTP(404, "No encontrado.")


def arrancar(puerto_inicial=8765, abrir=True):
    token = secrets.token_urlsafe(32)
    for puerto in range(puerto_inicial, puerto_inicial + 20):
        try:
            servidor = HTTPServer(("127.0.0.1", puerto), Manejador)
            break
        except OSError:
            continue
    else:
        print("No hay ningún puerto libre entre 8765 y 8784. Cierra otras instancias y reintenta.")
        sys.exit(1)
    Manejador.token, Manejador.puerto = token, puerto
    datos.conectar().close()  # crea la base de datos si no existe
    url = f"http://127.0.0.1:{puerto}/#t={token}"
    print("CORREOS // app local en marcha")
    print(f"  Datos: {datos.RUTA_DB}")
    print("  Si el navegador no se abre solo, copia esta dirección:")
    print(f"  {url}")
    print("  Para cerrar la app: botón «Cerrar app» o cierra esta ventana.")
    if abrir:
        threading.Timer(0.5, webbrowser.open, args=(url,)).start()
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        servidor.server_close()
        print("App cerrada.")


if __name__ == "__main__":
    arrancar(abrir="--sin-navegador" not in sys.argv)
