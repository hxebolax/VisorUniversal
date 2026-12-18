# -*- coding: utf-8 -*-
"""La voz de Linux, contra un ``speech-dispatcher`` de mentira."""

from __future__ import annotations

import socket
import sys
import threading

import pytest

from nucleo import motores_voz, voz, voz_speechd


class Demonio:
    """Contesta lo justo del protocolo y apunta lo que le piden."""

    VOCES = {"espeak-ng": ["English\ten\tnone", "Spanish (Spain)\tes-es\tnone",
                           "Spanish (Spain)+Adam\tes-es\tAdam"],
             "openevv": ["eses-male1\tes-es\tnone"]}

    def __init__(self):
        self.ordenes: list[str] = []
        self.textos: list[str] = []
        self._modulo = "espeak-ng"
        self._mensaje = 0
        self._servidor = None

    def abrir(self):
        cliente, self._servidor = socket.socketpair()
        cliente.settimeout(5)
        threading.Thread(target=self._atender, args=(self._servidor,),
                         daemon=True).start()
        return cliente

    def _enviar(self, *lineas):
        self._servidor.sendall("".join(l + "\r\n" for l in lineas).encode("utf-8"))

    def terminar_frase(self):
        self._enviar("702-%d" % self._mensaje, "702-1", "702 END")

    def _atender(self, enchufe):
        entrada = enchufe.makefile("rb")
        texto = None
        for cruda in entrada:
            linea = cruda.decode("utf-8").rstrip("\r\n")
            if texto is not None:
                if linea == ".":
                    self.textos.append("\n".join(texto))
                    texto = None
                    self._mensaje += 1
                    self._enviar("225-%d" % self._mensaje, "225 OK MESSAGE QUEUED")
                else:
                    texto.append(linea)
                continue
            self.ordenes.append(linea)
            if linea == "SPEAK":
                texto = []
                self._enviar("230 OK RECEIVING DATA")
            elif linea == "GET OUTPUT_MODULE":
                self._enviar("251-" + self._modulo, "251 OK GET RETURNED")
            elif linea == "LIST OUTPUT_MODULES":
                self._enviar("250-openevv", "250-espeak-ng", "250 OK MODULE LIST SENT")
            elif linea == "LIST SYNTHESIS_VOICES":
                self._enviar(*["249-" + v for v in self.VOCES[self._modulo]],
                             "249 OK VOICE LIST SENT")
            else:
                if linea.startswith("SET self OUTPUT_MODULE "):
                    self._modulo = linea.split()[-1]
                self._enviar("200 OK")


@pytest.fixture
def demonio():
    return Demonio()


@pytest.fixture
def motor(demonio):
    uno = voz_speechd.SintetizadorSpeechd(demonio.abrir)
    yield uno
    uno.cerrar()


def test_cumple_el_contrato_de_los_motores(motor):
    assert motores_voz.comprobar_contrato(motor) == []


def test_ofrece_las_voces_de_todos_los_sintetizadores(motor):
    """Sin las variantes de espeak, que son miles de repeticiones."""
    assert motor.voces() == ["English (espeak-ng)", "Spanish (Spain) (espeak-ng)",
                             "eses-male1 (openevv)"]
    assert motor.voz_para_idioma("es-ES") == "Spanish (Spain) (espeak-ng)"


def test_sin_elegir_voz_manda_el_sintetizador_de_siempre(motor, monkeypatch):
    """Aunque otro sintetizador tenga una voz del mismo país y este no."""
    monkeypatch.setattr(voz_speechd, "idioma_del_sistema", lambda: "es-MX")
    assert motor.voz_actual() == "Spanish (Spain) (espeak-ng)"


def test_elegir_voz_pone_su_sintetizador(motor, demonio):
    assert motor.elegir_voz("eses-male1 (openevv)")
    assert demonio.ordenes[-2:] == ["SET self OUTPUT_MODULE openevv",
                                    "SET self SYNTHESIS_VOICE eses-male1"]
    assert motor.voz_actual() == "eses-male1 (openevv)"


def test_las_escalas_de_sapi_pasan_a_las_suyas(motor, demonio):
    motor.establecer_velocidad(-4)
    motor.establecer_volumen(100)
    assert demonio.ordenes[-2:] == ["SET self RATE -40", "SET self VOLUME 100"]


def test_la_lectura_sabe_cuando_acaba_cada_frase(motor, demonio):
    assert motor.decir("Una frase.")
    assert motor.hablando
    demonio.terminar_frase()
    for _intento in range(500):
        if not motor.hablando:
            break
        threading.Event().wait(0.01)
    assert not motor.hablando


def test_pausar_calla_y_continuar_repite_la_frase(motor, demonio):
    motor.decir("Una frase.")
    motor.pausar()
    assert demonio.ordenes[-1] == "CANCEL self"
    assert motor.pausada and motor.hablando
    motor.continuar()
    assert not motor.pausada
    assert demonio.textos == ["Una frase.", "Una frase."]


def test_detener_estando_en_pausa_no_deja_nada_pendiente(motor, demonio):
    motor.decir("Una frase.")
    motor.pausar()
    motor.detener()
    motor.continuar()
    assert demonio.textos == ["Una frase."]


def test_el_texto_del_libro_llega_intacto(motor, demonio):
    motor.decir("a < b & c\n.\nfin")
    assert demonio.textos == ["a < b & c\n..\nfin"]
    assert "SET self SSML_MODE off" in demonio.ordenes


def test_con_tono_va_marcado_y_escapado(motor, demonio):
    motor.decir(motor.con_tono("a < b", 4), con_marcas=True)
    assert demonio.textos == ['<speak><prosody pitch="+20%">a &lt; b</prosody></speak>']
    assert "SET self SSML_MODE on" in demonio.ordenes


def test_sin_servicio_no_rompe_y_dice_por_que():
    def nadie():
        raise FileNotFoundError("no hay socket")

    motor = voz_speechd.SintetizadorSpeechd(nadie)
    assert not motor.disponible
    assert not motor.decir("hola")
    assert not motor.hablando
    assert "speech-dispatcher" in motor.problema()


def test_cada_plataforma_tiene_su_sintetizador():
    tipo = type(voz.crear_sintetizador())
    if sys.platform.startswith("linux"):
        assert tipo is voz_speechd.SintetizadorSpeechd
    else:
        assert tipo is voz.Sintetizador
