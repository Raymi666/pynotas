"""Explain a supported pandas receiver chain from input to destination.

Only source syntax is read. Known rebinding disables pandas-specific claims;
unresolved notebook inputs are described conditionally. No values are invented.
"""
import ast
from dataclasses import dataclass
from .i18n import tr
from .ml import instance


@dataclass(frozen=True)
class ChainReading:
    title: str
    summary: str
    details: tuple[str, ...]
    flow: tuple[str, ...]
    kind: str
    result_type: str


def _parts(node):
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
        root, parts = _parts(node.func.value)
        return root, parts + [node]
    if isinstance(node, ast.Subscript):
        root, parts = _parts(node.value)
        return root, parts + [node]
    return node, []


def _argument(call, position, key, default=None):
    return next((k.value for k in call.keywords if k.arg == key),
                call.args[position] if len(call.args) > position else default)


def _label(node):
    return ast.unparse(node)


def _columns(node):
    return (isinstance(node, ast.Constant) and type(node.value) in (str, int)
            or isinstance(node, (ast.List, ast.Tuple)) and bool(node.elts)
            and all(isinstance(n, ast.Constant) and type(n.value) in (str, int) for n in node.elts))


def describe(node, names):
    value = getattr(node, 'value', None)
    if value is None or any(isinstance(n, ast.NamedExpr) for n in ast.walk(value)):
        return None
    root, parts = _parts(value)
    # Root constructor calls are not themselves receiver operations.
    while parts and isinstance(root, ast.Name) and root.id in names and names[root.id] == 'pandas':
        first = parts.pop(0)
        root = first
        if instance(root, names):
            break
        return None
    if not parts:
        return None
    identity = instance(root, names)
    unknown = (isinstance(root, ast.Name) and root.id not in names
               or identity == '@?pandas.DataFrame')
    if identity != '@pandas.DataFrame' and not unknown:
        return None
    source = _label(root)
    condition = tr('Si {source} es una tabla de pandas, ', source=source) if unknown else ''
    details, actions, route = [], [], [source]
    grouped = False
    selected = tr('las columnas seleccionadas')
    result_type = '@pandas.DataFrame'
    reductions = {'max': tr('el máximo'), 'min': tr('el mínimo'),
                  'mean': tr('el promedio'), 'sum': tr('la suma'),
                  'count': tr('la cantidad de valores no vacíos'),
                  'median': tr('la mediana'), 'std': tr('la desviación estándar')}
    methods = []
    for part in parts:
        if isinstance(part, ast.Subscript):
            if not grouped or not _columns(part.slice):
                return None
            selected = _label(part.slice)
            result_type = '@pandas.Series' if isinstance(part.slice, ast.Constant) else '@pandas.DataFrame'
            details.append(tr('Elegimos {columns}: los datos sobre los que haremos el cálculo.', columns=selected))
            continue
        method = part.func.attr
        methods.append(method)
        options = {k.arg: k.value for k in part.keywords}
        # Unknown **options or mutation would make the claimed result ambiguous.
        if None in options or ('inplace' in options and not
                (isinstance(options['inplace'], ast.Constant) and options['inplace'].value is False)):
            return None
        if method == 'groupby' and not grouped:
            key = _argument(part, 0, 'by')
            if key is None or not _columns(key) or 'level' in options:
                return None
            grouped = True
            group = _label(key)
            action = tr('agrupamos las filas por {key}', key=group)
            actions.append(action)
            details.append(tr('groupby({key}): reúne las filas con la misma clave; todavía no las resume.', key=group))
            route.append(tr('Grupos por {key}', key=group))
            result_type = ''  # A groupby object is not a DataFrame.
        elif method in reductions and grouped:
            action = tr('calculamos {measure} de {columns} en cada grupo', measure=reductions[method], columns=selected)
            actions.append(action)
            details.append(tr('{method}(): {action}.', method=method, action=action))
            route.append(tr('{measure} por grupo', measure=reductions[method]))
            # Conservative: only a later reset_index gives a tracked table.
            result_type = ''
            grouped = False
        elif method in {'agg', 'aggregate'} and grouped:
            specification = _argument(part, 0, 'func')
            if specification is None:
                return None
            spec = _label(specification)
            actions.append(tr('aplicamos los resúmenes {spec} a cada grupo', spec=spec))
            details.append(tr('agg({spec}): combina los cálculos indicados; sus nombres y columnas están escritos aquí.', spec=spec))
            route.append(tr('Resúmenes por grupo'))
            result_type = ''
            grouped = False
        elif method == 'reset_index' and not grouped:
            drop = options.get('drop', ast.Constant(False))
            if not isinstance(drop, ast.Constant) or type(drop.value) is not bool:
                return None
            details.append(tr('reset_index(): descarta el índice anterior.') if drop.value else
                           tr('reset_index(): lleva las claves del índice a columnas y crea un índice nuevo.'))
            if not drop.value:
                result_type = '@pandas.DataFrame'
        elif method == 'sort_values' and not grouped:
            # A reduction may have returned a Series. Its sort_values signature
            # has no `by` argument; do not describe it as sorting table rows.
            if result_type != '@pandas.DataFrame':
                return None
            by = _argument(part, 0, 'by')
            if by is None or not _columns(by):
                return None
            axis = options.get('axis', ast.Constant(0))
            if not isinstance(axis, ast.Constant) or axis.value not in (0, 'index'):
                return None
            ascending = options.get('ascending', ast.Constant(True))
            if isinstance(ascending, ast.Constant) and type(ascending.value) is bool:
                direction = tr('de menor a mayor') if ascending.value else tr('de mayor a menor')
            else:
                direction = tr('según ascending={value}', value=_label(ascending))
            actions.append(tr('ordenamos por {columns}, {direction}', columns=_label(by), direction=direction))
            details.append(tr('sort_values(): ordena las filas por {columns}, {direction}; no cambia sus valores.', columns=_label(by), direction=direction))
            route.append(tr('Filas ordenadas'))
        else:
            return None
        # Every non-primary option remains visible and gets an honest explanation.
        handled = {'groupby': {'by'}, 'agg': {'func'}, 'aggregate': {'func'},
                   'reset_index': {'drop'}, 'sort_values': {'by', 'ascending', 'axis'}}.get(method, set())
        for key, option in options.items():
            if key not in handled:
                meanings = {'as_index': tr('controla si las claves quedan en el índice del resumen'),
                            'dropna': tr('controla el tratamiento de claves vacías al agrupar'),
                            'sort': tr('controla el orden de las claves de grupo'),
                            'observed': tr('controla si se incluyen categorías no observadas'),
                            'skipna': tr('controla si se omiten los valores vacíos'),
                            'ddof': tr('resta este número a N en el divisor'),
                            'numeric_only': tr('limita el cálculo a columnas numéricas'),
                            'na_position': tr('ubica los valores vacíos al principio o al final')}
                details.append(tr('{key}={value}: {meaning}.', key=key, value=_label(option),
                                  meaning=meanings.get(key, tr('opción adicional; consulta la documentación de este método'))))
    if not actions or not any(m in {'groupby', 'sort_values'} for m in methods):
        return None
    target = None
    if isinstance(node, (ast.Assign, ast.AnnAssign)):
        targets = node.targets if isinstance(node, ast.Assign) else [node.target]
        target = ', '.join(_label(t) for t in targets)
    summary = condition + tr('tomamos {source}: ', source=source) + '; '.join(actions) + '.'
    if not condition:
        summary = summary[0].upper() + summary[1:]
    if target:
        summary += ' ' + tr('Guardamos el resultado en {target}.', target=target)
        route.append(target)
    else:
        route.append(tr('Resultado de la expresión'))
    is_group = 'groupby' in methods
    return ChainReading(tr('Resumir cada grupo') if is_group else tr('Ordenar los resultados'),
                        summary, tuple(details), tuple(route), 'group' if is_group else 'sort',
                        result_type.replace('@pandas.', '@?pandas.') if unknown else result_type)
