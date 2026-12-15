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
