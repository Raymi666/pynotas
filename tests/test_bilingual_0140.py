import ast
import io
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import string
import tempfile
import unittest
from unittest.mock import patch

import pynotas
from pynotas.i18n import catalog, current_language, using_language
from pynotas.layout import build, fonts, Page
from pynotas.infographic import plan, draw_card
from pynotas.data_chains import describe


CHAIN = """import pandas as pd
df = pd.DataFrame({'motor': [1, 1, 2], 'vibration': [2, 4, 3]})
summary = df.groupby('motor')['vibration'].mean().reset_index()
ordered = summary.sort_values('vibration', ascending=False)
"""
ML = """import shap
from tensorflow import keras
model = keras.Sequential([keras.layers.Dense(8, activation='relu'), keras.layers.Dense(1)])
model.compile(optimizer='adam', loss='mse')
model.fit(X_train, y_train, epochs=10, validation_split=0.2)
explainer = shap.Explainer(model, background)
values = explainer(X_test)
shap.plots.beeswarm(values)
"""


class LanguageTests(unittest.TestCase):
    def test_default_is_spanish_and_source_is_identical(self):
        code = "# comentario\nseñal = 'Mostrar información'\nprint(señal)"
        es, en = pynotas.analizar(code), pynotas.analizar(code, language='en')
        self.assertEqual(es.language, 'es')
        self.assertEqual(en.source, code)
        self.assertEqual([(s.code,s.line,s.end_line) for s in es.steps],
                         [(s.code,s.line,s.end_line) for s in en.steps])
        self.assertIn("'Mostrar información'", en.stages[0].summary)
        self.assertIn('señal', en.stages[0].summary)
        self.assertIn('Store the result', en.stages[0].summary)

    def test_context_restored_on_error_and_concurrent_calls(self):
        with self.assertRaises(SyntaxError):pynotas.analizar('if:', language='en')
        self.assertEqual(current_language(), 'es')
        def run(language):
            m=pynotas.analizar('x=1', language=language)
            return m.language, m.stages[0].summary
        with ThreadPoolExecutor(max_workers=4) as executor:
            results=list(executor.map(run, ['es','en']*10))
        for language,summary in results:
            self.assertIn('Guardamos' if language=='es' else 'Store', summary)

    def test_custom_objective_is_not_translated(self):
        objective='Datos de entrada: mi clase'
        m=pynotas.analizar('x=1', objective, language='en')
        self.assertEqual(m.objective, objective)

    def test_selection_and_render_remember_model_language(self):
        m=pynotas.analizar('temperature=85\nif temperature>80:\n    status="ALERTA"', language='en')
        rep=pynotas.seleccionar(m)
        self.assertIn('alternatives', rep.title)
        html=pynotas.renderizar(m,rep,downloads=False,collapsed=True)
        self.assertIn('lang="en"', html)
        self.assertIn('Open PyNotas explanation', html)
        self.assertIn('Hide PyNotas explanation', html)
        self.assertNotIn('Ver explicación', html)
        self.assertNotIn(' open>', html)

    def test_templates_preserve_fields_and_formatting(self):
        def fields(message):
            try:return sorted((name,spec,conversion) for _,name,spec,conversion in string.Formatter().parse(message) if name is not None)
            except ValueError:return None
        for es,en in catalog().items():
            self.assertEqual(fields(es), fields(en), es)

    def test_neural_network_and_shap_are_explained_in_english(self):
        m=pynotas.analizar(ML,language='en')
        text=' '.join(s.title+' '+s.summary+' '+' '.join(s.details)+' '+s.tip for s in m.stages)
        for phrase in ('weights','epochs=10','validation_split=0.2','SHAP','reference','contribution'):
            self.assertIn(phrase,text)
        for phrase in ('Creamos','Preparamos','capas','entrenamiento','Pedimos','Paso 1'):
            self.assertNotIn(phrase,text)
        self.assertIn('Step 1:',text)

    def test_unique_loop_keeps_context_in_both_languages(self):
        code="cols=['a','b']\nfor col in cols:\n    print(df[col].unique())"
        en=pynotas.analizar(code,language='en').stages[-1].summary
        es=pynotas.analizar(code).stages[-1].summary
        self.assertIn('each column of df visited through cols',en)
        self.assertIn('cada columna de df que recorremos en cols',es)

    def test_exported_pdf_and_jpg_match_letter_pages(self):
        from pypdf import PdfReader
        from PIL import Image
        with tempfile.TemporaryDirectory() as tmp:
            pdf=pynotas.export(CHAIN,Path(tmp)/'notes.pdf')
            reader=PdfReader(pdf)
            self.assertTrue(all(tuple(p.mediabox)[2:]==(612,792) for p in reader.pages))
            self.assertIn('THE DATA JOURNEY',' '.join(p.extract_text() for p in reader.pages))
            self.assertNotIn('Guardamos',' '.join(p.extract_text() for p in reader.pages))
            jpg=pynotas.export(CHAIN,Path(tmp)/'notes.jpg',dpi=144)
            self.assertEqual(len(jpg),len(reader.pages))
            for path in jpg:
                with Image.open(path) as image:self.assertEqual(image.size,(1224,1584))

    def test_download_labels_and_source_are_preserved(self):
        html=pynotas.generate("value = 'Descargar PDF'",downloads=True)
        self.assertIn('Download PDF</a>',html)
        self.assertIn('Download JPG</a>',html)
        self.assertIn('Descargar PDF',html)  # Student literal, intentionally unchanged.

    def test_no_execution_or_dependency_imports(self):
        source="import unavailable_library\nraise RuntimeError('never run')"
        with patch('builtins.eval',side_effect=AssertionError('evaluation')):
            m=pynotas.analizar(source,language='en')
            html=pynotas.renderizar(m,pynotas.seleccionar(m),downloads=False)
        self.assertIn('unavailable_library',html)

    def test_invalid_language_rejected(self):
        for language in ('fr','EN',None,True):
            with self.assertRaises(ValueError):pynotas.analizar('x=1',language=language)

    def test_long_english_sheet_keeps_every_line(self):
        code='\n'.join(f'long_variable_{i} = {i}' for i in range(35))
        m=pynotas.analizar(code,language='en')
        doc=build(m,pynotas.seleccionar(m))
        self.assertGreater(len(doc.pages),1)
        self.assertEqual(len(m.steps),35)
        for page in doc.pages:
            for op in page.ops:
                if op[0]=='text':
                    self.assertLessEqual(op[2],792)
                    self.assertLessEqual(op[1]+fonts().stringWidth(op[3],op[6],op[4]),612)


class ChainTests(unittest.TestCase):
    def test_names_columns_measure_and_destination_are_concrete(self):
        for language in ('es','en'):
            model=pynotas.analizar(CHAIN,language=language)
            group,sort=model.stages[2:]
            self.assertEqual(group.flow[0],'df')
            self.assertEqual(group.flow[-1],'summary')
            self.assertEqual(sort.flow[-1],'ordered')
            self.assertIn('vibration',group.summary)
            self.assertIn('motor',group.summary)
            self.assertNotIn('If ',sort.summary)
            self.assertNotIn('Si ',sort.summary)
            json.dumps(model.to_dict())

    def test_unknown_input_is_qualified_and_rebound_input_is_not_guessed(self):
        m=pynotas.analizar("r=df.groupby('motor')['v'].max()",language='en')
        self.assertTrue(m.stages[0].summary.startswith('If df is a pandas table'))
        for prefix in ('df=custom()', 'import other as df', 'df=[]'):
            m=pynotas.analizar(prefix+"\nr=df.groupby('motor')['v'].max()",language='en')
            self.assertEqual(m.stages[-1].flow,())

    def test_conditional_origin_stays_conditional_in_later_steps(self):
        source="r=df.groupby('motor')['v'].max().reset_index()\ns=r.sort_values('v')"
        m=pynotas.analizar(source,language='en')
        self.assertTrue(m.stages[1].summary.startswith('If r is a pandas table'))
        self.assertIn('from lowest to highest',m.stages[1].summary)
        self.assertTrue(m.stages[1].flow)

    def test_unsupported_or_mutating_chain_has_no_invented_flow(self):
        calls=["df.sort_values('v',inplace=True)", "df.sort_values('v',**options)",
               "df.groupby('motor').apply(custom)", "df.groupby(level=0).mean()",
               "df.groupby('motor')['v'].mean().sort_values('v')",
               "df.sort_values('v',axis=1)", "df[['motor','v']].groupby('motor').mean()"]
        for code in calls:
            self.assertIsNone(describe(ast.parse('r='+code).body[0],{'df':'@pandas.DataFrame'}),code)

    def test_aggregation_and_count_differ_from_mean(self):
        a=pynotas.analizar("r=df.groupby('motor')['v'].count()",language='en')
        self.assertIn('non-missing',a.stages[0].summary)
        b=pynotas.analizar("r=df.groupby('motor').agg({'v':['mean','max']}).reset_index()",language='en')
        self.assertIn("{'v': ['mean', 'max']}",b.stages[0].summary)

    def test_diagram_fits_measured_card(self):
        for lang in ('en','es'):
            m=pynotas.analizar(CHAIN,language=lang)
            with using_language(lang):
                for stage in m.stages:
                    for width in (276,564):
                        design=plan(stage,width);p=Page('test')
                        bottom=draw_card(p,24,0,width,stage,1,design)
                        self.assertLessEqual(bottom,design['height'])
                        for op in p.ops:
                            if op[0]=='text':self.assertLessEqual(op[1]+fonts().stringWidth(op[3],op[6],op[4]),24+width)


if __name__=='__main__':unittest.main()
