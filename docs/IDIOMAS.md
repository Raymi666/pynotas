# Idiomas / Languages

PyNotas 0.14 mantiene un único analizador y cambia el idioma de los mensajes.
El español continúa como opción predeterminada.

```python
import pynotas
pynotas.activar(idioma="es")
pynotas.enable(language="en")
```

En una llamada independiente: `generar(codigo, idioma="en")`,
`analizar(codigo, language="en")`, `guardar(codigo, ruta, idioma="en")` o
`exportar(codigo, ruta, idioma="en")`. Las alternativas en inglés son
`generate`, `enable`, `disable` y `export`.

El idioma se guarda en el modelo pedagógico y se recupera al seleccionar,
dibujar y exportar. Un contexto local evita que dos generaciones simultáneas
mezclen idiomas. Cambiarlo actualiza el observador existente; no añade otro.
Las notas anteriores conservan su idioma hasta volver a ejecutar su celda.

## Contribuir una traducción

Los mensajes revisados están en `src/pynotas/locales/en.json`. Las claves son
mensajes originales; sus valores son traducciones. Los campos `{source}`,
`{p0}`, etc. se mantienen exactamente, incluida su conversión o formato.

1. Escribe mensajes sencillos centrados en los datos y la acción.
2. Usa `tr("mensaje", source=nombre)` para textos con datos insertados.
3. Traduce el mensaje, nunca el nombre ni el código del estudiante.
4. Mantén sin traducir claves internas, nombres de métodos, rutas y opciones.
5. Añade un ejemplo que compruebe ambos idiomas y conserve el código original.

Los glosarios estáticos propios de la biblioteca se materializan en el idioma
activo mediante `localize_static`. Esa función no debe aplicarse al espacio de
variables del estudiante ni a sus resultados.

**English:** the same AST rules serve both languages. Translate developer-owned
messages and preserve interpolation fields. Do not translate student source,
identifiers or values. Run `python -m unittest discover -s tests -v` before
submitting a change. Include a minimal example when reporting an unclear note.

## Límites

La biblioteca no traduce comentarios, textos del programa ni objetivos escritos
por el docente. Las explicaciones no son una traducción automática en tiempo real:
no se envía código a un servicio ni se consulta un LLM.
