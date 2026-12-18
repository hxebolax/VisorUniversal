# -*- coding: utf-8 -*-
"""Lo que dicen las opciones cuando Tesseract no está."""

from __future__ import annotations

import sys
from types import SimpleNamespace

import pytest

from interfaz.dialogos import idiomas_ocr, opciones
from nucleo import tesseract

wx = pytest.importorskip("wx")


@pytest.fixture
def sin_tesseract(monkeypatch):
    monkeypatch.setattr(tesseract, "ejecutable", lambda: None)
    avisos, abiertos = [], []
    monkeypatch.setattr(wx, "MessageBox", lambda texto, *resto: avisos.append(texto))

    class Gestor:
        def __init__(self, *argumentos):
            abiertos.append(True)

        def __enter__(self):
            return self

        def __exit__(self, *fallo):
            return False

        def ShowModal(self):
            return wx.ID_OK

    monkeypatch.setattr(idiomas_ocr, "DialogoIdiomasOCR", Gestor)
    dialogo = SimpleNamespace(
        configuracion=None, etiqueta_tesseract=SimpleNamespace(SetLabel=lambda texto: None),
        Layout=lambda: None, _estado_de_tesseract=lambda: "")
    opciones.DialogoOpciones._al_idiomas_tesseract(dialogo, None)
    return avisos, abiertos


if sys.platform == "win32":

    def test_en_windows_se_abre_el_gestor_como_siempre(sin_tesseract):
        avisos, abiertos = sin_tesseract
        assert abiertos and not avisos
        assert opciones.DialogoOpciones._estado_de_tesseract(None) == "Tesseract: no disponible."

else:

    def test_no_se_ofrece_descargar_idiomas_que_no_servirian(sin_tesseract):
        avisos, abiertos = sin_tesseract
        assert not abiertos
        assert "tesseract-ocr" in avisos[0]

    def test_el_estado_dice_como_instalarlo(sin_tesseract):
        assert "tesseract-ocr" in opciones.DialogoOpciones._estado_de_tesseract(None)
