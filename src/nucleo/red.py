# -*- coding: utf-8 -*-
"""Peticiones HTTP que aguantan los cortes de red sin que nadie haga nada.

Por qué existe
--------------

Hay equipos donde una de cada cuatro conexiones se corta sola.  No es una
exageración: es lo que se midió en el equipo donde nació este módulo, con
AdGuard para Windows instalado.  Su controlador de red inspecciona también las
conexiones **dentro del propio equipo** (``127.0.0.1``) —la opción «Filtrar
localhost», que además se enciende sola si se tiene AdGuard VPN— y de vez en
cuando las corta con un ``WinError 10054``.  Con dos programas Python hablando
entre sí, sin HTTP siquiera, fallaban 19 de cada 80 conexiones.  Por la
dirección local de IPv6 (``::1``), en cambio, 200 de 200 salieron bien.

Eso tiraba la descripción por lotes de la IA local: el Ollama del programa
habla con su motor por ``127.0.0.1``, cada imagen abre tres o cuatro
conexiones, y tres fallos seguidos bastaban para que el lote se rindiera en la
séptima imagen de doscientas.  Los antivirus con «protección web», las VPN y
los proxies de empresa producen el mismo síntoma con conexiones a internet.

Qué hace
--------

1. **Reintenta solo lo que tiene arreglo.**  Un corte de conexión, un servidor
   que se ha reiniciado, un 502, un 503 o un 500 que en realidad es «se me ha
   cortado la conexión con mi motor» se repiten con esperas crecientes (medio
   segundo, uno, dos, cuatro...).  Una clave mala, un modelo que no existe o
   una petición mal hecha **no** se repiten: fallarían igual y solo harían
   esperar.
2. **No pasa por ningún proxy para hablar con el propio equipo.**  Python mira
   el proxy del sistema también para ``localhost`` si la lista de excepciones
   no dice ``<local>``, y algunos filtros web se instalan como proxy.
3. **Prefiere la dirección local de IPv6** cuando el equipo la tiene, que es lo
   que esquiva el filtro de AdGuard (:func:`host_local`).

Todo con la biblioteca estándar, como el resto del programa.
"""

from __future__ import annotations

import http.client
import io
import json
import random
import socket
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

from .registro import obtener_registro

log = obtener_registro(__name__)

#: Esperas entre intentos, en segundos.  Crecen para no machacar a un servidor
#: que se está reiniciando, y se cortan en ocho porque más allá ya no es un
#: corte pasajero y quien espera merece saberlo.
ESPERAS = (0.5, 1.0, 2.0, 4.0, 6.0, 8.0, 8.0)

#: Intentos por omisión, contando el primero.  Con cortes de uno de cada
#: cuatro, fallar seis veces seguidas pasa una vez de cada cuatro mil.
INTENTOS = 6

#: Códigos HTTP que significan «ahora no, prueba otra vez».  El 429 (cuota) no
#: está: eso lo resuelve cada proveedor cambiando de clave, y reintentar con
#: la misma solo gasta tiempo.
CODIGOS_PASAJEROS = (502, 503, 504, 520, 521, 522, 524, 529)

#: Lo que dice un 500 cuando no es un fallo del modelo, sino que al servidor se
#: le ha cortado la conexión con su propio motor —el caso de Ollama, que habla
#: con ``llama-server`` por ``127.0.0.1``— o el motor se está recargando.
SENALES_DE_CORTE = (
    "wsarecv", "wsasend", "forcibly closed", "forzado la interrupci",
    "connection reset", "connection refused", "broken pipe", "eof",
    "health resp", "tokenize", "llama-server", "llama runner",
    "runner process", "server busy", "no longer running",
    "do_handshake", "timed out",
)

#: Excepciones de bajo nivel que son, siempre, un corte de la conexión.
EXCEPCIONES_DE_CORTE = (
    ConnectionResetError, ConnectionAbortedError, ConnectionRefusedError,
    BrokenPipeError, http.client.RemoteDisconnected, http.client.IncompleteRead,
    http.client.BadStatusLine, socket.timeout, TimeoutError,
)


class Cancelado(InterruptedError):
    """Quien pidió la petición ha dicho que pare mientras se esperaba."""


# ---------------------------------------------------------------------------
# Direcciones locales
# ---------------------------------------------------------------------------

_HOST_LOCAL: str | None = None
_cerrojo_host = threading.Lock()


def _ipv6_local_disponible() -> bool:
    """Comprueba que se puede escuchar y conectar por ``::1``.

    Se prueba de verdad —abrir un puerto y conectarse— porque hay equipos con
    IPv6 desactivado a mano en el registro, y ahí ``::1`` no existe.
    """
    if not socket.has_ipv6:
        return False
    servidor = cliente = None
    try:
        servidor = socket.socket(socket.AF_INET6, socket.SOCK_STREAM)
        servidor.bind(("::1", 0))
        servidor.listen(1)
        puerto = servidor.getsockname()[1]
        cliente = socket.create_connection(("::1", puerto), timeout=1.0)
        aceptado, _origen = servidor.accept()
        aceptado.close()
        return True
    except OSError:
        return False
    finally:
        for extremo in (cliente, servidor):
            if extremo is not None:
                try:
                    extremo.close()
                except OSError:
                    pass


def host_local() -> str:
    """Dirección del propio equipo que conviene usar: ``::1`` o ``127.0.0.1``.

    Se calcula una vez por sesión.  La de IPv6 va primero porque los filtros
    que cortan conexiones locales —AdGuard con «Filtrar localhost»— solo miran
    la de IPv4; si el equipo no tiene IPv6, se usa la de siempre.
    """
    global _HOST_LOCAL
    with _cerrojo_host:
        if _HOST_LOCAL is None:
            _HOST_LOCAL = "::1" if _ipv6_local_disponible() else "127.0.0.1"
            log.info("Las conexiones con el propio equipo irán por %s", _HOST_LOCAL)
        return _HOST_LOCAL


def para_url(host: str) -> str:
    """Escribe un host como va en una dirección: ``[::1]`` lleva corchetes."""
    return "[%s]" % host if ":" in host and not host.startswith("[") else host


def es_local(url: str) -> bool:
    """Indica si la dirección es del propio equipo."""
    try:
        nombre = (urllib.parse.urlsplit(url).hostname or "").lower()
    except ValueError:
        return False
    return nombre in ("localhost", "127.0.0.1", "::1", "0.0.0.0") or \
        nombre.startswith("127.") or nombre.endswith(".localhost")


_SIN_PROXY = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def _abridor(url: str):
    """El abridor que toca: sin proxy para el propio equipo, el normal fuera."""
    return _SIN_PROXY if es_local(url) else urllib.request.build_opener()


# ---------------------------------------------------------------------------
# Qué es pasajero
# ---------------------------------------------------------------------------

class ErrorHTTP(urllib.error.HTTPError):
    """Un error HTTP cuyo cuerpo ya se ha leído y **se puede volver a leer**.

    El ``HTTPError`` normal solo deja leer su cuerpo una vez, y aquí hay que
    leerlo para decidir si se reintenta; después, el proveedor lo vuelve a leer
    para enseñarle el mensaje al usuario.  Sin esto, el usuario recibía «el
    servidor ha respondido con el código 500» en vez de lo que decía de verdad.
    """

    def __init__(self, original: urllib.error.HTTPError, cuerpo: bytes) -> None:
        super().__init__(original.url, original.code, original.msg,
                         original.headers, io.BytesIO(cuerpo))
        self.cuerpo = cuerpo

    def read(self, *argumentos):  # noqa: D401 - misma firma que el original
        """Devuelve siempre el cuerpo entero, cuantas veces haga falta."""
        return self.cuerpo


def mensaje_del_cuerpo(cuerpo: bytes) -> str:
    """El mensaje de error que trae el cuerpo de una respuesta, si trae."""
    texto = (cuerpo or b"").decode("utf-8", "replace").strip()
    try:
        datos = json.loads(texto)
    except ValueError:
        return texto[:500]
    if isinstance(datos, dict):
        error = datos.get("error", datos.get("message", ""))
        if isinstance(error, dict):
            error = error.get("message", "") or json.dumps(error, ensure_ascii=False)
        return str(error or "")[:500]
    return texto[:500]


def es_pasajero(error: BaseException) -> bool:
    """Indica si merece la pena volver a intentarlo.

    Un 500 solo cuenta como pasajero si su mensaje delata un corte: un 500 por
    un modelo que no existe o por una imagen que el modelo no admite fallaría
    igual las veinte veces.
    """
    if isinstance(error, urllib.error.HTTPError):
        if error.code in CODIGOS_PASAJEROS:
            return True
        if error.code == 500:
            cuerpo = getattr(error, "cuerpo", b"") or b""
            mensaje = mensaje_del_cuerpo(cuerpo).lower()
            return any(senal in mensaje for senal in SENALES_DE_CORTE)
        return False
    if isinstance(error, EXCEPCIONES_DE_CORTE):
        return True
    if isinstance(error, urllib.error.URLError):
        motivo = error.reason
        if isinstance(motivo, EXCEPCIONES_DE_CORTE):
            return True
        if isinstance(motivo, OSError) and getattr(motivo, "winerror", None) in (
                10053, 10054, 10060, 10061, 10065, 10050, 10051):
            return True
        texto = str(motivo).lower()
        return any(senal in texto for senal in SENALES_DE_CORTE) or "timed out" in texto
    if isinstance(error, OSError) and getattr(error, "winerror", None) in (
            10053, 10054, 10060, 10061):
        return True
    return False


def describir_fallo(error: BaseException) -> str:
    """Una línea con lo que ha pasado, para el registro."""
    if isinstance(error, urllib.error.HTTPError):
        mensaje = mensaje_del_cuerpo(getattr(error, "cuerpo", b"") or b"")
        return "HTTP %d %s" % (error.code, mensaje or error.msg)
    return "%s: %s" % (type(error).__name__, error)


# ---------------------------------------------------------------------------
# La petición
# ---------------------------------------------------------------------------

def pedir(peticion, tiempo: float = 60.0, intentos: int = INTENTOS,
          cancelar=None, al_reintentar=None, antes_de_reintentar=None) -> bytes:
    """Hace la petición y devuelve el cuerpo **entero** de la respuesta.

    El cuerpo se lee dentro del bucle de intentos a propósito: los cortes no
    solo llegan al conectar, también a mitad de la respuesta, y una respuesta
    leída a medias es un fallo igual que cualquier otro.

    :param peticion: ``urllib.request.Request`` o una dirección.
    :param tiempo: Espera máxima de cada intento, en segundos.
    :param intentos: Cuántas veces se intenta en total.
    :param cancelar: Función que devuelve ``True`` si hay que dejarlo.  Se
                     consulta durante las esperas entre intentos.
    :param al_reintentar: ``(numero, total, error)``, para avisar al usuario.
    :param antes_de_reintentar: Función que se llama antes de cada repetición
                                —por ejemplo, para arrancar otra vez un
                                servidor local que se ha caído—.
    :raises urllib.error.HTTPError: Con el cuerpo legible otra vez.
    :raises Cancelado: Si se pidió parar durante una espera.
    """
    if isinstance(peticion, str):
        peticion = urllib.request.Request(peticion)
    url = peticion.full_url
    abridor = _abridor(url)
    intentos = max(1, int(intentos))
    for numero in range(1, intentos + 1):
        try:
            with abridor.open(peticion, timeout=tiempo) as respuesta:
                return respuesta.read()
        except urllib.error.HTTPError as error:
            try:
                cuerpo = error.read() or b""
            except Exception:
                cuerpo = b""
            fallo: BaseException = ErrorHTTP(error, cuerpo)
        except Exception as error:      # cortes, esperas agotadas, DNS...
            fallo = error
        if numero >= intentos or not es_pasajero(fallo):
            if numero > 1:
                log.warning("Se deja %s tras %d intentos: %s", _corta(url), numero,
                            describir_fallo(fallo))
            raise fallo
        espera = ESPERAS[min(numero - 1, len(ESPERAS) - 1)]
        espera += random.uniform(0, espera / 4)       # que no coincidan dos hilos
        log.info("Corte pasajero hablando con %s (intento %d de %d): %s. Se repite en %.1f s",
                 _corta(url), numero, intentos, describir_fallo(fallo), espera)
        if al_reintentar is not None:
            try:
                al_reintentar(numero, intentos, fallo)
            except Exception:
                log.debug("El aviso de reintento ha fallado", exc_info=True)
        _esperar(espera, cancelar)
        if antes_de_reintentar is not None:
            try:
                antes_de_reintentar()
            except Exception:
                log.debug("La preparación del reintento ha fallado", exc_info=True)
    raise AssertionError("no se llega aquí")      # pragma: no cover


def pedir_json(peticion, tiempo: float = 60.0, **opciones):
    """Como :func:`pedir`, devolviendo el JSON ya interpretado."""
    return json.loads(pedir(peticion, tiempo, **opciones).decode("utf-8", "replace"))


def abrir(peticion, tiempo: float = 60.0):
    """Abre la petición sin reintentos y sin proxy si es local.

    Es para las respuestas que se leen **por trozos** —descargas grandes,
    progresos de Ollama— y que se reanudan a su manera; quien la usa se
    encarga de cerrar la respuesta.
    """
    if isinstance(peticion, str):
        peticion = urllib.request.Request(peticion)
    return _abridor(peticion.full_url).open(peticion, timeout=tiempo)


def _esperar(segundos: float, cancelar=None) -> None:
    """Espera, mirando cada poco si han pedido parar."""
    limite = time.monotonic() + segundos
    while True:
        if cancelar is not None and cancelar():
            raise Cancelado()
        quedan = limite - time.monotonic()
        if quedan <= 0:
            return
        time.sleep(min(0.2, quedan))


def _corta(url: str) -> str:
    """La dirección sin la ruta ni las claves, para el registro."""
    try:
        partes = urllib.parse.urlsplit(url)
        return "%s://%s%s" % (partes.scheme, partes.netloc, partes.path)
    except ValueError:
        return url[:80]
