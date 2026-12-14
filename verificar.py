from pathlib import Path
from io import BytesIO
from zipfile import ZipFile
from hashlib import sha256
from motor import render_template,FIELDS,N,SLIDE,E
import csv
base=Path('modelo.pptx').read_bytes()
v={k:'PENDENTE' for keys in FIELDS.values() for k in keys}
v.update({f'analise_{i}':'14/12/26' for i in range(1,6)})
v.update(numero='PRÉVIA',cliente='ESCOLA FICTÍCIA',amostra='ESCOLA FICTÍCIA',coleta_dia='10/12/2026',entrada_dia='10/12/2026',coleta_hora='10:00',entrada_hora='10:40',emissao='14/12/2026',logradouro='RUA EXEMPLO',numero_end='100',bairro='CENTRO',cidade='Vitória',cep='00000-000')
out=render_template(base,v,sha256(base).hexdigest())
with ZipFile(BytesIO(base)) as a,ZipFile(BytesIO(out)) as b:
 assert [k for k in a.namelist() if a.read(k)!=b.read(k)]==[SLIDE]
 x,y=[E.fromstring(z.read(SLIDE)) for z in (a,b)]
 xr,yr=[el.findall('.//a:r',N) for el in (x,y)]
 assert len(xr)==len(yr)
 count=0
 for src,dst in zip(xr,yr):
  c=src.find('a:rPr/a:solidFill/a:srgbClr',N)
  if c is not None and c.get('val')=='FF0000':
   count+=1
   assert dst.find('a:rPr/a:solidFill/a:srgbClr',N).get('val')=='000000'
   dst.find('a:rPr/a:solidFill/a:srgbClr',N).set('val','FF0000')
   dst.find('a:t',N).text=src.find('a:t',N).text
 assert count==18
 from copy import deepcopy
 for src,dst in zip(x.findall('.//p:sp',N),y.findall('.//p:sp',N),strict=True):
  if int(src.find('p:nvSpPr/p:cNvPr',N).get('id')) in FIELDS:
   pr=dst.find('p:txBody/a:bodyPr',N)
   assert pr.get('wrap')=='none' and pr.find('a:noAutofit',N) is not None
   pr.getparent().replace(pr,deepcopy(src.find('p:txBody/a:bodyPr',N)))
 assert E.tostring(x,method='c14n')==E.tostring(y,method='c14n')
print('OK: 18 trechos marcados e controle de quebra das caixas editáveis; restante preservado.')
from cadastro import campos,formatar
with open('escolas.csv',encoding='utf-8',newline='') as f: rows=list(csv.DictReader(f))
with open('enderecos_pendentes.csv','w',encoding='utf-8-sig',newline='') as f:
 w=csv.writer(f,delimiter=';');w.writerow(['Escola','Município','Endereço no padrão','Campos em falta','Fonte'])
 failures=0
 for r in sorted(rows,key=lambda r:(r['cidade'].casefold(),r['cliente'].casefold())):
  missing=[k for k in campos if not r[k].strip()]
  if missing: w.writerow([r['cliente'],r['cidade'],formatar(r),', '.join(missing),r['fonte']]);failures+=1
print(f'{len(rows)} escolas; {failures} com campos vazios.')
