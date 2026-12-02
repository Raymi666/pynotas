"""Local, reviewed messages. Never translate source code or contact a service.

Language belongs to one analysis/render operation, not a process-wide switch.
Interpolated values are passed unchanged to translated message templates.
"""
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import fields, is_dataclass, replace
from functools import lru_cache, wraps
import json
from pathlib import Path

_LANGUAGE = ContextVar('pynotas_language', default='es')


def validate(language):
    if language not in ('es', 'en'):
        raise ValueError("idioma / language: use 'es' or 'en'.")
    return language


def current_language():
    return _LANGUAGE.get()


@contextmanager
def using_language(language):
    token = _LANGUAGE.set(validate(language))
    try:
        yield
    finally:
        _LANGUAGE.reset(token)


@lru_cache(maxsize=1)
def catalog():
    return json.loads((Path(__file__).parent / 'locales' / 'en.json').read_text(encoding='utf-8'))


def tr(message, **values):
    """Translate a developer-authored message; preserve interpolated user values."""
    template = catalog().get(message, message) if _LANGUAGE.get() == 'en' else message
    return template.format(**values) if values else template


def localize_static(value):
    """Materialize library-owned static glossary values in the active language.

    Only used at named, immutable glossary lookups; never applied to a student
    model, namespace, code string, identifier or runtime value.
    """
    if _LANGUAGE.get() == 'es':
        return value
    if isinstance(value, str):
        return tr(value)
    if isinstance(value, dict):
        return {key: localize_static(item) for key, item in value.items()}
    if isinstance(value, tuple):
        return tuple(localize_static(item) for item in value)
    if isinstance(value, list):
        return [localize_static(item) for item in value]
    if is_dataclass(value) and not isinstance(value, type):
        return replace(value, **{f.name: localize_static(getattr(value, f.name)) for f in fields(value)})
    return value


def model_language(function):
    """Rendering and selection honor the language saved with the model."""
    @wraps(function)
    def wrapped(model, *args, **kwargs):
        with using_language(model.language):
            return function(model, *args, **kwargs)
    return wrapped
