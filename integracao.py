from datetime import timedelta, datetime, date
from hashlib import sha256
from random import Random
from io import BytesIO
from zipfile import ZipFile, ZIP_DEFLATED
from agenda import planejar, somar_util, janelas
from rotas import origem, LAB
from expediente import turnos_escola
from motor import render_template, SLIDE, E, N
from pathlib import Path
from tempfile import TemporaryDirectory
import re
import shutil
import subprocess

HASH='ab6cc39085d1e7d086093ff6f499143f869efa76bc613025b0cf13051e89512e'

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
        s=E.fromstring(f'''<p:sp xmlns:p="{p}" xmlns:a="{a}"><p:nvSpPr><p:cNvPr id="{max(ids)+1}" name="Aviso de revisão"/><p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr><p:spPr><a:xfrm><a:off x="356948" y="10315000"/><a:ext cx="6820000" cy="300000"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr><p:txBody><a:bodyPr lIns="0" rIns="0" tIns="0" bIns="0"/><a:lstStyle/><a:p><a:pPr algn="ctr"/><a:r><a:rPr sz="1000" b="1"><a:solidFill><a:srgbClr val="B00020"/></a:solidFill><a:latin typeface="Arial"/></a:rPr><a:t>CONFERÊNCIA INTERNA — RESULTADOS DO MODELO NÃO VALIDADOS</a:t></a:r></a:p></p:txBody></p:sp>'''.encode())
        ext=tree.find('p:extLst',N)
        if ext is None: tree.append(s)
        else: tree.insert(tree.index(ext),s)
        for info in src.infolist(): dst.writestr(info,E.tostring(root,encoding='UTF-8',xml_declaration=True) if info.filename==SLIDE else src.read(info.filename))
    return out.getvalue()

def pacote(template,ready,base):
    out=BytesIO()
    refs=range(base,base+len(ready)) if isinstance(base,int) else base
    with ZipFile(out,'w',ZIP_DEFLATED) as z:
        for referencia,(k,d,v,draft) in zip(refs,ready,strict=True):
            simulacao=v.get('numero')=='PRÉVIA'
            valores=dict(v,numero=f'{referencia:08d}') if simulacao else v
            data=render_template(template,valores,HASH)
            if draft and not simulacao: data=marcar_previa(data)
            sufixo='_PREVIA' if simulacao else '_REVISAO'
            numero=valores['numero']
            prefixo=numero if re.fullmatch(r'[0-9]{8}',numero) else f'{referencia:08d}'
            z.writestr(f'{prefixo}_{d.isoformat()}_{k}{sufixo}.pptx',data)
    return out.getvalue()

def pacote_pdf(pptx_zip):
    """Converte o lote já gerado, sem reservar números novamente."""
    from fonts import registrar
    registrar()
    exe=shutil.which('libreoffice') or shutil.which('soffice')
    if not exe:
        raise RuntimeError('Instale o LibreOffice Impress no servidor (veja o README).')
    out=BytesIO()
    with TemporaryDirectory(prefix='hsl-pdf-') as temp, ZipFile(BytesIO(pptx_zip)) as src:
        p=Path(temp); saida=p/'pdf'; saida.mkdir()
        items=[]
        for i,arq in enumerate(src.namelist()):
            m=re.match(r'^(\d{8})_.*\.pptx$',arq)
            if not m: raise ValueError('O nome do PPTX não contém a referência interna esperada.')
            item=p/f'item-{i:02d}.pptx'; item.write_bytes(src.read(arq))
            items.append((item,f'LAUDO ({int(m[1])}).pdf'))
        if not items: raise ValueError('O lote está vazio.')
        try:
            subprocess.run([exe,f'-env:UserInstallation={(p/"perfil").as_uri()}', '--headless','--convert-to','pdf:impress_pdf_Export','--outdir',str(saida),*[str(item) for item,_ in items]],check=True,capture_output=True,timeout=180)
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError('A conversão excedeu o tempo limite. Tente um lote menor.') from exc
        except subprocess.CalledProcessError as exc:
            raise RuntimeError('O LibreOffice não conseguiu converter o lote.') from exc
        with ZipFile(out,'w',ZIP_DEFLATED) as dst:
            for item,nome in items:
                pdf=saida/(item.stem+'.pdf')
                if not pdf.is_file(): raise RuntimeError(f'O conversor não produziu {nome}.')
                dados=pdf.read_bytes()
                if not dados.startswith(b'%PDF-'): raise RuntimeError(f'Arquivo inválido: {nome}.')
                dst.writestr(nome,dados)
    return out.getvalue()
