from datetime import time,date
import re,json
from cadastro import banco
from agenda import JORNADA

HORARIO_PADRAO=';'.join(f'{a:%H:%M}-{b:%H:%M}' for a,b in JORNADA)
EXPEDIENTE_PADRAO=dict(dias=[HORARIO_PADRAO]*5+['',''],fechamentos='',fonte='Padrão de simulação: expediente do HSL; não é confirmação da escola')

def validar(texto):
    turnos=[]
    for trecho in texto.split(';'):
        m=re.fullmatch(r'\s*(\d{2}:\d{2})\s*-\s*(\d{2}:\d{2})\s*',trecho)
        if not m: raise ValueError('Use 07:00-11:30;13:00-17:30, por exemplo.')
        ini,fim=map(time.fromisoformat,m.groups())
        if ini>=fim: raise ValueError('Cada turno deve começar antes de terminar.')
        turnos.append((ini,fim))
    turnos.sort()
    if any(a[1]>b[0] for a,b in zip(turnos,turnos[1:])): raise ValueError('Turnos sobrepostos.')
    return turnos

def tabela(db):
    db.execute('CREATE TABLE IF NOT EXISTS expediente_30995 (escola TEXT PRIMARY KEY, dados TEXT NOT NULL)')

def carregar_expedientes():
    with banco() as (db,_):
        tabela(db)
        return {k:json.loads(v) for k,v in db.execute('SELECT escola,dados FROM expediente_30995')}

def salvar_expediente(k,dados):
    if not dados['fonte'].strip(): raise ValueError('Informe a fonte ou confirmação da escola.')
    if not any(dados['dias']): raise ValueError('Informe pelo menos um dia de atendimento.')
    for dia in dados['dias']:
        if dia.strip(): validar(dia)
    for x in dados['fechamentos'].split(): date.fromisoformat(x)
    with banco() as (db,q):
        tabela(db)
        db.execute(f'INSERT INTO expediente_30995 VALUES ({q},{q}) ON CONFLICT (escola) DO UPDATE SET dados=excluded.dados',(k,json.dumps(dados,ensure_ascii=False)))

def turnos_escola(conf,dia):
    if not conf: conf=EXPEDIENTE_PADRAO
    if dia.isoformat() in conf['fechamentos'].split(): raise ValueError('Escola fechada nessa data.')
    janela=conf['dias'][dia.weekday()]
    if not janela.strip(): raise ValueError('Escola sem janela de coleta neste dia da semana.')
    return validar(janela)
