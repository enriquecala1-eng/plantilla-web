#!/usr/bin/env python3
"""Botón rojo: construye la web, la revisa contra las directrices y la abre en local.

Doble clic en "Boton Rojo.command" (Mac) o "Boton Rojo.bat" (Windows),
o desde terminal: python3 boton-rojo.py      (añade --solo-revisar para no abrir el navegador)
"""
import functools, html.parser, http.server, json, os, re, socket, sys, threading, webbrowser

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import construir  # noqa: E402

WEB = construir.SALIDA
ROJO, AMARILLO, VERDE, NEGRITA, FIN = "\033[31m", "\033[33m", "\033[32m", "\033[1m", "\033[0m"

# Lo que nunca debe aparecer en el texto visible
PROHIBIDO = {
    "—": "raya larga", "–": "raya media",
    "claude": "mención a la herramienta", "anthropic": "mención a la herramienta",
    "chatgpt": "mención a la herramienta", "generado con ia": "mención a IA",
    "lorem ipsum": "texto de relleno",
}
# Promesas que no se pueden hacer (y en sanidad, menos)
PROMESAS = ["sin dolor", "sin riesgo", "garantizado", "garantizamos", "100 %", "100%", "definitivo", "para siempre", "el mejor", "la mejor"]


class Lector(html.parser.HTMLParser):
    def __init__(self):
        super().__init__()
        self.enlaces, self.imgs, self.h1, self.texto, self.titulo, self.desc = [], [], 0, [], "", ""
        self.rejillas, self._ignorar, self._en_titulo, self.robots = [], 0, False, ""

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("script", "style"):
            self._ignorar += 1
        if tag == "title":
            self._en_titulo = True
        if tag == "h1":
            self.h1 += 1
        if tag == "img":
            self.imgs.append(a)
        if tag == "meta" and a.get("name") == "description":
            self.desc = a.get("content", "")
        if tag == "meta" and a.get("name") == "robots":
            self.robots = a.get("content", "")
        if tag == "div" and "rejilla" == a.get("class"):
            self.rejillas.append(int(a.get("data-n", 0)))
        for k in ("href", "src"):
            if a.get(k):
                self.enlaces.append(a[k])

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self._ignorar -= 1
        if tag == "title":
            self._en_titulo = False

    def handle_data(self, d):
        if self._en_titulo:
            self.titulo += d
        if not self._ignorar:
            self.texto.append(d)


def existe(url):
    url = url.split("#")[0].split("?")[0]
    if not url.startswith("/") or url.startswith("//"):
        return True
    p = os.path.join(WEB, url.lstrip("/"))
    return os.path.exists(os.path.join(p, "index.html") if url.endswith("/") else p)


def revisar():
    errores, avisos, titulos = [], [], {}
    sitio = construir.SITIO
    for clave in ("logo", "imagen_social"):
        if sitio.get(clave) and not existe(sitio[clave]):
            errores.append(("sitio.json", f"{clave} apunta a {sitio[clave]}, que no existe en estatico/"))
    for raiz, _, ficheros in os.walk(WEB):
        for f in ficheros:
            if not f.endswith(".html"):
                continue
            ruta = os.path.join(raiz, f)
            pagina = "/" + os.path.relpath(ruta, WEB).replace(os.sep, "/").replace("index.html", "")
            l = Lector()
            l.feed(open(ruta, encoding="utf-8").read())
            texto = " ".join(l.texto)
            bajo = texto.lower()
            indexable = "noindex" not in l.robots

            if l.h1 != 1:
                errores.append((pagina, f"tiene {l.h1} h1 y debe tener exactamente uno"))
            if indexable:
                if not 30 <= len(l.titulo) <= 65:
                    avisos.append((pagina, f"el title mide {len(l.titulo)} caracteres (ideal entre 30 y 65)"))
                if not 70 <= len(l.desc) <= 160:
                    avisos.append((pagina, f"la descripción mide {len(l.desc)} caracteres (ideal entre 70 y 160)"))
                titulos.setdefault(l.titulo, []).append(pagina)
            for img in l.imgs:
                if not img.get("alt"):
                    errores.append((pagina, f"imagen sin texto alternativo: {img.get('src')}"))
                if not img.get("width") and not img.get("src", "").startswith("http"):
                    avisos.append((pagina, f"imagen sin medidas, puede mover el diseño al cargar: {img.get('src')}"))
            for u in l.enlaces:
                if not existe(u):
                    errores.append((pagina, f"enlace o recurso roto: {u}"))
            for clave, motivo in PROHIBIDO.items():
                if clave in bajo:
                    errores.append((pagina, f"{motivo} en el texto ({clave!r})"))
            for p in PROMESAS:
                if p in bajo:
                    avisos.append((pagina, f"promesa absoluta: {p!r}"))
            for n in l.rejillas:
                if n > 1 and n % 2 and n % 3:
                    avisos.append((pagina, f"rejilla con {n} tarjetas: deja hueco, usa 2, 3, 4, 6 u 8"))
    for t, ps in titulos.items():
        if len(ps) > 1:
            errores.append((", ".join(ps), f"title repetido: {t!r}"))
    return errores, avisos


def puerto_libre():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def main():
    os.system("")  # colores en la consola de Windows
    construir.construir()
    errores, avisos = revisar()
    for pag, m in errores:
        print(f"{ROJO}ERROR{FIN}  {pag}  {m}")
    for pag, m in avisos:
        print(f"{AMARILLO}AVISO{FIN}  {pag}  {m}")
    if not errores and not avisos:
        print(f"{VERDE}{NEGRITA}Todo en orden.{FIN}")
    else:
        print(f"\n{NEGRITA}{len(errores)} errores, {len(avisos)} avisos.{FIN}")
    if "--solo-revisar" in sys.argv:
        sys.exit(1 if errores else 0)
    puerto = puerto_libre()
    manejador = functools.partial(http.server.SimpleHTTPRequestHandler, directory=WEB)
    manejador.log_message = lambda *a: None
    servidor = http.server.ThreadingHTTPServer(("127.0.0.1", puerto), manejador)
    url = f"http://127.0.0.1:{puerto}/"
    print(f"\nWeb en {url}  (Ctrl+C para cerrar)")
    threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
