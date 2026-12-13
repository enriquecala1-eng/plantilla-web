# Plantilla web

Base para montar webs rápidas, bien posicionadas y listas para publicar en Cloudflare, sin frameworks ni dependencias. Escribes el contenido en archivos de texto, ejecutas un script y sale una web estática completa: páginas, SEO técnico, datos estructurados, sitemap, llms.txt y cabeceras de seguridad.

La uso como punto de partida para webs de clínicas y negocios locales. Está pensada para que cualquiera, persona o asistente de IA, pueda trabajar sobre ella siguiendo las mismas reglas.

## Qué trae

1. **Generador sin dependencias** (`construir.py`): solo necesita Python 3.9 o superior.
2. **Bloques de contenido** que alternan color de fondo automáticamente y mantienen el contraste.
3. **SEO técnico completo**: title, description, canonical, Open Graph, sitemap.xml, robots.txt y medidas de imagen para que el diseño no salte al cargar.
4. **Datos estructurados** de negocio local, web, página, migas de pan y preguntas frecuentes, generados solos.
5. **llms.txt** para que los asistentes de IA entiendan el negocio.
6. **WhatsApp siempre visible**, mapa sin clics y menú móvil accesible.
7. **Botón rojo** (`boton-rojo.py`): construye, revisa la web contra las directrices y la abre en local.
8. **Cabeceras de seguridad y caché** listas para Cloudflare Pages o Workers.

## Empezar

```bash
git clone https://github.com/enriquecala1-eng/plantilla-web mi-web
cd mi-web
python3 boton-rojo.py
```

En Mac también vale con doble clic en `Boton Rojo.command`, y en Windows en `Boton Rojo.bat`.

## Cómo se organiza

| Archivo o carpeta | Para qué sirve |
|---|---|
| `sitio.json` | Nombre, dominio, colores, contacto, dirección, horario, menú |
| `contenido/paginas/*.md` | Una página por archivo |
| `plantillas/base.html` | Estructura común de todas las páginas |
| `estatico/` | CSS, JS, imágenes y fuentes que se copian tal cual |
| `cabeceras.txt` | Cabeceras HTTP (se convierte en `_headers`) |
| `redirecciones.txt` | Redirecciones 301 (se convierte en `_redirects`) |
| `DIRECTRICES.md` | Reglas de diseño, texto y SEO que debe cumplir toda web |
| `publico/` | La web generada; es lo que se publica |

## Escribir una página

Cada archivo de `contenido/paginas` lleva una cabecera y el contenido en bloques:

```text
---
titulo: Servicios | Nombre de la marca
descripcion: Entre 70 y 160 caracteres que expliquen la página.
miga: Servicios
---
:::hero marca
# Titular de la página
Frase de apoyo.
[[whatsapp Escríbenos]]
![Foto real](/img/foto.webp)
:::

:::rejilla
### Tarjeta uno
Texto.
### Tarjeta dos
Texto.
:::

:::bloque marca
## Un bloque con el color de marca
[[boton Ver precios | /precios/]]
[[mapa]]
:::
```

Los bloques sin variante alternan solos entre claro y suave. Las variantes disponibles son `claro`, `suave`, `marca` y `acento`. Una sección `## Preguntas frecuentes` con preguntas en `###` se convierte en desplegables y en datos estructurados FAQPage.

El nombre del archivo define la dirección (`servicios.md` pasa a ser `/servicios/` e `inicio.md` es la portada). Para cambiarla, añade `url:` en la cabecera. Con `indexar: no` la página queda fuera de Google y del sitemap.

## Publicar en Cloudflare

**Pages:** conecta el repositorio, deja el comando de compilación como `python3 construir.py` y el directorio de salida como `publico`.

**Workers:** `python3 construir.py && npx wrangler deploy` con el `wrangler.toml` incluido.

## Licencia

MIT. Úsala, cámbiala y compártela.
