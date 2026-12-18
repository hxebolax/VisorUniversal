# -*- coding: utf-8 -*-
"""El nombre que oye quien llega a un control con el lector de pantalla."""

from __future__ import annotations

import ctypes
import sys

import pytest

from interfaz.accesible import etiquetar

wx = pytest.importorskip("wx")

#: Cómo crear cada tipo de control que se etiqueta.
CONTROLES = {
    "texto": lambda p: wx.TextCtrl(p, style=wx.TE_MULTILINE | wx.TE_READONLY),
    "línea": lambda p: wx.TextCtrl(p),
    "número": lambda p: wx.SpinCtrl(p),
    "desplegable": lambda p: wx.Choice(p),
    "lista": lambda p: wx.ListBox(p),
    "casillas": lambda p: wx.CheckListBox(p),
    "deslizador": lambda p: wx.Slider(p),
}


def _nombre_en_atk(control) -> str:
    """Lo que ATK contestaría al lector de pantalla."""
    puntero = ctypes.c_void_p
    gtk = ctypes.CDLL("libgtk-3.so.0")
    atk = ctypes.CDLL("libatk-1.0.so.0")
    gobject = ctypes.CDLL("libgobject-2.0.so.0")
    gtk.gtk_bin_get_child.argtypes = gtk.gtk_widget_get_accessible.argtypes = [puntero]
    gtk.gtk_bin_get_child.restype = gtk.gtk_widget_get_accessible.restype = puntero
    gobject.g_type_name_from_instance.argtypes = [puntero]
    gobject.g_type_name_from_instance.restype = ctypes.c_char_p
    atk.atk_object_get_name.argtypes = [puntero]
    atk.atk_object_get_name.restype = ctypes.c_char_p
    widget = int(control.GetGtkWidget())
    if gobject.g_type_name_from_instance(widget) == b"GtkScrolledWindow":
        widget = gtk.gtk_bin_get_child(widget)
    return (atk.atk_object_get_name(gtk.gtk_widget_get_accessible(widget)) or b"").decode()


@pytest.mark.parametrize("tipo", CONTROLES)
def test_el_control_etiquetado_tiene_nombre(tipo):
    # Otros archivos de pruebas crean su propia aplicación y la de la sesión
    # puede haber dejado de existir.
    aplicacion = wx.App.Get() or wx.App(False)
    ventana = wx.Frame(None)
    try:
        control = etiquetar(CONTROLES[tipo](wx.Panel(ventana)), "&Velocidad de lectura:")
        if sys.platform.startswith("linux"):
            assert _nombre_en_atk(control) == "Velocidad de lectura"
        else:
            assert control.GetName() == "Velocidad de lectura"
    finally:
        ventana.Destroy()
