# -*- coding: utf-8 -*-
"""«Abrir con Visor Universal» en los gestores de archivos de Linux.

Todos (Nautilus, Dolphin, Thunar, Nemo, PCManFM) siguen el mismo estándar: un
archivo ``.desktop`` que dice qué tipos MIME abre el programa.  Se escribe en
la carpeta del usuario, sin permisos de administrador, y con él salen a la vez
el menú del botón derecho y el diálogo «Abrir con».

No se cambia el programa predeterminado de ningún tipo: eso lo elige cada uno
en su gestor.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path
from xml.sax.saxutils import escape

from .idioma import _
from .registro import obtener_registro

log = obtener_registro(__name__)

#: Se llama igual que la entrada que instala el paquete de Nix, y la tapa.
ARCHIVO = "visoruniversal.desktop"

#: Extensiones con tipo conocido.  Las demás llevan uno propio del programa.
TIPOS = {
    ".azw": "application/vnd.amazon.ebook", ".azw3": "application/vnd.amazon.mobi8-ebook",
    ".cb7": "application/x-cb7", ".cbr": "application/vnd.comicbook-rar",
    ".cbt": "application/x-cbt", ".cbz": "application/vnd.comicbook+zip",
    ".chm": "application/vnd.ms-htmlhelp", ".djv": "image/vnd.djvu",
    ".djvu": "image/vnd.djvu", ".doc": "application/msword",
    ".docm": "application/vnd.ms-word.document.macroenabled.12",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".dot": "application/msword-template", ".eml": "message/rfc822",
    ".epub": "application/epub+zip", ".fb2": "application/x-fictionbook+xml",
    ".fodp": "application/vnd.oasis.opendocument.presentation-flat-xml",
    ".fods": "application/vnd.oasis.opendocument.spreadsheet-flat-xml",
    ".fodt": "application/vnd.oasis.opendocument.text-flat-xml",
    ".hlp": "application/winhlp", ".htm": "text/html", ".html": "text/html",
    ".log": "text/x-log", ".markdown": "text/markdown", ".md": "text/markdown",
    ".mht": "application/x-mimearchive", ".mhtml": "application/x-mimearchive",
    ".mobi": "application/x-mobipocket-ebook",
    ".mxl": "application/vnd.recordare.musicxml",
    ".musicxml": "application/vnd.recordare.musicxml+xml",
    ".nfo": "text/x-nfo", ".odp": "application/vnd.oasis.opendocument.presentation",
    ".ods": "application/vnd.oasis.opendocument.spreadsheet",
    ".odt": "application/vnd.oasis.opendocument.text",
    ".otp": "application/vnd.oasis.opendocument.presentation-template",
    ".ots": "application/vnd.oasis.opendocument.spreadsheet-template",
    ".pdf": "application/pdf", ".pot": "application/vnd.ms-powerpoint",
    ".pps": "application/vnd.ms-powerpoint", ".ppt": "application/vnd.ms-powerpoint",
    ".ppsx": "application/vnd.openxmlformats-officedocument.presentationml.slideshow",
    ".pptm": "application/vnd.ms-powerpoint.presentation.macroenabled.12",
    ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    ".prc": "application/x-mobipocket-ebook", ".rtf": "application/rtf",
    ".text": "text/plain", ".txt": "text/plain", ".xhtml": "application/xhtml+xml",
    ".xls": "application/vnd.ms-excel",
    ".xlsm": "application/vnd.ms-excel.sheet.macroenabled.12",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".xlt": "application/vnd.ms-excel", ".xml": "application/xml",
}


def disponible() -> bool:
    return True


def _datos() -> Path:
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")


def _entrada() -> Path:
    return _datos() / "applications" / ARCHIVO


def _tipos_propios() -> Path:
    return _datos() / "mime" / "packages" / "visoruniversal.xml"


def tipo_de(extension: str) -> str:
    return TIPOS.get(extension) or "application/x-visoruniversal-" + extension.lstrip(".")


def ejecutable() -> str:
    """Con qué se lanza el programa desde fuera.

    Los lanzadores (``VisorUniversal.sh`` y el paquete de Nix) lo dicen en
    ``VISOR_LANZADOR``.  El de Nix se busca además en el ``PATH``: la ruta del
    perfil no cambia al actualizar y la del almacén, sí.
    """
    lanzador = os.environ.get("VISOR_LANZADOR", "")
    if lanzador:
        if lanzador.startswith("/nix/store/"):
            return shutil.which("visoruniversal") or lanzador
        return lanzador
    return str(Path(sys.argv[0]).resolve())


def _citar(texto: str) -> str:
    """Un argumento de la clave ``Exec``, como manda el estándar."""
    for caracter in ("\\", '"', "`", "$"):
        texto = texto.replace(caracter, "\\" + caracter)
    # La cadena del archivo vuelve a interpretar las barras.
    return '"%s"' % texto.replace("\\", "\\\\").replace("%", "%%")


def _orden() -> str:
    programa = ejecutable()
    if programa.endswith(".py"):
        return "%s %s %%f" % (_citar(sys.executable), _citar(programa))
    return "%s %%f" % _citar(programa)


def _actualizar_bases() -> None:
    """Avisa al escritorio.  Si faltan las herramientas, se enterará más tarde."""
    for orden in (["update-mime-database", str(_datos() / "mime")],
                  ["update-desktop-database", str(_datos() / "applications")]):
        if shutil.which(orden[0]) and Path(orden[1]).is_dir():
            try:
                subprocess.run(orden, capture_output=True, timeout=60, check=False)
            except (OSError, subprocess.SubprocessError) as error:
                log.debug("%s: %s", orden[0], error)


def _texto_de_la_entrada(tipos: list[str], extensiones: list[str]) -> str:
    return "\n".join([
        "[Desktop Entry]", "Type=Application", "Version=1.0", "Name=Visor Universal",
        "Comment=" + _("Lector de documentos accesible"), "Exec=" + _orden(),
        "Terminal=false", "Categories=Office;Viewer;Accessibility;",
        "MimeType=%s;" % ";".join(tipos),
        "X-VisorUniversal-Formatos=" + " ".join(extensiones), ""])


def aplicar(extensiones, menu: bool = True, abrir_con: bool = True) -> bool:
    """Deja asociadas exactamente esas extensiones.

    En Linux el menú del botón derecho y «Abrir con» son lo mismo: basta con
    que se pida uno de los dos.
    """
    deseadas = sorted({str(e).lower() for e in extensiones if str(e).startswith(".")})
    if not deseadas or not (menu or abrir_con):
        return quitar()
    try:
        propias = [e for e in deseadas if e not in TIPOS]
        ruta = _tipos_propios()
        if propias:
            ruta.parent.mkdir(parents=True, exist_ok=True)
            ruta.write_text(
                '<?xml version="1.0" encoding="UTF-8"?>\n'
                '<mime-info xmlns="http://www.freedesktop.org/standards/shared-mime-info">\n'
                + "".join(
                    '  <mime-type type="%s"><comment>Visor Universal (%s)</comment>'
                    '<glob pattern="*%s"/></mime-type>\n'
                    % (escape(tipo_de(e)), escape(e), escape(e)) for e in propias)
                + "</mime-info>\n", encoding="utf-8")
        else:
            ruta.unlink(missing_ok=True)
        entrada = _entrada()
        entrada.parent.mkdir(parents=True, exist_ok=True)
        entrada.write_text(_texto_de_la_entrada(
            sorted({tipo_de(e) for e in deseadas}), deseadas), encoding="utf-8")
    except OSError as error:
        log.warning("No se ha podido escribir la integración: %s", error)
        return False
    _actualizar_bases()
    log.info("Integración con el escritorio: %d formatos", len(deseadas))
    return True


def quitar() -> bool:
    try:
        _entrada().unlink(missing_ok=True)
        _tipos_propios().unlink(missing_ok=True)
    except OSError as error:
        log.warning("No se ha podido quitar la integración: %s", error)
        return False
    _actualizar_bases()
    return True


def revisar(extensiones, menu: bool = True, abrir_con: bool = True) -> bool:
    """La rehace si el programa ha cambiado de sitio o falta el archivo."""
    if not extensiones or not (menu or abrir_con):
        return False
    try:
        if "\nExec=%s\n" % _orden() in _entrada().read_text(encoding="utf-8"):
            return False
    except OSError:
        pass
    return aplicar(extensiones, menu, abrir_con)
