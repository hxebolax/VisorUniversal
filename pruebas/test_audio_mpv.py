# -*- coding: utf-8 -*-
"""La reproducción fuera de Windows, sobre libmpv y sin tarjeta de sonido."""

from __future__ import annotations

import math
import struct
import subprocess
import sys
import time
import wave
from pathlib import Path

import pytest

from nucleo import audio

if sys.platform == "win32":

    def test_en_windows_sigue_sonando_con_bass():
        assert audio.Altavoz.__module__ == "nucleo.audio"

else:
    from nucleo import audio_mpv

    def test_fuera_de_windows_suena_con_libmpv():
        assert audio.Altavoz is audio_mpv.Altavoz
        assert audio.motivo_no_disponible is audio_mpv.motivo_no_disponible

    @pytest.mark.parametrize("modulo", ["nucleo.audio", "nucleo.audio_mpv"])
    def test_se_puede_importar_cualquiera_de_los_dos_primero(modulo):
        fuentes = str(Path(__file__).resolve().parent.parent / "src")
        orden = "import sys; sys.path.insert(0, sys.argv[1]); import %s" % modulo
        subprocess.run([sys.executable, "-c", orden, fuentes], check=True)

    def test_la_escala_de_velocidad_es_la_misma():
        for nombre in ("VELOCIDAD_NORMAL", "VELOCIDAD_MINIMA", "VELOCIDAD_MAXIMA"):
            assert getattr(audio_mpv, nombre) == getattr(audio, nombre)

    def test_sin_la_biblioteca_se_dice_cual_falta(monkeypatch):
        def no_esta():
            raise OSError("libmpv")

        monkeypatch.setattr(audio_mpv, "_cargar", no_esta)
        assert not audio.disponible()
        assert "libmpv" in audio.motivo_no_disponible()
        assert not audio.Altavoz().abrir(__file__)

    @pytest.fixture
    def altavoz(monkeypatch, tmp_path):
        if not audio_mpv.disponible():
            pytest.skip("no está libmpv")
        monkeypatch.setitem(audio_mpv.OPCIONES, "ao", "null")
        ruta = tmp_path / "tono con eñe.wav"
        with wave.open(str(ruta), "wb") as salida:
            salida.setnchannels(1)
            salida.setsampwidth(2)
            salida.setframerate(8000)
            salida.writeframes(b"".join(
                struct.pack("<h", int(8000 * math.sin(numero / 3)))
                for numero in range(8000 * 6)))
        aparato = audio.Altavoz()
        assert aparato.abrir(ruta)
        yield aparato
        aparato.cerrar()

    def test_abre_parado_y_sabe_cuanto_dura(altavoz):
        assert altavoz.abierto and not altavoz.sonando and not altavoz.terminado
        assert altavoz.duracion == pytest.approx(6.0, abs=0.05)
        assert altavoz.posicion == pytest.approx(0.0, abs=0.05)

    def test_al_saltar_la_posicion_ya_es_la_nueva(altavoz):
        for segundo in (4.25, 1.5, 3.0):
            altavoz.posicion = segundo
            assert altavoz.posicion == pytest.approx(segundo, abs=0.05)

    def test_suena_avanza_y_se_pausa(altavoz):
        altavoz.reproducir()
        time.sleep(0.6)
        assert altavoz.sonando and altavoz.posicion > 0.3
        altavoz.pausar()
        # libmpv tarda un instante en asentar la posición al pausar.
        time.sleep(0.3)
        parado = altavoz.posicion
        time.sleep(0.5)
        assert altavoz.posicion == pytest.approx(parado, abs=0.05)

    def test_la_velocidad_cambia_lo_que_avanza(altavoz):
        altavoz.velocidad = 250
        assert altavoz.velocidad_real() == pytest.approx(250)
        altavoz.reproducir()
        time.sleep(1.0)
        assert altavoz.posicion > 1.7

    def test_se_sabe_cuando_termina_y_se_puede_repetir(altavoz):
        altavoz.posicion = 5.8
        altavoz.reproducir()
        time.sleep(1.0)
        assert altavoz.terminado and not altavoz.sonando
        altavoz.reproducir()
        assert altavoz.posicion < 1.0 and not altavoz.terminado
