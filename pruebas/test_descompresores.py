# -*- coding: utf-8 -*-
"""Con qué se abren los RAR y los 7z en cada plataforma."""

from __future__ import annotations

import sys

import pytest

from nucleo import descomprimir


def _solo(monkeypatch, *instalados):
    monkeypatch.setattr(descomprimir.shutil, "which",
                        lambda nombre: "/bin/" + nombre if nombre in instalados else None)
    monkeypatch.setattr(descomprimir, "ruta_del_7zip", lambda: "")


@pytest.mark.skipif(not sys.platform.startswith("linux"),
                    reason="los nombres alternativos solo se buscan en Linux")
@pytest.mark.parametrize("instalado, programa", [
    ("7z", "7z"), ("7zz", "7z"), ("bsdtar", "tar")])
def test_en_linux_valen_los_nombres_de_las_distribuciones(monkeypatch, instalado, programa):
    _solo(monkeypatch, instalado)
    assert descomprimir._ruta_de(programa) == "/bin/" + instalado
    assert descomprimir.hay_extractor()


def test_el_tar_de_gnu_no_cuenta_como_descompresor(monkeypatch):
    """En Windows ``tar`` es bsdtar y sí sabe de RAR; en Linux, no."""
    _solo(monkeypatch, "tar", "7zz")
    ruta = descomprimir._ruta_de("tar")
    if sys.platform.startswith("linux"):
        assert ruta == ""
        _solo(monkeypatch, "tar")
        assert not descomprimir.hay_extractor()
        assert "bsdtar" in descomprimir.motivo_de_fallo("album.cbr")
    else:
        assert ruta.endswith("tar") or ruta.lower().endswith("tar.exe")
        assert descomprimir._ruta_de("7z") == ""
