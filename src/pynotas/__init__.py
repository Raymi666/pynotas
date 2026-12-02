"""PyNotas: código → modelo → representación → SVG/HTML."""
from .i18n import tr as _tr
from .analyzer import analyze as analizar
from .selector import select as seleccionar
from .renderers import render as renderizar
from .notebook import activate as activar, deactivate as desactivar, diagnostics as diagnostico

from ._version import __version__
__all__ = ["analizar", "seleccionar", "renderizar", "generar", "mostrar", "activar", "desactivar", "diagnostico", "guardar", "explicar_archivo", "exportar"]


def generar(codigo, formato="auto", nivel="inicial",
            objetivo="Comprender cómo los datos se transforman en un resultado",
            contexto="auto", oculto=False, descargas=True, idioma="es"):
    """Devuelve HTML autocontenido. No ejecuta codigo."""
    model = analizar(codigo, objetivo, nivel, context=contexto, language=idioma)
    return renderizar(model, seleccionar(model, formato), collapsed=oculto, downloads=descargas)


def mostrar(codigo, **opciones):
    """Muestra una lámina estática sin ejecutar codigo."""
    try:
        from IPython.display import HTML, display
    except ImportError as error:
        raise RuntimeError(_tr('mostrar() necesita IPython. Instala pynotas[notebook] o usa guardar().')) from error
    display(HTML(generar(codigo, **opciones)))


def load_ipython_extension(ipython):
    activar(shell=ipython)


def unload_ipython_extension(ipython):
    desactivar(shell=ipython)


from .files import guardar, explicar_archivo
from .exports import exportar


def enable(*, language="en", collapsed=True, downloads=True, capture_figures=True, shell=None):
    """Enable automatic notes in English (or Spanish) after each successful cell."""
    from .i18n import using_language
    with using_language(language):
        return activar(idioma=language, oculto=collapsed, descargas=downloads,
                       capturar_graficos=capture_figures, shell=shell)


def generate(code, *, language="en", collapsed=False, downloads=True):
    """Return standalone HTML without executing the supplied source."""
    return generar(code, idioma=language, oculto=collapsed, descargas=downloads)


def export(code, destination, *, language="en", overwrite=False, dpi=300):
    """Export source as PDF/JPG. None exports the last sheet in its own language."""
    options = {} if code is None else {"idioma": language}
    from .i18n import using_language
    with using_language(language):
        return exportar(code, destination, sobrescribir=overwrite, dpi=dpi, **options)


disable = desactivar
__all__ += ["enable", "disable", "generate", "export"]

# Importing in a notebook starts the existing post-run observer. No user code
# is executed here; normal Python imports do not create an interactive shell.
from .notebook import auto_activate as _auto_activate
_auto_activate()
