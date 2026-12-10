from motor import *
import sys
p=Path(sys.argv[1]).read_bytes()
v={k:'TESTE' for ks in FIELDS.values() for k in ks}
v.update(numero='00040000',entrada_dia='10/12/2026',coleta_dia='10/12/2026',coleta_hora='09:00',entrada_hora='10:00',emissao='16/12/2026',os_pagina='OS-01 p.1',fonte_hsl='REF',deslocamento_min='30')
for i in range(1,6): v[f'analise_{i}']='15/12/2026'; v[f'fim_hora_{i}']='10:00'
fields=validate(v,HOLIDAYS_2026,{2026}) | {'numero':v['numero']}
a=render_template(p,fields,sha256(p).hexdigest())
with ZipFile(BytesIO(p)) as x, ZipFile(BytesIO(a)) as y:
    assert [n for n in x.namelist() if x.read(n)!=y.read(n)]==[SLIDE]
    def signature(b):
        root=E.fromstring(b)
        for s in root.findall('.//p:sp',N):
            fid=int(s.find('p:nvSpPr/p:cNvPr',N).get('id'))
            if fid in FIELDS:
                rs=[r for r in s.findall('.//a:r',N) if (c:=r.find('a:rPr/a:solidFill/a:srgbClr',N)) is not None and c.get('val')=='FF0000']
                if not rs:
                    rs=s.findall('.//a:r',N) if fid not in (276,291) else [s.findall('.//a:r',N)[i] for i in ([0] if fid==276 else [0,2,4,6,8])]
                for r in rs:
                    r.find('a:t',N).text='MASK'; r.find('a:rPr/a:solidFill/a:srgbClr',N).set('val','MASK')
        return E.tostring(root,method='c14n')
    assert signature(x.read(SLIDE))==signature(y.read(SLIDE))
assert work_minutes(datetime(2026,12,10,10),datetime(2026,12,15,10),HOLIDAYS_2026,{2026})==1440
assert next_day(date(2026,12,24),HOLIDAYS_2026,{2026})==date(2026,12,28)
assert suggest(datetime(2026,12,10,10),1440,HOLIDAYS_2026,{2026})==datetime(2026,12,15,10)
assert to_pdf(a).startswith(b'%PDF')
print('OK: 18 campos, XML protegido, calendário, janela de 24h úteis e conversão PDF.')
