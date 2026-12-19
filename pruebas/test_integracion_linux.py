# -*- coding: utf-8 -*-
"""«Abrir con» en los gestores de archivos de Linux.

Nunca se escribe en la carpeta del usuario: ``XDG_DATA_HOME`` va a una temporal.
"""

from __future__ import annotations

import shutil
import subprocess
import sys

import pytest

from nucleo import integracion

if sys.platform == "win32":

    def test_en_windows_sigue_siendo_el_registro():
        assert integracion.aplicar.__module__ == "nucleo.integracion"

else:
    from nucleo import integracion_linux

    @pytest.fixture(autouse=True)
    def datos(monkeypatch, tmp_path):
        monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
        monkeypatch.setenv("VISOR_LANZADOR", "/opt/mi visor/VisorUniversal.sh")
        return tmp_path

    def _entrada(datos):
        return (datos / "applications" / "visoruniversal.desktop").read_text("utf-8")

    def test_la_pagina_de_opciones_se_ofrece():
        assert integracion.disponible()
        assert integracion.aplicar is integracion_linux.aplicar

    def test_solo_los_tipos_pedidos(datos):
        assert integracion.aplicar([".epub", ".pdf", "nada"])
        texto = _entrada(datos)
        assert "\nMimeType=application/epub+zip;application/pdf;\n" in texto
        assert '\nExec="/opt/mi visor/VisorUniversal.sh" %f\n' in texto

    def test_los_formatos_sin_tipo_conocido_llevan_uno_propio(datos):
        integracion.aplicar([".bra", ".epub"])
        propios = (datos / "mime" / "packages" / "visoruniversal.xml").read_text("utf-8")
        assert 'pattern="*.bra"' in propios and "epub" not in propios
        assert "application/x-visoruniversal-bra" in _entrada(datos)

    def test_quitar_no_deja_rastro(datos):
        integracion.aplicar([".bra"])
        assert integracion.quitar()
        assert not list(datos.rglob("visoruniversal*"))

    @pytest.mark.parametrize("pedido", [([], True, True), ([".epub"], False, False)])
    def test_sin_nada_que_pedir_se_quita(datos, pedido):
        integracion.aplicar([".epub"])
        integracion.aplicar(*pedido)
        assert not list(datos.rglob("visoruniversal.desktop"))

    def test_solo_se_rehace_si_el_programa_se_ha_movido(monkeypatch, datos):
        integracion.aplicar([".epub"])
        assert not integracion.revisar([".epub"])
        monkeypatch.setenv("VISOR_LANZADOR", "/otro/sitio/VisorUniversal.sh")
        assert integracion.revisar([".epub"])
        assert "/otro/sitio/" in _entrada(datos)

    def test_el_de_nix_se_nombra_por_el_perfil(monkeypatch):
        monkeypatch.setenv("VISOR_LANZADOR", "/nix/store/abc-visor/bin/visoruniversal")
        monkeypatch.setattr(integracion_linux.shutil, "which",
                            lambda nombre: "/home/yo/.nix-profile/bin/" + nombre)
        assert integracion_linux.ejecutable() == "/home/yo/.nix-profile/bin/visoruniversal"

    def test_una_ruta_con_signos_raros_va_entre_comillas(monkeypatch, datos):
        monkeypatch.setenv("VISOR_LANZADOR", '/a $b "c" 100%/v.sh')
        integracion.aplicar([".epub"])
        assert 'Exec="/a \\\\$b \\\\"c\\\\" 100%%/v.sh" %f' in _entrada(datos)

    @pytest.mark.skipif(not shutil.which("desktop-file-validate"),
                        reason="no está desktop-file-validate")
    def test_el_archivo_cumple_el_estandar(datos):
        integracion.aplicar([".epub", ".bra"])
        ruta = datos / "applications" / "visoruniversal.desktop"
        subprocess.run(["desktop-file-validate", str(ruta)], check=True)
