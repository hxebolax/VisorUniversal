# -*- coding: utf-8 -*-
"""Grabar la voz a un archivo fuera de Windows.

``speech-dispatcher``, por donde lee el programa, solo sabe sonar: no tiene
forma de dejar lo que dice en un archivo.  Para grabar se usa **eSpeak NG**
directamente, que está en todas las distribuciones, y para el MP3, **lame** o
**ffmpeg**.

Ofrece a :mod:`nucleo.audio_libro` lo mismo que la parte de Windows: un
locutor, saber si hay compresor y pasar un WAV a MP3.
"""

from __future__ import annotations

import io
import shutil
import subprocess
import wave
from pathlib import Path

from .idioma import _
from .registro import obtener_registro
from .voz import parecido, sapi_desde_porcentaje
from .voz_speechd import codigo_de_idioma, idioma_del_sistema

log = obtener_registro(__name__)

#: Palabras por minuto de eSpeak a velocidad normal, y sus topes.
NORMAL, MINIMA, MAXIMA = 175, 80, 450

#: Calidad del MP3, en kilobits por segundo, como en Windows.
CALIDAD = 96


def _programa() -> str:
    return shutil.which("espeak-ng") or ""


def falta_el_programa() -> str:
    return _("Para grabar audio hace falta eSpeak NG. Instálalo con el gestor de "
             "paquetes de tu sistema (espeak-ng).")


def _listar() -> list[tuple[str, str]]:
    """``(nombre visible, código de idioma)`` de las voces de eSpeak."""
    programa = _programa()
    if not programa:
        return []
    try:
        salida = subprocess.run([programa, "--voices"], capture_output=True, text=True,
                                encoding="utf-8", errors="replace", timeout=20, check=True)
    except (OSError, subprocess.SubprocessError) as error:
        log.warning("No se han podido listar las voces de eSpeak: %s", error)
        return []
    voces = []
    for linea in salida.stdout.splitlines()[1:]:
        campos = linea.split()
        if len(campos) >= 4:
            voces.append(("%s (%s)" % (campos[3].replace("_", " "), campos[1]), campos[1]))
    return voces


def voces() -> list[str]:
    """Voces con las que se puede grabar."""
    return [nombre for nombre, _codigo in _listar()]


def voz_preferida(elegida: str, idioma: str = "") -> str:
    """La voz que proponer: la de lectura si es de eSpeak, o una de su idioma.

    :param elegida: La voz de lectura, «nombre (módulo)» de speech-dispatcher.
    """
    todas = _listar()
    if not todas:
        return ""
    base = elegida.rsplit(" (", 1)[0]
    for nombre, _codigo in todas:
        if base and nombre.rsplit(" (", 1)[0] == base.replace("_", " "):
            return nombre
    idioma = idioma or idioma_del_sistema()
    notas = [(parecido(codigo_de_idioma(codigo), idioma), -numero, nombre)
             for numero, (nombre, codigo) in enumerate(todas)]
    nota, _orden, nombre = max(notas)
    return nombre if nota else todas[0][0]


def _codigo_de(nombre: str) -> str:
    """El código que entiende eSpeak a partir del nombre visible."""
    for visible, codigo in _listar():
        if visible == nombre:
            return codigo
    return codigo_de_idioma(idioma_del_sistema()).lower() or "es"


class Locutor:
    """eSpeak escribiendo a un WAV, con la interfaz del locutor de Windows."""

    def __init__(self, voz: str = "", velocidad: int = 50, volumen: int = 100) -> None:
        self.nombre_voz = voz
        self.velocidad = velocidad
        self.volumen = volumen
        self._orden: list[str] = []
        self._salida = None
        self._destino = None

    def preparar(self) -> None:
        programa = _programa()
        if not programa:
            raise RuntimeError(falta_el_programa())
        # La misma escala que SAPI: el extremo es el triple o un tercio.
        paso = sapi_desde_porcentaje(self.velocidad)
        palabras = max(MINIMA, min(MAXIMA, round(NORMAL * 3 ** (paso / 10))))
        self._orden = [programa, "-v", _codigo_de(self.nombre_voz), "-s", str(palabras),
                       "-a", str(max(0, min(100, int(self.volumen)))),
                       "-b", "1", "--stdin", "--stdout"]

    def abrir(self, destino: Path) -> None:
        self.cerrar()
        self._destino = Path(destino)

    def decir(self, texto: str) -> None:
        """Escribe un trozo en el archivo abierto; vuelve cuando está escrito."""
        if not texto.strip() or self._destino is None:
            return
        hecho = subprocess.run(self._orden, input=texto.encode("utf-8"),
                               capture_output=True, timeout=600, check=True)
        with wave.open(io.BytesIO(hecho.stdout)) as entrada:
            if self._salida is None:
                self._salida = wave.open(str(self._destino), "wb")
                self._salida.setparams(entrada.getparams())
            # Escribiendo a la salida estándar eSpeak no puede saber el tamaño
            # y la cabecera dice una barbaridad: se lee hasta donde haya.
            self._salida.writeframes(entrada.readframes(len(hecho.stdout)))

    def cerrar(self) -> None:
        if self._destino is None:
            return
        if self._salida is None:
            # Nada que decir: un archivo vacío pero válido.
            self._salida = wave.open(str(self._destino), "wb")
            self._salida.setparams((1, 2, 22050, 0, "NONE", "not compressed"))
        self._salida.close()
        self._salida = None
        self._destino = None

    def soltar(self) -> None:
        self.cerrar()


def _compresor() -> list[str]:
    """La orden que comprime, sin los nombres de los archivos."""
    for nombre in ("lame", "ffmpeg"):
        ruta = shutil.which(nombre)
        if ruta:
            return [ruta]
    return []


def hay_codificador() -> bool:
    return bool(_compresor())


def _a_mp3(origen: Path, destino: Path) -> None:
    """Convierte un WAV en MP3 y borra el WAV."""
    programa = _compresor()[0]
    if Path(programa).name.startswith("lame"):
        orden = [programa, "--quiet", "-b", str(CALIDAD), str(origen), str(destino)]
    else:
        orden = [programa, "-y", "-loglevel", "error", "-i", str(origen),
                 "-b:a", "%dk" % CALIDAD, str(destino)]
    subprocess.run(orden, stdin=subprocess.DEVNULL, capture_output=True, check=True)
    try:
        Path(origen).unlink(missing_ok=True)
    except OSError:
        pass
