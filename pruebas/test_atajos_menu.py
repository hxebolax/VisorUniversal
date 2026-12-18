# -*- coding: utf-8 -*-
"""Cómo se escriben los atajos en los menús de cada sistema."""

import pytest

from interfaz import atajos


@pytest.mark.parametrize("orden, escrito", [
    ("daisy_punto_anterior", "Ctrl+Alt+PageUp"),
    ("daisy_punto_siguiente", "Ctrl+Alt+PageDown"),
    ("ir_principio", "Ctrl+Home"),
    ("abrir", "Ctrl+O"),
])
def test_en_linux_van_los_nombres_que_entiende_gtk(monkeypatch, orden, escrito):
    monkeypatch.setattr("sys.platform", "linux")
    assert atajos.etiqueta_de_menu(orden).split("\t")[1] == escrito


@pytest.mark.parametrize("orden", ["pestana_siguiente", "pestana_anterior"])
def test_en_linux_el_tabulador_va_en_el_texto(monkeypatch, orden):
    """wxGTK no lo admite como atajo de menú y lo borraría."""
    monkeypatch.setattr("sys.platform", "linux")
    etiqueta = atajos.etiqueta_de_menu(orden)
    assert "\t" not in etiqueta
    assert etiqueta.endswith("(%s)" % atajos.orden(orden).atajo)


@pytest.mark.parametrize("orden", [d.identificador for d in atajos.ORDENES if d.atajo])
def test_en_windows_se_escriben_como_siempre(monkeypatch, orden):
    monkeypatch.setattr("sys.platform", "win32")
    assert atajos.etiqueta_de_menu(orden).split("\t")[1] == atajos.orden(orden).atajo
