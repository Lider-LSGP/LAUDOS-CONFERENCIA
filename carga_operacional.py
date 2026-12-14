import csv,io,json
from datetime import date
from cadastro import banco
from rotas import origem,LAB
from expediente import validar,tabela

DIAS=('seg','ter','qua','qui','sex','sab','dom')
CAMPOS=('id','escola','endereco','ida_min','volta_min',*DIAS,'fechamentos','fonte')

def modelo_csv(escolas,rotas,expedientes):
    buf=io.StringIO(); w=csv.DictWriter(buf,fieldnames=CAMPOS,delimiter=';'); w.writeheader()
    for k,s in escolas.items():
        a=origem(s); p=expedientes.get(k,{})
        w.writerow(dict(id=k,escola=s['cliente'],endereco=a,ida_min=rotas.get((a,LAB),('',))[0],volta_min=rotas.get((LAB,a),('',))[0],**dict(zip(DIAS,p.get('dias',['']*7))),fechamentos=p.get('fechamentos',''),fonte=p.get('fonte','')))
    return buf.getvalue().encode('utf-8-sig')

def aplicar_csv(data,escolas):
    if len(data)>1_000_000: raise ValueError('Arquivo excede 1 MB.')
    rd=csv.DictReader(io.StringIO(data.decode('utf-8-sig')),delimiter=';')
    if tuple(rd.fieldnames or ())!=CAMPOS: raise ValueError('Use o cabeçalho do modelo baixado pelo app.')
    vistos=set(); alteracoes=[]
    for i,row in enumerate(rd,2):
        try:
            if None in row or any(v is None for v in row.values()): raise ValueError('Quantidade de colunas incorreta.')
            row={k:v.strip() for k,v in row.items()}
            k=row['id']
            if k not in escolas or k in vistos: raise ValueError('ID desconhecido ou repetido.')
            vistos.add(k)
            a=origem(escolas[k]); dias=[row[d] for d in DIAS]; p=None; r=None
            if any(dias):
                if not row['fonte']: raise ValueError('Informe a fonte da janela escolar.')
                for d in filter(None,dias): validar(d)
                for x in row['fechamentos'].split(): date.fromisoformat(x)
                p=dict(dias=dias,fechamentos=row['fechamentos'],fonte=row['fonte'])
            elif row['fechamentos']: raise ValueError('Fechamentos exigem uma janela escolar.')
            if row['ida_min'] or row['volta_min']:
                if row['endereco']!=a: raise ValueError('Endereço diverge do cadastro atual.')
                r=tuple(int(row[f]) for f in ('ida_min','volta_min'))
                if not all(1<=m<=360 for m in r): raise ValueError('Informe 1 a 360 minutos em cada sentido.')
            if p or r: alteracoes.append((k,a,p,r))
        except ValueError as e: raise ValueError(f'Linha {i}: {e}') from e
    with banco() as (db,q):
        tabela(db)
        db.execute('CREATE TABLE IF NOT EXISTS rotas_30995 (origem TEXT NOT NULL, destino TEXT NOT NULL, minutos INTEGER NOT NULL, PRIMARY KEY(origem,destino))')
        for k,a,p,r in alteracoes:
            if p: db.execute(f'INSERT INTO expediente_30995 VALUES ({q},{q}) ON CONFLICT (escola) DO UPDATE SET dados=excluded.dados',(k,json.dumps(p,ensure_ascii=False)))
            if r:
                for x,y,m in ((a,LAB,r[0]),(LAB,a,r[1])):
                    db.execute(f'INSERT INTO rotas_30995 VALUES ({q},{q},{q}) ON CONFLICT (origem,destino) DO UPDATE SET minutos=excluded.minutos',(x,y,m))
    return len(alteracoes)
