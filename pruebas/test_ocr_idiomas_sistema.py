# -*- coding: utf-8 -*-
"""Idiomas descargados cuando el Tesseract es el del sistema."""

import subprocess
import sys

import pytest

from nucleo import tesseract


@pytest.fixture
def equipo(tmp_path, monkeypatch):
    """Un Tesseract del sistema con «spa», y «fra» descargado desde el programa."""
    sistema = tmp_path / "sistema"
    (sistema / "configs").mkdir(parents=True)
    (sistema / "configs" / "tsv").write_text("tessedit_create_tsv 1", encoding="utf-8")
    (sistema / "spa.traineddata").write_bytes(b"spa")
    propia = tmp_path / "datos" / "tessdata"
    propia.mkdir(parents=True)
    (propia / "fra.traineddata").write_bytes(b"fra")

    monkeypatch.setattr(tesseract, "carpeta", lambda: tmp_path / "datos")
    monkeypatch.setattr(tesseract, "ejecutable", lambda: tmp_path / "bin" / "tesseract")

    def listar(orden, **_resto):
        salida = 'List of available languages in "%s/" (1):\nspa\n' % sistema
        return subprocess.CompletedProcess(orden, 0, salida, "")

    monkeypatch.setattr(tesseract.subprocess, "run", listar)
    return sistema, propia


if sys.platform == "win32":

    def test_en_windows_la_carpeta_propia_sigue_mandando(equipo):
        _sistema, propia = equipo
        assert tesseract.instalados() == ["fra"]
        assert tesseract.directorio_datos_tesseract() == propia

    def test_en_windows_sin_portable_no_se_quita_nada(equipo):
        assert tesseract.quitables() == []

else:

    def test_solo_se_quita_lo_descargado(equipo):
        assert tesseract.quitables() == ["fra"]

    def test_el_boton_quita_lo_descargado_y_deja_lo_del_sistema(equipo, monkeypatch):
        import wx
        from unittest.mock import MagicMock

        from interfaz.dialogos import idiomas_ocr

        avisos = []
        monkeypatch.setattr(idiomas_ocr.wx, "MessageBox",
                            lambda texto, *a, **k: avisos.append(texto) or wx.YES)
        app = wx.App.Get() or wx.App(False)
        dialogo = idiomas_ocr.DialogoIdiomasOCR(None, MagicMock(
            obtener=lambda clave, defecto=None: "spa+fra"))
        try:
            assert dialogo.boton_quitar.IsEnabled()
            dialogo._al_quitar(None)
            assert "Français" in avisos[-1] and "Español" not in avisos[-1]
            assert tesseract.instalados() == ["spa"]
            assert not dialogo.boton_quitar.IsEnabled()
            dialogo.lista_puestos.Check(0, True)
            dialogo._al_quitar(None)
            assert "gestor de" in avisos[-1]
            assert tesseract.instalados() == ["spa"]
        finally:
            dialogo.Destroy()

    def test_bajar_un_idioma_no_esconde_los_del_sistema(equipo):
        assert tesseract.instalados() == ["fra", "spa"]

    def test_tesseract_recibe_una_carpeta_con_todo(equipo):
        datos = tesseract.directorio_datos_tesseract()
        assert (datos / "spa.traineddata").read_bytes() == b"spa"
        assert (datos / "fra.traineddata").read_bytes() == b"fra"
        assert (datos / "configs" / "tsv").is_file()

    def test_al_quitar_un_idioma_desaparece_de_la_carpeta_junta(equipo):
        _sistema, propia = equipo
        (propia / "cat.traineddata").write_bytes(b"cat")
        tesseract.directorio_datos_tesseract()
        tesseract.quitar_idioma("cat")
        datos = tesseract.directorio_datos_tesseract()
        assert sorted(a.stem for a in datos.glob("*.traineddata")) == ["fra", "spa"]

    def test_el_descargado_gana_al_del_sistema(equipo):
        _sistema, propia = equipo
        (propia / "spa.traineddata").write_bytes(b"preciso")
        datos = tesseract.directorio_datos_tesseract()
        assert (datos / "spa.traineddata").read_bytes() == b"preciso"

    def test_sin_nada_descargado_no_se_pasa_carpeta(equipo):
        _sistema, propia = equipo
        (propia / "fra.traineddata").unlink()
        assert tesseract.directorio_datos_tesseract() is None
