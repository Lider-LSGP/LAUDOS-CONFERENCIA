import os
import tempfile
import unittest
from datetime import date
from io import BytesIO
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile
from streamlit.testing.v1 import AppTest

class Interface(unittest.TestCase):
    def test_simulacao_exportacao(self):
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ,{'DATABASE_URL':'','CONTADOR_DB':str(Path(d)/'c.sqlite'),'CADASTRO_DB':str(Path(d)/'a.sqlite')}):
            app=AppTest.from_file(str(Path(__file__).with_name('app.py')),default_timeout=20).run()
            def click(label):
                next(b for b in app.button if b.label==label).click().run()
                self.assertFalse(app.exception)
                self.assertFalse(app.error)
            app.multiselect[0].select(next(o for o in app.multiselect[0].options if 'cmei-41' in o)).run()
            app.date_input[0].set_value(date(2026,9,4)).run()
            click('Adicionar ao lote')
            p=next(iter(app.session_state['simulacao'][1].values()))
            self.assertIn('fim',p)
            self.assertEqual(p['minutos'],14)
            click('Gerar lote PPTX')
            with ZipFile(BytesIO(app.session_state['saida'][1])) as z:
                self.assertEqual(z.namelist(),['00030995_2026-09-04_cmei-41_PREVIA.pptx'])
                with ZipFile(BytesIO(z.read(z.namelist()[0]))) as px:
                    slide=px.read('ppt/slides/slide1.xml')
                    self.assertNotIn('NÃO É LAUDO EMITIDO'.encode(),slide)
                    self.assertIn(b'>00030995<',slide)
            self.assertTrue(next(b for b in app.button if b.label=='Gerar lote PPTX').disabled)
            from shutil import which
            if which('libreoffice') or which('soffice'):
                from contador import ler
                antes=ler()
                click('Preparar PDFs do lote')
                with ZipFile(BytesIO(app.session_state['saida_pdf'][1])) as z:
                    self.assertEqual(z.namelist(),['LAUDO (30995).pdf'])
                    pdf=z.read('LAUDO (30995).pdf')
                    self.assertTrue(pdf.startswith(b'%PDF-'))
                    if which('pdftotext'):
                        from subprocess import run
                        texto=run(['pdftotext','-','-'],input=pdf,capture_output=True,check=True).stdout.decode()
                        self.assertIn('00030995',texto)
                self.assertEqual(ler(),antes)
