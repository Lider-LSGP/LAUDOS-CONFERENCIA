import os
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from io import BytesIO
from hashlib import sha256
from motor import FIELDS,SLIDE,render_template
from contador import ler,editar,reservar_e_gerar

p=Path('modelo.pptx').read_bytes()
v=dict(numero='TESTE',cliente='ESCOLA FICTÍCIA',amostra='AMOSTRA DE TESTE',logradouro='RUA EXEMPLO',numero_end='100',bairro='BAIRRO EXEMPLO',cidade='Vitória',cep='00000-000',coleta_dia='10/12/2026',coleta_hora='09:50',entrada_dia='10/12/2026',entrada_hora='10:20',emissao='15/12/2026')
v.update({f'analise_{n}':'15/12/26' for n in range(1,6)})
a=render_template(p,v,sha256(p).hexdigest())
with ZipFile(BytesIO(p)) as original,ZipFile(BytesIO(a)) as teste:
 assert [n for n in original.namelist() if original.read(n)!=teste.read(n)]==[SLIDE]
 assert b'>TESTE<' in teste.read(SLIDE)
Path('exemplo_TESTE_30995.pptx').write_bytes(a)
with TemporaryDirectory() as tmp:
 os.environ.pop('DATABASE_URL',None)
 os.environ['CONTADOR_DB']=str(Path(tmp)/'teste.sqlite3')
 assert ler()==(30994,30994)
 assert reservar_e_gerar(2,lambda n:n)==(30995,30995)
 assert ler()==(30996,30996)
 editar(30995)
 assert reservar_e_gerar(1,lambda n:n)[0]==30997
 def falha(n): raise ValueError('teste rollback')
 try: reservar_e_gerar(1,falha)
 except ValueError: pass
 assert ler()==(30997,30997)
print('Modelo de teste e persistência SQLite verificados.')
