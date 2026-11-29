# -*- coding: utf-8 -*-
"""El lote de «describir todas las imágenes» no se rinde por cortes sueltos.

Es el caso real que motivó la 1.4.0: con un filtro de red cortando conexiones,
tres fallos seguidos bastaban para abandonar un libro de doscientas imágenes en
la séptima.  Aquí un servicio falso falla a ratos y se comprueba que el lote
sigue, que las que fallan se vuelven a intentar al final y que se cuentan bien.
"""

from __future__ import annotations

import pytest
import wx

from nucleo.marcas import Marca, TipoMarca


class _ServicioCaprichoso:
    """Falla la primera vez con las imágenes que se le digan."""

    def __init__(self, fallan_una_vez=(), fallan_siempre=()):
        self.fallan_una_vez = set(fallan_una_vez)
        self.fallan_siempre = set(fallan_siempre)
        self.vistas: list[str] = []

    def describir(self, datos, referencia, prompt=None, contexto="", cancelar=None,
                  al_reintentar=None):
        self.vistas.append(referencia)
        if referencia in self.fallan_siempre:
            raise RuntimeError("el modelo no admite imágenes")
        if referencia in self.fallan_una_vez:
            self.fallan_una_vez.discard(referencia)
            raise ConnectionError("la conexión se ha cortado varias veces seguidas")
        return "Descripción de %s" % referencia

    def descripcion_del_modelo(self):
        return "modelo de prueba"

    def motivo_no_disponible(self):
        return ""


@pytest.fixture
def dialogo(aplicacion, configuracion, monkeypatch):
    from interfaz.dialogos import ia
    from nucleo.descripciones import Coleccion

    monkeypatch.setattr(wx, "MessageBox", lambda *a, **k: wx.OK)
    marcas = [Marca(TipoMarca.IMAGEN, numero * 10, "", "img%d.png" % numero, 0, 5)
              for numero in range(12)]
    ventana = ia.DialogoDescribirTodo(None, marcas, configuracion, Coleccion(),
                                      lambda marca: b"\x89PNG", lambda marca: "")
    ventana.ESPERA_SEGUNDA_VUELTA = 0
    yield ventana
    ventana.Destroy()


def _atender():
    for _vuelta in range(50):
        wx.SafeYield()


def test_los_cortes_sueltos_se_recuperan_en_la_segunda_vuelta(dialogo):
    # Cuatro seguidas fallan una vez: antes, con tres, se abandonaba el libro.
    servicio = _ServicioCaprichoso(fallan_una_vez={"img2.png", "img3.png", "img4.png",
                                                   "img5.png"})
    dialogo.servicio = servicio
    dialogo._trabajo(list(dialogo.marcas), None, 0)
    _atender()
    assert dialogo.hechas == 12
    assert dialogo.fallidas == 0
    assert len(dialogo.coleccion) == 12
    # Las cuatro se han intentado dos veces: una en cada vuelta.
    assert servicio.vistas.count("img3.png") == 2


def test_lo_que_falla_siempre_se_cuenta_como_fallido(dialogo):
    servicio = _ServicioCaprichoso(fallan_siempre={"img7.png"})
    dialogo.servicio = servicio
    dialogo._trabajo(list(dialogo.marcas), None, 0)
    _atender()
    assert dialogo.hechas == 11
    assert dialogo.fallidas == 1


def test_un_fallo_que_no_se_arregla_acaba_abandonando(dialogo):
    """Si todo falla —una clave mala—, se para en vez de insistir con doscientas."""
    servicio = _ServicioCaprichoso(fallan_siempre={m.referencia for m in dialogo.marcas})
    dialogo.servicio = servicio
    dialogo._trabajo(list(dialogo.marcas), None, 0)
    _atender()
    assert len(servicio.vistas) == dialogo.FALLOS_SEGUIDOS
    assert dialogo.hechas == 0
    assert dialogo.fallidas == dialogo.FALLOS_SEGUIDOS
