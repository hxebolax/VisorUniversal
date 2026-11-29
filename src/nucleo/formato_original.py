# -*- coding: utf-8 -*-
"""El formato con el que estaba escrito el documento original.

El programa enseña el texto **con el aspecto de quien lee** —su letra, su
tamaño, sus colores—, que es lo que se quiere casi siempre.  Pero a veces lo
que interesa es justo lo contrario: revisar un trabajo que pide Times New
Roman de 12 puntos con sangría de primera línea de 1,25 cm, o comprobar que un
ensayo cumple las normas de presentación.  Quien ve lo mira; quien no ve
necesita que se lo digan.

Aquí se guarda, por párrafo, lo que el documento declara: la fuente, el
tamaño, la negrita y la cursiva del párrafo entero, la sangría de la primera
línea, el margen izquierdo, la alineación y el interlineado.  Se recoge al
convertir:

* **Word** (DOCX): de las propiedades del párrafo y de su estilo, siguiendo la
  cadena de estilos («Normal» ← «Cuerpo de texto» ← ...) hasta los valores por
  defecto del documento.
* **EPUB y páginas web**: de las hojas de estilo del libro (selectores de
  etiqueta, de clase y de las dos cosas) y del atributo ``style``.
* **PDF sin etiquetar**: de la geometría —el nombre de la fuente que trae el
  PDF, el cuerpo medido y la sangría del primer renglón frente a los demás—.

No se inventa nada: lo que el documento no dice, no se dice.  Se guarda como
una marca más del documento (:data:`~nucleo.marcas.TipoMarca.ESTILO`), con las
propiedades en la referencia, y se consulta con una orden (Control+Mayúsculas+F).
"""

from __future__ import annotations

import re

from .idioma import _

#: Propiedades CSS que se recogen.
PROPIEDADES = ("font-family", "font-size", "font-weight", "font-style",
               "text-indent", "margin-left", "text-align", "line-height")

#: Las que un párrafo hereda del bloque que lo contiene si no dice otra cosa.
HEREDABLES = ("font-family", "font-size", "font-weight", "font-style",
              "text-align", "line-height")

_DECLARACION = re.compile(r"([a-zA-Z-]+)\s*:\s*([^;]+)")
_REGLA = re.compile(r"([^{}]+)\{([^{}]*)\}")
_COMENTARIO = re.compile(r"/\*.*?\*/", re.S)
_SELECTOR_SIMPLE = re.compile(r"^([a-zA-Z][a-zA-Z0-9]*)?((?:\.[\w-]+)*)$")


def leer_declaraciones(texto: str) -> dict[str, str]:
    """Saca las propiedades que interesan de un ``style="..."`` o de una regla."""
    salida: dict[str, str] = {}
    for nombre, valor in _DECLARACION.findall(texto or ""):
        nombre = nombre.strip().lower()
        valor = valor.replace("!important", "").strip()
        if nombre == "font" and valor:
            # Atajo «font: italic bold 12pt/1.5 Times»: se saca lo que se puede.
            salida.update(_desmontar_font(valor))
        elif nombre in PROPIEDADES and valor:
            salida[nombre] = valor
    return salida


def _desmontar_font(valor: str) -> dict[str, str]:
    """Lo que se puede sacar del atajo ``font``."""
    salida: dict[str, str] = {}
    trozos = valor.split()
    for numero, trozo in enumerate(trozos):
        bajo = trozo.lower()
        if bajo in ("italic", "oblique"):
            salida["font-style"] = "italic"
        elif bajo in ("bold", "bolder", "700", "800", "900"):
            salida["font-weight"] = "bold"
        elif re.match(r"^[\d.]+(pt|px|em|rem|%|cm|mm|in)(/[\d.]+\w*%?)?$", bajo):
            tamano, _barra, interlineado = trozo.partition("/")
            salida["font-size"] = tamano
            if interlineado:
                salida["line-height"] = interlineado
            familia = " ".join(trozos[numero + 1:]).strip()
            if familia:
                salida["font-family"] = familia
            break
    return salida


class HojaEstilos:
    """Las reglas de las hojas de estilo de un libro, lo justo para un párrafo.

    No es un motor CSS: se entienden los selectores que usan los libros de
    verdad para dar formato a un párrafo —``p``, ``.sangria``, ``p.cita``,
    listas separadas por comas— y se ignoran los demás (descendientes,
    pseudoclases, atributos), que no cambian el párrafo y que entenderlos
    obligaría a reproducir el navegador entero.
    """

    def __init__(self) -> None:
        #: ``(etiqueta o "", clases, especificidad, orden, propiedades)``.
        self._reglas: list[tuple[str, frozenset, int, int, dict]] = []

    def __bool__(self) -> bool:
        return bool(self._reglas)

    def agregar(self, css: str) -> None:
        """Añade el contenido de una hoja de estilo."""
        css = _COMENTARIO.sub("", css or "")
        # Las reglas de @media se leen como si estuvieran fuera: casi siempre
        # son la versión para pantalla de lo mismo.
        for selectores, cuerpo in _REGLA.findall(css):
            propiedades = leer_declaraciones(cuerpo)
            if not propiedades:
                continue
            for selector in selectores.split(","):
                selector = selector.strip()
                if selector.startswith("@"):
                    continue
                encaje = _SELECTOR_SIMPLE.match(selector)
                if not encaje:
                    continue
                etiqueta = (encaje.group(1) or "").lower()
                clases = frozenset(c for c in (encaje.group(2) or "").split(".") if c)
                if not etiqueta and not clases:
                    continue
                especificidad = (1 if etiqueta else 0) + 10 * len(clases)
                self._reglas.append((etiqueta, clases, especificidad,
                                     len(self._reglas), propiedades))

    def para(self, etiqueta: str, clases) -> dict[str, str]:
        """Las propiedades que le tocan a un elemento, por orden de prioridad."""
        if not self._reglas:
            return {}
        propias = frozenset(clases or ())
        validas = [regla for regla in self._reglas
                   if (not regla[0] or regla[0] == etiqueta) and regla[1] <= propias]
        validas.sort(key=lambda regla: (regla[2], regla[3]))
        salida: dict[str, str] = {}
        for regla in validas:
            salida.update(regla[4])
        return salida


def heredar(padre: dict, propias: dict) -> dict:
    """Las propiedades de un bloque teniendo en cuenta las del que lo contiene."""
    salida = {clave: valor for clave, valor in (padre or {}).items() if clave in HEREDABLES}
    salida.update(propias or {})
    return salida


def serializar(propiedades: dict) -> str:
    """Las propiedades en una línea, para guardarlas en la marca."""
    return ";".join("%s=%s" % (clave, propiedades[clave].replace(";", ","))
                    for clave in PROPIEDADES if propiedades.get(clave))


def deserializar(texto: str) -> dict[str, str]:
    """Lo contrario de :func:`serializar`."""
    salida: dict[str, str] = {}
    for trozo in (texto or "").split(";"):
        clave, _igual, valor = trozo.partition("=")
        if clave and valor:
            salida[clave] = valor
    return salida


# ---------------------------------------------------------------------------
# Decirlo con palabras
# ---------------------------------------------------------------------------

_GENERICAS = {"serif": _("con remates (serif)"), "sans-serif": _("sin remates (sans serif)"),
              "monospace": _("de ancho fijo"), "cursive": _("caligráfica"),
              "fantasy": _("decorativa")}

_TAMANOS = {"xx-small": _("diminuta"), "x-small": _("muy pequeña"), "small": _("pequeña"),
            "medium": _("normal"), "large": _("grande"), "x-large": _("muy grande"),
            "xx-large": _("enorme"), "smaller": _("algo más pequeña"),
            "larger": _("algo más grande")}

_ALINEACIONES = {"left": _("a la izquierda"), "start": _("a la izquierda"),
                 "right": _("a la derecha"), "end": _("a la derecha"),
                 "center": _("centrada"), "justify": _("justificada")}


def _numero(texto: str) -> str:
    """«1.25» → «1,25», que es como se dice."""
    try:
        valor = float(texto)
    except ValueError:
        return texto
    if valor == int(valor):
        return str(int(valor))
    return ("%.2f" % valor).rstrip("0").rstrip(".").replace(".", ",")


def medida(valor: str) -> str:
    """Una longitud CSS dicha en voz alta."""
    valor = (valor or "").strip().lower()
    encaje = re.match(r"^(-?[\d.]+)\s*(pt|px|em|rem|%|cm|mm|in|ex|ch)?$", valor)
    if not encaje:
        return valor
    cifra, unidad = encaje.group(1), encaje.group(2) or ""
    numero = _numero(cifra)
    if unidad == "pt":
        return _("%s puntos") % numero
    if unidad == "px":
        # A 96 puntos por pulgada, que es lo que supone CSS: 16 px son 12 pt.
        return _("%(pt)s puntos (%(px)s píxeles)") % {
            "pt": _numero(str(float(cifra) * 0.75)), "px": numero}
    if unidad in ("em", "rem"):
        return _("%s veces la letra") % numero
    if unidad == "%":
        return _("%s por ciento") % numero
    if unidad == "cm":
        return _("%s centímetros") % numero
    if unidad == "mm":
        return _("%s milímetros") % numero
    if unidad == "in":
        return _("%s pulgadas") % numero
    return "%s %s" % (numero, unidad)


def _familia(valor: str) -> str:
    """La primera fuente de la lista, que es la que se pidió."""
    primera = (valor or "").split(",")[0].strip().strip("'\"")
    return _GENERICAS.get(primera.lower(), primera)


def describir(propiedades: dict, negrita: bool = False, cursiva: bool = False) -> str:
    """Frase con el formato, lista para anunciar.

    :param negrita: Si el texto en el cursor está en negrita aunque el párrafo
                    no lo esté (una palabra destacada).
    """
    partes: list[str] = []
    letra: list[str] = []
    if propiedades.get("font-family"):
        letra.append(_("letra %s") % _familia(propiedades["font-family"]))
    if propiedades.get("font-size"):
        tamano = propiedades["font-size"]
        letra.append(_TAMANOS.get(tamano.lower(), medida(tamano)))
    peso = (propiedades.get("font-weight") or "").lower()
    if negrita or peso in ("bold", "bolder", "600", "700", "800", "900"):
        letra.append(_("negrita"))
    if cursiva or (propiedades.get("font-style") or "").lower() in ("italic", "oblique"):
        letra.append(_("cursiva"))
    if letra:
        partes.append(", ".join(letra))
    sangria = propiedades.get("text-indent", "")
    if sangria and not re.match(r"^-?0+(\.0+)?\w*$", sangria):
        if sangria.strip().startswith("-"):
            partes.append(_("sangría francesa de %s") % medida(sangria.strip()[1:]))
        else:
            partes.append(_("sangría de primera línea de %s") % medida(sangria))
    margen = propiedades.get("margin-left", "")
    if margen and not re.match(r"^-?0+(\.0+)?\w*$", margen) and margen != "auto":
        partes.append(_("margen izquierdo de %s") % medida(margen))
    alineacion = (propiedades.get("text-align") or "").lower()
    if alineacion in _ALINEACIONES:
        partes.append(_("alineación %s") % _ALINEACIONES[alineacion])
    interlineado = (propiedades.get("line-height") or "").strip().lower()
    if interlineado and interlineado != "normal":
        if re.match(r"^[\d.]+$", interlineado):
            partes.append(_("interlineado de %s") % _numero(interlineado))
        else:
            partes.append(_("interlineado de %s") % medida(interlineado))
    if not partes:
        return ""
    return " ".join(parte[:1].upper() + parte[1:] + "." for parte in partes)


# ---------------------------------------------------------------------------
# Ayudas para los analizadores
# ---------------------------------------------------------------------------

def nombre_de_fuente_pdf(nombre: str) -> str:
    """Deja el nombre de una fuente de PDF como se diría.

    ``ABCDEF+TimesNewRomanPS-BoldMT`` → ``Times New Roman``: se quita el
    prefijo del subconjunto, el estilo de detrás del guion y las coletillas
    técnicas, y se separan las palabras pegadas.
    """
    limpio = (nombre or "").split("+", 1)[-1]
    limpio = limpio.split("-", 1)[0].split(",", 1)[0]
    limpio = re.sub(r"(PSMT|PS|MT|Std|Pro|LT)$", "", limpio)
    limpio = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", limpio)
    return limpio.strip()


def css_de_puntos(puntos: float) -> str:
    """Una medida en puntos tipográficos, como se escribe en CSS."""
    return "%spt" % _numero("%.1f" % puntos).replace(",", ".")


def css_de_centimetros(puntos: float) -> str:
    """Una distancia en puntos, escrita en centímetros (72 puntos por pulgada)."""
    return "%scm" % ("%.2f" % (puntos * 2.54 / 72.0)).rstrip("0").rstrip(".")


def a_estilo_html(propiedades: dict) -> str:
    """Las propiedades como atributo ``style`` para el XHTML intermedio."""
    texto = "; ".join("%s: %s" % (clave, propiedades[clave])
                      for clave in PROPIEDADES if propiedades.get(clave))
    return texto.replace('"', "'")


# ---------------------------------------------------------------------------
# Word
# ---------------------------------------------------------------------------

_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"

#: Alineaciones de Word en CSS.
_JC = {"left": "left", "start": "left", "center": "center", "right": "right",
       "end": "right", "both": "justify", "distribute": "justify"}


def _activo(elemento) -> bool:
    """Una propiedad de sí o no de Word: presente y sin ``val="0"``."""
    return elemento is not None and (elemento.get(_W + "val") or "1") not in (
        "0", "false", "off")


class EstilosWord:
    """Resuelve el formato de un párrafo de Word siguiendo sus estilos.

    Word guarda muy poco en cada párrafo: casi todo está en el estilo («Normal»,
    «Cuerpo de texto»), que a su vez se basa en otro, y lo que ninguno dice lo
    ponen los valores por defecto del documento.  Para saber con qué letra está
    escrito un párrafo hay que recorrer esa cadena, que es lo que se hace aquí.
    """

    def __init__(self, estilos_xml, tema_xml=None) -> None:
        from lxml import etree

        self._estilos: dict = {}
        self._por_omision = ""
        self._p_defecto = None
        self._r_defecto = None
        self._tema: dict = {}
        parser = etree.XMLParser(resolve_entities=False, no_network=True, recover=True)
        if tema_xml:
            try:
                tema = etree.fromstring(tema_xml, parser=parser)
                for clave, ruta in (("major", ".//%smajorFont/%slatin" % (_A, _A)),
                                    ("minor", ".//%sminorFont/%slatin" % (_A, _A))):
                    nodo = tema.find(ruta)
                    if nodo is not None and nodo.get("typeface"):
                        self._tema[clave] = nodo.get("typeface")
            except Exception:
                pass
        if not estilos_xml:
            return
        try:
            raiz = etree.fromstring(estilos_xml, parser=parser)
        except Exception:
            return
        defectos = raiz.find(_W + "docDefaults")
        if defectos is not None:
            self._r_defecto = defectos.find("%srPrDefault/%srPr" % (_W, _W))
            self._p_defecto = defectos.find("%spPrDefault/%spPr" % (_W, _W))
        for estilo in raiz.findall(_W + "style"):
            if estilo.get(_W + "type") != "paragraph":
                continue
            identificador = estilo.get(_W + "styleId") or ""
            self._estilos[identificador] = estilo
            if estilo.get(_W + "default") in ("1", "true"):
                self._por_omision = identificador

    def _cadena(self, identificador: str) -> list:
        """El estilo y todos aquellos en los que se basa, del más general al propio."""
        cadena = []
        vistos = set()
        while identificador and identificador not in vistos:
            vistos.add(identificador)
            estilo = self._estilos.get(identificador)
            if estilo is None:
                break
            cadena.append(estilo)
            base = estilo.find(_W + "basedOn")
            identificador = base.get(_W + "val") if base is not None else ""
        return list(reversed(cadena))

    def _fuente(self, fuentes) -> str:
        """El nombre de la fuente de un ``rFonts``, resolviendo las del tema."""
        for atributo in ("ascii", "hAnsi", "cs"):
            nombre = fuentes.get(_W + atributo)
            if nombre:
                return nombre
        for atributo in ("asciiTheme", "hAnsiTheme"):
            tema = (fuentes.get(_W + atributo) or "").lower()
            if tema:
                return self._tema.get("major" if tema.startswith("major") else "minor", "")
        return ""

    def _aplicar_r(self, rpr, salida: dict) -> None:
        if rpr is None:
            return
        fuentes = rpr.find(_W + "rFonts")
        if fuentes is not None:
            nombre = self._fuente(fuentes)
            if nombre:
                salida["font-family"] = nombre
        tamano = rpr.find(_W + "sz")
        if tamano is not None and (tamano.get(_W + "val") or "").isdigit():
            salida["font-size"] = css_de_puntos(int(tamano.get(_W + "val")) / 2.0)
        negrita = rpr.find(_W + "b")
        if negrita is not None:
            salida["font-weight"] = "bold" if _activo(negrita) else "normal"
        cursiva = rpr.find(_W + "i")
        if cursiva is not None:
            salida["font-style"] = "italic" if _activo(cursiva) else "normal"

    @staticmethod
    def _aplicar_p(ppr, salida: dict) -> None:
        if ppr is None:
            return
        sangria = ppr.find(_W + "ind")
        if sangria is not None:
            def twips(nombre):
                valor = sangria.get(_W + nombre)
                return int(valor) if valor and valor.lstrip("-").isdigit() else None
            primera, colgante = twips("firstLine"), twips("hanging")
            izquierda = twips("left")
            if izquierda is None:
                izquierda = twips("start")
            if colgante:
                salida["text-indent"] = "-" + css_de_centimetros(colgante / 20.0)
            elif primera is not None:
                salida["text-indent"] = css_de_centimetros(primera / 20.0)
            if izquierda is not None:
                salida["margin-left"] = css_de_centimetros(izquierda / 20.0)
        alineacion = ppr.find(_W + "jc")
        if alineacion is not None:
            valor = _JC.get(alineacion.get(_W + "val") or "")
            if valor:
                salida["text-align"] = valor
        espaciado = ppr.find(_W + "spacing")
        if espaciado is not None and (espaciado.get(_W + "line") or "").isdigit():
            regla = espaciado.get(_W + "lineRule") or "auto"
            linea = int(espaciado.get(_W + "line"))
            if regla == "auto":
                salida["line-height"] = ("%.2f" % (linea / 240.0)).rstrip("0").rstrip(".")
            else:
                salida["line-height"] = css_de_puntos(linea / 20.0)

    def de_parrafo(self, parrafo) -> dict:
        """El formato de un ``<w:p>`` con todo lo que hereda."""
        salida: dict = {}
        self._aplicar_r(self._r_defecto, salida)
        self._aplicar_p(self._p_defecto, salida)
        ppr = parrafo.find(_W + "pPr")
        estilo = self._por_omision
        if ppr is not None:
            marca = ppr.find(_W + "pStyle")
            if marca is not None and marca.get(_W + "val"):
                estilo = marca.get(_W + "val")
        for eslabon in self._cadena(estilo):
            self._aplicar_r(eslabon.find(_W + "rPr"), salida)
            self._aplicar_p(eslabon.find(_W + "pPr"), salida)
        self._aplicar_p(ppr, salida)
        # El formato directo de la primera corrida con texto: es lo que se ve
        # cuando alguien selecciona el párrafo y le cambia la letra a mano.
        for corrida in parrafo.iter(_W + "r"):
            if corrida.find(_W + "t") is not None:
                self._aplicar_r(corrida.find(_W + "rPr"), salida)
                break
        # Lo que es igual a «nada» no se dice.
        if salida.get("font-weight") == "normal":
            salida.pop("font-weight")
        if salida.get("font-style") == "normal":
            salida.pop("font-style")
        return salida
