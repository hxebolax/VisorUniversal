# -*- coding: utf-8 -*-
"""Con qué suenan los avisos en cada plataforma."""

from __future__ import annotations

import sys

import pytest

from sonidos import gestor

wx = pytest.importorskip("wx")


def test_en_linux_suena_con_un_reproductor_y_en_windows_no(
        aplicacion, monkeypatch, tmp_path):
    lanzados = []

    class Proceso:
        def __init__(self, orden, **_ajustes):
            lanzados.append(orden)

        def poll(self):
            return 0

    monkeypatch.setattr(gestor.rutas, "ruta_sonidos", lambda: tmp_path)
    monkeypatch.setattr(gestor.shutil, "which", lambda nombre: "/usr/bin/" + nombre)
    monkeypatch.setattr(gestor.subprocess, "Popen", Proceso)

    sonidos = gestor.GestorSonidos()
    sonidos.reproducir("enlace")

    if sys.platform.startswith("linux"):
        assert lanzados == [["/usr/bin/pw-play", str(tmp_path / "enlace.wav")]]
    else:
        assert lanzados == []


def test_apagados_no_lanzan_nada(aplicacion, monkeypatch, tmp_path):
    lanzados = []
    monkeypatch.setattr(gestor.rutas, "ruta_sonidos", lambda: tmp_path)
    monkeypatch.setattr(gestor.subprocess, "Popen",
                        lambda *orden, **ajustes: lanzados.append(orden))

    gestor.GestorSonidos(activado=False).reproducir("enlace")

    assert lanzados == []
