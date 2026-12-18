# -*- coding: utf-8 -*-
"""Fuera de Windows la IA local usa el Ollama instalado en el sistema."""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import time

import pytest

from nucleo.ia import ollama

if sys.platform == "win32":

    def test_en_windows_sigue_siendo_el_portable():
        assert ollama.ejecutable() == ollama.carpeta_ollama() / "ollama.exe"
        assert not ollama.del_sistema()

else:

    def test_se_usa_el_del_sistema(monkeypatch, tmp_path):
        suyo = tmp_path / "ollama"
        suyo.touch()
        monkeypatch.setattr(ollama.shutil, "which", lambda nombre: str(suyo))
        assert ollama.instalado()
        assert ollama.ejecutable() == suyo

    def test_sin_el_se_dice_como_conseguirlo(monkeypatch):
        monkeypatch.setattr(ollama.shutil, "which", lambda nombre: None)
        gestor = ollama.Ollama()
        assert not ollama.instalado()
        for orden in (gestor.iniciar, gestor.instalar, gestor.ultima_version):
            with pytest.raises(ollama.ErrorOllama, match="ollama.com"):
                orden()
        assert not gestor.asegurar_en_marcha()

    def test_si_no_se_puede_ejecutar_se_explica(monkeypatch, tmp_path):
        roto = tmp_path / "ollama"
        roto.write_text("no es un programa", encoding="utf-8")
        monkeypatch.setattr(ollama.shutil, "which", lambda nombre: str(roto))
        monkeypatch.setattr(ollama.Ollama, "estado", lambda self: ollama.EstadoServidor())
        with pytest.raises(ollama.ErrorOllama):
            ollama.Ollama().iniciar()

    def test_se_sabe_quien_escucha_en_un_puerto():
        with socket.socket() as escucha:
            escucha.bind(("127.0.0.1", 0))
            escucha.listen()
            puerto = escucha.getsockname()[1]
            assert ollama.Ollama._pid_escuchando(puerto) == os.getpid()
        assert ollama.Ollama._pid_escuchando(puerto) == 0

    def test_el_servidor_nuestro_se_reconoce_por_su_almacen():
        """También el que quedó de otra sesión, del que no se guarda nada."""
        dormir = [sys.executable, "-c", "import time; time.sleep(30)"]
        for almacen, esperado in ((str(ollama.carpeta_modelos()), True), ("/otro/sitio", False)):
            proceso = subprocess.Popen(dormir, env=dict(os.environ, OLLAMA_MODELS=almacen))
            try:
                time.sleep(0.2)
                assert ollama.Ollama._es_nuestro(proceso.pid, "") is esperado
            finally:
                proceso.kill()
                proceso.wait()

    def test_al_parar_no_quedan_ayudantes():
        orden = ("import subprocess, sys, time; "
                 "h = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)']); "
                 "print(h.pid, flush=True); time.sleep(30)")
        padre = subprocess.Popen([sys.executable, "-c", orden], stdout=subprocess.PIPE,
                                 text=True, start_new_session=True)
        hijo = int(padre.stdout.readline())
        ollama.Ollama._matar_arbol(padre.pid, True)
        padre.wait(timeout=5)
        time.sleep(0.3)
        try:
            with open("/proc/%d/stat" % hijo) as estado:
                assert estado.read().split(") ")[1].startswith("Z")
        except FileNotFoundError:
            pass

    def test_se_mide_la_memoria():
        assert ollama.equipo().memoria_gb > 0
