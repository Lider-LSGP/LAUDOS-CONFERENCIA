import os, sqlite3
from contextlib import contextmanager
from datetime import date

# Avanço observado, não uma lista de protocolos livres.
AVANCO, DIAS = 938, 48

def estimar_referencias(base, datas, ultima_data=None):
    if not datas or list(datas)!=sorted(datas): raise ValueError('Ordene as datas antes de numerar.')
    ancora=ultima_data or datas[0]
    numeros=[]
    for dia in datas:
        intervalo=max(0,(dia-ancora).days)
        projetado=base+(intervalo*AVANCO+DIAS//2)//DIAS-(1 if ultima_data and intervalo else 0)
        numeros.append(max(projetado,numeros[-1]+1 if numeros else base))
    return numeros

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
        db.execute(f'INSERT INTO coleta_counter VALUES (1,{START},0) ON CONFLICT (id) DO NOTHING')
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
        db.execute('CREATE TABLE IF NOT EXISTS coleta_counter_dia (id INTEGER PRIMARY KEY, dia TEXT NOT NULL)')
        db.execute('DELETE FROM coleta_counter_dia WHERE id=1')

def reservar_por_data(datas,gerar):
    if not 1<=len(datas)<=50: raise ValueError('Lote deve ter de 1 a 50 itens.')
    with banco() as (db,pg):
        ultimo,teto=estado(db,pg)
        db.execute('CREATE TABLE IF NOT EXISTS coleta_counter_dia (id INTEGER PRIMARY KEY, dia TEXT NOT NULL)')
        registro=db.execute('SELECT dia FROM coleta_counter_dia WHERE id=1').fetchone()
        anterior=date.fromisoformat(registro[0]) if registro else None
        numeros=estimar_referencias(max(ultimo,teto)+1,datas,anterior)
        if numeros[-1]>MAX: raise ValueError('Sequência esgotada: limite de oito dígitos.')
        output=gerar(numeros)
        salvar(db,pg,numeros[-1],numeros[-1])
        q='%s' if pg else '?'
        dia=max(datas[-1],anterior or datas[-1]).isoformat()
        db.execute(f'INSERT INTO coleta_counter_dia VALUES (1,{q}) ON CONFLICT (id) DO UPDATE SET dia=excluded.dia',(dia,))
    return numeros,output

def reservar_e_gerar(qtd,gerar):
    if not 1<=qtd<=50: raise ValueError('Lote deve ter de 1 a 50 itens.')
    with banco() as (db,pg):
        ultimo,teto=estado(db,pg); base=max(ultimo,teto)+1
        fim=base+qtd-1
        if fim>MAX: raise ValueError('Sequência esgotada: limite de oito dígitos.')
        output=gerar(base)
        salvar(db,pg,fim,fim)
    return base,output
