# -*- coding: utf-8 -*-
"""Bandeja y teclas globales donde el escritorio no las ofrece."""

from __future__ import annotations

import sys
from types import SimpleNamespace

import pytest

from interfaz import anuncios, bandeja, teclas_globales
from interfaz.dialogos.opciones import DialogoOpciones
from interfaz.ventana import VentanaPrincipal

wx = pytest.importorskip("wx")


@pytest.fixture
def ventana(configuracion):
    # Otros archivos de pruebas crean su propia aplicación.
    aplicacion = wx.App.Get() or wx.App(False)
    configuracion.establecer("teclas_globales_activas", False)
    configuracion.establecer("primer_uso_hecho", True)
    # La voz se prepara por COM la primera vez.  Si eso ocurre al construir una
    # página, dentro del mensaje de cambio de pestaña, Windows lo rechaza y
    # «faulthandler» lo anota como «fatal exception 0x8001010d».
    anuncios.obtener_voz()
    principal = VentanaPrincipal(configuracion, "pruebas")
    yield principal
    principal.Destroy()


def test_sin_bandeja_no_se_esconde_la_ventana(monkeypatch):
    """Sin icono no habría forma de volver a ella."""
    monkeypatch.setattr(bandeja, "disponible", lambda: False)
    escondida = []
    falsa = SimpleNamespace(icono_bandeja=None, Hide=lambda: escondida.append(True))

    VentanaPrincipal.esconder_en_bandeja(falsa)

    assert not escondida and falsa.icono_bandeja is None


def test_fuera_de_windows_no_se_intentan_las_teclas_globales(monkeypatch, configuracion):
    monkeypatch.setattr(teclas_globales, "disponibles", lambda: False)
    configuracion.establecer("teclas_globales_activas", True)
    registro = teclas_globales.Registro(SimpleNamespace(), lambda accion: None)

    assert registro.aplicar(configuracion) == 0
    assert registro.fallidas == {}


def test_las_teclas_globales_son_de_windows(monkeypatch):
    for sistema, hay in (("win32", True), ("linux", False)):
        monkeypatch.setattr(teclas_globales.sys, "platform", sistema)
        assert teclas_globales.disponibles() is hay


@pytest.mark.parametrize("teclas, hay_bandeja, titulo", [
    (True, True, "Teclas globales"),
    (False, True, "Al minimizar, quedarse en la bandeja"),
    (False, False, None),
])
def test_opciones_solo_ofrece_lo_que_funciona(ventana, monkeypatch, teclas, hay_bandeja, titulo):
    monkeypatch.setattr(teclas_globales, "disponibles", lambda: teclas)
    monkeypatch.setattr(bandeja, "disponible", lambda: hay_bandeja)
    dialogo = DialogoOpciones(ventana, ventana.configuracion, ventana.sonidos)
    try:
        nombres = [dialogo.cuaderno.GetPageText(n) for n in range(dialogo.cuaderno.GetPageCount())]
        de_la_pagina = {"Teclas globales", "Al minimizar, quedarse en la bandeja"}
        assert [n for n in nombres if n in de_la_pagina] == ([titulo] if titulo else [])
        if titulo:
            dialogo.cuaderno.SetSelection(nombres.index(titulo))
            assert dialogo.a_bandeja.IsShown()
            assert dialogo.globales_activas.IsShown() is teclas
            assert dialogo.lista_globales.IsShown() is teclas
    finally:
        dialogo.Destroy()
