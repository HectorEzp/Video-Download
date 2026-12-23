"""BajaVideo: interfaz web local para yt-dlp."""
import html
import re
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urljoin, urlparse
from urllib.request import Request, urlopen

import yt_dlp

HOST, PUERTO = "127.0.0.1", 8000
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


def descargar(url, calidad):
    opciones = {
        "outtmpl": str(CARPETA / "%(title).80s [%(id)s].%(ext)s"),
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
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(pagina.encode())

    def do_GET(self):
        self.responder()

    def do_POST(self):
        # Impide que otras webs abiertas en el navegador usen la app
        host = self.headers.get("Host")
        origen = self.headers.get("Origin")
        if host not in (f"{HOST}:{PUERTO}", f"localhost:{PUERTO}") or (
            origen and urlparse(origen).netloc != host
        ):
            return self.send_error(403)
        largo = int(self.headers.get("Content-Length", 0))
        datos = parse_qs(self.rfile.read(largo).decode())
        url = datos.get("url", [""])[0].strip()
        if urlparse(url).scheme not in ("http", "https"):
            return self.responder("El enlace debe empezar con http o https.", "error")
        try:
            archivo = descargar(url, datos.get("calidad", ["video"])[0])
            self.responder(f"Guardado en {archivo}", "ok")
        except Exception as e:
            self.responder(f"No se pudo descargar. {e}", "error")


if __name__ == "__main__":
    direccion = f"http://{HOST}:{PUERTO}"
    print(f"BajaVideo en {direccion} (Ctrl+C para cerrar)")
    servidor = ThreadingHTTPServer((HOST, PUERTO), App)
    webbrowser.open(direccion)
    servidor.serve_forever()
