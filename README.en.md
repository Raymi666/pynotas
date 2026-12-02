# PyNotas

**Understand your Python code, step by step.** Open-source visual learning notes
for students, teachers and anyone studying code written by a person or an LLM.

[Español](README.md) · English

PyNotas reads recognized Python syntax and turns it into illustrated cheatsheets:
the original code, short explanations, parameter meanings and a practice prompt.
The notebook's normal output stays visible; the notes start collapsed and can
be opened, downloaded as PDF or JPG, and hidden again.

It uses local analysis and reviewed templates. **No LLM, API key or paid service
is required. Your cell is not executed a second time.**

## Install in Colab or Jupyter

```python
%pip install pynotas
```

In a new cell:

```python
import pynotas
pynotas.enable(language="en")
```

Now run your own Python cells. Open **Open PyNotas explanation** below their
normal output. `import pynotas` alone enables Spanish notes; `enable` switches
the existing observer to English without registering another one.

Already installed? Use `%pip install --upgrade pynotas`, restart the runtime,
and run the import/enable cell again. Existing saved notes are not retroactively
translated; rerun the cells whose notes you want to regenerate.

For a reproducible class, pin `%pip install "pynotas==0.14.0"`.

## What's new in 0.14

- Spanish and English explanations, controls and downloads in the same package.
- More concrete pandas grouping and sorting: the source, columns, calculation
  and destination are named explicitly.
- A data-flow diagram for supported grouping/sorting chains, with no invented
  numeric results.
- Neural-network and SHAP explanations in both languages.

For example, `summary = df.groupby('motor')['vibration'].mean().reset_index()`
explains grouping by motor and calculating mean vibration within each group,
then saving the result as `summary`. When the source does not establish that
`df` is a pandas table, the explanation states that assumption explicitly.

See the runnable [bilingual notebook](examples/02_Bilingual.ipynb).

## Options and standalone files

```python
pynotas.enable(language="en", collapsed=True)
pynotas.enable(language="es")
pynotas.disable()
```

Outside a notebook, source text can be explained without running it:

```python
import pynotas
code = "values = [2, 4, 6]\nmean = sum(values) / len(values)"
html = pynotas.generate(code, language="en")
pynotas.export(code, "notes.pdf", language="en")
pynotas.export(code, "notes.jpg", language="en")
```

PDF export produces one file; JPG export returns one file per Letter page.
`pynotas.export(None, "notes.pdf")` exports the last successful notebook sheet
in the language in which it was generated, including supported captured figures.

The command line also works: `python -m pynotas example.py --language en`.
Source comments, identifiers, string values and custom teacher objectives are
preserved, including Spanish names inside English explanations.

## Scope

PyNotas explains supported syntax and known operations; it does not verify
program correctness, inspect data values, observe executed branches or guarantee
an explanation for every third-party function. Unknown calls receive an honest
general description. Long code may need several Letter pages.

Already displayed PNG/JPEG figures can be included without recomputing them.
HTML tables and interactive charts that only publish HTML are not captured.
See [coverage and limitations](docs/EXPLICACIONES.md).

## Contribute

Share a small code example and explain which note was unclear. Contributions to
rules, translations, examples and accessibility are welcome. See
[CONTRIBUTING.md](CONTRIBUTING.md) and [localization](docs/IDIOMAS.md).

Licensed under [MIT](LICENSE). Included fonts retain their own license.
The package name remains **pynotas** in both languages; no separate `pynotes`
package is needed.
