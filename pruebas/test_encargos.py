# -*- coding: utf-8 -*-
"""Qué hace la ventana ya abierta cuando otra copia le deja un encargo."""

from __future__ import annotations

import sys
from types import SimpleNamespace

from interfaz.ventana import VentanaPrincipal
from nucleo import instancia


def test_el_encargo_trae_la_ventana_y_abre_el_libro(monkeypatch):
    """Fuera de Windows, además, pide la atención del escritorio."""
    hecho = []
    ventana = SimpleNamespace(
        traer_al_frente=lambda: hecho.append("frente"),
        RequestUserAttention=lambda: hecho.append("atencion"),
        abrir_libro=lambda ruta: hecho.append(ruta))
    monkeypatch.setattr(instancia, "recoger_encargo", lambda: "libro.epub")

    VentanaPrincipal._al_revisar_encargos(ventana, None)

    if sys.platform == "win32":
        assert hecho == ["frente", "libro.epub"]
    else:
        assert hecho == ["frente", "atencion", "libro.epub"]
