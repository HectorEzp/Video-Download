"""BajaVideo: interfaz web local para yt-dlp."""
import base64
import hmac
import html
import os
import re
import shutil
import tempfile
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urljoin, urlparse
from urllib.request import Request, urlopen

import yt_dlp

# En Render existe PORT; en tu computadora no
EN_LINEA = "PORT" in os.environ
HOST = "0.0.0.0" if EN_LINEA else "127.0.0.1"
PUERTO = int(os.environ.get("PORT", 8000))
CLAVE = os.environ.get("CLAVE", "")
CARPETA = Path.home() / "Downloads"
PLANTILLA = Path(__file__).with_name("index.html")


def buscar_medio(pagina):
    """Devuelve el primer video o GIF enlazado en el HTML de una página."""
    pedido = Request(pagina, headers={"User-Agent": "Mozilla/5.0"})
    with urlopen(pedido, timeout=20) as r:
        texto = r.read(3_000_000).decode("utf-8", "ignore").replace("\\/", "/")
    for ext in ("mp4", "webm", "gif"):
        m = re.search(rf"""["']([^"'<>\s]+\.{ext}(?:\?[^"'<>\s]*)?)["']""", texto)
        if m:
            enlace = urljoin(pagina, html.unescape(m.group(1)))
            if urlparse(enlace).scheme in ("http", "https"):
                return enlace
    raise ValueError("No se encontró ningún video en esa página.")


def descargar(url, calidad, carpeta):
    opciones = {
        "outtmpl": str(Path(carpeta) / "%(title).80s [%(id)s].%(ext)s"),
        "noplaylist": True,
        "no_color": True,
        "format": "bestaudio/best" if calidad == "audio" else "bv*+ba/b",
        "http_headers": {"Referer": url},
    }
    with yt_dlp.YoutubeDL(opciones) as ydl:
        try:
            info = ydl.extract_info(url, download=True)
        except yt_dlp.utils.DownloadError as e:
            if "Unsupported URL" not in str(e):
                raise
            info = ydl.extract_info(buscar_medio(url), download=True)
        pedidos = info.get("requested_downloads") or [{}]
        return pedidos[0].get("filepath") or ydl.prepare_filename(info)


class App(BaseHTTPRequestHandler):
    def responder(self, mensaje="", estado=""):
        pagina = PLANTILLA.read_text(encoding="utf-8")
        pagina = pagina.replace("__ESTADO__", estado).replace("__MSG__", html.escape(mensaje))
        if EN_LINEA:
            # La descarga no recarga la página: no se bloquea el botón
            pagina = re.sub(r' onsubmit="[^"]*"', "", pagina)
            pagina = pagina.replace("guárdalo en tu carpeta de Descargas", "descárgalo")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(pagina.encode())

    def autorizado(self):
        if not EN_LINEA:
            return True
        esperado = "Basic " + base64.b64encode(f"admin:{CLAVE}".encode()).decode()
        recibido = self.headers.get("Authorization", "")
        if hmac.compare_digest(recibido.encode(), esperado.encode()):
            return True
        self.send_response(401)
        self.send_header("WWW-Authenticate", 'Basic realm="BajaVideo"')
        self.end_headers()
        return False

    def enviar(self, archivo):
        ruta = Path(archivo)
        self.send_response(200)
        self.send_header("Content-Type", "application/octet-stream")
        self.send_header("Content-Length", str(ruta.stat().st_size))
        self.send_header("Content-Disposition", f"attachment; filename*=UTF-8''{quote(ruta.name)}")
        self.end_headers()
        with ruta.open("rb") as f:
            shutil.copyfileobj(f, self.wfile)

    def do_GET(self):
        if self.autorizado():
            self.responder()

    def do_POST(self):
        # Impide que otras webs abiertas en el navegador usen la app
        if not self.autorizado():
            return
        host = self.headers.get("Host")
        origen = self.headers.get("Origin")
        local = (f"{HOST}:{PUERTO}", f"localhost:{PUERTO}")
        if (not EN_LINEA and host not in local) or (
            origen and urlparse(origen).netloc != host
        ):
            return self.send_error(403)
        largo = int(self.headers.get("Content-Length", 0))
        datos = parse_qs(self.rfile.read(largo).decode())
        url = datos.get("url", [""])[0].strip()
        if urlparse(url).scheme not in ("http", "https"):
            return self.responder("El enlace debe empezar con http o https.", "error")
        calidad = datos.get("calidad", ["video"])[0]
        try:
            if EN_LINEA:
                with tempfile.TemporaryDirectory() as tmp:
                    return self.enviar(descargar(url, calidad, tmp))
            self.responder(f"Guardado en {descargar(url, calidad, CARPETA)}", "ok")
        except Exception as e:
            self.responder(f"No se pudo descargar. {e}", "error")


if __name__ == "__main__":
    if EN_LINEA and not CLAVE:
        raise SystemExit("Define la variable de entorno CLAVE.")
    direccion = f"http://{HOST}:{PUERTO}"
    print(f"BajaVideo en {direccion} (Ctrl+C para cerrar)")
    servidor = ThreadingHTTPServer((HOST, PUERTO), App)
    if not EN_LINEA:
        webbrowser.open(direccion)
    servidor.serve_forever()
