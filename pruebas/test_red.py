# -*- coding: utf-8 -*-
"""Pruebas de :mod:`nucleo.red`: los reintentos ante cortes de conexión.

El caso real que lo motivó: un filtro de red (AdGuard con «Filtrar localhost»)
que corta al azar una de cada cuatro conexiones por ``127.0.0.1``.  Aquí se
monta un servidor local que corta a propósito las primeras conexiones —con un
RST de verdad, el mismo ``WinError 10054``— y se comprueba que la petición
acaba saliendo bien sin que quien la hace se entere.
"""

from __future__ import annotations

import http.server
import json
import socket
import struct
import threading
import urllib.error
import urllib.request

import pytest

from nucleo import red


class _Servidor(http.server.ThreadingHTTPServer):
    """Servidor que corta las ``cortes`` primeras conexiones y luego contesta."""

    daemon_threads = True
    # Por la dirección local preferida: en un equipo con AdGuard filtrando
    # localhost, por 127.0.0.1 la prueba recibiría cortes **de verdad** además
    # de los suyos, y contar peticiones dejaría de ser fiable.
    address_family = socket.AF_INET6 if red.host_local() == "::1" else socket.AF_INET

    def __init__(self, cortes: int = 0, codigo: int = 200, cuerpo: bytes = b'{"ok": true}'):
        super().__init__((red.host_local(), 0), _Manejador)
        self.cortes = cortes
        self.codigo = codigo
        self.cuerpo = cuerpo
        self.peticiones = 0


class _Manejador(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        self.do_GET()

    def do_GET(self):
        servidor = self.server
        servidor.peticiones += 1
        longitud = int(self.headers.get("Content-Length") or 0)
        if longitud:
            self.rfile.read(longitud)
        if servidor.cortes > 0:
            servidor.cortes -= 1
            # SO_LINGER a cero: al cerrar se manda un RST, que es exactamente
            # lo que recibe el cliente cuando un filtro corta la conexión.
            self.connection.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER,
                                       struct.pack("ii", 1, 0))
            self.connection.close()
            return
        self.send_response(servidor.codigo)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(servidor.cuerpo)))
        self.end_headers()
        self.wfile.write(servidor.cuerpo)

    def log_message(self, *_argumentos):
        pass


@pytest.fixture
def servidor():
    creados = []

    def crear(**opciones):
        nuevo = _Servidor(**opciones)
        threading.Thread(target=nuevo.serve_forever, daemon=True).start()
        creados.append(nuevo)
        return nuevo, "http://%s:%d/v1/chat" % (red.para_url(red.host_local()),
                                                nuevo.server_address[1])

    yield crear
    for viejo in creados:
        viejo.shutdown()
        viejo.server_close()


@pytest.fixture(autouse=True)
def _sin_esperas(monkeypatch):
    """Las esperas entre intentos no hacen falta para probar la lógica."""
    monkeypatch.setattr(red, "ESPERAS", (0.01,))


def test_una_conexion_cortada_se_repite_y_sale_bien(servidor):
    servidor_local, url = servidor(cortes=2)
    avisos = []
    datos = red.pedir_json(url, 5, al_reintentar=lambda n, t, e: avisos.append(n))
    assert datos == {"ok": True}
    assert servidor_local.peticiones == 3
    assert avisos == [1, 2]


def test_si_no_deja_de_cortarse_acaba_dando_el_error(servidor):
    _servidor, url = servidor(cortes=50)
    with pytest.raises(Exception) as fallo:
        red.pedir(url, 5, intentos=3)
    assert red.es_pasajero(fallo.value)


def test_un_error_de_verdad_no_se_repite(servidor):
    """Una clave mala o un modelo que no existe fallarían igual: no se insiste."""
    servidor_local, url = servidor(codigo=401, cuerpo=b'{"error": "clave mala"}')
    with pytest.raises(urllib.error.HTTPError) as fallo:
        red.pedir(url, 5)
    assert servidor_local.peticiones == 1
    # Y el cuerpo sigue legible para el mensaje al usuario.
    assert b"clave mala" in fallo.value.read()
    assert b"clave mala" in fallo.value.read()


def test_el_500_de_ollama_por_un_corte_interno_se_repite():
    """Ollama devuelve 500 cuando se le corta la conexión con su motor."""
    cuerpo = json.dumps({"error": {"message": (
        'error reading llama-server response: read tcp 127.0.0.1:52745->127.0.0.1:49498: '
        'wsarecv: Se ha forzado la interrupción de una conexión existente por el host '
        'remoto.')}}).encode()
    error = red.ErrorHTTP(urllib.error.HTTPError("http://x", 500, "x", {}, None), cuerpo)
    assert red.es_pasajero(error)


def test_el_500_de_un_fallo_del_modelo_no_se_repite():
    cuerpo = b'{"error": {"message": "model does not support images"}}'
    error = red.ErrorHTTP(urllib.error.HTTPError("http://x", 500, "x", {}, None), cuerpo)
    assert not red.es_pasajero(error)


@pytest.mark.parametrize("codigo", [502, 503, 504])
def test_los_codigos_de_servidor_ocupado_son_pasajeros(codigo):
    error = red.ErrorHTTP(urllib.error.HTTPError("http://x", codigo, "x", {}, None), b"")
    assert red.es_pasajero(error)


def test_la_cuota_no_se_reintenta_con_la_misma_clave():
    """El 429 lo resuelve cada proveedor cambiando de clave."""
    error = red.ErrorHTTP(urllib.error.HTTPError("http://x", 429, "x", {}, None), b"")
    assert not red.es_pasajero(error)


def test_se_puede_parar_durante_la_espera(servidor, monkeypatch):
    monkeypatch.setattr(red, "ESPERAS", (5.0,))
    _servidor, url = servidor(cortes=50)
    with pytest.raises(red.Cancelado):
        red.pedir(url, 5, cancelar=lambda: True)


def test_las_direcciones_locales_no_pasan_por_el_proxy(monkeypatch):
    """Un proxy del sistema sin «<local>» en las excepciones se tragaba localhost."""
    monkeypatch.setenv("HTTP_PROXY", "http://proxy-que-no-existe.invalid:3128")
    assert red._abridor("http://127.0.0.1:11436/api/version") is red._SIN_PROXY
    assert red._abridor("http://[::1]:11436/api/version") is red._SIN_PROXY
    assert red._abridor("https://api.openai.com/v1") is not red._SIN_PROXY
    assert red.es_local("http://localhost:8080/v1")
    assert not red.es_local("https://xebolax.synology.me/VisorUniversal")


def test_ipv6_va_entre_corchetes_en_la_direccion():
    assert red.para_url("::1") == "[::1]"
    assert red.para_url("127.0.0.1") == "127.0.0.1"
    assert red.host_local() in ("::1", "127.0.0.1")


def test_el_cliente_local_sobrevive_a_los_cortes(servidor):
    """De punta a punta: el cliente de IA local con un servidor que corta."""
    from nucleo.ia.local import Local

    cuerpo = json.dumps({"choices": [{"message": {"content": "Un mapa antiguo."}}]})
    _servidor, url = servidor(cortes=3, cuerpo=cuerpo.encode())
    cliente = Local(url.replace("/chat", ""), "modelo", 5.0)
    cliente.url = url
    assert cliente.describir(b"\x89PNG", "image/png", "Describe") == "Un mapa antiguo."
