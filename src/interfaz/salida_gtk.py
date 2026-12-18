# -*- coding: utf-8 -*-
"""Lo que se le dice al lector de pantalla en Linux, por la accesibilidad de GTK.

``accessible_output2`` y las regiones activas son de Windows.  En Linux el
camino es otro: se pide al control con el foco que emita una notificación de
accesibilidad, que Orca recibe y dice con su voz y su línea braille.  No hace
falta ninguna biblioteca nueva: se usa la GTK que wxPython ya tiene cargada.

wxPython no da acceso al objeto accesible, así que se llega a él con
``ctypes``.  Y el control se le pregunta a GTK y no a wx porque
``GetHandle()`` no devuelve aquí un ``GtkWidget``.
"""

from __future__ import annotations

import ctypes

from nucleo.registro import obtener_registro

log = obtener_registro(__name__)

#: Valores de ``AtkLive``: esperar a que el lector termine, o cortarle.
_EDUCADO = 1
_URGENTE = 2


class _Lista(ctypes.Structure):
    """Un nodo de ``GList``."""


_Lista._fields_ = [("dato", ctypes.c_void_p),
                   ("siguiente", ctypes.POINTER(_Lista)),
                   ("anterior", ctypes.POINTER(_Lista))]


def nombrar(control, nombre: str) -> None:
    """Le pone a un control de wx su nombre accesible.

    :param control: Control de wxPython sobre GTK.
    :param nombre: Lo que tiene que anunciar el lector de pantalla.
    """
    puntero = ctypes.c_void_p
    gtk = ctypes.CDLL("libgtk-3.so.0")
    gobject = ctypes.CDLL("libgobject-2.0.so.0")
    atk = ctypes.CDLL("libatk-1.0.so.0")
    for funcion in (gtk.gtk_bin_get_child, gtk.gtk_widget_get_accessible):
        funcion.argtypes = [puntero]
        funcion.restype = puntero
    gobject.g_type_name_from_instance.argtypes = [puntero]
    gobject.g_type_name_from_instance.restype = ctypes.c_char_p
    atk.atk_object_set_name.argtypes = [puntero, ctypes.c_char_p]

    widget = int(control.GetGtkWidget())
    # Los que tienen barras de desplazamiento van dentro de una caja, y el
    # foco no lo coge la caja sino lo de dentro.
    if gobject.g_type_name_from_instance(widget) == b"GtkScrolledWindow":
        widget = gtk.gtk_bin_get_child(widget)
    atk.atk_object_set_name(gtk.gtk_widget_get_accessible(widget), nombre.encode("utf-8"))


class SalidaGtk:
    """Habla con el lector de pantalla como :class:`anuncios.SalidaAutomatica`.

    :raises OSError: Si no están las bibliotecas de GTK.
    :raises RuntimeError: Si su versión no sabe emitir avisos.
    """

    def __init__(self) -> None:
        puntero = ctypes.c_void_p
        gtk = ctypes.CDLL("libgtk-3.so.0")
        self._glib = ctypes.CDLL("libglib-2.0.so.0")
        self._gobject = ctypes.CDLL("libgobject-2.0.so.0")
        atk = ctypes.CDLL("libatk-1.0.so.0")
        gtk.gtk_window_list_toplevels.restype = ctypes.POINTER(_Lista)
        gtk.gtk_window_list_toplevels.argtypes = []
        for funcion in (gtk.gtk_window_is_active, gtk.gtk_widget_get_visible):
            funcion.argtypes = [puntero]
        for funcion in (gtk.gtk_window_get_focus, gtk.gtk_widget_get_accessible):
            funcion.argtypes = [puntero]
            funcion.restype = puntero
        self._glib.g_list_free.argtypes = [ctypes.POINTER(_Lista)]
        atk.atk_object_get_type.restype = ctypes.c_size_t
        self._gobject.g_signal_lookup.argtypes = [ctypes.c_char_p, ctypes.c_size_t]
        self._gobject.g_type_class_ref.argtypes = [ctypes.c_size_t]
        self._gobject.g_type_class_ref.restype = puntero
        self._gtk = gtk
        # Las señales de una clase no existen hasta que la clase se crea.
        tipo = atk.atk_object_get_type()
        self._gobject.g_type_class_ref(tipo)
        # ``notification`` llegó con ATK 2.50; antes solo había
        # ``announcement``, que no distingue si debe cortar.
        for senal in (b"notification", b"announcement"):
            if self._gobject.g_signal_lookup(senal, tipo):
                self._senal = senal
                break
        else:
            raise RuntimeError("esta versión de ATK no sabe emitir avisos")

    def _control(self) -> int | None:
        """El control con el foco de la ventana activa (o la ventana)."""
        primero = self._gtk.gtk_window_list_toplevels()
        nodo, visible = primero, None
        try:
            while nodo:
                ventana = nodo.contents.dato
                if self._gtk.gtk_widget_get_visible(ventana):
                    if self._gtk.gtk_window_is_active(ventana):
                        return self._gtk.gtk_window_get_focus(ventana) or ventana
                    visible = visible or ventana
                nodo = nodo.contents.siguiente
            return visible
        finally:
            self._glib.g_list_free(primero)

    def speak(self, texto: str, interrupt: bool = True) -> None:
        """Entrega el aviso al lector de pantalla."""
        control = self._control()
        if not control:
            raise RuntimeError("no hay ninguna ventana desde la que avisar")
        objeto = ctypes.c_void_p(self._gtk.gtk_widget_get_accessible(control))
        argumentos = [ctypes.c_char_p(texto.encode("utf-8"))]
        if self._senal == b"notification":
            argumentos.append(ctypes.c_int(_URGENTE if interrupt else _EDUCADO))
        self._gobject.g_signal_emit_by_name(objeto, self._senal, *argumentos)

    def braille(self, texto: str) -> None:
        """Nada que hacer: el lector ya lleva el aviso a la línea braille."""
