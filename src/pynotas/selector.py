from .i18n import tr as _tr
from .analyzer import walk_blocks
from .model import Representation, is_preparation
from .i18n import model_language

FORMATS = ("auto", "despiece", "flujo", "decisiones")


def _select(model, requested="auto"):
    if requested not in FORMATS:
        raise ValueError(_tr('Formato válido: ') + ", ".join(FORMATS))
    decision = any(b.kind == "decision" for b in walk_blocks(model.blocks))
    simple = all(b.kind in {"data", "transform", "operation", "call"} for b in model.blocks)
    compound = any(b.expression for b in model.blocks)
    if requested == "despiece" and not simple:
        raise ValueError(_tr('Despiece requiere asignaciones simples y expresiones sin control compuesto. Usa auto o flujo.'))
    if requested == "decisiones" and not decision:
        raise ValueError(_tr('No se detectó una condición if para representar decisiones.'))
    fmt = requested
    if fmt == "auto":
        fmt = "decisiones" if decision else "despiece" if simple and compound else "flujo"
    if fmt == "flujo" and is_preparation(model):
        aliased = next((r for b in model.blocks for r in b.resources if r.alias), None)
        practice = (_tr('Si cambias el alias {p0}, ¿qué nombres debes actualizar al usar ese recurso?', p0=(aliased.alias))
                    if aliased else _tr('Elige una importación: identifica el recurso y el nombre con el que lo usarás.'))
        check = (_tr('El alias {p0} es un nombre local. Si lo cambias en el import, cambia también las referencias posteriores a ese alias.', p0=(aliased.alias))
                 if aliased else _tr('import prepara un recurso. Una llamada posterior, con paréntesis, solicita una operación concreta.'))
        return Representation(fmt, _tr('Prepara tu entorno en Python'),
            _tr('Esta celda prepara herramientas y, si aparece, solicita conectar Drive. Las tarjetas agrupan recursos; no representan dependencias entre ellos.'),
            _tr('Reconoce qué herramienta aporta cada importación y cómo la usarás en el código.'),
            practice,
            _tr('Escribe las importaciones para una tarea de tu clase. Justifica qué aporta cada recurso que elegiste.'),
            check)
    if fmt == "decisiones":
        return Representation(fmt, _tr('Comprender las alternativas'),
            _tr('Hay condiciones if: se muestran sus caminos posibles.'),
            _tr('Una condición abre caminos alternativos que pueden volver a reunirse.'),
            _tr('Predice un caso verdadero, uno falso y un caso en el límite. Justifica cada salida.'),
            _tr('Adapta la condición a un problema de tu especialidad con datos ficticios.'))
    if fmt == "despiece":
        return Representation(fmt, _tr('De los datos a la expresión'),
            _tr('Se conectan nombres definidos en esta celda y se descompone una operación.'),
            _tr('Relaciona cada nombre con su definición anterior y reconoce qué datos participan en el cálculo.'),
            _tr('Cambia un dato y predice qué expresiones podrían verse afectadas antes de ejecutar.'),
            _tr('Reutiliza esta estructura de cálculo con datos ficticios de tu especialidad.'))
    titles = {b.title for b in model.blocks}
    practice = _tr('Elige una caja y explica con tus palabras qué datos necesita y qué produce.')
    apply = _tr('Repite estos pasos con un ejemplo pequeño de tu clase. Explica qué cambiaste.')
    if _tr('Detectar registros repetidos') in titles:
        practice = _tr('Imagina dos filas con el mismo ID y Cycle. ¿Qué debería marcar la búsqueda de repeticiones?')
        apply = _tr('Crea una tabla de tres filas, repite una clave y comprueba qué filas quedan marcadas.')
    elif _tr('Calcular la media y la escala') in titles or _tr('Poner los datos en otra escala') in titles:
        practice = _tr('¿Qué datos se usan para aprender la media y la escala? Localízalos en el código.')
        apply = _tr('Transforma otra campaña con la misma referencia y compara sus valores.')
    elif _tr('Elegir filas y columnas') in titles:
        practice = _tr('Predice qué parte de la tabla quedará después de la selección.')
        apply = _tr('Cambia un criterio de selección y comprueba qué filas o columnas aparecen.')
    elif _tr('Resumir por ID') in titles:
        practice = _tr('¿Cuántos grupos esperas? Comprueba cuántos ID diferentes aparecen.')
        apply = _tr('Añade un resumen que te ayude a comparar las campañas y explica qué calcula.')
    elif _tr('Guardar una tabla en CSV') in titles:
        practice = _tr('Localiza el nombre del archivo y la tabla que se guardará en él.')
        apply = _tr('Abre el archivo guardado y comprueba sus filas y columnas.')
    return Representation(fmt, _tr('Así trabaja tu código'),
        _tr('Las cajas resumen las acciones que reconoce el analizador local.'),
        _tr('Cada caja explica una acción. El código completo conserva sus líneas originales.'),
        practice, apply)


@model_language
def select(model, requested="auto"):
    """Select both the representation and its reviewed local lesson."""
    from dataclasses import replace
    from .lessons import choose_lesson
    representation = _select(model, requested)
    return replace(representation, lesson_key=choose_lesson(model, representation).key)
