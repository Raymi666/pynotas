"""Source-linked reading steps. AST and tokens only; no execution or object lookup."""
from .i18n import tr as _tr
import ast
import io
import tokenize
from dataclasses import replace
from .model import ReadingStep, CaseContext
from .teaching import short, recipe
from .teacher import explain as teacher_explanation


DEFAULTS = {'os': 'os', 'scipy': 'scipy', 'np': 'numpy', 'numpy': 'numpy'}


def qualified(node, bindings):
    if isinstance(node, ast.Name):
        return bindings.get(node.id, '')
    if isinstance(node, ast.Attribute):
        base = qualified(node.value, bindings)
        return base + '.' + node.attr if base else ''
    return ''


def condition(node, bindings):
    if isinstance(node, ast.Call):
        q = qualified(node.func, bindings)
        arg = short(node.args[0]) if node.args else _tr('la ruta indicada')
        if q == 'os.path.exists':
            return _tr('Comprueba si existe la ruta {p0}.', p0=(arg))
        if q == 'os.path.isdir':
            return _tr('Comprueba si {p0} es una carpeta.', p0=(arg))
        if isinstance(node.func, ast.Attribute) and node.args:
            who = short(node.func.value)
            if node.func.attr == 'endswith':
                return _tr('Conserva los nombres de {p0} que terminan en {p1}.', p0=(who), p1=(arg))
            if node.func.attr == 'startswith':
                return _tr('Comprueba si {p0} comienza por {p1}.', p0=(who), p1=(arg))
    if (isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not)
            and isinstance(node.operand, ast.Call) and isinstance(node.operand.func, ast.Attribute)
            and node.operand.func.attr == 'startswith' and node.operand.args):
        return _tr('Excluye las claves de {p0} que comienzan por {p1}.', p0=(short(node.operand.func.value)), p1=(short(node.operand.args[0])))
    return _tr('Comprueba {p0}; el resultado decide si continúa por este camino.', p0=(short(node)))


def expression_steps(node, bindings):
    """Short, concrete actions for an expression, including its actual operands."""
    if isinstance(node, ast.IfExp):
        yes = ' '.join(expression_steps(node.body, bindings))
        no = ' '.join(expression_steps(node.orelse, bindings))
        return [condition(node.test, bindings), _tr('Si se cumple: ') + yes, _tr('Si no: ') + no]
    if isinstance(node, (ast.ListComp, ast.DictComp, ast.SetComp, ast.GeneratorExp)):
        result = []
        for g in node.generators:
            if (isinstance(g.iter, ast.Call) and qualified(g.iter.func, bindings) == 'os.listdir'
                    and g.iter.args):
                result.append(_tr('Lista los nombres de {p0} y llama {p1} a cada nombre.', p0=(short(g.iter.args[0])), p1=(short(g.target))))
            elif isinstance(g.iter, ast.Call) and isinstance(g.iter.func, ast.Attribute) and g.iter.func.attr == 'items':
                result.append(_tr('Recorre los pares nombre y valor de {p0} como {p1}.', p0=(short(g.iter.func.value)), p1=(short(g.target))))
            else:
                result.append(_tr('Recorre {p0} usando {p1} para cada elemento.', p0=(short(g.iter)), p1=(short(g.target))))
            result.extend(condition(c, bindings) for c in g.ifs)
        if isinstance(node, ast.DictComp):
            value = node.value
            if isinstance(value, ast.Call) and isinstance(value.func, ast.Name) and value.func.id == 'type' and value.args:
                result.append(_tr('Asocia cada clave {p0} con el tipo de {p1}, usando type().', p0=(short(node.key)), p1=(short(value.args[0]))))
            else:
                result.append(_tr('Asocia {p0} con {p1} en un diccionario.', p0=(short(node.key)), p1=(short(node.value))))
        elif isinstance(node, ast.GeneratorExp):
            result.append(_tr('Prepara {p0} para obtenerlo al recorrer el generador; aún no crea una lista.', p0=(short(node.elt))))
        else:
            result.append(_tr('Reúne {p0} en ', p0=(short(node.elt))) + (_tr('una lista.') if isinstance(node, ast.ListComp) else _tr('un conjunto sin repetidos.')))
        return result
    if isinstance(node, ast.Call):
        q = qualified(node.func, bindings)
        args = [short(a) for a in node.args]
        numeric = {'numpy.sqrt':('sqrt',_tr('Obtiene la raíz cuadrada de')),
                   'numpy.mean':('mean',_tr('Calcula el promedio de')),
                   'numpy.square':('square',_tr('Eleva al cuadrado los valores de')),
                   'numpy.abs':('abs',_tr('Obtiene el valor absoluto de')),
                   'numpy.absolute':('absolute',_tr('Obtiene el valor absoluto de')),
                   'numpy.max':('max',_tr('Selecciona el valor máximo de')),
                   'numpy.amax':('amax',_tr('Selecciona el valor máximo de'))}
        if q in numeric and args:
            name,verb=numeric[q]
            nested = expression_steps(node.args[0],bindings) if isinstance(node.args[0],(ast.BinOp,ast.Call)) else []
            return nested+[f'{verb} '+(_tr('ese resultado') if nested else args[0])+_tr(' con {p0}().', p0=(name))]
        if q in {'numpy.array','numpy.asarray'} and args:
            return [_tr('Organiza {p0} como un arreglo de NumPy para operar con sus valores.', p0=(args[0]))]
        if q == 'numpy.arange':
            return [_tr('Crea una secuencia numérica con los límites y el paso escritos; el límite final queda fuera.')]
        if q == 'os.path.join':
            return [_tr('Une los componentes ') + ', '.join(args) + _tr(' para formar una ruta.')] + [
                _tr('{p0} elige el primer elemento: en Python la posición inicial es 0.', p0=(short(a)))
                for a in node.args if isinstance(a, ast.Subscript) and isinstance(a.slice, ast.Constant) and a.slice.value == 0]
        if q == 'scipy.io.loadmat' and args:
            return [_tr('Lee el archivo MATLAB de {p0}.', p0=(args[0])), _tr('Devuelve un diccionario: cada nombre permite acceder a una variable del archivo.')]
        if q == 'os.listdir' and args:
            return [_tr('Lista los nombres que contiene la carpeta {p0}; no carga su contenido.', p0=(args[0]))]
        if q in {'os.path.exists', 'os.path.isdir'}:
            return [condition(node, bindings)]
        if isinstance(node.func, ast.Name) and node.func.id in {'print', 'display'}:
            formats = [a for a in node.args if isinstance(a, ast.JoinedStr)]
            fields = [short(v.value) for a in formats for v in a.values if isinstance(v, ast.FormattedValue)]
            if fields:
                result = [_tr('Construye el mensaje insertando ') + ', '.join(fields) + _tr(' en las llaves {…}.'), _tr('Muestra el mensaje debajo de la celda.')]
                for a in formats:
                    for v in a.values:
                        if isinstance(v,ast.FormattedValue) and v.format_spec:
                            spec=''.join(n.value for n in v.format_spec.values if isinstance(n,ast.Constant) and isinstance(n.value,str))
                            if spec.startswith('.') and spec.endswith('f') and spec[1:-1].isdigit():
                                result.append(_tr('{p0} presenta {p1} con {p2} decimales; no cambia el valor guardado.', p0=(spec), p1=(short(v.value)), p2=(int(spec[1:-1]))))
                for a in node.args:
                    for n in ast.walk(a):
                        if (isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == 'getattr'
                                and len(n.args) == 3 and isinstance(n.args[1], ast.Constant) and n.args[1].value == 'shape'):
                            result.append(_tr('getattr consulta las dimensiones de {p0}; usa {p1} si no tiene shape.', p0=(short(n.args[0])), p1=(short(n.args[2]))))
                return result
            return [_tr('Muestra ') + (', '.join(args) if args else _tr('una línea vacía')) + _tr(' debajo de la celda.')]
        if isinstance(node.func, ast.Name) and node.func.id in {'sum', 'len', 'type'} and args:
            return [{'sum':_tr('Suma los valores de {p0}.', p0=(args[0])), 'len':_tr('Cuenta los elementos de {p0}.', p0=(args[0])),
                     'type':_tr('Consulta el tipo de objeto de {p0}.', p0=(args[0]))}[node.func.id]]
        title, detail = recipe(node)
        if title == _tr('Usar una función'):
            params = args + [(k.arg + '=' if k.arg else '**') + short(k.value) for k in node.keywords]
            return [_tr('Llama a {p0} con ', p0=(short(node.func))) + (', '.join(params) if params else _tr('ningún argumento')) + '.',
                    _tr('Su tarea concreta depende de cómo esté definida esa función.')]
        return [detail]
    if isinstance(node, ast.BinOp):
        left, right = short(node.left), short(node.right)
        if isinstance(node.op,ast.Pow) and isinstance(node.right,ast.Constant) and node.right.value==2:
            return [_tr('Eleva {p0} al cuadrado (potencia 2).', p0=(left))]
        verbs = {ast.Div:_tr('Divide {p0} entre {p1}. El divisor debe ser distinto de cero.', p0=(left), p1=(right)),
                 ast.Mult:_tr('Multiplica {p0} por {p1}.', p0=(left), p1=(right)), ast.Sub:_tr('Resta {p0} de {p1}.', p0=(right), p1=(left)),
                 ast.Pow:_tr('Eleva {p0} a la potencia {p1}.', p0=(left), p1=(right)), ast.Add:_tr('Combina {p0} y {p1} mediante +, según su tipo.', p0=(left), p1=(right)),
                 ast.Mod:_tr('Calcula el resto de dividir {p0} entre {p1}.', p0=(left), p1=(right)), ast.FloorDiv:_tr('Divide {p0} entre {p1} y redondea hacia abajo.', p0=(left), p1=(right))}
        return [verbs.get(type(node.op), recipe(node)[1])]
    if isinstance(node, ast.Constant):
        return [_tr('Usa el valor {p0}.', p0=(short(node)))]
    if isinstance(node, (ast.List, ast.Tuple, ast.Set, ast.Dict)):
        if isinstance(node, ast.List) and not node.elts:
            return [_tr('Crea una lista vacía: [].')]
        return [recipe(node)[1]]
    if isinstance(node, ast.Name):
        return [_tr('Usa el objeto llamado {p0}; no crea una copia.', p0=(node.id))]
    if isinstance(node, ast.Subscript):
        if isinstance(node.slice, ast.Constant) and node.slice.value == 0:
            return [_tr('Toma el primer elemento de {p0}: la posición inicial es 0.', p0=(short(node.value)))]
        return [_tr('Selecciona en {p0} la parte indicada por [{p1}].', p0=(short(node.value)), p1=(short(node.slice)))]
    return [recipe(node)[1]]


def describe(node, block, bindings):
    title = block.title if block else _tr('Leer esta instrucción')
    fallback = list(block.summaries) if block else []
    if block and block.kind == 'setup':
        return title, fallback
    if isinstance(node, (ast.Import, ast.ImportFrom)):
        return title, [r.purpose + _tr(' Nombre de uso: ') + (r.access_name or r.binding) + '.' for r in block.resources]
    if isinstance(node, ast.If):
        test = short(node.test)
        detail = (_tr('Comprueba si {p0} tiene un valor verdadero. Una lista vacía cuenta como falso.', p0=(test))
                  if isinstance(node.test, ast.Name) else condition(node.test, bindings))
        alternate = _tr('Si es falso, pasa a la alternativa escrita abajo.') if node.orelse else _tr('Si es falso, omite esas líneas y continúa fuera del if.')
        return _tr('Elegir qué camino seguir'), [detail, _tr('Si es verdadero, entra en las líneas indentadas. ')+alternate]
    if isinstance(node, (ast.For, ast.AsyncFor)):
        return _tr('Repetir para cada elemento'), [_tr('Recorre {p0} y asigna cada elemento a {p1}.', p0=(short(node.iter)), p1=(short(node.target))),
                    _tr('Repite las líneas indentadas para cada elemento; si no hay elementos, no entra.')]
    if isinstance(node, ast.While):
        return title, [condition(node.test, bindings), _tr('Repite las líneas indentadas mientras se cumpla; revisa la condición antes de cada vuelta.')]
    value = getattr(node, 'value', None)
    if isinstance(node, (ast.Assign, ast.AnnAssign, ast.AugAssign, ast.Expr, ast.Return)) and value is not None:
        parts = expression_steps(value, bindings)
        numeric_q=qualified(value.func,bindings) if isinstance(value,ast.Call) else ''
        precise_numeric=numeric_q in {'numpy.sqrt','numpy.mean','numpy.square','numpy.abs','numpy.absolute','numpy.max','numpy.amax'}
        if block and block.topics and block.summaries and not precise_numeric and not isinstance(value, (ast.IfExp, ast.ListComp, ast.DictComp, ast.SetComp)):
            parts = list(block.summaries)
        if isinstance(node, ast.AugAssign):
            parts = fallback
        if isinstance(value, ast.IfExp) and isinstance(value.body, ast.ListComp):
            title = _tr('Buscar y filtrar nombres')
        elif isinstance(value, ast.DictComp):
            title = _tr('Organizar nombres y tipos') if any(isinstance(n, ast.Call) and short(n.func) == 'type' for n in ast.walk(value.value)) else _tr('Construir un diccionario')
        elif isinstance(value, ast.Call):
            q = qualified(value.func, bindings)
            title = {'numpy.array':_tr('Organizar datos numéricos'),'numpy.asarray':_tr('Organizar datos numéricos'),
                     'numpy.arange':_tr('Crear una secuencia numérica'),
                     'numpy.sqrt':_tr('Obtener la raíz cuadrada'),'numpy.mean':_tr('Calcular el promedio'),
                     'os.path.join':_tr('Construir la ruta del archivo'), 'scipy.io.loadmat':_tr('Cargar las variables de MATLAB'),
                     'os.listdir':_tr('Listar los nombres de una carpeta')}.get(q, title)
            if title == _tr('Usar una función'):
                title = _tr('Llamar a ') + short(value.func)
        if isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            target = ', '.join(short(t) for t in targets)
            if not any(_tr('Guarda el resultado en ') + target in p for p in parts):
                parts.append(_tr('Guarda el resultado en ') + target + '.')
        if isinstance(node, ast.Return):
            parts.append(_tr('Entrega ese valor y termina esta llamada a la función.'))
        return title, parts
    return title, fallback or [block.explanation if block else _tr('Lee esta instrucción según la sintaxis escrita.')]


def brief_reading(node,parts,bindings):
    """Short parallel reading for Letter; the full explanations remain in the model."""
    value=getattr(node,'value',None)
    if isinstance(node,ast.If):
        if parts and parts[0].startswith(_tr('Comprueba si la lista ')):
            return parts[0]+_tr(' Si tiene elementos, sigue las líneas indentadas; si no, toma la alternativa.') if node.orelse else parts[0]+_tr(' Si tiene elementos, sigue las líneas indentadas.')
        return _tr('Si {p0} es verdadero, entra en el bloque.', p0=(short(node.test)))+(_tr(' Si es falso, usa la alternativa.') if node.orelse else _tr(' Si es falso, lo omite.'))
    if isinstance(node,(ast.For,ast.AsyncFor)):
        return _tr('Recorre {p0}: cada elemento pasa a {p1}. Repite las líneas indentadas.', p0=(short(node.iter)), p1=(short(node.target)))
    if isinstance(value,ast.IfExp) and isinstance(value.body,ast.ListComp) and len(value.body.generators)==1:
        g=value.body.generators[0]
        if (isinstance(value.test,ast.Call) and qualified(value.test.func,bindings)=='os.path.exists'
                and isinstance(g.iter,ast.Call) and qualified(g.iter.func,bindings)=='os.listdir'
                and value.test.args and g.iter.args and isinstance(value.body.elt,ast.Name)
                and isinstance(g.target,ast.Name) and value.body.elt.id==g.target.id
                and len(g.ifs)==1 and isinstance(g.ifs[0],ast.Call)
                and isinstance(g.ifs[0].func,ast.Attribute) and g.ifs[0].func.attr=='endswith'
                and isinstance(g.ifs[0].func.value,ast.Name) and g.ifs[0].func.value.id==g.target.id
                and len(g.ifs[0].args)==1 and isinstance(value.orelse,ast.List) and not value.orelse.elts):
            return (_tr('Si existe {p0}, lista los nombres de {p1} y conserva los que terminan en {p2}. Si la ruta no existe, crea una lista vacía [].', p0=(short(value.test.args[0])), p1=(short(g.iter.args[0])), p2=(short(g.ifs[0].args[0]))))
        return (_tr('Si {p0} es verdadero, recorre {p1} como {p2}', p0=(short(value.test)), p1=(short(g.iter)), p2=(short(g.target)))
                + (_tr(' y conserva lo que cumple ')+', '.join(short(c) for c in g.ifs) if g.ifs else '')
                + _tr('. Si no, usa {p0}.', p0=(short(value.orelse))))
    if isinstance(value,ast.DictComp) and len(value.generators)==1:
        g=value.generators[0]
        if (isinstance(g.target,ast.Tuple) and len(g.target.elts)==2
                and all(isinstance(a,ast.Name) for a in g.target.elts)
                and isinstance(value.key,ast.Name) and value.key.id==g.target.elts[0].id
                and isinstance(value.value,ast.Call) and isinstance(value.value.func,ast.Name)
                and value.value.func.id=='type' and len(value.value.args)==1
                and isinstance(value.value.args[0],ast.Name) and value.value.args[0].id==g.target.elts[1].id):
            return (_tr('Recorre las parejas de {p0} y asocia cada clave con el tipo de su valor. ', p0=(short(g.iter)))
                    +' '.join(condition(c,bindings) for c in g.ifs))
        return (_tr('Recorre {p0} como {p1}; ', p0=(short(g.iter)), p1=(short(g.target)))
                + (_tr('filtra con ')+', '.join(short(c) for c in g.ifs)+'; ' if g.ifs else '')
                + _tr('asocia {p0} con {p1}.', p0=(short(value.key)), p1=(short(value.value))))
    if isinstance(value,ast.Call):
        q=qualified(value.func,bindings)
        if q=='scipy.io.loadmat' and value.args:return _tr('Lee {p0}: devuelve las variables del archivo en un diccionario.', p0=(short(value.args[0])))
        if q=='os.path.join':return _tr('Construye la ruta uniendo ')+', '.join(short(a) for a in value.args)+_tr('. [0] selecciona el primer elemento.') if any(isinstance(a,ast.Subscript) and isinstance(a.slice,ast.Constant) and a.slice.value==0 for a in value.args) else ' '.join(parts)
        if isinstance(value.func,ast.Name) and value.func.id=='print':
            fields=[v for a in value.args if isinstance(a,ast.JoinedStr) for v in a.values if isinstance(v,ast.FormattedValue)]
            shape=next((n for a in value.args for n in ast.walk(a) if isinstance(n,ast.Call) and short(n.func)=='getattr' and len(n.args)==3 and isinstance(n.args[1],ast.Constant) and n.args[1].value=='shape'),None)
            if shape:return _tr('Muestra el mensaje con los valores indicados; getattr consulta las dimensiones (shape) y usa {p0} si ese atributo no existe.', p0=(short(shape.args[2])))
            if fields:
                formats=[]
                for v in fields:
                    if v.format_spec:
                        spec=''.join(n.value for n in v.format_spec.values if isinstance(n,ast.Constant) and isinstance(n.value,str))
                        if spec.startswith('.') and spec.endswith('f') and spec[1:-1].isdigit():formats.append(_tr('{p0}: {p1} decimales', p0=(spec), p1=(int(spec[1:-1]))))
                return _tr('Inserta ')+', '.join(short(v.value) for v in fields)+_tr(' en el texto y lo muestra.')+(' '+'; '.join(formats)+'.' if formats else '')
            if all(isinstance(a,ast.Constant) and isinstance(a.value,str) for a in value.args):return _tr('Muestra el texto entre comillas en la salida de la celda.')
    compact=[p for p in parts if not p.startswith(_tr('Guarda el resultado en '))]
    return ' '.join(compact or parts)


def enrich_reading(model, tree, initial=None):
    from .analyzer import walk_details
    from .ml import update_bindings
    from .data_reading import invalidate_loops
    blocks = {(b.line, b.end_line, b.column, b.end_column): b for b in walk_details(model.blocks)}
    lines = model.source.splitlines(keepends=True)
    offsets = [0]
    for line in lines:
        offsets.append(offsets[-1] + len(line))
    tokens = list(tokenize.generate_tokens(io.StringIO(model.source).readline))
    candidates = []
    matlab_calls = []

    def position(line, bytecol):
        return offsets[line - 1] + len(lines[line - 1].encode('utf-8')[:bytecol].decode('utf-8'))

    def marker(keyword, after, before, scope, label, detail, kind='clause'):
        matches = [t for t in tokens if t.type == tokenize.NAME and t.string == keyword
                   and after < t.start[0] <= before]
        if not matches:
            return
        t = matches[0]
        candidates.append((offsets[t.start[0]-1]+t.start[1],t.start[0],label,(detail,),scope,kind))

    def visit(statements, bindings, scope=(), known_lists=(), loops=None):
        aliases = dict(bindings)
        lists=set(known_lists)
        loop_vars = dict(loops or {})
        for node in statements:
            b = blocks.get((node.lineno, node.end_lineno, node.col_offset, node.end_col_offset))
            title, parts = describe(node, b, aliases)
            if isinstance(node,ast.If) and isinstance(node.test,ast.Name) and node.test.id in lists:
                title=_tr('Comprobar si hay elementos')
                parts[0]=_tr('Comprueba si la lista {p0} contiene algún elemento. Una lista vacía cuenta como falso.', p0=(node.test.id))
            start = position(node.lineno, node.col_offset)
            if getattr(node, 'decorator_list', ()):
                start = position(node.decorator_list[0].lineno, max(0,node.decorator_list[0].col_offset-1))
            title, brief, aside = teacher_explanation(node,title,brief_reading(node,parts,aliases),aliases,qualified,b,loop_vars)
            candidates.append((start,node.lineno,title,tuple(parts),scope,'decision' if isinstance(node, ast.If) else 'instruction',brief,aside))
            expr = getattr(node,'value',None)
            if isinstance(expr,ast.Call) and qualified(expr.func,aliases)=='scipy.io.loadmat':
                matlab_calls.append(node.lineno)
            if isinstance(node, ast.If):
                tag = f'L{node.lineno}: {short(node.test)}'
                visit(node.body, aliases, scope + (_tr('Si es verdadero · ')+tag,),lists,loop_vars)
                if node.orelse:
                    last = node.body[-1].end_lineno
                    is_elif = isinstance(node.orelse[0],ast.If) and lines[node.orelse[0].lineno-1].lstrip().startswith('elif ')
                    if not is_elif:
                        marker('else',last,node.orelse[0].lineno,scope,_tr('Tomar el camino alternativo'),_tr('Solo entra aquí si la condición anterior es falsa.'))
                    visit(node.orelse,aliases,scope+(_tr('Si es falso · ')+tag,),lists,loop_vars)
            elif isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)):
                local = dict(aliases)
                # Function locals shadow imports throughout the function body.
                if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef)):
                    for arg in ast.walk(node.args):
                        if isinstance(arg,ast.arg):local[arg.arg]=''
                    for stmt in node.body:
                        for child in ast.walk(stmt):
                            if isinstance(child,ast.Name) and isinstance(child.ctx,ast.Store):local[child.id]=''
                visit(node.body,local,scope+((_tr('Dentro de la clase ') if isinstance(node,ast.ClassDef) else _tr('Dentro de la función '))+node.name+_tr(' · lectura del cuerpo'),))
            elif isinstance(node,(ast.For,ast.AsyncFor,ast.While,ast.With,ast.AsyncWith)):
                local = dict(aliases)
                inner_loops = dict(loop_vars)
                for n in ast.walk(getattr(node,'target',ast.Pass())):
                    if isinstance(n,ast.Name):
                        local[n.id]=''
                        inner_loops.pop(n.id,None)
                if isinstance(node,(ast.For,ast.AsyncFor)) and isinstance(node.target,ast.Name):
                    # Keep the source of the current item only inside this body.
                    inner_loops[node.target.id]=node.iter
                if isinstance(node,(ast.With,ast.AsyncWith)):
                    for item in node.items:
                        if item.optional_vars:
                            inner_loops=invalidate_loops(inner_loops,item.optional_vars)
                visit(node.body,local,scope+((_tr('En cada vuelta') if isinstance(node,(ast.For,ast.AsyncFor,ast.While)) else _tr('Dentro del contexto'))+f' · L{node.lineno}',),loops=inner_loops)
                if getattr(node,'orelse',()):
                    marker('else',node.body[-1].end_lineno,node.orelse[0].lineno,scope,_tr('Al terminar sin break'),_tr('Se usa si la repetición termina sin ejecutar break.'))
                    visit(node.orelse,local,scope+(_tr('Al terminar sin break'),),loops=invalidate_loops(loop_vars,node))
            elif isinstance(node,(ast.Try,getattr(ast,'TryStar',ast.Try))):
                visit(node.body,aliases,scope+(_tr('Intento dentro de try'),),loops=loop_vars)
                last=node.body[-1].end_lineno
                for handler in node.handlers:
                    name=short(handler.type) if handler.type else _tr('cualquier excepción')
                    marker('except',last,handler.body[0].lineno,scope,_tr('Responder a un error'),_tr('Maneja ')+name+_tr(' si se produce en el intento.'))
                    local=dict(aliases)
                    if handler.name:local[handler.name]=''
                    handler_loops={k:v for k,v in loop_vars.items() if k!=handler.name}
                    visit(handler.body,local,scope+(_tr('Si ocurre ')+name,),loops=handler_loops);last=handler.end_lineno
                for key,label in [('orelse',_tr('Sin excepción')),('finalbody',_tr('Al salir del intento'))]:
                    body=getattr(node,key)
                    if body:
                        marker('else' if key=='orelse' else 'finally',last,body[0].lineno,scope,label,
                               _tr('Se usa si try termina sin excepción.') if key=='orelse' else _tr('Se ejecuta al salir del intento, incluso si hubo un error.'))
                        visit(body,aliases,scope+(label,),loops=invalidate_loops(loop_vars,node));last=body[-1].end_lineno
            elif isinstance(node,ast.Match):
                last=node.lineno
                for case in node.cases:
                    pattern=short(case.pattern)
                    marker('case',last,case.body[0].lineno,scope,_tr('Comparar un patrón'),_tr('Prueba ')+pattern+(_tr(' y la condición ')+short(case.guard) if case.guard else '')+'.')
                    local=dict(aliases)
                    for n in ast.walk(case.pattern):
                        if isinstance(n,(ast.MatchAs,ast.MatchStar)) and n.name:local[n.name]=''
                    case_loops={k:v for k,v in loop_vars.items() if k not in {
                        n.name for n in ast.walk(case.pattern) if isinstance(n,(ast.MatchAs,ast.MatchStar)) and n.name}}
                    visit(case.body,local,scope+(_tr('Caso ')+pattern,),loops=case_loops);last=case.body[-1].end_lineno
            def list_expression(value):
                return isinstance(value,(ast.List,ast.ListComp)) or (isinstance(value,ast.IfExp) and list_expression(value.body) and list_expression(value.orelse))
            if isinstance(node,(ast.Assign,ast.AnnAssign)):
                targets=node.targets if isinstance(node,ast.Assign) else [node.target]
                for target in targets:
                    if isinstance(target,ast.Name):
                        lists.discard(target.id)
                        if list_expression(node.value):lists.add(target.id)
                    else:lists.clear()
            elif not isinstance(node,(ast.Import,ast.ImportFrom,ast.Pass)):
                lists.clear()
            aliases = update_bindings(node, aliases)
            loop_vars = invalidate_loops(loop_vars,node)
        return aliases

    aliases=dict(DEFAULTS);aliases.update(initial or {})
    visit(tree.body,aliases)
    candidates.sort(key=lambda c:c[0])
    # A leading comment belongs beside the following instruction, not the previous one.
    for i,candidate in enumerate(candidates):
        start=candidate[0]
        line_index=model.source.count('\n',0,start)
        prefix=model.source[offsets[line_index]:start]
        if prefix.strip():continue
        first=line_index
        while first>0 and (not lines[first-1].strip() or lines[first-1].lstrip().startswith('#')):
            if i and offsets[first-1] <= candidates[i-1][0]:break
            first-=1
        # Skip blank separator lines; include comments exactly as written.
        while first<line_index and not lines[first].strip():first+=1
        if first<line_index:
            candidates[i]=(offsets[first],)+candidate[1:]
    steps=[]
    asides=0
    for i,candidate in enumerate(candidates):
        start,line,title,parts,scope,kind=candidate[:6]
        brief=candidate[6] if len(candidate)>6 else ' '.join(parts)
        aside=candidate[7] if len(candidate)>7 and asides<2 else ''
        if aside:asides+=1
        # Partition the original source, including comments and clause headers.
        # It appears once beside the corresponding explanation, never as a second full copy.
        if i==0:start=0
        end=candidates[i+1][0] if i+1<len(candidates) else len(model.source)
        raw=model.source[start:end].rstrip()
        # Preserve indentation when starting at an AST token inside a physical line.
        line_index=model.source.count('\n',0,start)+1
        col=start-offsets[line_index-1]
        prefix=model.source[offsets[line_index-1]:start]
        if prefix.isspace():raw=' '*col+raw
        raw=raw.rstrip('; \t\r\n')
        end_line=line_index+raw.count('\n')
        steps.append(ReadingStep(title,raw,line_index,end_line,parts,scope,kind,brief,aside))
    case=None
    if matlab_calls:
        case=CaseContext(_tr('Abrir un archivo MATLAB y reconocer sus datos'),
            _tr('La carga de un archivo .mat permite usar en Python variables guardadas desde MATLAB. Sigue cada instrucción para entender cómo prepara estos datos.'),
            (_tr('Un archivo .mat guarda variables de MATLAB; pueden ser señales, matrices u otros datos.'),
             _tr('loadmat devuelve un diccionario. Las claves __header__, __version__ y __globals__ son metadatos del archivo.'),
             _tr('El tipo dice qué clase de objeto es cada valor; shape indica sus dimensiones. Conocer su estructura ayuda a elegir qué datos analizar.')),
            (_tr('Archivo .mat'),_tr('Cargar variables'),_tr('Diccionario en Python')),
            ('https://docs.scipy.org/doc/scipy/reference/generated/scipy.io.loadmat.html',))
        if 'os.listdir' in model.source and '[0]' in model.source:
            case=replace(case,facts=case.facts+(_tr('listdir no garantiza un orden: [0] elige el primer nombre de esa lista, no necesariamente el más reciente. exists comprueba existencia, no que la ruta sea una carpeta.'),),
                         sources=case.sources+('https://docs.python.org/3/library/os.html#os.listdir',))
    return replace(model,steps=tuple(steps),case=case)
