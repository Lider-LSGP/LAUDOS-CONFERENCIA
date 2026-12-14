from urllib.parse import urlencode
from pathlib import Path
import csv
from functools import lru_cache

@lru_cache(maxsize=1)
def tabela_rotas():
    with Path(__file__).with_name('rotas_escolas.csv').open(encoding='utf-8-sig',newline='') as f:
        return {r['id']:r for r in csv.DictReader(f)}

def rotas_embutidas():
    out={}
    for r in tabela_rotas().values():
        a=r['endereco']
        out[a,LAB]=int(r['escola_hsl_min']),float(r['escola_hsl_km'])
        out[LAB,a]=int(r['hsl_escola_min']),float(r['hsl_escola_km'])
    return out

def detalhe(k,endereco,rota):
    r=tabela_rotas().get(k)
    if rota and rota[1] is None: return 'Tempo ajustado no cadastro'
    if not r or r['endereco']!=endereco: return 'Endereço alterado: o tempo anterior não é reaproveitado'
    return f"{r['metodo']} · {r['precisao']} · sem garantia de trânsito"
from cadastro import banco

LAB='Rua Doutor Américo de Oliveira, 120, loja 02, Consolação, Vitória, ES, CEP 29045-560, Brasil'

def origem(row):
    return ', '.join(str(x).strip() for x in [*(row.get(k,'') for k in ('logradouro','numero_end','bairro','cidade')),'ES',row.get('cep',''),'Brasil'] if str(x).strip())

# Estimativas pontuais em mapa, não medições de trânsito ou tempos garantidos.
ESCOLA_REFERENCIA=origem(dict(logradouro='AVENIDA DESEMBARGADOR SANTOS NEVES',numero_end='91',bairro='SANTA LÚCIA',cidade='Vitória',cep='29056-055'))
ANISIO=origem(dict(logradouro='RUA AMÉRICA DO SUL',numero_end='100',bairro='RESISTÊNCIA',cidade='Vitória',cep='29032-570'))
CECILIA=origem(dict(logradouro='RUA PASTOR ROBERTO RABELO',numero_end='680',bairro='MONTE BELO',cidade='Vitória',cep='29053-210'))
PADRAO={}
for escola,ida,volta in ((ESCOLA_REFERENCIA,(6,2.2),(12,3.0)),(ANISIO,(16,5.0),(15,5.1)),(CECILIA,(5,1.1),(5,1.1))):
    PADRAO[escola,LAB]=ida
    PADRAO[LAB,escola]=volta

def mapa(a,b):
    return 'https://www.google.com/maps/dir/?'+urlencode(dict(api=1,origin=a,destination=b,travelmode='driving'))

def carregar_rotas():
    with banco() as (db,_):
        db.execute('CREATE TABLE IF NOT EXISTS rotas_30995 (origem TEXT NOT NULL, destino TEXT NOT NULL, minutos INTEGER NOT NULL, PRIMARY KEY(origem,destino))')
        return rotas_embutidas() | {(a,b):(m,None) for a,b,m in db.execute('SELECT origem,destino,minutos FROM rotas_30995')}

def salvar_rotas(escola,ida,volta):
    if any(not isinstance(m,int) or not 1<=m<=360 for m in (ida,volta)):
        raise ValueError('Informe de 1 a 360 minutos em cada direção.')
    with banco() as (db,q):
        db.execute('CREATE TABLE IF NOT EXISTS rotas_30995 (origem TEXT NOT NULL, destino TEXT NOT NULL, minutos INTEGER NOT NULL, PRIMARY KEY(origem,destino))')
        for a,b,m in ((escola,LAB,ida),(LAB,escola,volta)):
            db.execute(f'INSERT INTO rotas_30995 VALUES ({q},{q},{q}) ON CONFLICT (origem,destino) DO UPDATE SET minutos=excluded.minutos',(a,b,m))

def consultar(rotas,a,b):
    if (a,b) not in rotas:
        sentido='escola → HSL' if b==LAB else 'HSL → próxima escola'
        raise ValueError(f'Sem tempo estimado para o endereço atual ({sentido}). Confira o cadastro.')
    return rotas[a,b]
