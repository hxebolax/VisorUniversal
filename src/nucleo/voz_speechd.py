# -*- coding: utf-8 -*-
"""Voz del sistema en Linux, por ``speech-dispatcher``.

Es el servicio por el que hablan Orca y las demás aplicaciones, así que sirven
todos los sintetizadores que el usuario tenga puestos en él, sean los que sean.
Se le habla por su protocolo (SSIP) sobre un socket, solo con la biblioteca
estándar: no hace falta instalar nada en Python.

A diferencia de una envoltura de «di esto», el protocolo **avisa de cuándo
termina cada frase**, que es lo que permite encadenar la lectura.

Su orden de pausa, en cambio, no se usa: según el sintetizador sigue hasta
acabar la frase, o al reanudar avisa de que ha terminado antes de tiempo y la
lectura se la salta.  Aquí pausar es callar, y continuar, repetir la frase.

La clase cumple el mismo contrato que :class:`nucleo.voz.Sintetizador` y usa sus
mismas escalas: velocidad y tono de -10 a 10, volumen de 0 a 100.
"""

from __future__ import annotations

import getpass
import os
import select
import shutil
import socket
import subprocess
import time

from .idioma import _
from .registro import obtener_registro
from .voz import VELOCIDAD_MAXIMA, VELOCIDAD_MINIMA, parecido

log = obtener_registro(__name__)

#: Cuánto se espera como mucho a que conteste el servicio, en segundos.
ESPERA = 10.0

#: Prioridad de la lectura.  Con la normal (``text``), cualquier cosa que diga
#: Orca cancela la frase del libro y la lectura se la salta.
PRIORIDAD = "message"

#: Respuestas a partir de este número son avisos que llegan cuando quieren.
_AVISO = 700
_FIN, _CANCELADA = 702, 703


class ErrorSpeechd(OSError):
    """El servicio ha rechazado una orden o ha dejado de contestar."""


def ruta_del_socket() -> str:
    """Dónde escucha ``speech-dispatcher`` para este usuario."""
    direccion = os.environ.get("SPEECHD_ADDRESS", "")
    if direccion.startswith("unix_socket:"):
        return direccion.partition(":")[2]
    base = os.environ.get("XDG_RUNTIME_DIR") or "/run/user/%d" % os.getuid()
    return os.path.join(base, "speech-dispatcher", "speechd.sock")


def conectar() -> socket.socket:
    """Se conecta con el servicio, arrancándolo si no estaba en marcha."""
    enchufe = socket.socket(socket.AF_UNIX)
    enchufe.settimeout(ESPERA)
    try:
        enchufe.connect(ruta_del_socket())
        return enchufe
    except OSError:
        programa = shutil.which("speech-dispatcher")
        if not programa:
            enchufe.close()
            raise
    subprocess.run([programa, "--spawn"], stdin=subprocess.DEVNULL,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                   timeout=ESPERA, check=False)
    for intento in range(20):
        try:
            enchufe.connect(ruta_del_socket())
            return enchufe
        except OSError:
            if intento == 19:
                enchufe.close()
                raise
            time.sleep(0.1)


def codigo_de_idioma(texto: str) -> str:
    """Pasa ``es_es.UTF-8`` o ``es-es`` a la forma ``es-ES`` del programa."""
    partes = (texto or "").split(".")[0].replace("_", "-").split("-")
    if not partes[0] or partes[0] in ("C", "POSIX", "none"):
        return ""
    if len(partes) > 1 and len(partes[1]) == 2:
        return "%s-%s" % (partes[0].lower(), partes[1].upper())
    return partes[0].lower()


def idioma_del_sistema() -> str:
    for variable in ("LC_ALL", "LC_MESSAGES", "LANG"):
        codigo = codigo_de_idioma(os.environ.get(variable, ""))
        if codigo:
            return codigo
    return "es"


class SintetizadorSpeechd:
    """Voz del sistema de Linux.

    Se conecta la primera vez que hace falta y no al construirse.  Cada voz se
    nombra «voz (módulo)», porque dos sintetizadores pueden llamar igual a las
    suyas.

    :param abrir: Cómo conectarse; se cambia en las pruebas.
    """

    def __init__(self, abrir=conectar) -> None:
        self._abrir = abrir
        self._enchufe = None
        self._resto = b""
        self._voces = None
        self._elegida = ""
        #: Órdenes de voz, velocidad y volumen, para repetirlas al reconectar.
        self._ajustes: dict[str, str] = {}
        #: Mensaje que está sonando o esperando turno.
        self._en_curso = ""
        self._pausado = False
        #: Lo último que se mandó decir, y lo que la pausa dejó a medias.
        self._ultimo: tuple[str, bool] = ("", False)
        self._a_medias: tuple[str, bool] | None = None
        self._fallo = ""

    # -- protocolo -----------------------------------------------------------

    def _asegurar(self) -> bool:
        if self._enchufe is not None:
            return True
        try:
            self._enchufe = self._abrir()
            self._resto = b""
            self._orden("SET self CLIENT_NAME %s:visor_universal:lectura"
                        % getpass.getuser())
            self._orden("SET self PRIORITY " + PRIORIDAD)
            self._orden("SET self NOTIFICATION ALL on")
            for orden in list(self._ajustes.values()):
                self._orden(orden)
        except Exception as error:
            log.warning("No se puede usar speech-dispatcher: %s", error)
            self._fallo = str(error)
            self.cerrar()
            return False
        self._fallo = ""
        return True

    def _linea(self) -> str:
        while b"\r\n" not in self._resto:
            trozo = self._enchufe.recv(65536)
            if not trozo:
                raise ErrorSpeechd("el servicio ha cerrado la conexión")
            self._resto += trozo
        linea, _separador, self._resto = self._resto.partition(b"\r\n")
        return linea.decode("utf-8", "replace")

    def _respuesta(self) -> tuple[int, list[str]]:
        """Una respuesta completa: su número y los datos que trae."""
        datos = []
        while True:
            linea = self._linea()
            if linea[3:4] != "-":
                return int(linea[:3]), datos
            datos.append(linea[4:])

    def _atender(self, numero: int, datos: list[str]) -> None:
        if numero in (_FIN, _CANCELADA) and datos and datos[0] == self._en_curso:
            self._en_curso = ""

    def _contestacion(self) -> list[str]:
        """La respuesta a lo que se acaba de enviar, atendiendo los avisos."""
        while True:
            numero, datos = self._respuesta()
            if numero >= _AVISO:
                self._atender(numero, datos)
                continue
            if numero >= 300:
                raise ErrorSpeechd("orden rechazada (%d)" % numero)
            return datos

    def _orden(self, orden: str) -> list[str]:
        self._enchufe.sendall((orden + "\r\n").encode("utf-8"))
        return self._contestacion()

    def _intentar(self, orden: str) -> bool:
        """Envía una orden sin dejar que un fallo llegue a la interfaz."""
        if not self._asegurar():
            return False
        try:
            self._orden(orden)
            return True
        except ErrorSpeechd as error:
            log.debug("speech-dispatcher, «%s»: %s", orden, error)
        except OSError as error:
            log.debug("Se ha perdido speech-dispatcher: %s", error)
            self.cerrar()
        return False

    def _ponerse_al_dia(self) -> None:
        """Lee los avisos que hayan llegado, sin esperar a ninguno."""
        try:
            while self._enchufe is not None and (
                    b"\r\n" in self._resto
                    or select.select([self._enchufe], [], [], 0)[0]):
                self._atender(*self._respuesta())
        except (OSError, ValueError) as error:
            log.debug("Se ha perdido speech-dispatcher: %s", error)
            self.cerrar()

    def cerrar(self) -> None:
        if self._enchufe is not None:
            try:
                self._enchufe.close()
            except OSError:                                  # pragma: no cover
                pass
        self._enchufe = None
        self._en_curso = ""
        self._pausado = False

    # -- voces ---------------------------------------------------------------

    def _listar(self) -> list[tuple[str, str, str, str]]:
        """``(nombre visible, idioma, módulo, voz)`` de todo lo instalado."""
        if self._voces is not None:
            return self._voces
        if not self._asegurar():
            return []
        voces = []
        try:
            actual = self._orden("GET OUTPUT_MODULE")[0]
            modulos = self._orden("LIST OUTPUT_MODULES")
            # El que está puesto, primero: a igualdad de idioma se prefiere.
            for modulo in sorted(modulos, key=lambda uno: uno != actual):
                try:
                    self._orden("SET self OUTPUT_MODULE " + modulo)
                    fichas = self._orden("LIST SYNTHESIS_VOICES")
                except ErrorSpeechd as error:
                    log.debug("El módulo %s no da sus voces: %s", modulo, error)
                    continue
                for ficha in fichas:
                    nombre, idioma = (ficha.split("\t") + [""])[:2]
                    # espeak-ng ofrece cada lengua repetida con un centenar de
                    # variantes («+Adam», «+Alex»...): miles de entradas.
                    if modulo.startswith("espeak") and "+" in nombre:
                        continue
                    voces.append(("%s (%s)" % (nombre, modulo),
                                  codigo_de_idioma(idioma), modulo, nombre))
            self._orden("SET self OUTPUT_MODULE " + actual)
            for orden in list(self._ajustes.values()):
                self._orden(orden)
        except (OSError, IndexError) as error:
            log.warning("No se han podido listar las voces: %s", error)
            self.cerrar()
            return []
        self._voces = voces
        return voces

    @property
    def disponible(self) -> bool:
        return bool(self._listar())

    def voces(self) -> list[str]:
        return [voz[0] for voz in self._listar()]

    def voces_con_idioma(self) -> list[tuple[str, str]]:
        return [(voz[0], voz[1]) for voz in self._listar()]

    def voz_para_idioma(self, codigo: str) -> str:
        if not codigo:
            return ""
        mejor, mejor_nota = "", 0
        for nombre, idioma in self.voces_con_idioma():
            nota = parecido(idioma, codigo)
            if nota > mejor_nota:
                mejor, mejor_nota = nombre, nota
        return mejor

    def voz_actual(self) -> str:
        """La elegida o, si no hay ninguna, una en el idioma del sistema.

        Se toma del sintetizador que el usuario tiene puesto por omisión, que
        es el primero de la lista, aunque otro tenga una de su mismo país.
        """
        if not self._elegida:
            idioma = idioma_del_sistema()
            voces = self._listar()
            nombre = next((v[0] for v in voces
                           if v[2] == voces[0][2] and parecido(v[1], idioma)),
                          "") or self.voz_para_idioma(idioma)
            if nombre:
                self.elegir_voz(nombre)
        return self._elegida

    def elegir_voz(self, nombre: str) -> bool:
        for visible, _idioma, modulo, voz in self._listar():
            if visible != nombre:
                continue
            ordenes = {"modulo": "SET self OUTPUT_MODULE " + modulo,
                       "voz": "SET self SYNTHESIS_VOICE " + voz}
            if not all([self._intentar(orden) for orden in ordenes.values()]):
                return False
            self._ajustes.update(ordenes)
            self._elegida = nombre
            return True
        return False

    # -- ajustes -------------------------------------------------------------

    def establecer_velocidad(self, valor: int) -> None:
        valor = max(VELOCIDAD_MINIMA, min(VELOCIDAD_MAXIMA, int(valor)))
        self._ajustes["velocidad"] = "SET self RATE %d" % (valor * 10)
        self._intentar(self._ajustes["velocidad"])

    def establecer_volumen(self, valor: int) -> None:
        # El servicio va de -100 a 100, y 100 es su volumen normal.
        valor = max(0, min(100, int(valor)))
        self._ajustes["volumen"] = "SET self VOLUME %d" % (valor * 2 - 100)
        self._intentar(self._ajustes["volumen"])

    # -- reproducción --------------------------------------------------------

    def decir(self, texto: str, con_marcas: bool = False) -> bool:
        """Empieza a decir un texto, descartando lo que hubiera antes.

        :param con_marcas: Si el texto lleva las marcas de :meth:`con_tono`.
        """
        if not texto:
            return False
        self.detener()
        if not self._asegurar():
            return False
        original = texto
        if con_marcas:
            texto = "<speak>%s</speak>" % texto
        # Un punto solo en una línea acaba el envío: los que abren línea se doblan.
        lineas = ["." + linea if linea.startswith(".") else linea
                  for linea in texto.splitlines()]
        try:
            self._orden("SET self SSML_MODE " + ("on" if con_marcas else "off"))
            self._orden("SPEAK")
            self._enchufe.sendall(("\r\n".join(lineas) + "\r\n.\r\n").encode("utf-8"))
            self._en_curso = self._contestacion()[0]
            self._ultimo = (original, con_marcas)
            return True
        except (OSError, IndexError) as error:
            log.error("No se ha podido leer en voz alta: %s", error)
            self._fallo = str(error)
            self.cerrar()
            return False

    @staticmethod
    def con_tono(texto: str, tono: int) -> str:
        """Envuelve un texto en una marca SSML que le cambia el tono."""
        limpio = (texto.replace("&", "&amp;").replace("<", "&lt;")
                  .replace(">", "&gt;"))
        if not tono:
            return limpio
        return '<prosody pitch="%+d%%">%s</prosody>' % (
            max(-10, min(10, tono)) * 5, limpio)

    def pausar(self) -> None:
        if self._enchufe is None or self._pausado:
            return
        self._ponerse_al_dia()
        a_medias = self._ultimo if self._en_curso else None
        self.detener()
        self._a_medias = a_medias
        self._pausado = True

    def continuar(self) -> None:
        if not self._pausado:
            return
        self._pausado = False
        a_medias, self._a_medias = self._a_medias, None
        if a_medias:
            self.decir(*a_medias)

    def detener(self) -> None:
        self._pausado = False
        self._a_medias = None
        if self._enchufe is None:
            return
        self._intentar("CANCEL self")
        self._en_curso = ""

    @property
    def pausada(self) -> bool:
        return self._pausado

    @property
    def hablando(self) -> bool:
        if self._pausado:
            return True
        self._ponerse_al_dia()
        return bool(self._en_curso)

    def problema(self) -> str:
        """Por qué no puede hablar, o cadena vacía."""
        if not self._fallo:
            return ""
        return _("No se puede usar speech-dispatcher, el servicio de voz del "
                 "sistema. Comprueba que está instalado.")
