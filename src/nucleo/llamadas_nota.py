# -*- coding: utf-8 -*-
"""Cómo se escriben en el texto las llamadas de nota al pie.

Un libro anotado escribe la llamada de muchas maneras —«[12]», un 12 volado,
«(12)»— y cada forma suena distinta según el lector de pantalla y su nivel de
puntuación: con NVDA en «algunos», «[12]» se oye «corchete doce corchete», y
en un libro con quinientas notas eso son mil corchetes.  Balabolka resolvió lo
mismo cambiando los corchetes por paréntesis, que casi ningún lector dice.

Aquí se puede elegir, y además escribir una forma propia con ``{n}`` en el
sitio del número: ``({n})``, ``nota {n}``, ``^{n}``...  El ajuste cambia el
**texto** del documento, así que forma parte de la firma del análisis y el
libro se vuelve a convertir al cambiarlo; los marcadores no se pierden.
"""

from __future__ import annotations

import hashlib

from .idioma import _

#: Las formas que se ofrecen, en el orden en que salen en Opciones.  Las
#: claves se guardan en la configuración y no deben cambiar.
ESTILOS = (
    ("original", _("Como vienen en el libro: [12]")),
    ("parentesis", _("Entre paréntesis: (12)")),
    ("numero", _("Solo el número: 12")),
    ("nota", _("Con la palabra nota: [nota 12]")),
    ("nota_parentesis", _("Con la palabra nota, entre paréntesis: (nota 12)")),
    ("plantilla", _("Con una forma propia")),
)

CLAVES = tuple(clave for clave, _rotulo in ESTILOS)

#: Forma propia que se propone la primera vez.
PLANTILLA_POR_OMISION = "({n})"

#: Lo que se quita alrededor del número para quedarse con él.
_ENVOLTORIOS = "[](){}<>«»"


def estilo_de(configuracion) -> str:
    """El estilo elegido, entendiendo también el ajuste antiguo de sí o no."""
    estilo = str(configuracion.obtener("llamadas_de_nota_estilo", "") or "")
    if estilo in CLAVES:
        return estilo
    return "nota" if configuracion.obtener("marcar_llamadas_de_nota", False) else "original"


def plantilla_de(configuracion) -> str:
    """La forma propia, con un valor razonable si se ha dejado vacía."""
    plantilla = str(configuracion.obtener("llamadas_de_nota_plantilla", "") or "")
    return plantilla if plantilla.strip() else PLANTILLA_POR_OMISION


def firma(estilo: str, plantilla: str = "") -> str:
    """Trozo de la firma del análisis.  Vacío con el estilo de siempre.

    ``-connotas`` es el que usaban las versiones anteriores para «[nota 12]»;
    se mantiene para no tirar la caché de quien ya lo tenía puesto.
    """
    if estilo == "original" or estilo not in CLAVES:
        return ""
    if estilo == "nota":
        return "-connotas"
    if estilo == "plantilla":
        huella = hashlib.sha1(plantilla.encode("utf-8")).hexdigest()[:8]
        return "-notas-plantilla-%s" % huella
    return "-notas-%s" % estilo


def rotular(rotulo: str, estilo: str, plantilla: str = "") -> str:
    """Escribe la llamada como pide el estilo.

    Se conserva siempre el número, que es lo que ata la llamada con su nota.
    Si la llamada no es un número —un asterisco, una daga—, se usa el signo
    tal cual en lugar del número.

    >>> rotular("[12]", "parentesis")
    '(12)'
    >>> rotular("12", "nota")
    '[nota 12]'
    >>> rotular("[3]", "plantilla", "nota {n}")
    'nota 3'
    """
    if estilo == "original" or estilo not in CLAVES:
        return rotulo
    numero = rotulo.strip().strip(_ENVOLTORIOS).strip()
    if not numero:
        return rotulo
    es_numero = numero.isdigit()
    if estilo == "parentesis":
        return "(%s)" % numero
    if estilo == "numero":
        return numero
    if estilo == "nota":
        return _("[nota %s]") % numero if es_numero else _("[nota]")
    if estilo == "nota_parentesis":
        return _("(nota %s)") % numero if es_numero else _("(nota)")
    forma = plantilla or PLANTILLA_POR_OMISION
    if "{n}" not in forma:
        forma += "{n}"
    return forma.replace("{n}", numero)
