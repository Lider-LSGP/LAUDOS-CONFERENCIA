import os, tempfile, unittest
from datetime import date, timedelta
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile
import pandas as pd
from agenda import FERIADOS_2026
from contador import ler, editar, reservar_e_gerar
from integracao import simular, previsto, pacote
from motor import E,N,SLIDE,FIELDS,work_minutes

ROOT=Path(__file__).resolve().parent
class Integrado(unittest.TestCase):
 def test_lote(self):
    escolas=pd.read_csv(ROOT/'escolas.csv',dtype=str,keep_default_na=False).set_index('id').to_dict('index')
    self.assertEqual(len(escolas),486)
    d=date(2026,9,4); e=date(2026,9,3)
    fila=[('emef-25',d),('emef-25',e),('32040067',d)]
    chamadas=[]
    def rota(a,b):
        chamadas.append((a,b)); return (6,2.2)
    janela=dict(dias=['09:50-11:00;14:30-16:00']*5+['',''],fechamentos='',fonte='Teste sintético')
    expedientes={k:janela for k,_ in fila}
    self.assertIn('fim',simular([fila[0]],escolas,FERIADOS_2026,rota,{})[fila[0]])
    chamadas.clear()
    r=simular(fila,escolas,FERIADOS_2026,rota,expedientes)
    self.assertEqual(list(r),[fila[1],fila[0],fila[2]])
    self.assertEqual(len(chamadas),4)
    self.assertGreaterEqual(r[fila[2]]['coleta'],r[fila[0]]['entrada']+timedelta(minutes=16))
    itens=[]
    for (k,day),p in r.items():
        self.assertEqual(p['coleta'].minute%10,0)
        self.assertTrue('09:50'<=p['coleta'].strftime('%H:%M')<'11:00' or '14:30'<=p['coleta'].strftime('%H:%M')<'16:00')
        self.assertTrue(16<= (p['entrada']-p['coleta']).total_seconds()/60 <=360)
        self.assertTrue(1440<=work_minutes(p['entrada'],p['fim'],FERIADOS_2026,{2026})<=2880)
        self.assertEqual(p['coleta'].date(),day)
        s=escolas[k]
        campos={f:s[f] for f in ('logradouro','numero_end','bairro','cidade','cep','cliente','amostra')}
        itens.append((k,day,previsto(dict(campos,coleta_dia=day.strftime('%d/%m/%Y')),p),True))
    pacote_base=(ROOT/'modelo.pptx').read_bytes()
    with ZipFile(BytesIO(pacote(pacote_base,itens,30995))) as z, ZipFile(BytesIO(pacote_base)) as src:
        self.assertEqual(len(z.namelist()),3)
        self.assertTrue(z.namelist()[0].startswith('00030995_2026-09-03'))
        for nome in z.namelist():
          with ZipFile(BytesIO(z.read(nome))) as dst:
            x,y=[E.fromstring(f.read(SLIDE)) for f in (src,dst)]
            aviso=y.find('.//p:cNvPr[@name="Aviso de revisão"]',N)
            self.assertIsNone(aviso)
            changes=0
            for a,b in zip(x.findall('.//a:r',N),y.findall('.//a:r',N),strict=True):
                c=a.find('a:rPr/a:solidFill/a:srgbClr',N)
                if c is not None and c.get('val')=='FF0000':
                    changes+=1
                    v=b.find('a:rPr/a:solidFill/a:srgbClr',N)
                    self.assertEqual(v.get('val'),'000000'); v.set('val','FF0000')
                    b.find('a:t',N).text=a.find('a:t',N).text
            self.assertEqual(changes,18)
            from copy import deepcopy
            for a,b in zip(x.findall('.//p:sp',N),y.findall('.//p:sp',N),strict=True):
                if int(a.find('p:nvSpPr/p:cNvPr',N).get('id')) in FIELDS:
                    srcprop=a.find('p:txBody/a:bodyPr',N)
                    dstprop=b.find('p:txBody/a:bodyPr',N)
                    dstprop.getparent().replace(dstprop,deepcopy(srcprop))
            self.assertEqual(E.tostring(x,method='c14n'),E.tostring(y,method='c14n'))
    self.assertIn('erro',simular([('emef-25',date(2026,9,7))],escolas,FERIADOS_2026,rota,expedientes)['emef-25',date(2026,9,7)])
 def test_contador(self):
    from unittest.mock import patch
    with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,{'DATABASE_URL':'','CONTADOR_DB':str(Path(tmp)/'test.sqlite3')}):
        self.assertEqual(ler(),(30994,0))
        self.assertEqual(reservar_e_gerar(2,lambda n:b'arquivo'),(30995,b'arquivo'))
        editar(30990)
        def falha(n): raise ValueError('falha intencional')
        with self.assertRaises(ValueError): reservar_e_gerar(1,falha)
        self.assertEqual(ler(),(30990,30996))
        self.assertEqual(reservar_e_gerar(1,lambda n:b'arquivo')[0],30997)

 def test_numeracao_cronologica(self):
    from unittest.mock import patch
    from contador import reservar_por_data
    d=date(2026,9,9)
    with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,{'DATABASE_URL':'','CONTADOR_DB':str(Path(tmp)/'test.sqlite3')}):
        editar(30056)
        refs,_=reservar_por_data([d,d,d+timedelta(days=1)],lambda ns:b'pptx')
        self.assertEqual(refs,[30057,30058,30077])
        self.assertEqual(reservar_por_data([d+timedelta(days=48)],lambda ns:b'pptx')[0],[30995])
        with self.assertRaises(ValueError):
            reservar_por_data([d+timedelta(days=49),d],lambda ns:b'pptx')
        self.assertEqual(ler(),(30995,30995))

if __name__=='__main__': unittest.main()
