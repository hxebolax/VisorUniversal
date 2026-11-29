# -*- coding: utf-8 -*-
"""Las ventanas de exportar e importar un paquete ``.vupaq``.

Un paquete junta un documento con todo lo que se ha hecho en él (ver
:mod:`nucleo.paquete`).  Las dos ventanas dejan elegir **qué** partes van o se
traen —todo viene marcado, que es lo que se quiere casi siempre—, porque hay
casos en que no: mandar a alguien las notas de un libro que ya tiene, sin el
libro; o traer las descripciones de las imágenes sin pisar por dónde iba uno.
"""

from __future__ import annotations

import os
from pathlib import Path

import wx

from interfaz.accesible import etiquetar, fila_etiquetada
from interfaz.dialogos import ayuda_opcion
from nucleo import paquete
from nucleo.idioma import _

MARGEN = 8


def carpeta_de_importados(configuracion) -> str:
    """Dónde se guardan los documentos que llegan en un paquete.

    Por omisión, «Visor Universal» dentro de Documentos: es donde se busca
    un archivo cuando se quiere encontrar, y no dentro de la carpeta del
    programa, que en un pendrive se pierde al cambiar de equipo.
    """
    guardada = str(configuracion.obtener("paquete_carpeta_importados", "") or "")
    if guardada:
        return guardada
    documentos = Path(os.path.expanduser("~")) / "Documents"
    try:
        from ctypes import create_unicode_buffer, windll

        bufer = create_unicode_buffer(260)
        # CSIDL_PERSONAL = 5: la carpeta Documentos de verdad, aunque se haya
        # movido a otra unidad o se llame distinto en otro idioma.
        if windll.shell32.SHGetFolderPathW(None, 5, None, 0, bufer) == 0 and bufer.value:
            documentos = Path(bufer.value)
    except Exception:
        pass
    return str(documentos / "Visor Universal")


class DialogoExportarPaquete(wx.Dialog):
    """Elige qué se mete en el paquete.

    :param cuantos: ``{parte: texto}`` con lo que hay de cada parte, para que
                    la casilla diga «12 marcadores» y no solo «Marcadores».
    """

    def __init__(self, padre, titulo: str, cuantos: dict) -> None:
        super().__init__(padre, title=_("Exportar un paquete con todo"),
                         style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        contenedor = wx.BoxSizer(wx.VERTICAL)
        contenedor.Add(wx.StaticText(self, label=_(
            "Un paquete junta «%s» con todo lo que has hecho en él, en un solo archivo\n"
            "que se abre en otro equipo con el Visor Universal o en el teléfono con Lector\n"
            "Universal, y deja el libro como lo tenías.") % titulo), 0, wx.ALL, MARGEN)
        contenedor.Add(wx.StaticText(self, label=_("Qué se mete en el paquete:")),
                       0, wx.LEFT | wx.RIGHT | wx.TOP, MARGEN)
        nombres = paquete.nombres_de_partes()
        self.casillas: dict[str, wx.CheckBox] = {}
        letras = {"documento": "&d", "lectura": "&p", "anotaciones": "&m",
                  "descripciones": "&s", "pronunciacion": "p&r", "correcciones": "&c"}
        for parte in paquete.PARTES:
            rotulo = nombres[parte]
            if cuantos.get(parte):
                rotulo = "%s (%s)" % (rotulo, cuantos[parte])
            rotulo = _poner_letra(rotulo, letras.get(parte, ""))
            casilla = wx.CheckBox(self, label=rotulo, name="parte_" + parte)
            etiquetar(casilla, rotulo.replace("&", ""))
            casilla.SetValue(True)
            self.casillas[parte] = casilla
            setattr(self, "parte_" + parte, casilla)
            contenedor.Add(casilla, 0, wx.LEFT | wx.RIGHT | wx.TOP, MARGEN)
        contenedor.Add(wx.StaticText(self, label=_(
            "Sin el documento, el paquete lleva solo tus datos: sirve para pasárselos a\n"
            "alguien que ya tiene el libro, o para llevarlos a un equipo donde ya está.")),
            0, wx.ALL, MARGEN)
        botones = self.CreateStdDialogButtonSizer(wx.OK | wx.CANCEL)
        if botones is not None:
            aceptar = self.FindWindowById(wx.ID_OK)
            if aceptar is not None:
                aceptar.SetLabel(_("&Exportar..."))
            contenedor.Add(botones, 0, wx.EXPAND | wx.ALL, MARGEN)
        self.SetSizerAndFit(contenedor)
        self.CentreOnParent()
        self.casillas["documento"].SetFocus()
        ayuda_opcion.enganchar(self)

    def partes(self) -> list[str]:
        """Las partes marcadas."""
        return [parte for parte, casilla in self.casillas.items() if casilla.GetValue()]


class DialogoImportarPaquete(wx.Dialog):
    """Enseña qué trae el paquete y deja elegir qué se trae y dónde."""

    def __init__(self, padre, manifiesto: dict, configuracion, abierto: str = "") -> None:
        super().__init__(padre, title=_("Importar un paquete"),
                         style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self.configuracion = configuracion
        self.manifiesto = manifiesto
        contenedor = wx.BoxSizer(wx.VERTICAL)

        self.resumen = fila_etiquetada(
            self, contenedor, _("&Qué trae el paquete:"),
            lambda p: wx.TextCtrl(p, value=_describir_manifiesto(manifiesto),
                                  size=(520, 150), style=wx.TE_MULTILINE | wx.TE_READONLY))
        self.resumen.SetInsertionPoint(0)

        traidas = set((manifiesto.get("partes") or {}).keys())
        nombres = paquete.nombres_de_partes()
        contenedor.Add(wx.StaticText(self, label=_("Qué se trae:")),
                       0, wx.LEFT | wx.RIGHT | wx.TOP, MARGEN)
        self.casillas: dict[str, wx.CheckBox] = {}
        letras = {"documento": "&d", "lectura": "&p", "anotaciones": "&m",
                  "descripciones": "&s", "pronunciacion": "p&r", "correcciones": "&c"}
        for parte in paquete.PARTES:
            rotulo = _poner_letra(nombres[parte], letras.get(parte, ""))
            casilla = wx.CheckBox(self, label=rotulo, name="parte_" + parte)
            etiquetar(casilla, rotulo.replace("&", ""))
            presente = parte in traidas
            casilla.SetValue(presente)
            casilla.Enable(presente)
            self.casillas[parte] = casilla
            setattr(self, "parte_" + parte, casilla)
            contenedor.Add(casilla, 0, wx.LEFT | wx.RIGHT | wx.TOP, MARGEN)

        self.carpeta = fila_etiquetada(
            self, contenedor, _("Carpeta donde se guarda el docum&ento:"),
            lambda p: wx.TextCtrl(p, value=carpeta_de_importados(configuracion)))
        self.boton_carpeta = wx.Button(self, label=_("E&xaminar..."))
        contenedor.Add(self.boton_carpeta, 0, wx.LEFT | wx.RIGHT, MARGEN)
        self.boton_carpeta.Bind(wx.EVT_BUTTON, self._al_examinar)

        self.ir_a_posicion = wx.CheckBox(
            self, label=_("&Llevar el cursor a donde iba el paquete"))
        etiquetar(self.ir_a_posicion, _("Llevar el cursor a donde iba el paquete"))
        self.ir_a_posicion.SetValue(True)
        contenedor.Add(self.ir_a_posicion, 0, wx.ALL, MARGEN)

        if abierto:
            contenedor.Add(wx.StaticText(self, label=_(
                "No trae el documento: los datos se aplicarán a «%s», que es el que tienes\n"
                "abierto.") % abierto), 0, wx.ALL, MARGEN)
        self.casillas["documento"].Bind(wx.EVT_CHECKBOX, self._al_cambiar_documento)
        self._al_cambiar_documento(None)

        botones = self.CreateStdDialogButtonSizer(wx.OK | wx.CANCEL)
        if botones is not None:
            aceptar = self.FindWindowById(wx.ID_OK)
            if aceptar is not None:
                aceptar.SetLabel(_("&Importar"))
            contenedor.Add(botones, 0, wx.EXPAND | wx.ALL, MARGEN)
        self.SetSizerAndFit(contenedor)
        self.CentreOnParent()
        self.resumen.SetFocus()
        ayuda_opcion.enganchar(self)

    def _al_cambiar_documento(self, _evento) -> None:
        """La carpeta solo hace falta si se trae el documento."""
        activa = self.casillas["documento"].GetValue()
        self.carpeta.Enable(activa)
        self.boton_carpeta.Enable(activa)

    def _al_examinar(self, _evento) -> None:
        with wx.DirDialog(self, _("Elige dónde guardar el documento"),
                          self.carpeta.GetValue()) as dialogo:
            if dialogo.ShowModal() == wx.ID_OK:
                self.carpeta.SetValue(dialogo.GetPath())
                self.carpeta.SetFocus()

    def partes(self) -> list[str]:
        """Las partes marcadas."""
        return [parte for parte, casilla in self.casillas.items()
                if casilla.IsEnabled() and casilla.GetValue()]


def _poner_letra(rotulo: str, letra: str) -> str:
    """Pone la letra de acceso en la primera aparición de esa letra del rótulo."""
    if not letra or "&" in rotulo:
        return rotulo
    caracter = letra.replace("&", "")[-1:]
    sitio = rotulo.lower().find(caracter.lower())
    if sitio < 0:
        return rotulo
    return rotulo[:sitio] + "&" + rotulo[sitio:]


def _describir_manifiesto(manifiesto: dict) -> str:
    """El resumen del paquete, renglón a renglón, para leerlo con las flechas."""
    documento = manifiesto.get("documento") or {}
    creador = manifiesto.get("creado_por") or {}
    nombres = paquete.nombres_de_partes()
    lineas = [
        _("Documento: %s") % (documento.get("titulo") or documento.get("nombre") or "?"),
    ]
    if documento.get("autor"):
        lineas.append(_("Autor: %s") % documento["autor"])
    lineas.append(_("Archivo: %s") % (documento.get("nombre") or "?"))
    if documento.get("tamano"):
        lineas.append(_("Tamaño: %.1f MB") % (int(documento["tamano"]) / 1048576.0))
    lineas.append(_("Hecho con: %(app)s %(version)s, el %(fecha)s") % {
        "app": creador.get("aplicacion", "?"), "version": creador.get("version", ""),
        "fecha": str(manifiesto.get("fecha", ""))[:16].replace("T", " ")})
    for parte in paquete.PARTES:
        if parte in (manifiesto.get("partes") or {}):
            lineas.append(_("Trae: %s") % nombres[parte])
    if "documento" not in (manifiesto.get("partes") or {}):
        lineas.append(_("No trae el documento, solo los datos."))
    return "\n".join(lineas)
