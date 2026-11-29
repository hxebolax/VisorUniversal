# -*- coding: utf-8 -*-
"""Paquetes ``.vupaq``: un documento con todo lo que se ha hecho en él.

Para qué
--------

Un libro en el que se ha trabajado es mucho más que el archivo: lleva por
dónde iba, los marcadores, las notas, los pasajes resaltados con sus
etiquetas, las descripciones de las doscientas imágenes que costó media tarde
hacer con inteligencia artificial, la pronunciación de los nombres de la saga
y las correcciones de estructura de un PDF.  Nada de eso viaja si se copia el
EPUB a otro equipo o al teléfono.

Un paquete lo junta todo en **un solo archivo** que se importa en otro Visor
Universal o en otra aplicación —la idea es que lo abra también Lector
Universal para Android— y deja el libro exactamente como estaba.

El formato
----------

Es un ZIP, como un EPUB, y se ha pensado para que cualquier programa pueda
leerlo sin conocer las tripas de este:

* ``mimetype`` va el primero y sin comprimir, con
  ``application/vnd.xebolax.vupaq+zip``: así se reconoce sin abrirlo.
* ``paquete.json`` es el manifiesto: qué documento lleva, quién lo hizo y qué
  partes trae.
* ``documento/`` lleva el archivo original **tal cual**, byte a byte (o la
  carpeta entera, en un libro DAISY).
* ``datos/*.json`` lleva cada cosa en su archivo: lectura, anotaciones,
  descripciones, pronunciación y correcciones.  Lo que una aplicación no
  entienda, lo ignora; lo que no venga, no se toca.

La especificación completa, para quien programe el otro lado, está en
``adjuntos/FORMATO_PAQUETE_VUPAQ.md``.

Cómo se sabe dónde va cada nota
-------------------------------

Es lo difícil.  Cada programa convierte el libro a texto a su manera, así que
«posición 12.345» no significa lo mismo en dos sitios.  Cada anotación lleva
por eso **varias formas de encontrarla**, de la más exacta a la más
aproximada —es lo que hace el estándar de anotaciones web del W3C con sus
selectores—:

1. La posición en el texto de este programa, que vale si el texto es el mismo
   (lo dice ``huella_texto``).
2. El archivo del libro donde está (el capítulo) y la posición dentro de él.
3. **El trozo de texto exacto**, con unas palabras de antes y de después.  Es
   lo que permite encontrarla en cualquier programa: se busca el trozo y, si
   aparece varias veces, se elige el que tiene el mismo contexto.
4. El porcentaje del libro, como último recurso.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import time
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

from .idioma import _
from .registro import obtener_registro

log = obtener_registro(__name__)

FORMATO = "vupaq"
VERSION = 1
EXTENSION = ".vupaq"
MIME = "application/vnd.xebolax.vupaq+zip"

#: Letras de contexto que se guardan antes y después de cada anotación.  Con
#: menos, una frase corriente («dijo que no») aparece cien veces en una novela
#: y no hay forma de saber cuál era; con más, cualquier diferencia de
#: conversión entre dos programas (un espacio, una comilla) rompe la búsqueda.
CONTEXTO = 48

#: Tope del trozo exacto que se guarda de un resaltado.  Un pasaje resaltado
#: de tres páginas no necesita ir entero para encontrarse.
MAXIMO_EXACTO = 600

#: Partes que puede traer un paquete, en el orden en que se ofrecen.
PARTES = ("documento", "lectura", "anotaciones", "descripciones", "pronunciacion",
          "correcciones")

ARCHIVOS = {
    "lectura": "datos/lectura.json",
    "anotaciones": "datos/anotaciones.json",
    "descripciones": "datos/descripciones.json",
    "pronunciacion": "datos/pronunciacion.json",
    "correcciones": "datos/correcciones.json",
}


class ErrorPaquete(Exception):
    """El paquete no se puede leer o no se puede crear.  Mensaje para el usuario."""


def nombres_de_partes() -> dict[str, str]:
    """Cómo se llama cada parte en las ventanas."""
    return {
        "documento": _("El documento original"),
        "lectura": _("Por dónde vas, el historial y el tiempo de lectura"),
        "anotaciones": _("Marcadores, notas y pasajes resaltados, con sus etiquetas"),
        "descripciones": _("Descripciones de las imágenes"),
        "pronunciacion": _("Reglas de pronunciación de este libro"),
        "correcciones": _("Correcciones de estructura (títulos, descripciones)"),
    }


# ---------------------------------------------------------------------------
# Huellas y anclas
# ---------------------------------------------------------------------------

def sha256_de_archivo(ruta: Path) -> str:
    """Resumen SHA-256 de un archivo, leyéndolo por trozos."""
    cuenta = hashlib.sha256()
    with open(ruta, "rb") as archivo:
        for trozo in iter(lambda: archivo.read(1024 * 1024), b""):
            cuenta.update(trozo)
    return cuenta.hexdigest()


def huella_de_texto(texto: str) -> str:
    """Resumen del texto convertido: dice si dos programas ven el mismo texto."""
    return hashlib.sha256((texto or "").encode("utf-8", "surrogatepass")).hexdigest()


def _seccion_de(documento, posicion: int):
    """El capítulo (archivo del libro) que contiene una posición."""
    for indice, seccion in enumerate(getattr(documento, "secciones", None) or []):
        if seccion.inicio <= posicion < max(seccion.fin, seccion.inicio + 1):
            return indice, seccion
    return -1, None


def ancla(documento, inicio: int, fin: int | None = None) -> dict:
    """Todas las formas de volver a encontrar un tramo del texto.

    :param inicio: Primera posición, en el texto de este programa.
    :param fin: Posición siguiente a la última; igual que ``inicio`` para un
                punto (un marcador sin selección).
    """
    texto = documento.texto
    total = max(len(texto), 1)
    inicio = max(0, min(int(inicio), len(texto)))
    fin = inicio if fin is None else max(inicio, min(int(fin), len(texto)))
    salida = {
        "porcentaje": round(inicio * 100.0 / total, 4),
        "visor": {"inicio": inicio, "fin": fin},
        "cita": {
            "exacto": texto[inicio:min(fin, inicio + MAXIMO_EXACTO)],
            "antes": texto[max(0, inicio - CONTEXTO):inicio],
            "despues": texto[fin:fin + CONTEXTO],
        },
    }
    indice, seccion = _seccion_de(documento, inicio)
    if seccion is not None:
        salida["seccion"] = {"ruta": seccion.ruta, "indice": indice,
                             "desplazamiento": inicio - seccion.inicio,
                             "titulo": seccion.titulo}
    return salida


def _flexible(trozo: str) -> str:
    """Expresión que encuentra el trozo aunque cambien los espacios y saltos."""
    palabras = (trozo or "").split()
    return r"\s+".join(re.escape(palabra) for palabra in palabras)


def _coincidencias(texto: str, buscado: str, desde: int = 0, hasta: int | None = None,
                   tope: int = 500) -> list[tuple[int, int]]:
    """Dónde aparece el trozo: primero tal cual y, si no, con espacios flexibles."""
    hasta = len(texto) if hasta is None else hasta
    salida: list[tuple[int, int]] = []
    sitio = texto.find(buscado, desde, hasta)
    while sitio >= 0 and len(salida) < tope:
        salida.append((sitio, sitio + len(buscado)))
        sitio = texto.find(buscado, sitio + 1, hasta)
    if salida:
        return salida
    patron = _flexible(buscado)
    if not patron:
        return []
    for encaje in re.finditer(patron, texto[desde:hasta]):
        salida.append((desde + encaje.start(), desde + encaje.end()))
        if len(salida) >= tope:
            break
    return salida


def _parecido_final(uno: str, otro: str) -> int:
    """Cuántas letras coinciden empezando por el final (contexto de antes)."""
    uno, otro = " ".join(uno.split()), " ".join(otro.split())
    cuenta = 0
    while cuenta < min(len(uno), len(otro)) and uno[-1 - cuenta] == otro[-1 - cuenta]:
        cuenta += 1
    return cuenta


def _parecido_inicial(uno: str, otro: str) -> int:
    """Cuántas letras coinciden empezando por el principio (contexto de después)."""
    uno, otro = " ".join(uno.split()), " ".join(otro.split())
    cuenta = 0
    while cuenta < min(len(uno), len(otro)) and uno[cuenta] == otro[cuenta]:
        cuenta += 1
    return cuenta


def reanclar(documento, datos: dict, misma_huella: bool = False) -> tuple[int, int, str]:
    """Encuentra en este documento el tramo que describe un ancla.

    :param misma_huella: Si el texto es exactamente el del programa que hizo
                         el paquete; entonces la posición guardada vale tal cual.
    :return: ``(inicio, fin, como)``, donde ``como`` dice qué forma de
             encontrarla ha funcionado (``"posicion"``, ``"texto"``,
             ``"contexto"`` o ``"porcentaje"``), para el resumen.
    """
    texto = documento.texto
    total = len(texto)
    visor = datos.get("visor") or {}
    if misma_huella and isinstance(visor.get("inicio"), int):
        inicio = max(0, min(int(visor["inicio"]), total))
        fin = max(inicio, min(int(visor.get("fin", inicio)), total))
        return inicio, fin, "posicion"

    cita = datos.get("cita") or {}
    exacto = str(cita.get("exacto") or "")
    antes = str(cita.get("antes") or "")
    despues = str(cita.get("despues") or "")
    porcentaje = float(datos.get("porcentaje") or 0.0)
    cerca = int(total * max(0.0, min(100.0, porcentaje)) / 100.0)

    # Dónde buscar primero: el mismo capítulo, si este documento lo tiene.
    tramos = []
    seccion = datos.get("seccion") or {}
    if seccion.get("ruta"):
        for propia in getattr(documento, "secciones", None) or []:
            if propia.ruta == seccion["ruta"]:
                tramos.append((propia.inicio, propia.fin))
                break
    tramos.append((0, total))

    def elegir(candidatos):
        return max(candidatos, key=lambda tramo: (
            _parecido_final(texto[max(0, tramo[0] - CONTEXTO * 2):tramo[0]], antes)
            + _parecido_inicial(texto[tramo[1]:tramo[1] + CONTEXTO * 2], despues),
            -abs(tramo[0] - cerca)))

    if exacto.strip():
        for desde, hasta in tramos:
            candidatos = _coincidencias(texto, exacto, desde, hasta)
            if candidatos:
                inicio, fin = elegir(candidatos)
                return inicio, fin, "texto"
    # Un marcador sin selección se encuentra por lo que lo rodea.
    for alrededor, desplazamiento in ((antes + despues, len(antes)),
                                      (despues, 0), (antes, len(antes))):
        if len(alrededor.strip()) < 12:
            continue
        for desde, hasta in tramos:
            candidatos = _coincidencias(texto, alrededor, desde, hasta)
            if candidatos:
                inicio, fin = elegir([(c[0], c[0]) for c in candidatos])
                # Con espacios flexibles la longitud real puede variar un poco;
                # se recoloca buscando el final del contexto de antes.
                punto = min(inicio + desplazamiento, total)
                if alrededor is not despues and antes.strip():
                    resto = _coincidencias(texto, antes, max(0, inicio - 4),
                                           min(total, inicio + len(antes) + 64), tope=1)
                    if resto:
                        punto = resto[0][1]
                # Si lo que venía detrás empezaba con letra, el punto va en la
                # letra y no en el espacio que este programa ponga delante.
                if despues[:1] and not despues[:1].isspace():
                    while punto < total and texto[punto].isspace():
                        punto += 1
                return punto, punto, "contexto"
    punto = documento.posicion_de_porcentaje(porcentaje) if total else 0
    return punto, punto, "porcentaje"


# ---------------------------------------------------------------------------
# Exportar
# ---------------------------------------------------------------------------

@dataclass
class Resumen:
    """Lo que se ha metido o sacado de un paquete, para contárselo al usuario."""

    documento: str = ""
    marcadores: int = 0
    notas: int = 0
    resaltados: int = 0
    descripciones: int = 0
    reglas: int = 0
    correcciones: int = 0
    aproximadas: int = 0
    perdidas: list[str] = field(default_factory=list)

    def frase(self) -> str:
        partes = []
        if self.marcadores:
            partes.append(_("%d marcadores") % self.marcadores)
        if self.notas:
            partes.append(_("%d notas") % self.notas)
        if self.resaltados:
            partes.append(_("%d pasajes resaltados") % self.resaltados)
        if self.descripciones:
            partes.append(_("%d descripciones de imágenes") % self.descripciones)
        if self.reglas:
            partes.append(_("%d reglas de pronunciación") % self.reglas)
        if self.correcciones:
            partes.append(_("%d correcciones de estructura") % self.correcciones)
        texto = ", ".join(partes) if partes else _("ningún dato propio")
        if self.aproximadas:
            texto += ". " + _("%d anotaciones no estaban en el mismo sitio exacto y se han "
                              "colocado por su texto o por el porcentaje") % self.aproximadas
        return texto


def _escribir_json(archivo: zipfile.ZipFile, nombre: str, contenido) -> None:
    archivo.writestr(nombre, json.dumps(contenido, ensure_ascii=False, indent=1),
                     compress_type=zipfile.ZIP_DEFLATED)


def _ficha_de(documento) -> dict:
    meta = documento.metadatos
    return {clave: valor for clave, valor in (
        ("titulo", meta.titulo), ("autor", meta.autor), ("idioma", meta.idioma),
        ("editorial", meta.editorial), ("fecha", meta.fecha),
        ("identificador", meta.identificador), ("descripcion", meta.descripcion)) if valor}


def _tipo_de(ruta: Path) -> str:
    return ruta.suffix.lower().lstrip(".") or ("carpeta" if ruta.is_dir() else "")


def exportar(destino, ruta_documento, documento, configuracion, partes=PARTES,
             version_programa: str = "", progreso=None) -> Resumen:
    """Crea el paquete.

    :param destino: Archivo ``.vupaq`` que se escribe.
    :param ruta_documento: Archivo (o carpeta DAISY) original.
    :param documento: El documento ya analizado: de él salen las anclas.
    :param configuracion: Las preferencias, donde están los datos del libro.
    :param partes: Qué partes se meten (ver :data:`PARTES`).
    :param progreso: ``(mensaje)`` para ir contando.
    :raises ErrorPaquete: Si no se puede escribir.
    """
    from . import descripciones as modulo_descripciones

    origen = Path(ruta_documento)
    destino = Path(destino)
    partes = set(partes)
    datos = configuracion.datos_de(str(origen))
    resumen = Resumen(documento=origen.name)
    avisar = progreso or (lambda _mensaje: None)

    manifiesto = {
        "formato": FORMATO,
        "version": VERSION,
        "creado_por": {"aplicacion": "Visor Universal", "version": version_programa,
                       "plataforma": "windows"},
        "fecha": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "documento": {
            "nombre": origen.name,
            "tipo": _tipo_de(origen),
            "carpeta": origen.is_dir(),
            "titulo": documento.metadatos.titulo or datos.titulo or origen.stem,
            "autor": documento.metadatos.autor or datos.autor,
            "idioma": documento.metadatos.idioma,
        },
        "texto": {"caracteres": len(documento.texto),
                  "huella_texto": huella_de_texto(documento.texto)},
        "ficha": _ficha_de(documento),
        "partes": {},
    }
    if datos.coleccion:
        manifiesto["ficha"]["coleccion"] = datos.coleccion

    temporal = destino.with_name(destino.name + ".parte")
    try:
        with zipfile.ZipFile(temporal, "w") as archivo:
            # Como en el EPUB: primero y sin comprimir, para reconocerlo leyendo
            # los primeros bytes.
            archivo.writestr("mimetype", MIME, compress_type=zipfile.ZIP_STORED)

            if "documento" in partes:
                avisar(_("Copiando el documento..."))
                if origen.is_dir():
                    for carpeta, _subcarpetas, nombres in os.walk(origen):
                        for nombre in sorted(nombres):
                            ruta = Path(carpeta) / nombre
                            interno = "documento/%s/%s" % (
                                origen.name, ruta.relative_to(origen).as_posix())
                            archivo.write(ruta, interno, compress_type=zipfile.ZIP_DEFLATED)
                    manifiesto["documento"]["archivo"] = "documento/%s/" % origen.name
                else:
                    archivo.write(origen, "documento/" + origen.name,
                                  compress_type=zipfile.ZIP_DEFLATED)
                    manifiesto["documento"]["archivo"] = "documento/" + origen.name
                    manifiesto["documento"]["tamano"] = origen.stat().st_size
                    manifiesto["documento"]["sha256"] = sha256_de_archivo(origen)
                manifiesto["partes"]["documento"] = manifiesto["documento"]["archivo"]
            elif origen.is_file():
                # Sin el documento se apuntan igual su tamaño y su huella: es
                # lo que deja al otro lado comprobar que tiene el mismo libro.
                manifiesto["documento"]["tamano"] = origen.stat().st_size
                manifiesto["documento"]["sha256"] = sha256_de_archivo(origen)

            if "lectura" in partes:
                historial = [ancla(documento, posicion) for posicion in datos.historial[-50:]]
                _escribir_json(archivo, ARCHIVOS["lectura"], {
                    "posicion": ancla(documento, datos.posicion),
                    "progreso": round(datos.posicion * 100.0 / max(len(documento.texto), 1), 2),
                    "historial": historial,
                    "indice_historial": datos.indice_historial,
                    "lectura": datos.lectura,
                    "actualizado": datos.actualizado,
                })
                manifiesto["partes"]["lectura"] = ARCHIVOS["lectura"]

            if "anotaciones" in partes:
                lista = []
                for marcador in datos.marcadores:
                    if marcador.es_resaltado:
                        tipo = "resaltado"
                        resumen.resaltados += 1
                    elif marcador.es_nota:
                        tipo = "nota"
                        resumen.notas += 1
                    else:
                        tipo = "marcador"
                        resumen.marcadores += 1
                    lista.append({
                        "tipo": tipo,
                        "nota": marcador.nota,
                        "fragmento": marcador.fragmento,
                        "etiquetas": list(marcador.etiquetas),
                        "ancla": ancla(documento, marcador.inicio, marcador.fin),
                    })
                _escribir_json(archivo, ARCHIVOS["anotaciones"], {"anotaciones": lista})
                manifiesto["partes"]["anotaciones"] = ARCHIVOS["anotaciones"]

            if "descripciones" in partes:
                avisar(_("Juntando las descripciones de las imágenes..."))
                imagenes = _descripciones_para_exportar(
                    modulo_descripciones.Coleccion(str(origen)), documento, origen)
                resumen.descripciones = len(imagenes)
                _escribir_json(archivo, ARCHIVOS["descripciones"], {"imagenes": imagenes})
                manifiesto["partes"]["descripciones"] = ARCHIVOS["descripciones"]

            if "pronunciacion" in partes:
                reglas = [regla for regla in (datos.pronunciacion or []) if isinstance(regla, dict)]
                resumen.reglas = len(reglas)
                _escribir_json(archivo, ARCHIVOS["pronunciacion"], {"reglas": reglas})
                manifiesto["partes"]["pronunciacion"] = ARCHIVOS["pronunciacion"]

            if "correcciones" in partes and origen.is_file():
                contenido = _correcciones_de(origen, documento)
                if contenido:
                    resumen.correcciones = (len(contenido.get("elementos") or {})
                                            + len(contenido.get("descripciones") or {}))
                    _escribir_json(archivo, ARCHIVOS["correcciones"], contenido)
                    manifiesto["partes"]["correcciones"] = ARCHIVOS["correcciones"]

            archivo.writestr("LEEME.txt", _leeme(manifiesto),
                             compress_type=zipfile.ZIP_DEFLATED)
            _escribir_json(archivo, "paquete.json", manifiesto)
        os.replace(temporal, destino)
    except OSError as error:
        try:
            temporal.unlink(missing_ok=True)
        except OSError:
            pass
        raise ErrorPaquete(_("No se ha podido crear el paquete: %s") % error) from error
    log.info("Paquete creado: %s (%s)", destino, resumen.frase())
    return resumen


def _descripciones_para_exportar(coleccion, documento, origen: Path) -> list[dict]:
    """Las descripciones con lo que hace falta para reconocer su imagen fuera."""
    from formatos import base as formatos_base
    from .marcas import TipoMarca

    primera_aparicion: dict[str, int] = {}
    for marca in documento.marcas.grupo(TipoMarca.IMAGEN):
        if marca.referencia and marca.referencia not in primera_aparicion:
            primera_aparicion[marca.referencia] = marca.posicion
    salida = []
    for referencia, descripcion in sorted(coleccion._descripciones.items()):
        entrada = {"referencia": referencia, "descripcion": descripcion.como_dict()}
        try:
            datos = formatos_base.extraer_recurso(origen, referencia) if origen.is_file() else None
        except Exception:
            datos = None
        if datos:
            entrada["sha256"] = hashlib.sha256(datos).hexdigest()
            entrada["tamano"] = len(datos)
        if referencia in primera_aparicion:
            entrada["ancla"] = ancla(documento, primera_aparicion[referencia])
        salida.append(entrada)
    return salida


def _correcciones_de(origen: Path, documento) -> dict:
    """El contenido del archivo de correcciones del documento, si tiene."""
    from . import correcciones as modulo

    huella = getattr(documento.metadatos, "huella", "") or ""
    if not huella:
        return {}
    destino = modulo.ruta_de(huella)
    if not destino.is_file():
        return {}
    try:
        contenido = json.loads(destino.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if isinstance(contenido, dict):
        contenido["huella"] = huella
        return contenido
    return {}


def _leeme(manifiesto: dict) -> str:
    """Texto para quien abra el paquete con un descompresor."""
    documento = manifiesto["documento"]
    return _(
        "Paquete del Visor Universal\n"
        "===========================\n\n"
        "Este archivo junta un documento con todo lo que se ha hecho en él: por dónde\n"
        "se iba, los marcadores, las notas, los pasajes resaltados, las descripciones de\n"
        "las imágenes y la pronunciación.\n\n"
        "Documento: %(titulo)s (%(nombre)s)\n"
        "Creado: %(fecha)s\n\n"
        "Para usarlo, ábrelo con el Visor Universal (Archivo, Importar un paquete) o con\n"
        "otra aplicación que entienda los paquetes .vupaq. El documento original está\n"
        "tal cual en la carpeta «documento»; los datos, en «datos», en JSON.\n") % {
        "titulo": documento.get("titulo", ""), "nombre": documento.get("nombre", ""),
        "fecha": manifiesto.get("fecha", "")}


# ---------------------------------------------------------------------------
# Leer e importar
# ---------------------------------------------------------------------------

def leer_manifiesto(ruta) -> dict:
    """Abre el paquete y devuelve su manifiesto, comprobando que lo es.

    :raises ErrorPaquete: Si no es un paquete o es de una versión más nueva.
    """
    try:
        with zipfile.ZipFile(ruta) as archivo:
            manifiesto = json.loads(archivo.read("paquete.json").decode("utf-8"))
    except KeyError:
        raise ErrorPaquete(_("El archivo no es un paquete del Visor Universal: le falta "
                             "«paquete.json»."))
    except (OSError, zipfile.BadZipFile, ValueError) as error:
        raise ErrorPaquete(_("El paquete está dañado o no se puede leer: %s") % error)
    if not isinstance(manifiesto, dict) or manifiesto.get("formato") != FORMATO:
        raise ErrorPaquete(_("El archivo no es un paquete del Visor Universal."))
    if int(manifiesto.get("version", 0) or 0) > VERSION:
        raise ErrorPaquete(_("El paquete es de una versión más nueva del formato (%s). "
                             "Actualiza el programa para poder abrirlo.")
                           % manifiesto.get("version"))
    return manifiesto


def _seguro(nombre: str) -> str:
    """Un nombre de archivo sin nada que lo saque de su carpeta."""
    nombre = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", os.path.basename(nombre or "")).strip(". ")
    return nombre or "documento"


def extraer_documento(ruta_paquete, carpeta, manifiesto: dict) -> Path:
    """Saca el documento del paquete a una carpeta y devuelve dónde ha quedado.

    Si ya hay un archivo con ese nombre **y es el mismo** (misma huella), se
    reutiliza; si es otro, se guarda con un número detrás en vez de pisarlo.
    """
    carpeta = Path(carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)
    datos_doc = manifiesto.get("documento") or {}
    interno = str(datos_doc.get("archivo") or "")
    if not interno:
        raise ErrorPaquete(_("Este paquete no trae el documento, solo sus datos. Abre "
                             "primero el documento y vuelve a importar el paquete."))
    nombre = _seguro(datos_doc.get("nombre") or interno.rstrip("/").rsplit("/", 1)[-1])
    with zipfile.ZipFile(ruta_paquete) as archivo:
        if datos_doc.get("carpeta") or interno.endswith("/"):
            destino = _libre(carpeta / nombre, None)
            raiz = os.path.realpath(destino)
            for ficha in archivo.infolist():
                if not ficha.filename.startswith(interno) or ficha.is_dir():
                    continue
                relativo = ficha.filename[len(interno):]
                salida = os.path.realpath(os.path.join(destino, relativo))
                if not salida.startswith(raiz + os.sep):
                    continue          # un nombre con «..» no sale de la carpeta
                os.makedirs(os.path.dirname(salida), exist_ok=True)
                with archivo.open(ficha) as entrada, open(salida, "wb") as escrito:
                    shutil.copyfileobj(entrada, escrito)
            return destino
        huella = str(datos_doc.get("sha256") or "")
        destino = _libre(carpeta / nombre, huella)
        if destino.is_file():
            return destino            # el mismo archivo, ya estaba
        temporal = destino.with_name(destino.name + ".parte")
        with archivo.open(interno) as entrada, open(temporal, "wb") as escrito:
            shutil.copyfileobj(entrada, escrito)
        if huella and sha256_de_archivo(temporal) != huella:
            temporal.unlink(missing_ok=True)
            raise ErrorPaquete(_("El documento del paquete está dañado: no coincide con su "
                                 "huella."))
        os.replace(temporal, destino)
        return destino


def _libre(destino: Path, huella: str | None) -> Path:
    """El nombre donde guardar sin pisar otro archivo distinto."""
    if not destino.exists():
        return destino
    if huella and destino.is_file() and sha256_de_archivo(destino) == huella:
        return destino
    for numero in range(2, 1000):
        candidato = destino.with_name("%s (%d)%s" % (destino.stem, numero, destino.suffix))
        if not candidato.exists():
            return candidato
        if huella and candidato.is_file() and sha256_de_archivo(candidato) == huella:
            return candidato
    raise ErrorPaquete(_("No hay sitio para guardar el documento en %s") % destino.parent)


def _leer_parte(archivo: zipfile.ZipFile, manifiesto: dict, parte: str):
    nombre = (manifiesto.get("partes") or {}).get(parte) or ARCHIVOS.get(parte)
    if not nombre:
        return None
    try:
        return json.loads(archivo.read(nombre).decode("utf-8"))
    except (KeyError, ValueError):
        return None


def aplicar(ruta_paquete, ruta_documento, documento, configuracion, partes=PARTES,
            reemplazar_posicion: bool = True) -> Resumen:
    """Vuelca los datos del paquete en el documento ya extraído y analizado.

    Las reglas de mezcla son las de la sincronización entre equipos (ver
    :mod:`nucleo.sincronizacion`): **nada se pierde**.  Los marcadores se
    suman y los repetidos se quitan; una descripción de imagen solo se
    sustituye si la del paquete es más reciente; las reglas de pronunciación
    se juntan.

    :param documento: El documento analizado **con este programa**: es donde
                      se buscan las anclas.
    :param reemplazar_posicion: Si se lleva el cursor a donde iba el paquete.
    """
    from . import descripciones as modulo_descripciones
    from .configuracion import Marcador

    manifiesto = leer_manifiesto(ruta_paquete)
    partes = set(partes)
    origen = Path(ruta_documento)
    datos = configuracion.datos_de(str(origen))
    resumen = Resumen(documento=origen.name)
    misma = (manifiesto.get("texto") or {}).get("huella_texto") == huella_de_texto(
        documento.texto)

    with zipfile.ZipFile(ruta_paquete) as archivo:
        if "lectura" in partes:
            lectura = _leer_parte(archivo, manifiesto, "lectura") or {}
            if lectura.get("posicion") and reemplazar_posicion:
                datos.posicion = reanclar(documento, lectura["posicion"], misma)[0]
            if isinstance(lectura.get("historial"), list):
                datos.historial = [reanclar(documento, punto, misma)[0]
                                   for punto in lectura["historial"] if isinstance(punto, dict)]
                datos.indice_historial = min(int(lectura.get("indice_historial") or 0),
                                             max(len(datos.historial) - 1, 0))
            if isinstance(lectura.get("lectura"), dict) and not datos.lectura:
                datos.lectura = dict(lectura["lectura"])

        if "anotaciones" in partes:
            contenido = _leer_parte(archivo, manifiesto, "anotaciones") or {}
            existentes = {(m.inicio, m.fin, m.nota) for m in datos.marcadores}
            for entrada in contenido.get("anotaciones") or []:
                if not isinstance(entrada, dict) or not isinstance(entrada.get("ancla"), dict):
                    continue
                inicio, fin, como = reanclar(documento, entrada["ancla"], misma)
                if como in ("contexto", "porcentaje") and entrada.get("tipo") == "resaltado":
                    fin = max(fin, inicio)
                if como == "porcentaje" or (como == "contexto" and entrada.get("tipo") == "resaltado"):
                    resumen.aproximadas += 1
                tipo = str(entrada.get("tipo") or "marcador")
                marcador = Marcador(
                    inicio=inicio, fin=fin, nota=str(entrada.get("nota") or ""),
                    fragmento=str(entrada.get("fragmento") or documento.texto[inicio:fin][:200]),
                    resaltado=tipo == "resaltado",
                    etiquetas=[str(e) for e in entrada.get("etiquetas") or []])
                if (marcador.inicio, marcador.fin, marcador.nota) in existentes:
                    continue
                existentes.add((marcador.inicio, marcador.fin, marcador.nota))
                datos.marcadores.append(marcador)
                if tipo == "resaltado":
                    resumen.resaltados += 1
                elif marcador.es_nota:
                    resumen.notas += 1
                else:
                    resumen.marcadores += 1
            datos.marcadores.sort(key=lambda m: (m.inicio, m.fin))

        if "pronunciacion" in partes:
            contenido = _leer_parte(archivo, manifiesto, "pronunciacion") or {}
            actuales = list(datos.pronunciacion or [])
            vistas = {(str(r.get("buscar")), str(r.get("decir"))) for r in actuales
                      if isinstance(r, dict)}
            for regla in contenido.get("reglas") or []:
                if not isinstance(regla, dict) or not str(regla.get("buscar") or "").strip():
                    continue
                clave = (str(regla.get("buscar")), str(regla.get("decir")))
                if clave in vistas:
                    continue
                vistas.add(clave)
                actuales.append({"buscar": str(regla.get("buscar", "")),
                                 "decir": str(regla.get("decir", "")),
                                 "palabra": bool(regla.get("palabra", True)),
                                 "mayusculas": bool(regla.get("mayusculas", False))})
                resumen.reglas += 1
            datos.pronunciacion = actuales

        if "descripciones" in partes:
            contenido = _leer_parte(archivo, manifiesto, "descripciones") or {}
            coleccion = modulo_descripciones.Coleccion(str(origen))
            for entrada in contenido.get("imagenes") or []:
                if not isinstance(entrada, dict) or not entrada.get("referencia"):
                    continue
                nueva = modulo_descripciones.Descripcion.desde_dict(
                    entrada.get("descripcion") or {})
                if not nueva.texto.strip():
                    continue
                vieja = coleccion.obtener(entrada["referencia"])
                if vieja is not None and (vieja.fecha or "") >= (nueva.fecha or ""):
                    continue
                coleccion.guardar(str(entrada["referencia"]), nueva)
                resumen.descripciones += 1

        if "correcciones" in partes:
            contenido = _leer_parte(archivo, manifiesto, "correcciones")
            if isinstance(contenido, dict) and contenido.get("huella"):
                from . import correcciones as modulo

                destino = modulo.ruta_de(str(contenido["huella"]))
                if not destino.is_file():
                    contenido = dict(contenido)
                    contenido.pop("huella", None)
                    destino.write_text(json.dumps(contenido, ensure_ascii=False, indent=1),
                                       encoding="utf-8")
                    resumen.correcciones = (len(contenido.get("elementos") or {})
                                            + len(contenido.get("descripciones") or {}))

    ficha = manifiesto.get("ficha") or {}
    if ficha.get("coleccion") and not datos.coleccion:
        datos.coleccion = str(ficha["coleccion"])
    datos.titulo = datos.titulo or str(ficha.get("titulo") or "")
    datos.autor = datos.autor or str(ficha.get("autor") or "")
    datos.total = len(documento.texto)
    datos.actualizado = time.time()
    configuracion.guardar()
    log.info("Paquete importado en %s: %s", origen, resumen.frase())
    return resumen
