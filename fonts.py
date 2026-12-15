"""Fontes do modelo dentro do PDF.

O app lê o que está em fonts/, instala no perfil do servidor e resolve o que
falta. Nada é sobrescrito: se a fonte original existe, ela é usada.

Situação de cada família:
- original            -> arquivo enviado por você, usado como está;
- substituta métrica   -> família ausente; usa Carlito/Caladea/Liberation, que têm
                          as mesmas larguras (mesmas posições, desenho diferente);
- face regular criada  -> a família tem negrito/itálico originais mas não tem o
                          regular; o app cria uma face regular da substituta com o
                          nome da família para o LibreOffice não sintetizar negrito.
"""
from functools import lru_cache
from pathlib import Path
import shutil
import subprocess

MODELO=('Calibri','Cambria','Arial','Times New Roman')
FALLBACK={'Calibri':'Carlito','Cambria':'Caladea','Arial':'Liberation Sans',
          'Times New Roman':'Liberation Serif','Aptos':'Carlito','Aptos Display':'Carlito'}
PASTA=Path(__file__).with_name('fonts')
CONF='modelo-30995.conf'
MARCA='30995-face-'
ESTILOS=('Regular','Bold','Italic')

def _run(cmd,timeout=180):
    try: return subprocess.run(cmd,capture_output=True,text=True,timeout=timeout)
    except (OSError,subprocess.SubprocessError): return None

def _exe(n): return shutil.which(n)

def _pastas():
    return {p.suffix.lower() for p in PASTA.glob('*')} if PASTA.is_dir() else set()

def inventario():
    """Família -> {estilo: arquivo} lido dos arquivos enviados em fonts/."""
    try:
        from fontTools.ttLib import TTFont, TTCollection
    except ImportError:
        return {}
    saida={}
    if not PASTA.is_dir(): return saida
    for p in sorted(PASTA.iterdir()):
        if p.suffix.lower() not in {'.ttf','.otf','.ttc'}: continue
        try:
            lote=TTCollection(str(p)).fonts if p.suffix.lower()=='.ttc' else [TTFont(str(p),lazy=True)]
        except (OSError,ValueError):
            continue
        for f in lote:
            try:
                nomes={r.nameID:str(r) for r in f['name'].names if r.platformID==3}
                familia=(nomes.get(1) or '').strip()
                if not familia: continue
                peso=f['OS/2'].usWeightClass if 'OS/2' in f else 400
                rotulo=(nomes.get(2) or '').lower()
                italico=bool(f['OS/2'].fsSelection & 1) if 'OS/2' in f else False
                italico=italico or any(x in rotulo for x in ('italic','itálico','italique','cursiva'))
                estilo=('Bold Italic' if italico else 'Bold') if peso>=600 else ('Italic' if italico else 'Regular')
                saida.setdefault(familia,{})[estilo]=p.name
            except (KeyError,AttributeError):
                continue
            finally:
                f.close()
    return saida

def familias():
    exe=_exe('fc-list')
    if not exe: return set()
    r=_run([exe,'--format','%{family}\n'],60)
    return {n.strip() for linha in (r.stdout.splitlines() if r else []) for n in linha.split(',')}

def _estilos_instalados(familia):
    exe=_exe('fc-list')
    if not exe: return set()
    r=_run([exe,'--format','%{style[0]}\n',f'family={familia}'],60)
    return {l.strip().lower() for l in (r.stdout.splitlines() if r else []) if l.strip()}

def _copiar():
    if not PASTA.is_dir(): return
    alvo=Path.home()/'.fonts'
    try: alvo.mkdir(exist_ok=True)
    except OSError: return
    for p in PASTA.iterdir():
        if p.suffix.lower() not in {'.ttf','.otf','.ttc'}: continue
        destino=alvo/p.name
        try:
            if not destino.exists() or destino.stat().st_size!=p.stat().st_size: shutil.copy2(p,destino)
        except OSError: pass

def _criar_face_regular(familia):
    """Regular sintética a partir da métrica da substituta, com o nome da família."""
    try:
        from fontTools.ttLib import TTFont
    except ImportError: return False
    exe=_exe('fc-match')
    if not exe: return False
    r=_run([exe,'-f','%{file}',f'{FALLBACK[familia]}:regular'],20)
    origem=Path((r.stdout or '').strip()) if r else None
    if not origem or not origem.is_file(): return False
    alvo=Path.home()/'.fonts'/f'{MARCA}{familia.replace(" ","")}-Regular.ttf'
    try:
        t=TTFont(str(origem)); n=t['name']
        for reg in list(n.names):
            valor={1:familia,16:familia,2:'Regular',17:'Regular',
                   4:f'{familia} Regular',6:familia.replace(' ','')+'-Regular'}.get(reg.nameID)
            if valor is not None: n.setName(valor,reg.nameID,reg.platformID,reg.platEncID,reg.langID)
        t['OS/2'].usWeightClass=400
        try: t['OS/2'].fsSelection=(t['OS/2'].fsSelection & ~0b100001) | 0b1000000
        except AttributeError: pass
        alvo.parent.mkdir(parents=True,exist_ok=True); t.save(str(alvo)); return True
    except (OSError,KeyError,ValueError):
        return False

def _limpar(manter):
    pasta=Path.home()/'.fonts'
    if not pasta.is_dir(): return
    for f in pasta.glob(f'{MARCA}*'):
        if f.name not in manter:
            try: f.unlink()
            except OSError: pass

def _aliases(ausentes):
    linhas=['<?xml version="1.0"?>','<!DOCTYPE fontconfig SYSTEM "urn:fontconfig:fonts.dtd">','<fontconfig>']
    for familia in ausentes:
        destino=FALLBACK.get(familia)
        if not destino: continue
        linhas+=[' <match target="pattern">'
                 f'<test name="family" qual="any"><string>{familia}</string></test>'
                 f'<edit name="family" mode="assign" binding="same"><string>{destino}</string></edit>'
                 '</match>']
    linhas.append('</fontconfig>')
    alvo=Path.home()/'.config/fontconfig'/CONF
    try:
        alvo.parent.mkdir(parents=True,exist_ok=True)
        texto='\n'.join(linhas)+'\n'
        if not alvo.exists() or alvo.read_text()!=texto: alvo.write_text(texto)
    except OSError: pass

@lru_cache(maxsize=1)
def registrar():
    """Instala fonts/, resolve ausências e recria o cache. Retorna as substituições feitas."""
    inv=inventario()
    _copiar()
    for familia in MODELO:
        if 'Regular' in inv.get(familia,{}):
            (Path.home()/'.fonts'/f'{MARCA}{familia.replace(" ","")}-Regular.ttf').unlink(missing_ok=True)
    presentes=familias()
    ausentes=[f for f in MODELO if f not in presentes]
    _aliases(ausentes)
    if _exe('fc-cache'): _run([_exe('fc-cache'),'-f'],180)
    criadas=[]
    for familia in MODELO:
        if familia in ausentes: continue
        if {'regular','normal'} & _estilos_instalados(familia): continue
        if _criar_face_regular(familia): criadas.append(f'{MARCA}{familia.replace(" ","")}-Regular.ttf')
    _limpar(set(criadas))
    if criadas and _exe('fc-cache'): _run([_exe('fc-cache'),'-f'],180)
    return tuple(ausentes)

@lru_cache(maxsize=1)
def situacao():
    """Palavra final por família/estilo, para conferência na tela e no README."""
    registrar()
    inv=inventario(); out={}
    for familia in MODELO:
        for estilo in ('Regular','Bold'):
            chave=f'{familia} {estilo}'
            if estilo in inv.get(familia,{}):
                out[chave]=f'original ({inv[familia][estilo]})'
            elif familia in registrar():
                out[chave]=f'substituta métrica ({FALLBACK[familia]})'
            else:
                out[chave]=f'face regular criada a partir de {FALLBACK[familia]}'
    return out

def conferir():
    exe=_exe('fc-match')
    if not exe: return {}
    pedidos=('Calibri','Calibri:bold','Cambria','Cambria:bold','Arial','Arial:bold','Times New Roman')
    return {k:(_run([exe,'-f','%{family}|%{style[0]}',k],15).stdout or 'indisponível') for k in pedidos}

def faltam_arquivos():
    inv=inventario(); falta={}
    for familia in MODELO:
        for estilo in ('Regular','Bold'):
            if estilo not in inv.get(familia,{}):
                falta[f'{familia} {estilo}']={'Calibri':'calibri.ttf','Cambria':'cambria.ttf','Arial':'arial.ttf','Times New Roman':'times.ttf'}[familia] if estilo=='Regular' else {'Calibri':'calibrib.ttf','Cambria':'cambriab.ttf','Arial':'arialbd.ttf','Times New Roman':'timesbd.ttf'}[familia]
    return falta
