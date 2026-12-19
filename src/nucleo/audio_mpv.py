# -*- coding: utf-8 -*-
"""Reproducción de audio fuera de Windows, con **libmpv**.

Ofrece lo mismo que la parte de :mod:`nucleo.audio` que va sobre BASS, que solo
existe para Windows: saltar a un segundo exacto, saber por dónde va y cambiar
la velocidad sin que suba el tono de la voz.  libmpv es libre, está en todas
las distribuciones y abre cualquier formato que traiga un libro.

``libmpv`` trabaja en sus propios hilos: cargar y saltar son órdenes que se
cumplen después.  Aquí se espera a que lo haga, porque quien llama lee la
posición a continuación y con la de antes daría la frase por terminada.
"""

from __future__ import annotations

import ctypes
import ctypes.util
import locale
import os
import time
from pathlib import Path

from nucleo.idioma import _
from nucleo.registro import obtener_registro

log = obtener_registro(__name__)

#: La misma escala que :mod:`nucleo.audio`, que es quien importa este módulo y
#: por eso no se le puede pedir aquí.
VELOCIDAD_NORMAL = 100
VELOCIDAD_MINIMA = 50
VELOCIDAD_MAXIMA = 300

#: Ajustes con los que se crea cada reproductor.
OPCIONES = {
    "config": "no", "terminal": "no", "load-scripts": "no", "ytdl": "no",
    "vid": "no", "audio-display": "no", "input-default-bindings": "no",
    "idle": "yes", "keep-open": "yes", "pause": "yes", "hr-seek": "yes",
    # Sin descodificar un poco antes, en un MP3 el primer cuarto de segundo
    # tras saltar sale mudo y se come la primera sílaba de la frase.
    "hr-seek-demuxer-offset": "0.5",
    "audio-client-name": "Visor Universal",
}

#: Cuánto se espera, como mucho, a que libmpv cumpla una orden.
ESPERA = 5.0

# Identificadores de suceso de libmpv.
_FIN_DE_ARCHIVO = 7
_LISTO_PARA_SONAR = 21


class _Suceso(ctypes.Structure):
    _fields_ = [("event_id", ctypes.c_int), ("error", ctypes.c_int),
                ("reply_userdata", ctypes.c_uint64), ("data", ctypes.c_void_p)]


_biblioteca = None


def _cargar():
    """Carga libmpv una vez.  Lanza ``OSError`` si no está."""
    global _biblioteca
    if _biblioteca is not None:
        return _biblioteca
    nombres = [os.environ.get("VISOR_LIBMPV"), "libmpv.so.2", "libmpv.so.1",
               "libmpv.dylib", ctypes.util.find_library("mpv")]
    for nombre in filter(None, nombres):
        try:
            mpv = ctypes.CDLL(nombre)
            break
        except OSError:
            continue
    else:
        raise OSError("libmpv")
    mpv.mpv_create.restype = ctypes.c_void_p
    mpv.mpv_initialize.argtypes = [ctypes.c_void_p]
    mpv.mpv_terminate_destroy.argtypes = [ctypes.c_void_p]
    mpv.mpv_set_option_string.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_char_p]
    mpv.mpv_set_property_string.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_char_p]
    mpv.mpv_get_property_string.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
    mpv.mpv_get_property_string.restype = ctypes.c_void_p
    mpv.mpv_free.argtypes = [ctypes.c_void_p]
    mpv.mpv_command.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_char_p)]
    mpv.mpv_wait_event.argtypes = [ctypes.c_void_p, ctypes.c_double]
    mpv.mpv_wait_event.restype = ctypes.POINTER(_Suceso)
    _biblioteca = mpv
    return mpv


def disponible() -> bool:
    """Indica si se puede reproducir audio en este equipo."""
    try:
        _cargar()
    except OSError:
        return False
    return True


def motivo_no_disponible() -> str:
    """Explica qué falta para poder reproducir, o cadena vacía si no falta nada."""
    if disponible():
        return ""
    return _("Para escuchar la grabación de un libro DAISY hace falta la biblioteca "
             "libmpv. Instálala con el gestor de paquetes de tu sistema (en Ubuntu, "
             "libmpv2).")


def iniciar() -> bool:
    """No hay nada que arrancar: cada reproductor abre lo suyo."""
    return disponible()


def terminar() -> None:
    """Tampoco hay nada común que soltar al salir."""


class Altavoz:
    """La misma interfaz que el reproductor de Windows, sobre libmpv."""

    def __init__(self) -> None:
        self._mpv = None
        self._archivo = ""
        self._velocidad = VELOCIDAD_NORMAL
        self._volumen = 100

    # -- trato con la biblioteca ----------------------------------------------

    def _orden(self, *palabras) -> bool:
        lista = (ctypes.c_char_p * (len(palabras) + 1))(
            *[os.fsencode(palabra) for palabra in palabras], None)
        return _cargar().mpv_command(self._mpv, lista) >= 0

    def _poner(self, nombre: str, valor) -> None:
        if self._mpv:
            _cargar().mpv_set_property_string(self._mpv, nombre.encode(), str(valor).encode())

    def _leer(self, nombre: str) -> str:
        if not self._mpv:
            return ""
        mpv = _cargar()
        puntero = mpv.mpv_get_property_string(self._mpv, nombre.encode())
        if not puntero:
            return ""
        try:
            return ctypes.string_at(puntero).decode("utf-8", "replace")
        finally:
            mpv.mpv_free(puntero)

    def _numero(self, nombre: str) -> float:
        try:
            return float(self._leer(nombre))
        except ValueError:
            return 0.0

    def _vaciar_sucesos(self) -> None:
        mpv = _cargar()
        while mpv.mpv_wait_event(self._mpv, 0).contents.event_id:
            pass

    def _esperar(self) -> bool:
        """Aguarda a que se pueda sonar desde donde se ha pedido."""
        mpv = _cargar()
        limite = time.monotonic() + ESPERA
        while time.monotonic() < limite:
            suceso = mpv.mpv_wait_event(self._mpv, 0.1).contents.event_id
            if suceso == _LISTO_PARA_SONAR:
                return True
            if suceso == _FIN_DE_ARCHIVO:
                return False
        return False

    # -- apertura --------------------------------------------------------------

    @property
    def archivo(self) -> str:
        """Archivo que está abierto ahora mismo."""
        return self._archivo

    @property
    def abierto(self) -> bool:
        """Si hay algo cargado."""
        return self._mpv is not None

    def abrir(self, ruta) -> bool:
        """Carga un archivo de audio.  Si ya estaba cargado, no hace nada."""
        destino = Path(ruta)
        if self._mpv and self._archivo == str(destino):
            return True
        if not destino.exists():
            log.warning("No existe el audio %s", destino)
            return False
        if not disponible():
            return False
        self.cerrar()
        mpv = _cargar()
        # libmpv no se deja crear con los números escritos a la española.
        locale.setlocale(locale.LC_NUMERIC, "C")
        manejador = mpv.mpv_create()
        if not manejador:
            log.warning("No se ha podido crear el reproductor")
            return False
        for nombre, valor in OPCIONES.items():
            mpv.mpv_set_option_string(manejador, nombre.encode(), valor.encode())
        if mpv.mpv_initialize(manejador) < 0:
            mpv.mpv_terminate_destroy(manejador)
            log.warning("No se ha podido iniciar el reproductor")
            return False
        self._mpv = manejador
        if not (self._orden("loadfile", str(destino)) and self._esperar()):
            log.warning("libmpv no ha podido abrir %s", destino.name)
            self.cerrar()
            return False
        self._archivo = str(destino)
        self.velocidad = self._velocidad
        self.volumen = self._volumen
        return True

    def cerrar(self) -> None:
        """Suelta el archivo que estuviera abierto."""
        if self._mpv:
            _cargar().mpv_terminate_destroy(self._mpv)
        self._mpv = None
        self._archivo = ""

    # -- transporte ------------------------------------------------------------

    def reproducir(self) -> None:
        """Empieza a sonar, o sigue donde se quedó."""
        if self._mpv:
            if self._leer("eof-reached") == "yes":
                self.posicion = 0
            self._poner("pause", "no")

    def pausar(self) -> None:
        """Detiene el sonido dejando la posición donde está."""
        self._poner("pause", "yes")

    def parar(self) -> None:
        """Detiene el sonido."""
        self.pausar()

    @property
    def sonando(self) -> bool:
        """Si en este instante está saliendo sonido."""
        return self._leer("pause") == "no" and self._leer("eof-reached") == "no"

    @property
    def terminado(self) -> bool:
        """Si el archivo ha llegado al final."""
        return not self._mpv or self._leer("eof-reached") == "yes"

    # -- posición --------------------------------------------------------------

    @property
    def posicion(self) -> float:
        """Segundo por el que va."""
        return max(0.0, self._numero("time-pos"))

    @posicion.setter
    def posicion(self, segundos: float) -> None:
        """Salta a un segundo concreto del archivo."""
        if not self._mpv:
            return
        self._vaciar_sucesos()
        if self._orden("seek", "%.3f" % max(0.0, float(segundos)), "absolute+exact"):
            self._esperar()

    @property
    def duracion(self) -> float:
        """Lo que dura el archivo abierto."""
        return max(0.0, self._numero("duration"))

    # -- volumen y velocidad ---------------------------------------------------

    @property
    def volumen(self) -> int:
        """Volumen de 0 a 100."""
        return self._volumen

    @volumen.setter
    def volumen(self, valor: int) -> None:
        self._volumen = max(0, min(100, int(valor)))
        self._poner("volume", self._volumen)

    @property
    def velocidad(self) -> int:
        """Velocidad en porcentaje: 100 es la del narrador."""
        return self._velocidad

    @velocidad.setter
    def velocidad(self, valor: int) -> None:
        """Cambia la velocidad al vuelo; libmpv conserva el tono."""
        self._velocidad = max(VELOCIDAD_MINIMA, min(VELOCIDAD_MAXIMA, int(valor)))
        self._poner("speed", self._velocidad / 100.0)

    @property
    def velocidad_normal(self) -> bool:
        """Si va a la velocidad a la que se grabó."""
        return self._velocidad == VELOCIDAD_NORMAL

    def velocidad_real(self) -> float:
        """Lo que libmpv dice que está aplicando, para comprobaciones."""
        return self._numero("speed") * 100.0

    def __del__(self) -> None:
        self.cerrar()
