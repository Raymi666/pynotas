"""Command-line entry point. User scripts are always read, never executed."""
from .i18n import tr as _tr
import argparse
import sys
from .files import explicar_archivo
from ._version import __version__


def main(argv=None):
    from .i18n import using_language
    language_parser = argparse.ArgumentParser(add_help=False)
    language_parser.add_argument('--language', '--idioma', choices=['es', 'en'], default='es')
    preliminary, _ = language_parser.parse_known_args(argv)
    with using_language(preliminary.language):
        return _main(argv)


def _main(argv):
    parser = argparse.ArgumentParser(description=_tr('Explica un archivo Python como lámina HTML sin ejecutarlo.'))
    parser.add_argument('--version', action='version', version='PyNotas '+__version__)
    parser.add_argument('archivo', help=_tr('Archivo .py que quieres comprender'))
    parser.add_argument('-o','--salida','--output', dest='salida', help=_tr('Ruta del HTML; por defecto: archivo.pynotas.html'))
    parser.add_argument('--language', '--idioma', choices=['es', 'en'], default='es')
    parser.add_argument('--formato', choices=['auto','flujo','despiece','decisiones'], default='auto')
    parser.add_argument('--sobrescribir', '--overwrite', dest='sobrescribir', action='store_true', help=_tr('Permite reemplazar el HTML de destino'))
    args = parser.parse_args(argv)
    try:
        output = explicar_archivo(args.archivo,args.salida,sobrescribir=args.sobrescribir,formato=args.formato,idioma=args.language)
    except (OSError,UnicodeError,SyntaxError,ValueError,RecursionError) as error:
        print(_tr('No se pudo crear la lámina: {p0}', p0=(error)), file=sys.stderr)
        return 2
    print(_tr('Lámina guardada en {p0}. El archivo Python no se ejecutó.', p0=(output)))
    return 0
