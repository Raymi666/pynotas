"""Concrete, syntax-only teaching for recognized ML, neural-network and SHAP calls.

No imports of the student's libraries, data inspection, evaluation or network.
Rules are reviewed against the references in docs/EXPLICACIONES.md.
"""
from .i18n import tr as _tr
import ast
from dataclasses import dataclass
from .ml import (canonical, qualified, SHAP_EXPLAINERS, KERAS_MODELS,
                 TORCH_LAYERS, TORCH_LOSSES, TORCH_OPTIMIZERS, CONSTRUCTORS)


@dataclass(frozen=True)
class Lesson:
    title: str
    summary: str
    details: tuple[str, ...] = ()
    tip: str = ''
    kind: str = 'code'


def text(node):
    return ast.unparse(node)


def explain(call, names):
    if not isinstance(call, ast.Call):
        return None
    q = canonical(qualified(call.func, names))
    opts = {kw.arg: kw.value for kw in call.keywords if kw.arg is not None}
    used = set()

    def arg(index, key, default='lo indicado en el código'):
        if key in opts:
            used.add(key)
            return text(opts[key])
        return text(call.args[index]) if len(call.args) > index else _tr(default)

    def option(key, meaning, details):
        if key in opts:
            used.add(key)
            details.append(f'{key}={text(opts[key])}: {meaning}.')

    def result(title, summary, details=(), tip='', kind='code'):
        details = list(details)
        for kw in call.keywords:
            if kw.arg not in used:
                label = (kw.arg + '=') if kw.arg else '**'
                details.append(_tr('{p0}{p1}: opción adicional; su significado no está descrito por esta regla.', p0=(label), p1=(text(kw.value))))
        return Lesson(title, summary, tuple(details), tip, kind)

    if q == 'shap.datasets.california':
        count = arg(0, 'n_points', 'None')
        request = _tr(' Pedimos una muestra de {p0} registros.', p0=(count)) if count != 'None' else ''
        return result(_tr('Preparar un ejemplo de viviendas'),
            _tr('Cargamos el conjunto de viviendas de California.') + request,
            (_tr('El primer resultado contiene las características de cada zona; el segundo, el valor mediano de sus viviendas.'),),
            _tr('Aquí preparamos datos; todavía no entrenamos ni calculamos explicaciones SHAP.'))
    if q in {'shap.utils.sample', 'shap.sample'}:
        data, count = arg(0, 'X'), arg(1, 'nsamples', '100')
        details = []
        option('random_state', _tr('semilla para repetir la selección con la misma versión'), details)
        return result(_tr('Elegir una muestra de los datos'),
            _tr('Tomamos al azar hasta {p0} filas de {p1}, sin reemplazo en SHAP 0.42 o posterior.', p0=(count), p1=(data)), details,
            _tr('Esta muestra puede servir de referencia para SHAP; elegirla todavía no explica el modelo.'))
    if q == 'sklearn.linear_model.LinearRegression':
        details = []
        option('fit_intercept', _tr('controla si el modelo incluye un término independiente'), details)
        return result(_tr('Preparar una regresión lineal'),
            _tr('Creamos un modelo que combina las variables con pesos para estimar un número. Los pesos se aprenderán con fit.'), details)
    if q in {'sklearn.neural_network.MLPClassifier', 'sklearn.neural_network.MLPRegressor'}:
        details = []
        for key, meaning in [('hidden_layer_sizes', _tr('neuronas de cada capa oculta, en el orden escrito')), ('activation', _tr('transformación usada en las capas ocultas')), ('max_iter', _tr('límite de iteraciones del entrenamiento; puede detenerse antes')), ('random_state', _tr('semilla para repetir las operaciones aleatorias con la misma configuración'))]:
            option(key, meaning, details)
        task = _tr('distinguir clases') if q.endswith('Classifier') else _tr('estimar cantidades')
        return result(_tr('Preparar una red de varias capas'), _tr('Creamos una red para {p0}. Cada capa transforma los datos y entrega su salida a la siguiente; fit aprenderá los pesos.', p0=(task)), details)

    if q in KERAS_MODELS or q == 'torch.nn.Sequential':
        details = []
        if q.endswith('Sequential'):
            if q.startswith('keras.'):
                nodes = call.args[:1] or ([opts['layers']] if 'layers' in opts else [])
                if 'layers' in opts: used.add('layers')
                layers = nodes[0].elts if nodes and isinstance(nodes[0], (ast.List, ast.Tuple)) else nodes
            else:
                layers = call.args
            for i, layer in enumerate(layers, 1):
                child = explain(layer, names)
                detail = child.summary + (' ' + ' '.join(child.details) if child.details else '') if child else _tr('Usamos {p0}; revisa su definición para conocer esa capa.', p0=(text(layer)))
                details.append(_tr('Paso {p0}: {p1}', p0=(i), p1=(detail)))
            return result(_tr('Conectar las capas de la red'),
                _tr('Organizamos las capas en orden: cada una recibe la salida de la anterior. Construir la red todavía no la entrena.'), details)
        inputs, outputs = arg(0, 'inputs'), arg(1, 'outputs')
        return result(_tr('Unir entradas y salidas de la red'), _tr('Construimos el modelo que conecta {p0} con {p1}. Las capas intermedias ya definen ese recorrido.', p0=(inputs), p1=(outputs)))
    if q == 'keras.layers.Dense':
        units = arg(0, 'units')
        activation = arg(1, 'activation', 'None')
        meanings = {"'relu'": _tr('ReLU deja pasar los valores positivos y convierte los negativos en cero.'),
                    "'sigmoid'": _tr('Sigmoid lleva cada salida a un valor entre 0 y 1.'),
                    "'softmax'": _tr('Softmax convierte las salidas en proporciones que suman 1 en el eje aplicado.'),
                    'None': _tr('Sin activación adicional, la salida es una suma con pesos y, por defecto, un sesgo.'),
                    "'linear'": _tr('La activación lineal deja la combinación tal como está.')}
        details = [meanings.get(activation, _tr('activation={p0}: función que transforma la combinación de entradas.', p0=(activation)))]
        for key, meaning in [('input_shape', _tr('forma esperada de una muestra, sin contar el lote')), ('use_bias', _tr('controla si se añade un término independiente'))]:
            option(key, meaning, details)
        return result(_tr('Crear una capa de neuronas'), _tr('Creamos una capa con {p0} salidas. Cada una combina las entradas mediante pesos.', p0=(units)), details)
    if q in {'keras.Input', 'keras.layers.Input'}:
        return result(_tr('Indicar la forma de entrada'), _tr('Declaramos una entrada con forma {p0}, sin incluir el tamaño del lote. No estamos creando ejemplos de entrenamiento.', p0=(arg(0, "shape"))))
    if q in {'keras.layers.Dropout', 'torch.nn.Dropout'}:
        rate = arg(0, 'rate' if q.startswith('keras.') else 'p', '0.5')
        return result(_tr('Desactivar algunas entradas al entrenar'),
            _tr('Dropout pone entradas a cero al azar con proporción {p0} durante el entrenamiento y reescala las restantes.', p0=(rate)),
            tip=_tr('Durante la inferencia normal, Dropout deja pasar las entradas. No elimina neuronas de forma permanente.'))
    if q in {'keras.layers.Flatten', 'torch.nn.Flatten'}:
        details = []
        option('start_dim', _tr('primera dimensión que se combina'), details)
        option('end_dim', _tr('última dimensión que se combina'), details)
        return result(_tr('Reordenar los datos en una fila'), _tr('Flatten junta dimensiones para preparar la entrada de otra capa. Cambia la forma, no aprende pesos.'), details)
    if q == 'torch.nn.Linear':
        inputs, outputs = arg(0, 'in_features'), arg(1, 'out_features')
        details = []
        option('bias', _tr('controla si se añade un término independiente'), details)
        return result(_tr('Conectar entradas con salidas'), _tr('Creamos una capa que recibe {p0} valores por posición y produce {p1}. Combina las entradas con pesos; no añade una activación.', p0=(inputs), p1=(outputs)), details)
    if q in {'torch.nn.ReLU', 'torch.nn.Sigmoid', 'torch.nn.Softmax'}:
        op = q.rsplit('.', 1)[-1]
        summary = {'ReLU': _tr('Preparamos ReLU: deja pasar los valores positivos y convierte los negativos en cero.'),
                   'Sigmoid': _tr('Preparamos Sigmoid: transforma cada valor a un número entre 0 y 1.'),
                   'Softmax': _tr('Preparamos Softmax: convierte valores en proporciones que suman 1 en el eje indicado.')}[op]
        details = []
        option('dim', _tr('eje en el que se normalizan las proporciones'), details)
        return result(_tr('Preparar una activación'), summary, details)
    if q in TORCH_LOSSES:
        summaries = {'MSELoss': _tr('Preparamos una medida del error: eleva al cuadrado la diferencia entre predicción y objetivo; por defecto promedia.'),
                     'CrossEntropyLoss': _tr('Preparamos una pérdida de clasificación que compara las puntuaciones sin normalizar con los objetivos. No se aplica softmax antes para el caso habitual.'),
                     'BCEWithLogitsLoss': _tr('Preparamos una pérdida binaria que combina sigmoid y comparación con los objetivos en un cálculo estable.')}
        details = []
        option('reduction', _tr('cómo se reúnen los errores: media, suma o sin reducción'), details)
        return result(_tr('Elegir cómo medir el error'), summaries[q.rsplit('.', 1)[-1]], details)
    if q in TORCH_OPTIMIZERS or q == 'keras.optimizers.Adam':
        details = []
        if q.startswith('torch.'):
            details.append(_tr('params={p0}: pesos que podrá actualizar el optimizador.', p0=(arg(0, "params"))))
        for key in ('lr', 'learning_rate'):
            option(key, _tr('controla la escala de los ajustes de los pesos'), details)
        return result(_tr('Preparar el ajuste de los pesos'), _tr('Creamos el optimizador {p0}. Crear esta herramienta todavía no cambia los pesos.', p0=(q.rsplit(".", 1)[-1])), details)
    if q == 'keras.callbacks.EarlyStopping':
        details = []
        for key, meaning in [('monitor', _tr('medida cuyo progreso se observa')), ('patience', _tr('épocas sin mejora que se toleran antes de detenerse')), ('restore_best_weights', _tr('si es True, recupera los pesos del mejor valor observado')), ('mode', _tr('indica si mejorar significa subir o bajar la medida'))]:
            option(key, meaning, details)
        return result(_tr('Preparar una parada del entrenamiento'), _tr('Creamos una regla que puede detener fit cuando la medida observada deja de mejorar. Hay que pasarla a callbacks en fit.'), details)

    if q in SHAP_EXPLAINERS:
        model = arg(0, 'model')
        key = 'masker' if q == 'shap.Explainer' else 'data'
        reference = arg(1, key, '')
        types = {'Explainer': _tr('un explicador SHAP'), 'TreeExplainer': _tr('un explicador SHAP para árboles'),
                 'DeepExplainer': _tr('un explicador Deep SHAP para redes compatibles'),
                 'GradientExplainer': _tr('un explicador de gradientes esperados para redes compatibles'),
                 'KernelExplainer': _tr('un explicador Kernel SHAP para una función de predicción'),
                 'LinearExplainer': _tr('un explicador SHAP para modelos lineales')}
        summary = _tr('Preparamos {p0} para {p1}.', p0=(types[q.split(".")[-1]]), p1=(model))
        details = ([_tr('{p0}={p1}: referencia usada para comparar u ocultar variables; todavía no son las filas que vamos a explicar.', p0=(key), p1=(reference))] if reference else [])
        for key, meaning in [('algorithm', _tr('método para calcular las contribuciones')), ('model_output', _tr('salida del modelo que se quiere explicar')), ('feature_perturbation', _tr('cómo se trata la dependencia entre variables')), ('feature_names', _tr('nombres usados para identificar las variables')), ('seed', _tr('semilla para las operaciones aleatorias'))]:
            option(key, meaning, details)
        return result(_tr('Preparar la explicación del modelo'), summary, details,
                      _tr('Las contribuciones describen la salida del modelo respecto de una referencia; no prueban causas.'))
    is_explainer = q in {'@' + n for n in SHAP_EXPLAINERS}
    is_shap_values = q in {'@' + n + '.shap_values' for n in SHAP_EXPLAINERS}
    if is_explainer or is_shap_values:
        data = arg(0, 'X')
        details = []
        for key, meaning in [('nsamples', _tr('cantidad de evaluaciones o muestras usadas por el método')), ('max_evals', _tr('límite de evaluaciones para la explicación')), ('check_additivity', _tr('controla la comprobación de la suma de contribuciones'))]:
            option(key, meaning, details)
        return result(_tr('Calcular el aporte de las variables'),
            _tr('Pedimos contribuciones SHAP para las filas de {p0}. Indican cuánto aporta cada variable a la salida respecto de la referencia.', p0=(data)), details,
            _tr('Un aporte positivo sube la salida explicada y uno negativo la baja; las unidades dependen de esa salida.'))
    if q in {'shap.plots.beeswarm', 'shap.plots.bar', 'shap.plots.waterfall', 'shap.summary_plot', 'shap.dependence_plot', 'shap.force_plot'}:
        data = arg(0, 'shap_values')
        op = q.rsplit('.', 1)[-1]
        summaries = {
            'beeswarm': _tr('Dibujamos las contribuciones de {p0}. Cada punto representa una muestra para una variable; su posición indica el aporte.', p0=(data)),
            'bar': _tr('Dibujamos barras con las contribuciones de {p0}. Para varias muestras resume la magnitud media; con una explicación muestra sus aportes individuales.', p0=(data)),
            'waterfall': _tr('Dibujamos cómo los aportes de {p0} llevan desde la referencia hasta la salida explicada. Se necesita una sola predicción y una salida seleccionada.', p0=(data)),
            'summary_plot': _tr('Resumimos visualmente las contribuciones de {p0}; el tipo de gráfico depende de plot_type y de los datos.', p0=(data)),
            'dependence_plot': _tr('Dibujamos la variable {p0} frente a su contribución SHAP para observar cómo varía su aporte.', p0=(data)),
            'force_plot': _tr('Preparamos un gráfico de fuerzas desde la referencia {p0}: muestra aportes que suben o bajan la salida.', p0=(data))}
        details = []
        for key, meaning in [('max_display', _tr('máximo de entradas visibles en el resumen')), ('show', _tr('controla si la función muestra el gráfico al terminar')), ('plot_type', _tr('tipo de representación')), ('interaction_index', _tr('variable usada para colorear posibles interacciones'))]:
            option(key, meaning, details)
        return result(_tr('Dibujar la explicación SHAP'), summaries[op], details, _tr('El gráfico explica al modelo; no demuestra que una variable sea la causa del resultado.'), 'plot')

    if not q.startswith('@'):
        return None
    ctor, _, method = q[1:].rpartition('.')
    receiver = text(call.func.value) if isinstance(call.func, ast.Attribute) else text(call.func)
    if q in {'@' + n for n in TORCH_LOSSES}:
        return result(_tr('Comparar predicciones y objetivos'), _tr('Calculamos el error entre {p0} y {p1}, usando la pérdida preparada. Todavía no actualizamos pesos.', p0=(arg(0, "input")), p1=(arg(1, "target"))))
    if q == '@torch.loss_value.backward':
        return result(_tr('Calcular cómo cambia el error'), _tr('backward calcula gradientes: cuánto influye cada parámetro en el error. Los acumula; el optimizador usará esa información para ajustar pesos.'))
    if ctor in TORCH_OPTIMIZERS and method in {'zero_grad', 'step'}:
        return result(_tr('Limpiar los gradientes') if method == 'zero_grad' else _tr('Actualizar los pesos'),
            _tr('Limpiamos los gradientes anteriores antes de calcular los del siguiente paso; no borramos los pesos.') if method == 'zero_grad' else _tr('El optimizador ajusta los pesos con los gradientes disponibles y su configuración.'))
    if ctor in TORCH_LAYERS and method in {'train', 'eval'}:
        return result(_tr('Cambiar el modo de la red'),
            _tr('{p0}.eval() activa el modo de evaluación. No calcula métricas ni desactiva por sí solo los gradientes.', p0=(receiver)) if method == 'eval' else
            _tr('{p0}.train configura el modo con {p1}. Cambia el comportamiento de capas como Dropout; esta llamada no entrena pesos.', p0=(receiver), p1=(arg(0, "mode", "True"))))
    if q in {'@' + n for n in TORCH_LAYERS | KERAS_MODELS}:
        return result(_tr('Pasar los datos por la red'), _tr('Entregamos {p0} a {p1} y calculamos su salida con los pesos actuales. Esta llamada no realiza por sí sola un paso de optimización.', p0=(arg(0, "inputs")), p1=(receiver)))
    if ctor in KERAS_MODELS and method == 'add':
        layer = call.args[0] if call.args else opts.get('layer')
        child = explain(layer, names) if layer is not None else None
        if 'layer' in opts:used.add('layer')
        return result(_tr('Añadir una capa a la red'), _tr('Añadimos {p0} al final de {p1}.', p0=(text(layer) if layer is not None else _tr('la capa indicada')), p1=(receiver)),
                      (child.summary, *child.details) if child else ())
    if ctor in KERAS_MODELS and method == 'compile':
        details = []
        for key, meaning in [('optimizer', _tr('herramienta que actualiza los pesos')), ('loss', _tr('error que el entrenamiento intentará reducir')), ('metrics', _tr('medidas que se mostrarán para observar el desempeño'))]:
            option(key, meaning, details)
        return result(_tr('Elegir cómo aprenderá la red'), _tr('Configuramos {p0} antes de entrenar. Elegimos cómo medir el error y cómo ajustar sus pesos.', p0=(receiver)), details, _tr('compile prepara; fit entrena.'))
    if (ctor in KERAS_MODELS or ctor in CONSTRUCTORS) and method in {'fit', 'predict', 'evaluate'}:
        x = arg(0, 'x' if ctor in KERAS_MODELS else 'X')
        if method == 'predict':
            return result(_tr('Obtener predicciones'), _tr('Pasamos {p0} a {p1} para obtener sus estimaciones con los parámetros actuales. No volvemos a entrenarlo.', p0=(x), p1=(receiver)))
        y = arg(1, 'y', _tr('los objetivos suministrados'))
        if method == 'evaluate':
            return result(_tr('Medir el desempeño de la red'), _tr('Comparamos la salida de {p0} para {p1} con {p2}. Recibimos la pérdida y las métricas configuradas, sin ajustar pesos.', p0=(receiver), p1=(x), p2=(y)))
        details = []
        for key, meaning in [('epochs', _tr('límite de épocas; cada época recorre el entrenamiento y una parada temprana puede reducirlo')), ('batch_size', _tr('cantidad de ejemplos por lote')), ('validation_split', _tr('fracción reservada para validación; no se usa para ajustar pesos')), ('validation_data', _tr('datos y objetivos usados para comprobar el progreso')), ('callbacks', _tr('acciones ejecutadas durante el entrenamiento, como una parada temprana')), ('verbose', _tr('cantidad o estilo de mensajes de progreso'))]:
            option(key, meaning, details)
        if ctor in KERAS_MODELS:
            summary = _tr('Entrenamos {p0}: recibe {p1}, compara sus respuestas con {p2} y ajusta los pesos para reducir el error.', p0=(receiver), p1=(x), p2=(y))
        elif CONSTRUCTORS.get(ctor) in {'scaling', 'pca', 'kmeans'}:
            return None
        else:
            summary = _tr('Ajustamos {p0} con {p1} como entradas y {p2} como respuestas que debe aprender a estimar.', p0=(receiver), p1=(x), p2=(y))
        return result(_tr('Aprender con entradas y respuestas'), summary, details, _tr('Entrenar no mide cómo responderá con datos nuevos; eso se comprueba por separado.'))
    return None
