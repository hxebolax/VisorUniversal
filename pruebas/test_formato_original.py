# -*- coding: utf-8 -*-
"""Pruebas del formato original de los párrafos (fuente, tamaño, sangría...).

Es lo que pide quien revisa un trabajo con normas de presentación: «Times New
Roman, 12 puntos, sangría de primera línea de 1,25 cm, justificado,
interlineado 1,5».  Se comprueba que sale de Word siguiendo la cadena de
estilos, de las hojas de estilo de un EPUB y del atributo ``style``.
"""

from __future__ import annotations

import zipfile

from nucleo import formato_original as fo
from nucleo.marcas import TipoMarca

_W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"

_ESTILOS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:styles xmlns:w="%s">
  <w:docDefaults>
    <w:rPrDefault><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/>
      <w:sz w:val="22"/></w:rPr></w:rPrDefault>
    <w:pPrDefault><w:pPr><w:spacing w:line="259" w:lineRule="auto"/></w:pPr></w:pPrDefault>
  </w:docDefaults>
  <w:style w:type="paragraph" w:default="1" w:styleId="Normal">
    <w:name w:val="Normal"/>
  </w:style>
  <w:style w:type="paragraph" w:styleId="Trabajo">
    <w:name w:val="Trabajo"/><w:basedOn w:val="Normal"/>
    <w:pPr><w:ind w:firstLine="709"/><w:jc w:val="both"/>
      <w:spacing w:line="360" w:lineRule="auto"/></w:pPr>
    <w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman"/>
      <w:sz w:val="24"/></w:rPr>
  </w:style>
</w:styles>""" % _W

_DOCUMENTO = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:document xmlns:w="%s"><w:body>
  <w:p><w:pPr><w:pStyle w:val="Trabajo"/></w:pPr><w:r><w:t>Primer párrafo del ensayo.</w:t></w:r></w:p>
  <w:p><w:r><w:t>Un párrafo Normal.</w:t></w:r></w:p>
  <w:p><w:pPr><w:pStyle w:val="Trabajo"/><w:ind w:left="1134" w:hanging="567"/></w:pPr>
    <w:r><w:rPr><w:rFonts w:ascii="Arial" w:hAnsi="Arial"/><w:b/></w:rPr><w:t>Cita sangrada.</w:t></w:r></w:p>
</w:body></w:document>""" % _W


def _docx(carpeta):
    ruta = carpeta / "ensayo.docx"
    with zipfile.ZipFile(ruta, "w") as archivo:
        archivo.writestr("[Content_Types].xml", "<Types/>")
        archivo.writestr("word/document.xml", _DOCUMENTO)
        archivo.writestr("word/styles.xml", _ESTILOS)
    return ruta


def _formatos(documento):
    salida = []
    for marca in documento.marcas.todas():
        if marca.tipo == TipoMarca.ESTILO:
            texto = documento.texto[marca.posicion:marca.posicion + marca.longitud].strip()
            salida.append((texto, fo.deserializar(marca.referencia)))
    return salida


def test_word_sigue_la_cadena_de_estilos(tmp_path):
    import formatos.ofimatica  # noqa: F401  (registra el analizador)
    from formatos import base

    documento = base.analizar(_docx(tmp_path))
    formatos = dict(_formatos(documento))
    ensayo = formatos["Primer párrafo del ensayo."]
    assert ensayo["font-family"] == "Times New Roman"
    assert ensayo["font-size"] == "12pt"
    assert ensayo["text-align"] == "justify"
    assert ensayo["text-indent"] == "1.25cm"
    assert ensayo["line-height"] == "1.5"
    normal = formatos["Un párrafo Normal."]
    assert normal["font-family"] == "Calibri" and normal["font-size"] == "11pt"
    cita = formatos["Cita sangrada."]
    assert cita["font-family"] == "Arial"          # formato directo de la corrida
    assert cita["font-weight"] == "bold"
    assert cita["text-indent"].startswith("-")    # sangría francesa
    assert cita["margin-left"] == "2cm"


def test_dicho_en_voz_alta():
    frase = fo.describir({"font-family": "'Times New Roman', serif", "font-size": "12pt",
                          "text-indent": "1.25cm", "text-align": "justify",
                          "line-height": "1.5"})
    assert frase == ("Letra Times New Roman, 12 puntos. Sangría de primera línea de "
                     "1,25 centímetros. Alineación justificada. Interlineado de 1,5.")
    assert "píxeles" in fo.describir({"font-size": "16px"})
    assert "francesa" in fo.describir({"text-indent": "-1cm"})
    assert fo.describir({}) == ""


def test_hojas_de_estilo_de_un_libro():
    from formatos.conversor import ConversorXHTML

    hoja = fo.HojaEstilos()
    hoja.agregar("""/* comentario */ body { font-family: Georgia, serif; font-size: 1em }
                    p.sangria, .otra { text-indent: 1.5em }
                    div p { color: red }   /* descendiente: se ignora */
                    p { text-align: justify }""")
    conversor = ConversorXHTML()
    conversor.hoja_estilos = hoja
    resultado = conversor.convertir(
        b'<html xmlns="http://www.w3.org/1999/xhtml"><body>'
        b'<p class="sangria">Uno.</p><p style="font-size:14pt">Dos.</p></body></html>')
    marcas = [m for m in resultado.marcas if m.tipo == TipoMarca.ESTILO]
    assert len(marcas) == 2
    uno, dos = (fo.deserializar(m.referencia) for m in marcas)
    assert uno == {"font-family": "Georgia, serif", "font-size": "1em",
                   "text-indent": "1.5em", "text-align": "justify"}
    assert dos["font-size"] == "14pt" and dos["font-family"] == "Georgia, serif"


def test_sin_estilos_no_hay_marcas():
    """Un libro sin hojas de estilo no gasta nada en esto."""
    from formatos.conversor import ConversorXHTML

    resultado = ConversorXHTML().convertir(
        b'<html xmlns="http://www.w3.org/1999/xhtml"><body><p>Hola.</p></body></html>')
    assert not [m for m in resultado.marcas if m.tipo == TipoMarca.ESTILO]


def test_nombres_de_fuente_de_pdf():
    assert fo.nombre_de_fuente_pdf("ABCDEF+TimesNewRomanPS-BoldMT") == "Times New Roman"
    assert fo.nombre_de_fuente_pdf("Arial-ItalicMT") == "Arial"
    assert fo.nombre_de_fuente_pdf("Calibri") == "Calibri"
