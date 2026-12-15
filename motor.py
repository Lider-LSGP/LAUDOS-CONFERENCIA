from datetime import datetime, timedelta, time, date
from io import BytesIO
from zipfile import ZipFile
from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha256
import shutil
import subprocess
from lxml import etree as E
from encaixe import encaixar

class ErroDeEncaixe(ValueError):
    pass

N={'a':'http://schemas.openxmlformats.org/drawingml/2006/main','p':'http://schemas.openxmlformats.org/presentationml/2006/main'}
SLIDE='ppt/slides/slide1.xml'
FIELDS={137:['analise_5'],244:['analise_4'],246:['analise_3'],248:['analise_2'],250:['analise_1'],252:['emissao'],254:['entrada_dia'],256:['entrada_hora'],258:['coleta_dia'],260:['coleta_hora'],264:['amostra'],272:['numero'],276:['cliente'],291:['logradouro','numero_end','bairro','cidade','cep']}
HOLIDAYS_2026={date.fromisoformat('2026-'+s) for s in '01-01 04-03 04-13 04-21 05-01 06-04 09-07 09-08 10-12 11-02 11-15 11-20 12-25'.split()}
WINDOWS=((time(8),time(12)),(time(13),time(17)))

def working(d, closed, years):
    if d.year not in years: raise ValueError(f'Calendário do HSL ainda não habilitado para {d.year}.')
    return d.weekday()<5 and d not in closed

def slots(d,closed,years):
    if working(d,closed,years):
        for a,b in WINDOWS: yield datetime.combine(d,a),datetime.combine(d,b)

def in_hours(t,closed,years):
    return any(a<=t<=b for a,b in slots(t.date(),closed,years))

def next_day(d,closed,years):
    for _ in range(370):
        d+=timedelta(days=1)
        if working(d,closed,years): return d
    raise ValueError('Nenhum dia útil encontrado.')

def work_minutes(a,b,closed,years):
    if b<a or (b-a).days>90: raise ValueError('Intervalo de análise inválido ou superior a 90 dias.')
    d=a.date(); total=0
    while d<=b.date():
        for x,y in slots(d,closed,years): total+=max(0,(min(b,y)-max(a,x)).total_seconds()/60)
        d+=timedelta(days=1)
    return total

def suggest(start,mins,closed,years):
    d=start.date()
    for _ in range(90):
        for a,b in slots(d,closed,years):
            a=max(a,start); span=max(0,(b-a).total_seconds()/60)
            if span>=mins: return a+timedelta(minutes=mins)
            mins-=span
        d+=timedelta(days=1)
    raise ValueError('Não há janela de planejamento disponível.')

def dt(row,day,hour):
    return datetime.strptime(row[day]+' '+row[hour],'%d/%m/%Y %H:%M')

def validate(row,closed,years):
    if not all(row[k].strip() for k in ('os_pagina','cliente','amostra','logradouro','numero_end','bairro','cidade','cep','fonte_hsl')):
        raise ValueError('Preencha a referência da OS, os dados da escola e a referência do registro do HSL.')
    a=dt(row,'coleta_dia','coleta_hora'); b=dt(row,'entrada_dia','entrada_hora')
    travel=int(row['deslocamento_min'])
    if not 0<=travel<=360: raise ValueError('Deslocamento deve estar entre 0 e 360 minutos.')
    if not travel<= (b-a).total_seconds()/60 <=360: raise ValueError('O intervalo coleta–entrada deve cobrir o deslocamento e não superar 6 horas corridas.')
    if not in_hours(b,closed,years): raise ValueError('A entrada deve ocorrer no expediente do HSL.')
    ends=[dt(row,f'analise_{i}',f'fim_hora_{i}') for i in range(1,6)]
    for i,t in enumerate(ends,1):
        if not in_hours(t,closed,years) or not 1440<=work_minutes(b,t,closed,years)<=2880:
            raise ValueError(f'Análise {i}: término fora do expediente ou do limite de 24 a 48 horas úteis.')
    end=max(ends).date(); em=datetime.strptime(row['emissao'],'%d/%m/%Y').date()
    if em!=end and em!=next_day(end,closed,years): raise ValueError('Emissão deve ser no dia do último término ou no próximo dia útil.')
    values={k:row[k] for keys in FIELDS.values() for k in keys if k!='numero'}
    for i,t in enumerate(ends,1): values[f'analise_{i}']=t.strftime('%d/%m/%y')
    return values

def render_template(data,values,expected_hash):
    if sha256(data).hexdigest()!=expected_hash: raise ValueError('PPTX diferente do modelo validado.')
    from fonts import registrar
    registrar()  # use a mesma configuração de fontes no encaixe e na exportação
    out=BytesIO()
    with ZipFile(BytesIO(data)) as src, ZipFile(out,'w') as dest:
        x=E.fromstring(src.read(SLIDE),parser=E.XMLParser(resolve_entities=False,no_network=True))
        seen=set()
        for s in x.findall('.//p:sp',N):
            ident=int(s.find('p:nvSpPr/p:cNvPr',N).get('id'))
            runs=s.findall('.//a:r',N)
            red=[(r.find('a:t',N),c) for r in runs if (c:=r.find('a:rPr/a:solidFill/a:srgbClr',N)) is not None and c.get('val')=='FF0000']
            if len(red)!=len(FIELDS.get(ident,[])): raise ValueError('Marcações do modelo não conferem.')
            if not red: continue
            edicoes=[]
            for (t,c),k in zip(red,FIELDS[ident]):
                val=values[k].strip()
                if not val or any(not ch.isprintable() for ch in val): raise ValueError(f'Valor inválido: {k}.')
                edicoes.append((t,k,val))
            try:
                ajustados=encaixar(s,edicoes)
            except ValueError as e:
                raise ErroDeEncaixe(f'{values["cliente"]}: {e}') from e
            for (_,c),(t,k,_),val in zip(red,edicoes,ajustados):
                t.text=val; c.set('val','000000'); seen.add(k)
        if seen!=set(values): raise ValueError('Campos do modelo não conferem.')
        for entry in src.infolist(): dest.writestr(entry,E.tostring(x,encoding='UTF-8',xml_declaration=True) if entry.filename==SLIDE else src.read(entry.filename))
    return out.getvalue()

def to_pdf(data):
    from fonts import registrar
    registrar()
    exe=shutil.which('libreoffice') or shutil.which('soffice')
    if not exe: raise RuntimeError('Instale o LibreOffice Impress no servidor.')
    with TemporaryDirectory() as t:
        p=Path(t); (p/'modelo.pptx').write_bytes(data)
        subprocess.run([exe,f'-env:UserInstallation={(p/"lo").as_uri()}','--headless','--convert-to','pdf:impress_pdf_Export','--outdir',t,str(p/'modelo.pptx')],check=True,capture_output=True,timeout=120)
        return (p/'modelo.pdf').read_bytes()
