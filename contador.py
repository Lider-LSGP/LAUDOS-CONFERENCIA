import os, sqlite3
from contextlib import contextmanager

MAX=99999999
START=30994

@contextmanager
def banco():
    url=os.getenv('DATABASE_URL')
    if url:
        import psycopg
        db=psycopg.connect(url,connect_timeout=7)
    else:
        db=sqlite3.connect(os.getenv('CONTADOR_DB','contador.sqlite3'),timeout=10)
    try:
        if not url: db.execute('BEGIN IMMEDIATE')
        db.execute('CREATE TABLE IF NOT EXISTS coleta_counter (id INTEGER PRIMARY KEY, ultimo INTEGER NOT NULL, teto INTEGER NOT NULL)')
        db.execute(f'INSERT INTO coleta_counter VALUES (1,{START},{START}) ON CONFLICT (id) DO NOTHING')
        yield db, bool(url)
        db.commit()
    except BaseException:
        db.rollback(); raise
    finally:
        db.close()

def estado(db,pg):
    return db.execute('SELECT ultimo,teto FROM coleta_counter WHERE id=1'+(' FOR UPDATE' if pg else '')).fetchone()

def salvar(db,pg,ultimo,teto):
    q='%s' if pg else '?'
    db.execute(f'UPDATE coleta_counter SET ultimo={q}, teto={q} WHERE id=1',(ultimo,teto))

def ler():
    with banco() as (db,pg): return estado(db,pg)

def editar(n):
    if not 0<=n<=MAX: raise ValueError('Número fora do intervalo.')
    with banco() as (db,pg):
        _,teto=estado(db,pg)
        salvar(db,pg,n,teto)

def reservar_e_gerar(qtd,gerar):
    if not 1<=qtd<=50: raise ValueError('Lote deve ter de 1 a 50 itens.')
    with banco() as (db,pg):
        ultimo,teto=estado(db,pg); base=max(ultimo,teto)+1
        fim=base+qtd-1
        if fim>MAX: raise ValueError('Sequência esgotada: limite de oito dígitos.')
        output=gerar(base)
        salvar(db,pg,fim,fim)
    return base,output
