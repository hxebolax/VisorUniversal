# -*- coding: utf-8 -*-
"""Lo que se aconseja cuando no hay con qué reconocer depende del sistema."""

import pytest

from formatos import ocr
from nucleo import tesseract


@pytest.fixture
def sin_tesseract(monkeypatch):
    monkeypatch.setattr(tesseract, "ejecutable", lambda: None)


@pytest.mark.parametrize("modo", ["auto", "tesseract", "windows"])
def test_en_linux_no_se_aconseja_nada_de_windows(monkeypatch, sin_tesseract, modo):
    monkeypatch.setattr("sys.platform", "linux")
    aviso = ocr.motivo_sin_ocr(modo)
    assert "winsdk" not in aviso
    assert "data\\tesseract" not in aviso


@pytest.mark.parametrize("modo", ["auto", "tesseract"])
def test_en_linux_se_dice_que_paquetes_instalar(monkeypatch, sin_tesseract, modo):
    monkeypatch.setattr("sys.platform", "linux")
    assert "tesseract-ocr-spa" in ocr.motivo_sin_ocr(modo)


@pytest.mark.parametrize("modo, consejo", [
    ("auto", "winsdk"), ("windows", "winsdk"), ("tesseract", "data\\tesseract")])
def test_en_windows_el_consejo_es_el_de_siempre(monkeypatch, sin_tesseract, modo, consejo):
    monkeypatch.setattr("sys.platform", "win32")
    assert consejo in ocr.motivo_sin_ocr(modo)
