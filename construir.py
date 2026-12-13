#!/usr/bin/env python3
"""Genera la web estática en publico/ a partir de sitio.json, contenido/ y estatico/.

Sin dependencias: solo Python 3.9 o superior.
Uso: python3 construir.py
"""
import datetime, html, json, os, re, shutil, struct, sys

RAIZ = os.path.dirname(os.path.abspath(__file__))
SALIDA = os.path.join(RAIZ, "publico")
ESTATICO = os.path.join(RAIZ, "estatico")
PAGINAS = os.path.join(RAIZ, "contenido", "paginas")
PLANTILLAS = os.path.join(RAIZ, "plantillas")


def leer(ruta):
    with open(ruta, encoding="utf-8") as f:
        return f.read()


def escribir(ruta, texto):
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    with open(ruta, "w", encoding="utf-8") as f:
        f.write(texto)


SITIO = json.loads(leer(os.path.join(RAIZ, "sitio.json")))
DOMINIO = SITIO["dominio"].rstrip("/")
HOY = datetime.date.today().isoformat()


# Medidas de imagen, para escribir width y height y evitar saltos de diseño

def medidas(ruta):
    try:
        with open(ruta, "rb") as f:
            d = f.read(65536)
    except OSError:
        return None
    if d[:8] == b"\x89PNG\r\n\x1a\n":
        return struct.unpack(">II", d[16:24])
    if d[:4] == b"RIFF" and d[8:12] == b"WEBP":
        c = d[12:16]
        if c == b"VP8X":
            return 1 + int.from_bytes(d[24:27], "little"), 1 + int.from_bytes(d[27:30], "little")
        if c == b"VP8 ":
            w, h = struct.unpack("<HH", d[26:30])
            return w & 0x3FFF, h & 0x3FFF
        if c == b"VP8L":
            b = int.from_bytes(d[21:25], "little")
            return (b & 0x3FFF) + 1, ((b >> 14) & 0x3FFF) + 1
    if d[:2] == b"\xff\xd8":
        i = 2
        while i < len(d) - 9:
            if d[i] != 0xFF:
                i += 1
                continue
            m = d[i + 1]
            if m in (0xC0, 0xC1, 0xC2):
                h, w = struct.unpack(">HH", d[i + 5:i + 9])
                return w, h
            i += 2 + struct.unpack(">H", d[i + 2:i + 4])[0]
    if ruta.endswith(".svg"):
        t = d.decode("utf-8", "ignore")
        vb = re.search(r'viewBox="[\d.\s-]*?([\d.]+)\s+([\d.]+)"', t)
        if vb:
            return int(float(vb.group(1))), int(float(vb.group(2)))
    return None


# Markdown reducido: lo justo para escribir páginas sin pelearse con HTML

def en_linea(t):
    t = html.escape(t, quote=False)
    t = re.sub(r"!\[([^\]]*)\]\(([^)\s]+)\)", lambda m: imagen(m.group(2), m.group(1)), t)
    t = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", lambda m: enlace(m.group(2), m.group(1)), t)
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    return t


def enlace(url, texto):
    externo = url.startswith("http") and not url.startswith(DOMINIO)
    extra = ' rel="noopener" target="_blank"' if externo else ""
    return f'<a href="{url}"{extra}>{texto}</a>'


def imagen(src, alt, clase="", prioridad=False):
    m = medidas(os.path.join(ESTATICO, src.lstrip("/"))) if src.startswith("/") else None
    tam = f' width="{m[0]}" height="{m[1]}"' if m else ""
    carga = ' fetchpriority="high"' if prioridad else ' loading="lazy" decoding="async"'
    cls = f' class="{clase}"' if clase else ""
    return f'<img src="{src}" alt="{html.escape(alt)}"{tam}{carga}{cls}>'


def atajos(linea):
    """[[whatsapp Texto]]  [[mapa]]  [[boton Texto | /url]]"""
    m = re.fullmatch(r"\[\[(\w+)\s*(.*?)\]\]", linea.strip())
    if not m:
        return None
    tipo, arg = m.group(1), m.group(2).strip()
    if tipo == "whatsapp":
        return f'<p><a class="boton" href="{url_whatsapp()}" rel="noopener" target="_blank">{html.escape(arg or "Escríbenos por WhatsApp")}</a></p>'
    if tipo == "boton":
        texto, _, url = (p.strip() for p in arg.partition("|"))
        return f'<p><a class="boton boton-secundario" href="{url}">{html.escape(texto)}</a></p>'
    if tipo == "mapa":
        c = SITIO.get("coordenadas") or {}
        q = f'{c.get("lat")},{c.get("lng")}' if c else html.escape(SITIO["nombre"])
        return (f'<div class="mapa"><iframe title="Cómo llegar a {html.escape(SITIO["nombre"])}" '
                f'src="https://www.google.com/maps?q={q}&amp;z=16&amp;output=embed" loading="lazy" '
                f'referrerpolicy="no-referrer-when-downgrade"></iframe></div>')
    return None


def markdown(texto, faq_out=None):
    salida, parrafo, lista, tipo_lista = [], [], [], None
    en_faq, faq_actual = False, None

    def cerrar():
        nonlocal parrafo, lista, tipo_lista, faq_actual
        if parrafo:
            p = f"<p>{en_linea(' '.join(parrafo))}</p>"
            if faq_actual is not None:
                faq_actual["r"].append(p)
            else:
                salida.append(p)
            parrafo = []
        if lista:
            l = f"<{tipo_lista}>" + "".join(f"<li>{en_linea(i)}</li>" for i in lista) + f"</{tipo_lista}>"
            (faq_actual["r"] if faq_actual is not None else salida).append(l)
            lista, tipo_lista = [], None

    def cerrar_faq():
        nonlocal faq_actual
        cerrar()
        if faq_actual is not None:
            cuerpo = "".join(faq_actual["r"])
            salida.append(f'<details class="faq"><summary>{en_linea(faq_actual["p"])}</summary>{cuerpo}</details>')
            if faq_out is not None:
                faq_out.append((faq_actual["p"], re.sub(r"<[^>]+>", "", cuerpo)))
            faq_actual = None

    for linea in texto.splitlines():
        s = linea.strip()
        if not s:
            cerrar()
            continue
        a = atajos(s)
        if a:
            cerrar()
            salida.append(a)
            continue
        h = re.match(r"(#{1,4})\s+(.*)", s)
        if h:
            nivel, titulo = len(h.group(1)), h.group(2)
            if nivel == 3 and en_faq:
                cerrar_faq()
                faq_actual = {"p": titulo, "r": []}
                continue
            cerrar_faq()
            en_faq = nivel == 2 and titulo.lower().startswith("preguntas frecuentes")
            ident = slug(titulo)
            salida.append(f'<h{nivel} id="{ident}">{en_linea(titulo)}</h{nivel}>')
            continue
        img = re.fullmatch(r"!\[([^\]]*)\]\(([^)\s]+)\)", s)
        if img:
            cerrar()
            salida.append(f"<figure>{imagen(img.group(2), img.group(1))}</figure>")
            continue
        li = re.match(r"([-*]|\d+\.)\s+(.*)", s)
        if li:
            t = "ol" if li.group(1)[0].isdigit() else "ul"
            if parrafo or (lista and t != tipo_lista):
                cerrar()
            tipo_lista = t
            lista.append(li.group(2))
            continue
        if lista:
            cerrar()
        parrafo.append(s)
    cerrar_faq()
    cerrar()
    return "\n".join(salida)


def slug(t):
    t = t.lower()
    for a, b in zip("áéíóúüñ", "aeiouun"):
        t = t.replace(a, b)
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")


def url_whatsapp():
    from urllib.parse import quote
    return f'https://wa.me/{SITIO["whatsapp"]}?text={quote(SITIO.get("whatsapp_mensaje", ""))}'


# Bloques: cada página se escribe en bloques que alternan color de fondo

def bloques(cuerpo, faq):
    """:::hero  :::bloque marca|suave|claro|acento  :::rejilla  ... cerrados con :::"""
    partes = re.split(r"^:::[ \t]*(.*?)[ \t]*$", cuerpo, flags=re.M)
    html_final, alterno, indice = [], ["claro", "suave"], 0
    suelto = partes[0]
    if suelto.strip():
        html_final.append(seccion("claro", markdown(suelto, faq)))
        indice = 1
    i = 1
    while i < len(partes):
        cabecera, contenido = partes[i].strip(), partes[i + 1] if i + 1 < len(partes) else ""
        i += 2
        if not cabecera:
            if contenido.strip():
                html_final.append(seccion(alterno[indice % 2], markdown(contenido, faq)))
                indice += 1
            continue
        tipo, _, variante = cabecera.partition(" ")
        variante = variante.strip()
        if tipo == "hero":
            html_final.append(hero(contenido, variante))
        elif tipo == "rejilla":
            html_final.append(seccion(variante or alterno[indice % 2], rejilla(contenido)))
            indice += 1
        else:
            html_final.append(seccion(variante or alterno[indice % 2], markdown(contenido, faq)))
            indice += 1
    return "\n".join(html_final)


def seccion(variante, interior):
    return f'<section class="bloque bloque-{variante}"><div class="contenedor">{interior}</div></section>'


def hero(contenido, variante):
    img = re.search(r"!\[([^\]]*)\]\(([^)\s]+)\)", contenido)
    texto = re.sub(r"!\[[^\]]*\]\([^)\s]+\)", "", contenido)
    foto = f'<div class="hero-foto">{imagen(img.group(2), img.group(1), prioridad=True)}</div>' if img else ""
    return (f'<section class="hero bloque-{variante or "marca"}"><div class="contenedor hero-rejilla">'
            f'<div class="hero-texto">{markdown(texto)}</div>{foto}</div></section>')


def rejilla(contenido):
    trozos = re.split(r"^###\s+(.*)$", contenido, flags=re.M)
    intro = markdown(trozos[0]) if trozos[0].strip() else ""
    tarjetas = []
    for j in range(1, len(trozos), 2):
        cuerpo = markdown(trozos[j + 1]) if j + 1 < len(trozos) else ""
        tarjetas.append(f'<article class="tarjeta"><h3>{en_linea(trozos[j])}</h3>{cuerpo}</article>')
    n = len(tarjetas)
    return f'{intro}<div class="rejilla" data-n="{n}">{"".join(tarjetas)}</div>'


# Datos estructurados

def schema_negocio():
    d = SITIO.get("direccion", {})
    c = SITIO.get("coordenadas") or {}
    nodo = {
        "@type": SITIO.get("tipo_schema", "LocalBusiness"),
        "@id": DOMINIO + "/#negocio",
        "name": SITIO["nombre"],
        "url": DOMINIO + "/",
        "description": SITIO["descripcion"],
        "image": DOMINIO + SITIO.get("imagen_social", ""),
        "logo": DOMINIO + SITIO.get("logo", ""),
        "telephone": SITIO.get("telefono"),
        "email": SITIO.get("email"),
        "sameAs": SITIO.get("redes", []),
        "openingHours": SITIO.get("horario", []),
    }
    if d:
        nodo["address"] = {"@type": "PostalAddress", "streetAddress": d.get("calle"), "addressLocality": d.get("ciudad"),
                           "postalCode": d.get("cp"), "addressRegion": d.get("provincia"), "addressCountry": d.get("pais")}
    if c:
        nodo["geo"] = {"@type": "GeoCoordinates", "latitude": c["lat"], "longitude": c["lng"]}
    return {k: v for k, v in nodo.items() if v}


def schema_pagina(meta, url, faq):
    grafo = [
        schema_negocio(),
        {"@type": "WebSite", "@id": DOMINIO + "/#web", "url": DOMINIO + "/", "name": SITIO["nombre"],
         "inLanguage": SITIO["idioma"], "publisher": {"@id": DOMINIO + "/#negocio"}},
        {"@type": "WebPage", "@id": DOMINIO + url, "url": DOMINIO + url, "name": meta["titulo"],
         "description": meta["descripcion"], "isPartOf": {"@id": DOMINIO + "/#web"},
         "dateModified": meta.get("fecha", HOY)},
    ]
    if url != "/":
        migas = [{"@type": "ListItem", "position": 1, "name": "Inicio", "item": DOMINIO + "/"}]
        migas.append({"@type": "ListItem", "position": 2, "name": meta.get("miga", meta["titulo"]), "item": DOMINIO + url})
        grafo.append({"@type": "BreadcrumbList", "itemListElement": migas})
    if faq:
        grafo.append({"@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": p, "acceptedAnswer": {"@type": "Answer", "text": r}} for p, r in faq]})
    return json.dumps({"@context": "https://schema.org", "@graph": grafo}, ensure_ascii=False)


# Páginas

def leer_pagina(ruta):
    texto = leer(ruta)
    meta, cuerpo = {}, texto
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", texto, re.S)
    if m:
        for l in m.group(1).splitlines():
            if ":" in l:
                k, v = l.split(":", 1)
                meta[k.strip()] = v.strip()
        cuerpo = m.group(2)
    nombre = os.path.splitext(os.path.basename(ruta))[0]
    meta.setdefault("url", "/" if nombre == "inicio" else f"/{nombre}/")
    meta.setdefault("titulo", SITIO["nombre"])
    meta.setdefault("descripcion", SITIO["descripcion"])
    return meta, cuerpo


def menu_html(url_actual):
    items = []
    for i in SITIO.get("menu", []):
        actual = ' aria-current="page"' if i["url"] == url_actual else ""
        items.append(f'<li><a href="{i["url"]}"{actual}>{html.escape(i["texto"])}</a></li>')
    return "".join(items)


def pagina(meta, cuerpo, base):
    url = meta["url"]
    faq = []
    contenido = bloques(cuerpo, faq)
    imagen_social = DOMINIO + meta.get("imagen", SITIO.get("imagen_social", ""))
    ga = SITIO.get("analitica_ga4", "")
    analitica = (f'<script async src="https://www.googletagmanager.com/gtag/js?id={ga}"></script>'
                 f'<script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments)}}'
                 f'gtag("js",new Date());gtag("config","{ga}");</script>') if ga else ""
    d = SITIO.get("direccion", {})
    valores = {
        "idioma": SITIO["idioma"],
        "titulo": html.escape(meta["titulo"]),
        "descripcion": html.escape(meta["descripcion"]),
        "canonica": DOMINIO + url,
        "nombre": html.escape(SITIO["nombre"]),
        "imagen_social": imagen_social,
        "color_marca": SITIO["color_marca"],
        "color_acento": SITIO["color_acento"],
        "logo": SITIO.get("logo", ""),
        "schema": schema_pagina(meta, url, faq).replace("</", "<\\/"),
        "menu": menu_html(url),
        "contenido": contenido,
        "whatsapp": url_whatsapp(),
        "telefono": html.escape(SITIO.get("telefono", "")),
        "telefono_href": re.sub(r"[^\d+]", "", SITIO.get("telefono", "")),
        "email": html.escape(SITIO.get("email", "")),
        "direccion": html.escape(f'{d.get("calle", "")}, {d.get("cp", "")} {d.get("ciudad", "")}'.strip(", ")),
        "legal": "".join(f'<li><a href="{l["url"]}">{html.escape(l["texto"])}</a></li>' for l in SITIO.get("legal", [])),
        "anio": str(datetime.date.today().year),
        "analitica": analitica,
        "robots": "noindex, follow" if meta.get("indexar") == "no" else "index, follow, max-image-preview:large",
    }
    return re.sub(r"\{\{(\w+)\}\}", lambda m: valores.get(m.group(1), ""), base)


def construir():
    if os.path.isdir(SALIDA):
        shutil.rmtree(SALIDA)
    shutil.copytree(ESTATICO, SALIDA)
    base = leer(os.path.join(PLANTILLAS, "base.html"))
    indice = []
    for f in sorted(os.listdir(PAGINAS)):
        if not f.endswith(".md"):
            continue
        meta, cuerpo = leer_pagina(os.path.join(PAGINAS, f))
        destino = "404.html" if meta["url"] == "/404" else meta["url"].strip("/") + "/index.html"
        escribir(os.path.join(SALIDA, destino.lstrip("/")), pagina(meta, cuerpo, base))
        if meta["url"] != "/404" and meta.get("indexar") != "no":
            indice.append(meta)

    # sitemap.xml
    filas = "".join(f"<url><loc>{DOMINIO}{m['url']}</loc><lastmod>{m.get('fecha', HOY)}</lastmod></url>" for m in indice)
    escribir(os.path.join(SALIDA, "sitemap.xml"),
             f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{filas}</urlset>\n')

    # robots.txt: buscadores y asistentes de IA pueden leer la web
    escribir(os.path.join(SALIDA, "robots.txt"),
             f"User-agent: *\nAllow: /\n\nSitemap: {DOMINIO}/sitemap.xml\n")

    # llms.txt: resumen legible para asistentes de IA
    lineas = [f"# {SITIO['nombre']}", "", f"> {SITIO['descripcion']}", ""]
    d = SITIO.get("direccion", {})
    if d:
        lineas.append(f"Dirección: {d.get('calle')}, {d.get('cp')} {d.get('ciudad')}")
    if SITIO.get("telefono"):
        lineas.append(f"Teléfono: {SITIO['telefono']}")
    lineas.append(f"WhatsApp: {url_whatsapp()}")
    lineas += ["", "## Páginas", ""]
    lineas += [f"- [{m['titulo']}]({DOMINIO}{m['url']}): {m['descripcion']}" for m in indice]
    escribir(os.path.join(SALIDA, "llms.txt"), "\n".join(lineas) + "\n")

    # manifest
    escribir(os.path.join(SALIDA, "site.webmanifest"), json.dumps({
        "name": SITIO["nombre"], "short_name": SITIO["nombre"][:12], "start_url": "/", "display": "standalone",
        "background_color": "#ffffff", "theme_color": SITIO["color_marca"],
        "icons": [{"src": "/img/icono-512.png", "sizes": "512x512", "type": "image/png"}]}, ensure_ascii=False, indent=2))

    # Cabeceras y redirecciones (Cloudflare Pages y Workers Static Assets las leen igual)
    escribir(os.path.join(SALIDA, "_headers"), leer(os.path.join(RAIZ, "cabeceras.txt")))
    redir = os.path.join(RAIZ, "redirecciones.txt")
    if os.path.exists(redir):
        escribir(os.path.join(SALIDA, "_redirects"), "\n".join(
            l for l in leer(redir).splitlines() if l.strip() and not l.startswith("#")) + "\n")

    print(f"Web generada en publico/ con {len(indice)} páginas indexables.")
    return len(indice)


if __name__ == "__main__":
    sys.exit(0 if construir() else 1)
