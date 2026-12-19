<div align="center">

# Visor Universal

**Un lector de libros y documentos hecho para leer de oído y con los dedos.**

Abre veinticuatro familias de formatos, deduce la estructura de los que no la
traen, lee en voz alta y exporta a braille, a DAISY y a audio. Pensado desde el
primer día para manejarse con el teclado y con lector de pantalla: NVDA, JAWS y
Narrador en Windows, y Orca en Linux.

[![Última versión](https://img.shields.io/github/v/release/hxebolax/VisorUniversal?label=versi%C3%B3n)](https://github.com/hxebolax/VisorUniversal/releases/latest)
[![Licencia: GPL v3](https://img.shields.io/badge/licencia-GPL%20v3-blue.svg)](LICENSE)
![Windows 10 y 11](https://img.shields.io/badge/Windows-10%20%7C%2011-0078D6)
![Linux experimental](https://img.shields.io/badge/Linux-experimental-yellow)
![Python](https://img.shields.io/badge/Python-3.13%2B-3776AB)

[**Descargar**](https://github.com/hxebolax/VisorUniversal/releases/latest) ·
[Manual](data/idiomas/es/docs/MANUAL_USUARIO.md) ·
[Novedades](NOVEDADES.md) ·
[Documento técnico](LEEME.md) ·
[Informar de un fallo](https://github.com/hxebolax/VisorUniversal/issues)

</div>

---

## Índice

- [Qué es](#qué-es)
- [Qué vas a encontrar](#qué-vas-a-encontrar)
- [Descargar e instalar](#descargar-e-instalar)
- [Primeros pasos](#primeros-pasos)
- [Privacidad](#privacidad)
- [Para programadores](#para-programadores)
- [Colaborar](#colaborar)
- [Licencia y créditos](#licencia-y-créditos)
  - [Autores](#autores)
- [In English](#in-english)

---

## Qué es

El Visor Universal es un lector de escritorio para Windows (y, de forma
experimental, para [Linux](#linux-experimental)) que convierte
cualquier documento —un EPUB, un PDF escaneado, un Word de hace veinte años, un
libro DAISY, una partitura, un cómic— en un texto que **se recorre igual que una
página web con el lector de pantalla**: por encabezados, enlaces, tablas, listas,
notas, páginas o imágenes, con una sola tecla.

Lo que el documento no trae, el programa lo deduce: el índice de un PDF sin
etiquetas, los títulos de un `.txt`, las tablas de una hoja de cálculo, el texto
de una página escaneada. Y lo que no se puede leer como texto —una fórmula, un
gráfico, una partitura— se cuenta en palabras y se escribe en braille.

En Windows es **portable**: se descomprime en una carpeta (o en un pendrive) y
funciona, sin instalar nada. Tus ajustes, marcadores y notas viajan con él.

### Para quién es

- Personas **ciegas o con baja visión** que leen con lector de pantalla, línea
  braille o voz sintética.
- **Estudiantes y profesionales** que necesitan estudiar con muchos libros a la
  vez: buscar en todos, marcar, anotar, sacar la bibliografía y el cuaderno de
  estudio.
- Quien tiene una **biblioteca grande** (por ejemplo de calibre) y quiere
  consultarla, buscar dentro de los libros y ordenarla sin malabares.

---

## Qué vas a encontrar

### Formatos

| Familia | Extensiones |
|---|---|
| Libros electrónicos | EPUB 2 y 3, FictionBook (`.fb2`), Kindle sin DRM (`.kfx`, `.azw3`, `.azw`, `.mobi`, `.prc`…) |
| PDF | Accesibles (se navegan como un EPUB), sin etiquetas (se deduce la estructura) y **escaneados con OCR** |
| Office | Word, Excel y PowerPoint modernos **y de 97** (`.doc`, `.xls`, `.ppt`), LibreOffice (`.odt`, `.ods`, `.odp`), RTF |
| Audiolibros | DAISY 2.02 y 3, con texto, con grabación o con las dos cosas sincronizadas |
| Web y correo | HTML (se queda **solo el artículo**), `.mht`, `.eml`, y **traer una página de internet** por su dirección |
| Ayuda de Windows | `.chm` y el antiguo `.hlp`, con sus imágenes |
| Digitalizaciones | DjVu, con su texto o reconociéndolo |
| Otros | Partituras MusicXML, cómics (`.cbz`, `.cbr`, `.cb7`), braille `.bra`, texto y Markdown |

### Leer y moverse

- **Navegación de una sola tecla**: `H` encabezado, `T` tabla, `K` enlace, `G`
  imagen, `L` lista, `N` nota, `P` página… y con `Mayús`, hacia atrás.
- **Índice siempre disponible** (`Control+T`), aunque el documento no lo traiga.
- **Pestañas**: varios documentos a la vez, y se recuerda por dónde ibas en cada uno.
- **Sonidos** que anuncian lo que hay sin palabras (un encabezado, un enlace, una
  imagen), y un **modo lectura** para no oír nada que no sea el texto.
- Ritmo de lectura y **tiempo restante** estimados.

### Voz y braille

- **Lectura en voz alta** con las voces del sistema (SAPI 5 y OneCore en
  Windows, speech-dispatcher en Linux), que cambian solas con el idioma del texto
  y de tono en los diálogos.
- **Motores de voz instalables** como paquetes (`.motorvoz`): eSpeak NG,
  RHVoice, Eloquence, Vocalizer y otros.
- **Exportar a braille** (`.brf` y `.pef`) siguiendo las normas de la Comisión
  Braille Española: **matemáticas** (Código Matemático Unificado), **química** y
  **musicografía** braille.
- **Exportar a DAISY** y **a audio MP3**, con diccionario de pronunciación (en
  Linux se graba con la voz de eSpeak NG).

### Biblioteca

- **Todos tus libros en una lista**, con las columnas que elijas, agrupados por
  colección, autor, serie, etiqueta, editorial, idioma, formato o estado de lectura.
- **Importa bibliotecas de calibre enteras** con todos sus datos (autores, series,
  etiquetas, sinopsis, columnas propias) y las mantiene al día. Probado con
  bibliotecas de casi doscientos mil libros.
- **Busca dentro de todos los libros** a la vez, y abre cada resultado en su punto exacto.
- **Fichas a la carta**: eliges qué datos salen y en qué orden, y las exportas a
  texto o CSV.
- **Libros similares**: de la misma serie, del mismo autor, colección, etiqueta o
  editorial, con una tecla.
- **Bibliografía** en ISO 690, APA o MLA, exportable a BibTeX y RIS (Zotero,
  Mendeley, EndNote).
- **Sincronización sin servidor** entre equipos, mediante una carpeta que ya
  sincronices tú (Dropbox, OneDrive, un pendrive).

### Estudiar

- **Marcadores, notas y resaltados**, con su cuaderno de estudio por temas.
- **Paquetes `.vupaq`**: un libro con todo lo que has hecho en él —posición,
  notas, resaltados, descripciones de imágenes, pronunciación— en un solo archivo,
  para llevarlo a otro equipo o al teléfono.
- **El formato original** de cada párrafo (fuente, tamaño, sangría, alineación),
  para revisar trabajos con normas de presentación.
- **Copiar con la cita hecha**, **repasar lo marcado** y **practicar** con
  ejercicios sobre el propio documento.
- **Palabras relacionadas**: búsqueda por significado aprendida de tu propia
  biblioteca, sin conexión.

### Inteligencia artificial (opcional)

- Describir imágenes, resumir capítulos, preguntar sobre el documento y definir
  palabras, con un servicio de tu elección **o con un modelo instalado en tu
  propio equipo**. El programa funciona entero sin ella.
- **Resistente a los cortes de red**: reintenta solo, sin que tengas que tocar
  nada, aunque un filtro como AdGuard o un antivirus corte conexiones.

### Accesibilidad, de verdad

- **`Control+F1` explica cualquier control** de cualquier ventana: qué es, qué
  consigue y qué conviene poner. Más de doscientos, comprobados a máquina.
- **`Mayús+F1`** enseña todas las teclas, generadas del propio programa.
- Letras de acceso sin repetir, etiquetas en todos los controles, listas que
  anuncian su estado y progreso hablado en todo lo que tarda.
- Recorrido guiado la primera vez, y **teclas globales** opcionales (en Windows).

### Idiomas

Español, inglés, francés, italiano y portugués, con un editor accesible para
traducir a otros.

---

## Descargar e instalar

### Windows

1. Descarga el ZIP de la **[última versión](https://github.com/hxebolax/VisorUniversal/releases/latest)**
   (`VisorUniversal_v<versión>.zip`).
2. Descomprímelo donde quieras: el escritorio, `Documentos` o un pendrive.
3. Abre `VisorUniversal.exe`.

No hace falta instalar nada más: el programa trae dentro su reconocimiento de
texto (Tesseract), su 7-Zip y los componentes de Visual C++ que necesita.

**Requisitos:** Windows 10 u 11 de 64 bits.

### Linux (experimental)

> **La versión para Linux es obra de [Jesús Pavón Abián](https://github.com/jpavonabian)
> ([@jpavonabian](https://github.com/jpavonabian))**, que ha llevado el programa a
> Linux paso a paso sin cambiar nada de lo que ya funcionaba en Windows.

Se ejecuta desde el código fuente. Los anuncios llegan a Orca, y la voz, el
reconocimiento de texto y la IA local usan los programas del sistema. Cada
cambio se prueba automáticamente en Ubuntu antes de entrar.

#### NixOS y otras distribuciones con Nix

Hay que tener activados los *flakes*
(`experimental-features = nix-command flakes`).

```sh
nix run github:hxebolax/VisorUniversal              # probarlo sin instalar
nix profile install github:hxebolax/VisorUniversal  # instalarlo
```

El paquete trae la voz (speech-dispatcher), Tesseract con los cinco idiomas del
programa, 7-Zip, libmpv, eSpeak NG y lame. Queda la orden `visoruniversal` y una
entrada en el menú de aplicaciones. Tus ajustes, marcadores y notas están en
`~/.local/share/visoruniversal/data`. Para actualizar, `nix profile upgrade`
con el nombre que muestre `nix profile list`.

Para oírlo con Orca, en NixOS: `services.orca.enable = true;`.

#### Ubuntu 24.04 y parecidas

```sh
sudo apt install git python3-venv libgtk-3-0t64 libwebkit2gtk-4.1-0 libnotify4 libsdl2-2.0-0
sudo apt install speech-dispatcher tesseract-ocr tesseract-ocr-spa 7zip libmpv2 espeak-ng lame
git clone https://github.com/hxebolax/VisorUniversal.git
cd VisorUniversal
./VisorUniversal.sh
```

La primera vez crea el entorno e instala lo que falta; las siguientes solo abre
el programa. Hace falta Python 3.12 o posterior. En otras distribuciones cambian
los nombres de los paquetes. Para actualizar, `git pull`; si cambian los
requisitos, borra `entorno/.listo`.

Para que salga en «Abrir con» de tu gestor de archivos, marca los formatos en
`Opciones → Integración con el sistema`.

#### Lo que usa del sistema

| Para qué | Programa |
|---|---|
| Leer en voz alta | `speech-dispatcher` |
| Reconocer texto en páginas escaneadas | `tesseract` y sus idiomas |
| Abrir RAR y 7z | `7zz` o `bsdtar` |
| Sonidos | `pw-play`, `paplay` o `aplay` |
| La grabación de los libros DAISY | `libmpv` |
| Exportar a audio y a DAISY con voz | `espeak-ng`, y `lame` o `ffmpeg` para MP3 |
| IA local (opcional) | [Ollama](https://ollama.com) |

#### Lo que en Linux no hay

- Grabar audio con otra voz que no sea de eSpeak NG.
- Los motores de voz para Windows.
- Teclas globales; la bandeja, solo si el escritorio la tiene.
- Actualización desde el propio programa.

### Actualizaciones

En Windows, el programa comprueba al arrancar si hay una versión nueva (`Ayuda → Buscar
actualizaciones` para hacerlo a mano) y la instala en caliente: descarga,
comprueba, se cierra y vuelve a abrirse ya actualizado, **sin tocar tus ajustes,
marcadores ni notas**.

Cada versión se publica en **dos sitios**: el servidor del autor y las
[releases de GitHub](https://github.com/hxebolax/VisorUniversal/releases). En
`Opciones → Avanzado` eliges dónde buscarlas: en uno, en otro, en los dos (lo de
fábrica: si uno falla se usa el otro) o en una dirección personalizada. Venga de
donde venga, el paquete se comprueba con su resumen **SHA-256** y con la
**firma Ed25519** del autor: un paquete no firmado no se instala.

---

## Primeros pasos

| Tecla | Qué hace |
|---|---|
| `Control+O` | Abrir un documento |
| `Control+Mayús+B` | Biblioteca |
| `Control+T` | Índice del documento |
| `H` / `Mayús+H` | Encabezado siguiente / anterior |
| `F7` | Lista de elementos (encabezados, enlaces, tablas…) |
| `Control+F` | Buscar |
| `Control+M` | Poner un marcador |
| `F1` | Manual |
| `Mayús+F1` | Todas las teclas |
| `Control+F1` | Qué es el control en el que estás |

El [manual](data/idiomas/es/docs/MANUAL_USUARIO.md) cuenta qué hace cada cosa y
con qué tecla, y [NOVEDADES.md](NOVEDADES.md) lo que trae cada versión.

---

## Privacidad

- **No hay cuenta, ni telemetría, ni anuncios.**
- Lo único que el programa pregunta a internet por su cuenta es **si hay versión
  nueva** (en Windows), y se puede apagar.
- La **inteligencia artificial** es opcional y solo se usa cuando tú lo pides,
  con el servicio que elijas o con un modelo local.
- Tus ajustes, tu biblioteca, tus marcadores y tus notas se guardan en la carpeta
  `data`, junto al programa, y en ningún otro sitio (con el paquete de Nix, en
  `~/.local/share/visoruniversal/data`).

---

## Para programadores

El Visor Universal está escrito en **Python** con interfaz **wxPython**. Todo el
código, los comentarios, la interfaz y la documentación están en español, y los
textos de la interfaz pasan por `gettext` para poder traducirse.

### Requisitos

- Windows 10 u 11 de 64 bits.
- Python 3.13 o posterior, de 64 bits (se desarrolla con 3.15). Las compilaciones
  «sin GIL» no sirven: wxPython no las admite.
- Git.

En Linux basta con Python 3.12 o posterior y las bibliotecas de la
[guía de instalación](#linux-experimental); `./VisorUniversal.sh` prepara el
entorno, y en NixOS `nix develop` abre una consola con todo lo necesario. Las
órdenes para programar allí están en [LEEME.md](LEEME.md#en-linux).

### Puesta en marcha

```bash
git clone https://github.com/hxebolax/VisorUniversal.git
```

```bash
cd VisorUniversal
```

```bash
VisorUniversal.bat
```

`VisorUniversal.bat` es un menú accesible que lo hace todo:

| Opción | Qué hace |
|---|---|
| 1 | Elige la versión de Python, crea el entorno virtual en `entorno\` e instala los requisitos |
| 2 | Ejecuta el programa desde el código fuente |
| 3 | Compila el ejecutable con cx_Freeze en `build\VisorUniversal\` |
| 4 | Abre la carpeta del ejecutable compilado |
| 5 | Reinstala o actualiza los requisitos |
| 6 | Limpia compilaciones, caché y temporales |
| 7 | Comprueba la instalación |
| 8 | Elimina el entorno virtual |
| 9 | Prepara el paquete de actualización (ZIP firmado + `version.json`) |
| T | Editor accesible de traducciones |
| F | Estado de la firma de las actualizaciones |
| P | Batería de pruebas |

A mano, sin el menú:

```bash
python -m venv entorno
```

```bash
entorno\Scripts\python.exe -m pip install -r requirements.txt
```

```bash
entorno\Scripts\python.exe src\main.py
```

### Componentes externos

No están en el repositorio porque son binarios de terceros, pero se preparan con
un guion cada uno, que los deja donde el programa y la compilación los buscan:

| Componente | Para qué | Cómo |
|---|---|---|
| Tesseract | Reconocer texto en escaneados | `python herramientas/tesseract_portable.py` |
| 7-Zip | Abrir cómics RAR y 7z | `python herramientas/siete_zip_portable.py` |
| Motores de voz | Paquetes `.motorvoz` | `python plugins_voz/crear_paquetes.py` (ver [plugins_voz/fuentes/LEEME.md](plugins_voz/fuentes/LEEME.md)) |

Sin ellos el programa funciona igual; solo falta lo que cada uno aporta.
`basskit`, la biblioteca de audio para los DAISY grabados, va en `dependencias/`
y se instala con los requisitos; es solo de Windows, y en Linux esa grabación
suena con la libmpv del sistema.

### Pruebas y comprobaciones

```bash
entorno\Scripts\python.exe -m pytest
```

En Linux, sin pantalla: `xvfb-run -a python -m pytest`.

Más de mil trescientas pruebas. Además, unas herramientas que revisan el código y
fallan si algo se ha quedado a medias:

| Herramienta | Qué comprueba |
|---|---|
| `herramientas/revisar_ayuda.py` | Que **todos** los controles tengan su explicación de `Control+F1` |
| `herramientas/revisar_accesible.py` | Que todos los controles tengan un nombre que anunciar |
| `herramientas/revisar_menus.py` | Que no se repitan letras de acceso, en ningún idioma |
| `herramientas/revisar_opciones.py` | Que cada opción se guarde, se cargue y la use alguien |
| `herramientas/revisar_traducciones.py` | Variables, atajos y letras de acceso en las traducciones |
| `herramientas/revisar_textos.py` | Que ningún texto nombre algo que ya no existe |
| `herramientas/revisar_motores.py` | Que cada motor de voz use los ajustes que declara, y solo esos |

En cada *pull request* y en cada cambio de `main`, GitHub Actions pasa la batería y
los siete revisores en Ubuntu con Python 3.12 y 3.13
([`.github/workflows/linux.yml`](.github/workflows/linux.yml)).

### Organización

```text
src/
  main.py            Arranque, con red de seguridad e instancia única
  version.py         Versión, autoría, direcciones de actualización y clave pública
  formatos/          Un módulo por formato: cada uno convierte su archivo en un Documento
  nucleo/            Lo que no es interfaz: documento, biblioteca, voz, braille,
                     DAISY, IA, configuración, actualizaciones...
  interfaz/          Ventana principal, lector, diálogos y ayudas de Control+F1
pruebas/             Batería de pytest y sus archivos de muestra
herramientas/        Revisores, traducción, empaquetado, firma y preparación de binarios
plugins_voz/         Adaptadores de los motores de voz y el guion que arma los paquetes
data/idiomas/        Traducciones (.po/.mo) y el manual
data/sonidos/        Sonidos del programa
dependencias/        Ruedas que no están en PyPI
VisorUniversal.bat   Menú para preparar, ejecutar y compilar en Windows
VisorUniversal.sh    Prepara el entorno y ejecuta el programa en Linux
flake.nix            Paquete y entorno de desarrollo para NixOS y Nix
.github/workflows/   Pruebas automáticas en Linux
```

[LEEME.md](LEEME.md) es el documento técnico: cómo está hecho cada formato, las
decisiones de diseño y **por qué**, y lo que se midió para tomarlas.
[CREAR_MOTOR_DE_VOZ.md](data/idiomas/es/docs/CREAR_MOTOR_DE_VOZ.md) explica paso a
paso cómo hacer un paquete de voz.

### Publicar una versión

1. Cambia `VERSION` en `src/version.py` y escribe su apartado `## <versión>` en
   `NOVEDADES.md` (de ahí salen las notas que ve quien actualiza).
2. Compila (opción 3) y prepara el paquete (opción 9): quedan en `build/` el ZIP
   y el `version.json` **firmado**.
3. Sube los dos archivos al servidor y crea una release de GitHub con la etiqueta
   `v<versión>` y esos mismos dos archivos adjuntos.

La firma usa una clave privada Ed25519 que **no está en el repositorio** (vive en
`herramientas/claves/`, ignorada por Git). Sin ella se puede compilar y probar,
pero no publicar paquetes que acepten las copias ya instaladas.

---

## Colaborar

Las colaboraciones son bienvenidas: informes de fallos, ideas, traducciones y
código.

- **Fallos e ideas**: abre una [incidencia](https://github.com/hxebolax/VisorUniversal/issues)
  contando qué hacías, qué esperabas y qué pasó, con la versión del programa y,
  si puedes, el registro (`Ayuda → Ver registro de la aplicación`).
- **Traducciones**: el editor accesible (opción T del menú) trabaja sobre
  `data/idiomas/<código>/LC_MESSAGES/visor.po`; también sirve Poedit.
- **Código**: haz un *fork*, crea una rama y abre una *pull request*. Antes de
  enviarla:
  - escribe en español, como el resto del proyecto, y explica en los
    comentarios **por qué**, no solo qué;
  - todo control nuevo lleva su etiqueta, su letra de acceso sin repetir y su
    explicación de `Control+F1` en `src/interfaz/ayuda_control.py`;
  - todo lo que tarde va en otro hilo, con progreso hablado y forma de pararlo;
  - lo que solo deba pasar en un sistema va tras `sys.platform`, de modo que en
    el otro todo siga exactamente igual;
  - pasa `pytest` y los revisores de `herramientas/`.

---

## Licencia y créditos

Copyright © 2026 Héctor J. Benítez Corredera.

El Visor Universal es software libre: puedes redistribuirlo y modificarlo según
los términos de la [Licencia Pública General de GNU, versión 3](LICENSE).

### Autores

| Quién | Qué ha hecho |
|---|---|
| **Héctor J. Benítez Corredera** ([@hxebolax](https://github.com/hxebolax)) | Autor y responsable del proyecto |
| **Jesús Pavón Abián** ([@jpavonabian](https://github.com/jpavonabian)) | Colaborador: llevó el Visor Universal a Linux (Orca, speech-dispatcher, Tesseract y Ollama del sistema, la grabación de los DAISY con libmpv, exportación a audio y a DAISY con eSpeak NG, «Abrir con» del gestor de archivos, paquete de Nix, guía de instalación y pruebas automáticas en Ubuntu) |

¡Gracias a todas las personas que informan de fallos, proponen ideas y
traducen!

### Componentes de terceros

Usa, entre otros, [wxPython](https://wxpython.org),
[lxml](https://lxml.de), [pypdfium2](https://github.com/pypdfium2-team/pypdfium2),
[pdfplumber](https://github.com/jsvine/pdfplumber),
[Tesseract](https://github.com/tesseract-ocr/tesseract),
[7-Zip](https://www.7-zip.org), [BASS](https://www.un4seen.com) (gratuito para
uso no comercial) y, en Linux, [mpv](https://mpv.io),
[speech-dispatcher](https://freebsoft.org/speechd) y
[eSpeak NG](https://github.com/espeak-ng/espeak-ng). Cada componente conserva su
propia licencia.

Si te resulta útil, puedes
[invitar al autor a un café](https://www.paypal.com/paypalme/hjbcdonaciones).

---

## In English

**Visor Universal** is a portable, screen-reader-first document reader for
Windows 10 and 11, with experimental Linux support. It opens EPUB, PDF
(including scanned PDFs, via OCR), Kindle without DRM, Word/Excel/PowerPoint
(modern and 97), LibreOffice, DAISY, HTML, CHM/HLP, DjVu, MusicXML, comics and
more, and makes all of them navigable with single-key commands like a web page
in NVDA, JAWS or Orca. It reads aloud, exports to Spanish braille (including
maths, chemistry and music), DAISY and MP3, and manages large libraries —
including whole calibre libraries — with full-text search across every book.

The interface is available in Spanish, English, French, Italian and Portuguese.
The source code, comments and documentation are in Spanish. Download the latest
version from the [releases page](https://github.com/hxebolax/VisorUniversal/releases/latest).
Licensed under the GPL v3.

Linux support is experimental: on NixOS or with Nix, run
`nix run github:hxebolax/VisorUniversal`; on Ubuntu 24.04, clone the repository
and run `./VisorUniversal.sh` (see the Spanish guide above for the system
packages). It works with Orca and uses speech-dispatcher, Tesseract, libmpv
(for recorded DAISY books), eSpeak NG (for audio and DAISY export) and Ollama
from the system. It can also appear in your file manager's «Open with» menu.

**Authors:** Héctor J. Benítez Corredera ([@hxebolax](https://github.com/hxebolax)),
author and maintainer, and Jesús Pavón Abián
([@jpavonabian](https://github.com/jpavonabian)), who ported Visor Universal to
Linux.
