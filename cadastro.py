import json, os, sqlite3
from contextlib import contextmanager
from pathlib import Path

campos=('logradouro','numero_end','bairro','cidade','cep')

def formatar(r):
    rua,n,b,c,cep=(r[k].strip() or '[falta]' for k in campos)
    return f'{rua} (Nº {n}), - {b}  -  {c} - ES - CEP: {cep}'

@contextmanager
def banco():
    url=os.getenv('DATABASE_URL')
    if url:
        import psycopg
        db=psycopg.connect(url,connect_timeout=7)
    else:
        db=sqlite3.connect(os.getenv('CADASTRO_DB',str(Path(__file__).with_name('cadastro.sqlite3'))),timeout=10)
    try:
        db.execute('CREATE TABLE IF NOT EXISTS enderecos_30995 (escola TEXT PRIMARY KEY, dados TEXT NOT NULL)')
        yield db, '%s' if url else '?'
        db.commit()
    except BaseException:
        db.rollback(); raise
    finally:
        db.close()

def carregar():
    with banco() as (db,_):
        return {k:json.loads(v) for k,v in db.execute('SELECT escola,dados FROM enderecos_30995')}

def salvar(escola,dados):
    if set(dados)!=set(campos): raise ValueError('Campos inconsistentes')
    with banco() as (db,q):
        db.execute(f'INSERT INTO enderecos_30995 (escola,dados) VALUES ({q},{q}) ON CONFLICT (escola) DO UPDATE SET dados=excluded.dados',(escola,json.dumps(dados,ensure_ascii=False)))
