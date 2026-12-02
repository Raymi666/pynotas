"""A teacher's reading of syntax. Never imports, evaluates or inspects user data.

Return a plain explanation and an optional analogy separately, so the renderer
can give the explanation priority and limit jokes without dropping information.
"""
from .i18n import tr as _tr
import ast
from .teaching import short


def name(node):
    text = short(node)
    return text if len(text) <= 100 else _tr('la expresión escrita en el código')


def question(node):
    if isinstance(node, ast.Compare) and len(node.ops) == 1:
        words = {ast.Gt: _tr('es mayor que'), ast.GtE: _tr('es mayor o igual que'),
                 ast.Lt: _tr('es menor que'), ast.LtE: _tr('es menor o igual que'),
                 ast.Eq: _tr('es igual a'), ast.NotEq: _tr('es distinto de'),
                 ast.In: _tr('está en'), ast.NotIn: _tr('no está en'),
                 ast.Is: _tr('es el mismo objeto que'), ast.IsNot: _tr('es otro objeto distinto de')}
        if type(node.ops[0]) in words:
            return f'{name(node.left)} {words[type(node.ops[0])]} {name(node.comparators[0])}'
    return _tr('{p0} cuenta como verdadero', p0=(name(node)))


def destination(node):
    targets = node.targets if isinstance(node, ast.Assign) else [node.target]
    if len(targets) == 1 and isinstance(targets[0], (ast.Tuple, ast.List)):
        return _tr('Repartimos lo recibido entre {p0}, en ese orden.', p0=(name(targets[0])))
    return _tr('Guardamos el resultado en ') + ', '.join(name(t) for t in targets) + '.'


def explain(node, title, fallback, bindings, resolve, block=None, loops=None):
    """Prefer specific, qualified operations over guesses based on method names."""
    from .data_reading import explain as explain_data
    data_explanation = explain_data(node, bindings, loops or {})
    if data_explanation:
        return data_explanation
    from .data_chains import describe as describe_chain
    chain = describe_chain(node, bindings)
    if chain:
        return chain.title, chain.summary, ''
    if isinstance(node, (ast.Import, ast.ImportFrom)) and block:
        parts = []
        friendly = {
            'numpy': _tr('Traemos NumPy, una caja de herramientas para calcular con números y grupos de datos.'),
            'matplotlib.pyplot': _tr('Traemos pyplot, la herramienta de Matplotlib para dibujar y personalizar gráficos.'),
            'pandas': _tr('Traemos pandas para trabajar con tablas de filas y columnas.'),
            'os': _tr('Traemos os para trabajar con carpetas y rutas de archivos.'),
            'scipy.io': _tr('Traemos scipy.io para leer y guardar archivos de datos, como los .mat de MATLAB.'),
        }
        for r in block.resources:
            if r.binding == '*':
                parts.append(_tr('Traemos los nombres públicos del módulo. El * no muestra cuáles son en esta línea.'))
                continue
            parts.append(friendly.get(r.qualified_name, _tr('Traemos {p0}. {p1}', p0=(r.qualified_name), p1=(r.purpose))))
            parts.append(_tr('Le ponemos el apodo {p0} para usarlo en el código.', p0=(r.alias)) if r.alias
                         else _tr('Lo usamos como {p0}.', p0=(r.access_name or r.binding)))
        joke = _tr('¡Ya tenemos ayudante para las cuentas!') if any(r.qualified_name == 'numpy' for r in block.resources) else ''
        return _tr('Preparar las herramientas'), ' '.join(parts), joke
    if block and block.kind == 'setup':
        return title, fallback, ''
    if isinstance(node, ast.If):
        if fallback.startswith(_tr('Comprueba si la lista ')):
            detail = fallback.split('. ')[0] + _tr('. Si tiene elementos, seguimos las líneas desplazadas a la derecha.')
        else:
            detail = _tr('Preguntamos si {p0}. Si la respuesta es sí, seguimos las líneas desplazadas a la derecha.', p0=(question(node.test)))
        detail += _tr(' Si es no, vamos a la alternativa.') if node.orelse else _tr(' Si es no, saltamos esas líneas.')
        return _tr('Elegir un camino'), detail, _tr('Un cruce de caminos: la condición pone el semáforo.')
    if isinstance(node, (ast.For, ast.AsyncFor)):
        if (isinstance(node.iter, ast.Call) and isinstance(node.iter.func, ast.Attribute)
                and node.iter.func.attr == 'items' and isinstance(node.target, ast.Tuple)
                and len(node.target.elts) == 2):
            a, b = (name(n) for n in node.target.elts)
            return _tr('Revisar cada pareja'), (_tr('Recorremos las parejas de {p0} con items(). En cada vuelta, el nombre pasa a {p1} y el valor a {p2}. Repetimos las líneas desplazadas a la derecha.', p0=(name(node.iter.func.value)), p1=(a), p2=(b))), ''
        return _tr('Repetir, uno por uno'), (_tr('Tomamos cada elemento de {p0} y lo llamamos {p1}. Con cada uno repetimos las líneas desplazadas a la derecha. Si no hay elementos, no entramos.', p0=(name(node.iter)), p1=(name(node.target)))), _tr('Python hace las vueltas; tú te ahorras copiar y pegar.')
    if isinstance(node, ast.While):
        return _tr('Repetir mientras se cumpla'), (_tr('Comprobamos si {p0} antes de cada vuelta. Mientras se cumpla, repetimos las líneas desplazadas a la derecha. Cuando no, salimos.', p0=(question(node.test)))), ''
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        prefix = _tr('Preparamos una función asíncrona') if isinstance(node, ast.AsyncFunctionDef) else _tr('Preparamos una función')
        return _tr('Preparar {p0}', p0=(node.name)), (_tr('{p0} llamada {p1}. Las líneas desplazadas a la derecha son su receta; def la define, no ejecuta ahora ese cuerpo.', p0=(prefix), p1=(node.name))), _tr('Escribimos la receta antes de ponernos a cocinar.')
    if isinstance(node, ast.Return):
        detail = (_tr('Devolvemos ') + name(node.value) if node.value else _tr('Devolvemos None (ningún valor explícito)'))
        return _tr('Entregar la respuesta'), detail + _tr(' y terminamos esta llamada a la función.'), ''
    if isinstance(node, ast.AugAssign):
        verbs = {ast.Add: _tr('aplicamos +'), ast.Sub: 'restamos', ast.Mult: _tr('multiplicamos por'), ast.Div: _tr('dividimos entre')}
        if type(node.op) in verbs:
            return _tr('Actualizar un valor'), _tr('Tomamos {p0}, {p1} {p2} y guardamos el resultado de nuevo en {p3}.', p0=(name(node.target)), p1=(verbs[type(node.op)]), p2=(name(node.value)), p3=(name(node.target))), ''
    if isinstance(node, ast.AnnAssign) and node.value is None:
        return _tr('Indicar el tipo esperado'), _tr('Anotamos {p0} como tipo esperado para {p1}. Esta línea no le asigna un valor.', p0=(name(node.annotation)), p1=(name(node.target))), ''
    value = getattr(node, 'value', None)
    if not isinstance(node, (ast.Assign, ast.AnnAssign, ast.Expr)) or value is None:
        return title, fallback, ''
    detail, aside = '', ''
    assigned = isinstance(node, (ast.Assign, ast.AnnAssign))
    if isinstance(value, ast.Constant):
        title = _tr('Ponerle nombre a un dato')
        detail = _tr('Tomamos {p0}.', p0=(name(value)))
    elif isinstance(value, ast.List):
        title = _tr('Reunir los datos')
        detail = (_tr('Creamos una lista vacía [], lista para guardar elementos.') if not value.elts
                  else _tr('Reunimos los elementos entre [ ] en una lista. Conservan el orden escrito.'))
    elif isinstance(value, ast.DictComp) and len(value.generators) == 1 and 'type' not in bindings:
        g = value.generators[0]
        if (isinstance(value.value, ast.Call) and isinstance(value.value.func, ast.Name)
                and value.value.func.id == 'type' and len(value.value.args) == 1):
            detail = (_tr('Recorremos {p0}. Para cada {p1}, consultamos con type qué clase de dato es {p2}. Armamos un diccionario de nombres y tipos.', p0=(name(g.iter)), p1=(name(value.key)), p2=(name(value.value.args[0]))))
            # Preserve every filter, rather than assuming that all dictionaries
            # omit MATLAB metadata.
            for cond in g.ifs:
                if isinstance(cond, ast.UnaryOp) and isinstance(cond.op, ast.Not) and isinstance(cond.operand, ast.Call) and isinstance(cond.operand.func, ast.Attribute) and cond.operand.func.attr == 'startswith' and cond.operand.args:
                    detail += _tr(' Excluimos los nombres que comienzan por {p0}.', p0=(name(cond.operand.args[0])))
                else:detail += _tr(' Solo guardamos las parejas que cumplen {p0}.', p0=(name(cond)))
    elif isinstance(value, ast.Name):
        title = _tr('Usar un dato que ya tenemos')
        detail = _tr('Usamos lo que tiene el nombre {p0}. El nuevo nombre apunta al mismo objeto; no hacemos una copia.', p0=(value.id))
    elif isinstance(value, ast.BinOp):
        a, b = name(value.left), name(value.right)
        if isinstance(value.op, ast.Pow) and isinstance(value.right, ast.Constant) and value.right.value == 2:
            title, detail = _tr('Elevar al cuadrado'), _tr('Elevamos {p0} al cuadrado: **2 significa multiplicar por sí mismo. Con un arreglo de NumPy se hace en cada elemento.', p0=(a))
        elif isinstance(value.op, ast.Div):
            title, detail = _tr('Dividir'), _tr('Dividimos {p0} entre {p1}. El divisor debe ser distinto de cero.', p0=(a), p1=(b))
        elif isinstance(value.op, ast.Add):
            title, detail = _tr('Combinar con +'), _tr('Aplicamos + a {p0} y {p1}. Con números suma; con textos o listas los une. Depende de los datos.', p0=(a), p1=(b))
        elif isinstance(value.op, ast.Sub):
            title, detail = _tr('Restar'), _tr('A {p0} le restamos {p1}.', p0=(a), p1=(b))
        elif isinstance(value.op, ast.Mult):
            title, detail = _tr('Multiplicar con *'), _tr('Aplicamos * a {p0} y {p1}. Con números multiplica; un texto o una lista por un entero se repite.', p0=(a), p1=(b))
    elif isinstance(value, ast.Compare):
        title, detail = _tr('Comparar'), _tr('Comprobamos si {p0}. La comparación indica verdadero o falso; con arreglos puede producir varias respuestas.', p0=(question(value)))
    elif isinstance(value, ast.Subscript):
        title = _tr('Elegir una parte')
        if isinstance(value.slice, ast.Constant) and value.slice.value == 0:
            detail = _tr('Tomamos el elemento de {p0} que corresponde a [0]. En listas y arreglos es el primero: Python empieza a contar en cero.', p0=(name(value.value)))
        else:
            detail = _tr('Buscamos en {p0} la parte indicada entre [{p1}].', p0=(name(value.value)), p1=(name(value.slice)))
    elif isinstance(value, ast.Call):
        from .learning import explain as learning_explanation
        lesson = learning_explanation(value, bindings)
        if lesson:
            detail = ' '.join((lesson.summary,) + lesson.details)
            if assigned:
                detail += ' ' + destination(node)
            return lesson.title, detail, lesson.tip
        q = resolve(value.func, bindings)
        builtin = isinstance(value.func, ast.Name) and value.func.id not in bindings
        arg = name(value.args[0]) if value.args else ''
        nested = bool(value.args and isinstance(value.args[0], (ast.Call, ast.BinOp)))
        if q in {'numpy.mean', 'numpy.sqrt', 'numpy.square', 'numpy.array', 'numpy.asarray'} and arg and not nested:
            if q == 'numpy.mean':
                title = _tr('Calcular el promedio')
                if not value.keywords and len(value.args) == 1:
                    detail = _tr('Tomamos los números de {p0}, los sumamos y dividimos entre la cantidad de datos.', p0=(arg))
                    aside = _tr('Como repartir la cuenta en partes iguales.')
                else:
                    detail = _tr('Calculamos el promedio de {p0} siguiendo las opciones escritas en la llamada.', p0=(arg))
            elif q == 'numpy.sqrt':
                title, detail = _tr('Obtener la raíz cuadrada'), _tr('Pedimos a sqrt la raíz cuadrada de {p0}. Por ejemplo, la raíz de 9 es 3, porque 3 × 3 = 9.', p0=(arg))
            elif q == 'numpy.square':
                title, detail = _tr('Elevar al cuadrado'), _tr('Multiplicamos cada valor de {p0} por sí mismo con square.', p0=(arg))
            else:
                title, detail = _tr('Preparar números para calcular'), _tr('Organizamos {p0} en un arreglo de NumPy: un grupo de datos con el que podemos hacer cálculos.', p0=(arg))
        elif q == 'scipy.io.loadmat' and arg:
            title, detail = _tr('Abrir el archivo MATLAB'), _tr('Abrimos el archivo indicado por {p0}. Recibimos sus variables en un diccionario: cada nombre sirve para encontrar su dato.', p0=(arg))
            aside = _tr('Como un archivador: buscas la etiqueta y encuentras el contenido.')
        elif q == 'os.path.join':
            title, detail = _tr('Armar la dirección del archivo'), _tr('Unimos ') + ', '.join(name(a) for a in value.args) + _tr(' para construir una ruta.')
            if any(isinstance(a, ast.Subscript) and isinstance(a.slice, ast.Constant) and a.slice.value == 0 for a in value.args):
                detail += _tr(' [0] elige el primer elemento de la lista, no necesariamente el archivo más reciente.')
        elif q == 'numpy.arange' and value.args:
            title = _tr('Crear una secuencia de números')
            args = value.args
            opts = {k.arg:name(k.value) for k in value.keywords}
            start = arg if len(args)>1 or 'stop' in opts else '0'
            stop = name(args[1]) if len(args)>1 else opts.get('stop',arg)
            step = name(args[2]) if len(args)>2 else opts.get('step','1')
            detail = _tr('Creamos números desde {p0} hacia {p1}, con un paso de {p2}. El límite final queda fuera.', p0=(start), p1=(stop), p2=(step))
        elif q == 'numpy.sin' and arg:
            title, detail = _tr('Calcular el seno'), _tr('Pasamos {p0} a sin. Calcula el seno de esos ángulos, que deben estar en radianes. Con varios ángulos, devuelve un valor para cada uno.', p0=(arg))
        elif q in {'numpy.fft.fft', 'numpy.fft.rfft', 'scipy.fft.fft', 'scipy.fft.rfft'} and arg:
            title, detail = _tr('Transformar las muestras'), _tr('Entregamos las muestras de {p0} a {p1}. Devuelve números que representan sus componentes de frecuencia; esta llamada todavía no las dibuja.', p0=(arg), p1=(name(value.func)))
        elif q in {'numpy.fft.fftfreq', 'numpy.fft.rfftfreq', 'scipy.fft.fftfreq', 'scipy.fft.rfftfreq'} and arg:
            distance = next((name(k.value) for k in value.keywords if k.arg=='d'),name(value.args[1]) if len(value.args)>1 else _tr('1 (el valor predeterminado)'))
            title, detail = _tr('Preparar el eje de frecuencias'), _tr('Usamos {p0} como cantidad de muestras y {p1} como separación entre ellas. Con eso calculamos las frecuencias del eje.', p0=(arg), p1=(distance))
        elif q.startswith('matplotlib.pyplot.'):
            op = q.rsplit('.', 1)[-1]
            if op == 'plot':
                title = _tr('Dibujar los datos')
                if len(value.args) == 1:
                    detail = _tr('Dibujamos los valores de {p0} en el eje vertical. Su posición 0, 1, 2… se usa en el horizontal.', p0=(arg))
                elif len(value.args) == 2 and not isinstance(value.args[1], ast.Constant):
                    detail = _tr('Usamos {p0} para el eje horizontal y {p1} para el vertical. plot une los puntos según el orden de los datos.', p0=(arg), p1=(name(value.args[1])))
                else:detail = _tr('Dibujamos las series indicadas entre paréntesis, siguiendo los estilos y opciones escritos.')
            elif op in {'xlabel', 'ylabel', 'title'} and arg:
                where = {'xlabel':_tr('al eje horizontal'),'ylabel':_tr('al eje vertical'),'title':_tr('al título del gráfico')}[op]
                title, detail = _tr('Poner una etiqueta'), _tr('Ponemos el texto {p0} {p1}. Así sabemos qué estamos mirando.', p0=(arg), p1=(where))
            elif op == 'show':title, detail = _tr('Mostrar el gráfico'), _tr('Mostramos las figuras que hemos preparado. Los cálculos y el dibujo se hicieron en las llamadas anteriores.')
            elif op == 'legend':title, detail = _tr('Identificar las series'), _tr('Añadimos la leyenda al gráfico con las etiquetas indicadas, o con las que ya tienen las series.')
            elif op in {'figure','subplots'}:title, detail = _tr('Preparar dónde dibujar'), _tr('Preparamos una figura para los gráficos.') + (_tr(' subplots devuelve la figura y sus ejes: las zonas donde dibujaremos.') if op=='subplots' else '')
        elif builtin and value.func.id == 'range' and value.args:
            title, detail = _tr('Preparar las vueltas'), _tr('range prepara una secuencia de enteros con los límites de {p0}. El límite final no se incluye.', p0=(name(value)))
        elif builtin and value.func.id == 'print':
            title = _tr('Mostrar en pantalla')
            # Preserve format specifications and shape lookups from the precise reader.
            if any(isinstance(a, ast.JoinedStr) for a in value.args):
                detail = fallback.replace(_tr('Inserta '), _tr('Ponemos ')).replace(_tr(' en el texto y lo muestra.'), _tr(' dentro del mensaje y lo mostramos en pantalla.'))
                import re
                detail = re.sub(r'(\.\d+f): (\d+) decimales', _tr('El formato \\1 muestra \\2 decimales'), detail)
                if 'decimales' in detail:detail += _tr(' Cambia cómo se ve, no el valor guardado.')
                shape = next((n for a in value.args for n in ast.walk(a) if isinstance(n,ast.Call)
                              and isinstance(n.func,ast.Name) and n.func.id=='getattr' and 'getattr' not in bindings
                              and len(n.args)==3 and isinstance(n.args[1],ast.Constant) and n.args[1].value=='shape'),None)
                if shape:
                    detail = (_tr('Mostramos el mensaje con los valores entre llaves. getattr busca shape: la forma de los datos, por ejemplo filas y columnas. Si no encuentra ese atributo, usa {p0}.', p0=(name(shape.args[2]))))
            else:
                detail = _tr('Mostramos ') + (', '.join(name(a) for a in value.args) if value.args else _tr('una línea vacía')) + _tr(' en la salida de la celda.')
            if any(k.arg == 'file' for k in value.keywords):
                title = _tr('Enviar un mensaje');detail = _tr('Enviamos el texto al destino indicado por file, en lugar de la salida habitual.')
            elif len(value.args) == 1 and isinstance(value.args[0], ast.Name):
                aside = _tr('Ya tenemos el dato; ahora le damos voz.')
        elif builtin and value.func.id in {'sum', 'len', 'type'} and arg:
            title, detail = {
                'sum': (_tr('Sumar los datos'), _tr('Sumamos los elementos de {p0}.', p0=(arg))),
                'len': (_tr('Contar los elementos'), _tr('Contamos cuántos elementos tiene {p0}. No sumamos sus valores.', p0=(arg))),
                'type': (_tr('Reconocer el tipo'), _tr('Consultamos qué tipo de objeto es {p0}, por ejemplo una lista o un número.', p0=(arg))),
            }[value.func.id]
            if value.func.id == 'sum' and len(value.args) > 1:detail += _tr(' Empezamos la suma en {p0}.', p0=(name(value.args[1])))
        elif not q or not q.startswith(('numpy.', 'scipy.', 'os.', 'matplotlib.', 'pandas.', 'seaborn.', 'sklearn.', '@sklearn.', 'keras.', '@keras.', 'tensorflow.', '@tensorflow.', 'google.colab.')):
            # A method called mean/loadmat/fit is not necessarily NumPy/SciPy/ML.
            title = _tr('Pedir una tarea a ') + name(value.func)
            inputs = ', '.join(name(a) for a in value.args) or _tr('ningún dato posicional')
            detail = _tr('Llamamos a {p0} con {p1}. Su tarea depende de cómo se haya definido.', p0=(name(value.func)), p1=(inputs))
        if detail and value.keywords and not (builtin and value.func.id == 'print'):
            detail += _tr(' Opciones: ') + ', '.join((k.arg + '=' if k.arg else '**') + name(k.value) for k in value.keywords) + '.'
    if not detail:
        detail = fallback.replace(_tr('líneas indentadas'), _tr('líneas desplazadas a la derecha'))
        # Remove the old destination sentence before adding a consistent one below.
        if assigned and _tr('Guarda el resultado en ') in detail:
            detail = detail.split(_tr('Guarda el resultado en '))[0].rstrip()
    if assigned:
        detail += ' ' + destination(node)
    return title, detail, aside
