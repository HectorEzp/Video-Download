# BajaVideo

Interfaz web local para [yt-dlp](https://github.com/yt-dlp/yt-dlp).

## Instalación (Windows)

```
winget install Gyan.FFmpeg
winget install DenoLand.Deno
py -m pip install -U -r requirements.txt
py app.py
```

Se abre en http://127.0.0.1:8000.

## Límites

No funciona con todos los sitios ni con contenido protegido con DRM.
Descarga solo contenido propio, libre o con permiso.

## Render

Build: `pip install -r requirements.txt`
Start: `python app.py`
Variable de entorno: `CLAVE` (usuario: `admin`).
