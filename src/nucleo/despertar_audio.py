# -*- coding: utf-8 -*-
"""Mantener despiertos los auriculares y altavoces Bluetooth mientras se lee.

El problema
-----------

Muchos auriculares y altavoces Bluetooth —y algunas tarjetas de sonido USB—
se duermen en cuanto dejan de recibir sonido durante un momento, y tardan
medio segundo o un segundo en despertarse.  Con la lectura en voz alta eso se
nota en cada pausa larga de la voz —al final de un párrafo, en un cambio de
capítulo—: el principio de la frase siguiente se pierde, cortado.  NVDA lo
resolvió en 2024 con «tiempo para mantener el dispositivo de audio despierto».

La solución
-----------

Mientras se lee, y unos segundos después, se deja abierta una salida de sonido
propia que reproduce **silencio** (o, para los aparatos que detectan el
silencio digital y se apagan igual, un ruido tan débil que no se oye: unos
ochenta decibelios por debajo de la voz).  Para el aparato, eso es sonido, y
no se duerme.

Se hace con ``waveOut`` de Windows directamente, con un único búfer que se
repite solo (``WHDR_BEGINLOOP | WHDR_ENDLOOP``), y no con los sonidos del
programa: esos se reproducen con ``PlaySound``, que solo admite un sonido a la
vez, y el primer pitido de navegación cortaría el silencio.

No hace falta ningún hilo: el propio Windows repite el búfer hasta que se le
dice que pare.
"""

from __future__ import annotations

import ctypes
import os
import random
import struct
import threading
from ctypes import wintypes

from .registro import obtener_registro

log = obtener_registro(__name__)

#: Modos que se ofrecen en Opciones.  Las claves se guardan en la configuración.
MODOS = ("no", "leyendo", "siempre")

#: Muestras por segundo del silencio.  Bajo a propósito: no hay nada que oír,
#: y cuanto menos datos menos trabajo para el sistema de sonido.
FRECUENCIA = 16000

#: Duración del búfer que se repite, en segundos.
DURACION = 1.0

#: Amplitud del ruido «inaudible», sobre 32767: unos -80 dB.
AMPLITUD_RUIDO = 3

WAVE_MAPPER = 0xFFFFFFFF
WAVE_FORMAT_PCM = 1
CALLBACK_NULL = 0
WHDR_BEGINLOOP = 0x04
WHDR_ENDLOOP = 0x08
BUCLES_INFINITOS = 0xFFFFFFFF


class _FormatoOnda(ctypes.Structure):
    _fields_ = [("wFormatTag", wintypes.WORD), ("nChannels", wintypes.WORD),
                ("nSamplesPerSec", wintypes.DWORD), ("nAvgBytesPerSec", wintypes.DWORD),
                ("nBlockAlign", wintypes.WORD), ("wBitsPerSample", wintypes.WORD),
                ("cbSize", wintypes.WORD)]


class _CabeceraOnda(ctypes.Structure):
    pass


_CabeceraOnda._fields_ = [
    ("lpData", ctypes.c_void_p), ("dwBufferLength", wintypes.DWORD),
    ("dwBytesRecorded", wintypes.DWORD), ("dwUser", ctypes.c_void_p),
    ("dwFlags", wintypes.DWORD), ("dwLoops", wintypes.DWORD),
    ("lpNext", ctypes.POINTER(_CabeceraOnda)), ("reserved", ctypes.c_void_p)]


def muestras(ruido: bool, segundos: float = DURACION) -> bytes:
    """El búfer que se repite: silencio o un ruido que no se llega a oír."""
    cuantas = int(FRECUENCIA * segundos)
    if not ruido:
        return bytes(cuantas * 2)
    generador = random.Random(1234)
    return struct.pack("<%dh" % cuantas, *(generador.randint(-AMPLITUD_RUIDO, AMPLITUD_RUIDO)
                                          for _ in range(cuantas)))


class Despertador:
    """Una salida de sonido que no suena, abierta mientras haga falta."""

    def __init__(self) -> None:
        self._cerrojo = threading.RLock()
        self._salida = None
        self._cabecera = None
        self._datos = None
        self._ruido = False
        self._apagado_diferido: threading.Timer | None = None

    @property
    def encendido(self) -> bool:
        """Si la salida está abierta ahora mismo."""
        return self._salida is not None

    def encender(self, ruido: bool = False) -> bool:
        """Abre la salida, o la mantiene si ya estaba.  Devuelve si lo está."""
        with self._cerrojo:
            self._cancelar_apagado()
            if self._salida is not None and ruido == self._ruido:
                return True
            if self._salida is not None:
                self._cerrar()
            if os.name != "nt":
                return False
            try:
                self._abrir(ruido)
            except Exception as error:
                log.info("No se ha podido abrir la salida para mantener despierto el "
                         "audio: %s", error)
                self._cerrar()
                return False
            log.debug("Audio despierto (%s)", "ruido" if ruido else "silencio")
            return True

    def apagar_dentro_de(self, segundos: float) -> None:
        """Cierra la salida pasado un rato, salvo que antes se vuelva a encender.

        Es lo que deja despierto el aparato durante una pausa corta: parar la
        lectura un momento para pensar no debe costar la primera frase al
        reanudarla.
        """
        with self._cerrojo:
            if self._salida is None:
                return
            self._cancelar_apagado()
            if segundos <= 0:
                self._cerrar()
                return
            temporizador = threading.Timer(segundos, self.apagar)
            temporizador.daemon = True
            temporizador.name = "despertar-audio"
            self._apagado_diferido = temporizador
            temporizador.start()

    def apagar(self) -> None:
        """Cierra la salida ya."""
        with self._cerrojo:
            self._cancelar_apagado()
            self._cerrar()

    # -- por dentro ----------------------------------------------------------

    def _cancelar_apagado(self) -> None:
        if self._apagado_diferido is not None:
            self._apagado_diferido.cancel()
            self._apagado_diferido = None

    def _abrir(self, ruido: bool) -> None:
        winmm = ctypes.WinDLL("winmm")
        # Tipos explícitos: WAVE_MAPPER es 0xFFFFFFFF, que no cabe en el
        # entero con signo que ctypes supone si no se le dice nada.
        winmm.waveOutOpen.argtypes = [ctypes.POINTER(wintypes.HANDLE), wintypes.UINT,
                                      ctypes.POINTER(_FormatoOnda), ctypes.c_void_p,
                                      ctypes.c_void_p, wintypes.DWORD]
        for funcion in (winmm.waveOutPrepareHeader, winmm.waveOutWrite,
                        winmm.waveOutUnprepareHeader):
            funcion.argtypes = [wintypes.HANDLE, ctypes.POINTER(_CabeceraOnda), wintypes.UINT]
        for funcion in (winmm.waveOutReset, winmm.waveOutClose):
            funcion.argtypes = [wintypes.HANDLE]
        formato = _FormatoOnda(WAVE_FORMAT_PCM, 1, FRECUENCIA, FRECUENCIA * 2, 2, 16, 0)
        salida = wintypes.HANDLE()
        resultado = winmm.waveOutOpen(ctypes.byref(salida), WAVE_MAPPER,
                                      ctypes.byref(formato), None, None, CALLBACK_NULL)
        if resultado != 0:
            raise OSError("waveOutOpen devolvió %d" % resultado)
        self._salida = salida
        self._ruido = ruido
        self._datos = ctypes.create_string_buffer(muestras(ruido))
        cabecera = _CabeceraOnda()
        cabecera.lpData = ctypes.cast(self._datos, ctypes.c_void_p)
        cabecera.dwBufferLength = len(self._datos) - 1      # sin el nulo final
        cabecera.dwFlags = WHDR_BEGINLOOP | WHDR_ENDLOOP
        cabecera.dwLoops = BUCLES_INFINITOS
        self._cabecera = cabecera
        tamano = ctypes.sizeof(_CabeceraOnda)
        if winmm.waveOutPrepareHeader(salida, ctypes.byref(cabecera), tamano) != 0:
            raise OSError("waveOutPrepareHeader ha fallado")
        if winmm.waveOutWrite(salida, ctypes.byref(cabecera), tamano) != 0:
            raise OSError("waveOutWrite ha fallado")

    def _cerrar(self) -> None:
        salida, self._salida = self._salida, None
        if salida is None:
            return
        try:
            winmm = ctypes.WinDLL("winmm")
            winmm.waveOutReset(salida)
            if self._cabecera is not None:
                winmm.waveOutUnprepareHeader(salida, ctypes.byref(self._cabecera),
                                             ctypes.sizeof(_CabeceraOnda))
            winmm.waveOutClose(salida)
        except Exception:
            log.debug("Fallo al cerrar la salida de audio despierto", exc_info=True)
        self._cabecera = None
        self._datos = None
        log.debug("Audio dormido otra vez")


#: El único despertador del programa.
despertador = Despertador()


def al_empezar_a_leer(configuracion) -> None:
    """Lo que hace la lectura en voz alta al arrancar o al reanudar."""
    modo = str(configuracion.obtener("audio_mantener_despierto", "leyendo") or "no")
    if modo in ("leyendo", "siempre"):
        despertador.encender(bool(configuracion.obtener("audio_despierto_ruido", False)))


def al_dejar_de_leer(configuracion) -> None:
    """Lo que hace la lectura al parar o al pausar."""
    modo = str(configuracion.obtener("audio_mantener_despierto", "leyendo") or "no")
    if modo == "siempre":
        return
    segundos = float(configuracion.obtener("audio_despierto_segundos", 30) or 0)
    despertador.apagar_dentro_de(segundos)


def aplicar(configuracion) -> None:
    """Pone el despertador como digan las opciones; se llama al guardarlas."""
    modo = str(configuracion.obtener("audio_mantener_despierto", "leyendo") or "no")
    ruido = bool(configuracion.obtener("audio_despierto_ruido", False))
    if modo == "siempre":
        despertador.encender(ruido)
    elif modo == "no":
        despertador.apagar()
    elif despertador.encendido:
        despertador.encender(ruido)       # por si ha cambiado silencio ↔ ruido
