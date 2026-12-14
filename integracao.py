from datetime import timedelta, datetime, date
from hashlib import sha256
from random import Random
from io import BytesIO
from zipfile import ZipFile, ZIP_DEFLATED
from agenda import planejar, somar_util, janelas
from rotas import origem, LAB
from expediente import turnos_escola
from motor import render_template, SLIDE, E, N

HASH='555b9b6c7cd03b5e6a04bcb0d7420d9d87d07b9819aabc3551f8884acbff4dd8'

def simular(fila, escolas, fechados, consultar, expedientes):
    resultados={}; disponivel={}; bloqueados=set()
    for k,d in sorted(fila,key=lambda p:p[1]):
        try:
            if not list(janelas(d,fechados)): raise ValueError('HSL fechado nessa data.')
            if d in bloqueados: raise ValueError('Uma escola anterior desta data está sem programação.')
            s=escolas[k]
            if any(not s[f].strip() for f in ('logradouro','numero_end','bairro','cidade','cep')): raise ValueError('Complete o endereço no cadastro.')
            turnos=turnos_escola(expedientes.get(k),d)
            addr=origem(s); mins,km=consultar(addr,LAB)
            pronto=disponivel.get(d)
            if pronto is not None: pronto+=timedelta(minutes=consultar(LAB,addr)[0])
            p=planejar(d,mins,fechados,pronto,10,turnos)
            rng=Random(sha256(f'{k}:{d}'.encode()).digest())
            # Variação reproduzível, sem alterar a data escolhida nem os limites.
            try: p=planejar(d,mins,fechados,p['coleta']+timedelta(minutes=10*rng.randrange(4)),10,turnos)
            except ValueError: pass
            fim=somar_util(p['entrada'],1440+10*rng.randrange(145),fechados)
            em=fim.date()
            if rng.randrange(2):
                try:
                    nxt=em+timedelta(days=1)
                    while not list(janelas(nxt,fechados)): nxt+=timedelta(days=1)
                    em=nxt
                except ValueError: pass  # emissão no mesmo dia continua válida
            p.update(fim=fim,emissao=em,minutos=mins,km=km)
            disponivel[d]=p['entrada']+timedelta(minutes=10)
            resultados[k,d]=p
        except ValueError as e:
            resultados[k,d]={'erro':str(e)}; bloqueados.add(d)
    return resultados

def previsto(v,p):
    retorno=dict(v,numero='PRÉVIA',coleta_hora=p['coleta'].strftime('%H:%M'),entrada_dia=p['entrada'].strftime('%d/%m/%Y'),entrada_hora=p['entrada'].strftime('%H:%M'),emissao=p['emissao'].strftime('%d/%m/%Y'))
    retorno.update({f'analise_{i}':p['fim'].strftime('%d/%m/%y') for i in range(1,6)})
    return retorno

def marcar_previa(data):
    # Caixa adicional no rodapé; não toca em nenhuma caixa do modelo.
    out=BytesIO(); p=N['p']; a=N['a']
    with ZipFile(BytesIO(data)) as src, ZipFile(out,'w',ZIP_DEFLATED) as dst:
        root=E.fromstring(src.read(SLIDE)); tree=root.find('.//p:spTree',N)
        ids=[int(n.get('id')) for n in root.findall('.//p:cNvPr',N)]
        s=E.fromstring(f'''<p:sp xmlns:p="{p}" xmlns:a="{a}"><p:nvSpPr><p:cNvPr id="{max(ids)+1}" name="Aviso de revisão"/><p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr><p:spPr><a:xfrm><a:off x="356948" y="10315000"/><a:ext cx="6820000" cy="300000"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr><p:txBody><a:bodyPr lIns="0" rIns="0" tIns="0" bIns="0"/><a:lstStyle/><a:p><a:pPr algn="ctr"/><a:r><a:rPr sz="1000" b="1"><a:solidFill><a:srgbClr val="B00020"/></a:solidFill><a:latin typeface="Arial"/></a:rPr><a:t>PRÉVIA PARA CONFERÊNCIA — NÃO É LAUDO EMITIDO</a:t></a:r></a:p></p:txBody></p:sp>'''.encode())
        ext=tree.find('p:extLst',N)
        if ext is None: tree.append(s)
        else: tree.insert(tree.index(ext),s)
        for info in src.infolist(): dst.writestr(info,E.tostring(root,encoding='UTF-8',xml_declaration=True) if info.filename==SLIDE else src.read(info.filename))
    return out.getvalue()

def pacote(template,ready,base):
    out=BytesIO()
    with ZipFile(out,'w',ZIP_DEFLATED) as z:
        for i,(k,d,v,draft) in enumerate(ready):
            data=render_template(template,v,HASH)
            if draft: data=marcar_previa(data)
            z.writestr(f'{base+i:08d}_{d.isoformat()}_{k}'+('_PREVIA' if draft else '_REVISAO')+'.pptx',data)
    return out.getvalue()
