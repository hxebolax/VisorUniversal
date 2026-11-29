# -*- coding: utf-8 -*-
"""Pruebas de los paquetes ``.vupaq``: un documento con todo lo hecho en él.

Lo que importa de verdad es la ida y vuelta: exportar un libro con sus
marcadores, notas, resaltados, descripciones y pronunciación, importarlo en
otro sitio y encontrarlo todo **en el mismo punto del texto**, también cuando
el texto de quien importa no es idéntico (que es lo que pasará entre el Visor
Universal y una aplicación de Android).
"""

from __future__ import annotations

import json
import shutil
import zipfile
from pathlib import Path

import pytest

from nucleo import paquete

MUESTRA = (Path(__file__).resolve().parent.parent / "adjuntos" / "documentos_muestra"
           / "01_libros" / "vencejo.epub")


def _documento(ruta):
    import formatos.epub  # noqa: F401  (registra el analizador)
    from formatos import base

    return base.analizar(ruta)


@pytest.fixture
def libro(carpeta):
    if not MUESTRA.is_file():
        pytest.skip("No está el libro de muestra")
    destino = carpeta / "origen" / "vencejo.epub"
    destino.parent.mkdir()
    shutil.copy(MUESTRA, destino)
    return destino


def _preparar_datos(configuracion, ruta, documento):
    """Pone en el libro lo que tendría alguien que ha trabajado con él."""
    from nucleo.configuracion import Marcador
    from nucleo.descripciones import Coleccion, Descripcion

    texto = documento.texto
    frase = "ave"
    inicio = texto.index(frase)
    datos = configuracion.datos_de(str(ruta))
    datos.posicion = inicio + 3
    datos.marcadores = [
        Marcador(inicio, inicio),
        Marcador(inicio, inicio, nota="Mirar esto en la enciclopedia"),
        Marcador(inicio, inicio + len(frase), fragmento=frase, resaltado=True,
                 etiquetas=["aves"]),
    ]
    datos.pronunciacion = [{"buscar": "Apus", "decir": "ápus", "palabra": True,
                            "mayusculas": False}]
    configuracion.guardar()
    Coleccion(str(ruta)).guardar("OEBPS/imagen.png", Descripcion(
        "Un vencejo en vuelo.", "General", "IA local del programa (gemma)"))
    return inicio


def test_ida_y_vuelta_lo_conserva_todo(libro, carpeta, configuracion):
    documento = _documento(libro)
    inicio = _preparar_datos(configuracion, libro, documento)
    destino = carpeta / "vencejo.vupaq"

    resumen = paquete.exportar(destino, libro, documento, configuracion,
                               version_programa="1.4.0")
    assert resumen.marcadores == 1 and resumen.notas == 1 and resumen.resaltados == 1
    assert resumen.descripciones == 1 and resumen.reglas == 1

    with zipfile.ZipFile(destino) as archivo:
        nombres = archivo.namelist()
        assert nombres[0] == "mimetype"
        assert archivo.getinfo("mimetype").compress_type == zipfile.ZIP_STORED
        assert archivo.read("mimetype") == paquete.MIME.encode()
        manifiesto = json.loads(archivo.read("paquete.json"))
    assert manifiesto["formato"] == "vupaq" and manifiesto["version"] == 1
    assert manifiesto["documento"]["sha256"] == paquete.sha256_de_archivo(libro)

    # Importar en otra carpeta, como si fuera otro equipo.
    leido = paquete.leer_manifiesto(destino)
    nuevo = paquete.extraer_documento(destino, carpeta / "importados", leido)
    assert nuevo.read_bytes() == libro.read_bytes()
    documento_nuevo = _documento(nuevo)
    resumen = paquete.aplicar(destino, nuevo, documento_nuevo, configuracion)
    datos = configuracion.datos_de(str(nuevo))
    assert datos.posicion == inicio + 3
    assert len(datos.marcadores) == 3
    resaltado = [m for m in datos.marcadores if m.resaltado][0]
    assert (resaltado.inicio, resaltado.fin) == (inicio, inicio + 3)
    assert resaltado.etiquetas == ["aves"]
    assert any(m.nota == "Mirar esto en la enciclopedia" for m in datos.marcadores)
    assert datos.pronunciacion[0]["decir"] == "ápus"
    from nucleo.descripciones import Coleccion

    assert Coleccion(str(nuevo)).obtener("OEBPS/imagen.png").texto == "Un vencejo en vuelo."
    assert resumen.aproximadas == 0

    # Importar dos veces no duplica nada.
    paquete.aplicar(destino, nuevo, documento_nuevo, configuracion)
    assert len(configuracion.datos_de(str(nuevo)).marcadores) == 3


def test_extraer_dos_veces_no_duplica_el_documento(libro, carpeta, configuracion):
    documento = _documento(libro)
    destino = carpeta / "p.vupaq"
    paquete.exportar(destino, libro, documento, configuracion)
    manifiesto = paquete.leer_manifiesto(destino)
    primero = paquete.extraer_documento(destino, carpeta / "imp", manifiesto)
    segundo = paquete.extraer_documento(destino, carpeta / "imp", manifiesto)
    assert primero == segundo
    # Un archivo distinto con el mismo nombre no se pisa.
    (carpeta / "otro").mkdir()
    (carpeta / "otro" / "vencejo.epub").write_bytes(b"otra cosa")
    tercero = paquete.extraer_documento(destino, carpeta / "otro", manifiesto)
    assert tercero.name == "vencejo (2).epub"
    assert (carpeta / "otro" / "vencejo.epub").read_bytes() == b"otra cosa"


def test_las_anotaciones_se_encuentran_aunque_cambie_el_texto():
    """El caso de Android: otro programa convierte el libro con otros espacios."""
    from nucleo.documento import Documento

    original = Documento("Capítulo uno.\n\nEl vencejo común es un ave que pasa casi "
                         "toda su vida en el aire.\nSe alimenta de insectos.", [])
    sitio = original.texto.index("pasa casi")
    ancla = paquete.ancla(original, sitio, sitio + len("pasa casi toda su vida"))

    otro = Documento("CAPÍTULO 1\nCapítulo uno.\nEl vencejo común es un ave que pasa casi\n"
                     "toda su vida en el aire. Se alimenta de insectos.", [])
    inicio, fin, como = paquete.reanclar(otro, ancla)
    assert como == "texto"
    assert otro.texto[inicio:fin].split() == "pasa casi toda su vida".split()

    # Un marcador sin selección se encuentra por lo que lo rodea.
    punto = original.texto.index("Se alimenta")
    marca = paquete.ancla(original, punto)
    inicio, _fin, como = paquete.reanclar(otro, marca)
    assert como == "contexto"
    assert otro.texto[inicio:].startswith("Se alimenta")


def test_si_no_se_encuentra_se_usa_el_porcentaje():
    from nucleo.documento import Documento

    documento = Documento("a" * 1000, [])
    inicio, _fin, como = paquete.reanclar(documento, {"porcentaje": 50.0,
                                                       "cita": {"exacto": "zzz"}})
    assert como == "porcentaje"
    assert 0 <= inicio <= 1000


def test_un_archivo_cualquiera_no_es_un_paquete(carpeta):
    falso = carpeta / "falso.vupaq"
    with zipfile.ZipFile(falso, "w") as archivo:
        archivo.writestr("hola.txt", "no soy un paquete")
    with pytest.raises(paquete.ErrorPaquete):
        paquete.leer_manifiesto(falso)
    roto = carpeta / "roto.vupaq"
    roto.write_bytes(b"esto no es un zip")
    with pytest.raises(paquete.ErrorPaquete):
        paquete.leer_manifiesto(roto)


def test_una_version_futura_del_formato_se_rechaza_con_un_aviso(carpeta):
    futuro = carpeta / "futuro.vupaq"
    with zipfile.ZipFile(futuro, "w") as archivo:
        archivo.writestr("paquete.json", json.dumps({"formato": "vupaq", "version": 99}))
    with pytest.raises(paquete.ErrorPaquete, match="más nueva"):
        paquete.leer_manifiesto(futuro)


def test_sin_documento_solo_viajan_los_datos(libro, carpeta, configuracion):
    documento = _documento(libro)
    _preparar_datos(configuracion, libro, documento)
    destino = carpeta / "datos.vupaq"
    paquete.exportar(destino, libro, documento, configuracion,
                     partes=[p for p in paquete.PARTES if p != "documento"])
    with zipfile.ZipFile(destino) as archivo:
        assert not [n for n in archivo.namelist() if n.startswith("documento/")]
    manifiesto = paquete.leer_manifiesto(destino)
    assert "documento" not in manifiesto["partes"]
    assert manifiesto["documento"]["sha256"]          # para reconocer el libro
    with pytest.raises(paquete.ErrorPaquete):
        paquete.extraer_documento(destino, carpeta / "x", manifiesto)
