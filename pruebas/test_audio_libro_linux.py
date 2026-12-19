# -*- coding: utf-8 -*-
"""Grabar audio de un documento fuera de Windows."""

from __future__ import annotations

import shutil
import sys
import wave

import pytest

from nucleo import audio_libro, documento

if sys.platform == "win32":

    def test_en_windows_sigue_grabando_sapi():
        assert audio_libro.Locutor.__module__ == "nucleo.audio_libro"
        assert audio_libro._a_mp3.__module__ == "nucleo.audio_libro"

else:
    from nucleo import audio_libro_linux

    hace_falta_espeak = pytest.mark.skipif(not shutil.which("espeak-ng"),
                                           reason="no está espeak-ng")

    def test_sin_espeak_se_dice_que_instalar(monkeypatch):
        monkeypatch.setattr(audio_libro_linux.shutil, "which", lambda nombre: None)
        assert audio_libro.voces_para_grabar(None) == []
        assert not audio_libro.hay_codificador()
        with pytest.raises(RuntimeError, match="espeak-ng"):
            audio_libro.Locutor().preparar()

    @hace_falta_espeak
    def test_se_propone_la_voz_del_idioma_del_libro():
        assert audio_libro.voz_para_grabar("", "es-ES").endswith("(es)")
        assert "(en-" in audio_libro.voz_para_grabar("", "en-US")
        lectura = "Spanish (Latin America) (espeak-ng)"
        assert audio_libro.voz_para_grabar(lectura, "en").endswith("(es-419)")

    @hace_falta_espeak
    def test_graba_un_wav_que_dice_lo_que_dura(tmp_path):
        locutor = audio_libro.Locutor(audio_libro.voz_para_grabar("", "es"))
        locutor.preparar()
        destino = tmp_path / "uno.wav"
        locutor.abrir(destino)
        locutor.decir("Primera frase, con eñe.")
        primera = destino.stat().st_size
        locutor.decir("-v no es una orden, es texto.")
        locutor.soltar()
        with wave.open(str(destino)) as grabado:
            segundos = grabado.getnframes() / grabado.getframerate()
        assert 2 < segundos < 15
        assert destino.stat().st_size > primera

    @hace_falta_espeak
    def test_mas_deprisa_dura_menos(tmp_path):
        duraciones = []
        for velocidad in (50, 90):
            locutor = audio_libro.Locutor("", velocidad)
            locutor.preparar()
            destino = tmp_path / ("%d.wav" % velocidad)
            locutor.abrir(destino)
            locutor.decir("Una frase bastante larga para que la diferencia se note bien.")
            locutor.soltar()
            duraciones.append(audio_libro.duracion_de_wav(destino))
        assert duraciones[1] < duraciones[0] * 0.7

    def _libro():
        texto = "Primer capítulo. Dos frases.\nSegundo capítulo. Otras dos.\n"
        return documento.Documento(texto, [])

    @hace_falta_espeak
    def test_exporta_un_mp3_por_capitulo_y_uno_con_marcas(tmp_path):
        libro = _libro()
        corte = libro.texto.index("Segundo")
        capitulos = [audio_libro.Capitulo("Uno", 0, corte),
                     audio_libro.Capitulo("Dos", corte, len(libro.texto))]
        sueltos = audio_libro.exportar(libro, tmp_path / "a", capitulos)
        juntos = audio_libro.exportar(libro, tmp_path / "b", capitulos,
                                      un_solo_archivo=True, titulo="Libro")
        extension = ".mp3" if audio_libro.hay_codificador() else ".wav"
        assert [r.suffix for r in sueltos] == [extension] * 2
        assert juntos[0].suffix == extension
        assert all(r.stat().st_size > 1000 for r in sueltos + juntos[:1])
        if extension == ".mp3":
            assert b"CHAP" in juntos[0].read_bytes()[:4000]

    @hace_falta_espeak
    def test_el_grabador_de_frases_de_daisy(tmp_path):
        grabar = audio_libro.grabador_de_frases()
        comienzos, total = grabar(["Una.", "Dos.", "Tres."], tmp_path / "c.wav")
        grabar.soltar()
        assert len(comienzos) == 3 and comienzos[0] == 0
        assert comienzos == sorted(comienzos) and total > comienzos[-1]
