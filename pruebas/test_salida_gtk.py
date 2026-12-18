# -*- coding: utf-8 -*-
"""Cómo se avisa al lector de pantalla fuera de Windows."""

from __future__ import annotations

import ctypes
import sys
from types import SimpleNamespace

import pytest

from interfaz import anuncios
from interfaz.ventana import VentanaPrincipal

wx = pytest.importorskip("wx")


def test_cada_plataforma_usa_su_salida(monkeypatch):
    monkeypatch.setattr(anuncios, "_voz_intentada", False)
    monkeypatch.setattr(anuncios, "_voz_compartida", None)
    monkeypatch.setattr(anuncios, "SalidaAutomatica", lambda: "windows")

    voz = anuncios.obtener_voz()

    if sys.platform.startswith("linux"):
        assert type(voz).__name__ == "SalidaGtk"
    else:
        assert voz == "windows"


@pytest.mark.parametrize("linea, mensaje, fuera_de_windows", [
    ("Capítulo dos", "Encabezado.", "Capítulo dos. Encabezado."),
    ("Termina en punto.", "Enlace.", "Termina en punto. Enlace."),
    ("Capítulo dos", "Capítulo dos", "Capítulo dos"),
    ("", "Principio.", "Principio."),
])
def test_al_saltar_se_dice_la_linea_donde_hace_falta(linea, mensaje, fuera_de_windows):
    """En Windows la lee el lector al moverse el cursor; Orca, no."""
    ventana = SimpleNamespace(lector=SimpleNamespace(linea_actual=lambda: linea))

    dicho = VentanaPrincipal._con_la_linea(ventana, mensaje)

    assert dicho == (mensaje if sys.platform == "win32" else fuera_de_windows)


def test_el_aviso_sale_como_notificacion_de_accesibilidad():
    """Fuera de Linux se comprueba que este camino no se toca."""
    if not sys.platform.startswith("linux"):
        assert "interfaz.salida_gtk" not in sys.modules
        return
    from interfaz.salida_gtk import SalidaGtk

    aplicacion = wx.App.Get() or wx.App(False)
    marco = wx.Frame(None)
    marco.Show()
    wx.SafeYield()
    try:
        salida = SalidaGtk()
        recibido = []
        firma = [None, ctypes.c_void_p, ctypes.c_char_p]
        if salida._senal == b"notification":
            firma.append(ctypes.c_int)
        oyente = ctypes.CFUNCTYPE(*firma, ctypes.c_void_p)(
            lambda *datos: recibido.append(datos[1].decode("utf-8")))
        objeto = salida._gtk.gtk_widget_get_accessible(salida._control())
        salida._gobject.g_signal_connect_data(
            ctypes.c_void_p(objeto), salida._senal, oyente, None, None, 0)

        salida.speak("Encabezado de nivel 1: «índice»")

        assert recibido == ["Encabezado de nivel 1: «índice»"]
    finally:
        marco.Destroy()
        del aplicacion
