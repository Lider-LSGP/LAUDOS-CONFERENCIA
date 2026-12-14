"""Encaixe horizontal no modelo 30995; nenhuma redução de fonte ou geometria."""
import re
import subprocess
from functools import lru_cache
from itertools import product
from PIL import ImageFont

A='{http://schemas.openxmlformats.org/drawingml/2006/main}'
P='{http://schemas.openxmlformats.org/presentationml/2006/main}'
DE_PARA={
    'AVENIDA':'AV.', 'RODOVIA':'ROD.', 'TRAVESSA':'TV.', 'ESTRADA':'ESTR.',
    'ALAMEDA':'AL.', 'PRAÇA':'PÇA.', 'ESCADARIA':'ESC.', 'CONJUNTO':'CJ.',
    'DESEMBARGADOR':'DES.', 'GOVERNADOR':'GOV.', 'PRESIDENTE':'PRES.',
    'CORONEL':'CEL.', 'MARECHAL':'MAL.', 'DOUTOR':'DR.', 'DOUTORA':'DRA.',
    'PROFESSOR':'PROF.', 'PROFESSORA':'PROFª.', 'DEPUTADO':'DEP.',
    'NOSSA SENHORA':'N. SRA.', 'SANTO':'STO.', 'SANTA':'STA.', 'DISTRITO':'DISTR.',
    'LOTEAMENTO':'LOT.', 'UNIDADE':'UN.', 'MUNICIPAL':'MUN.', 'ESTADUAL':'EST.',
    'ENSINO FUNDAMENTAL':'ENS. FUND.', 'EDUCAÇÃO INFANTIL':'ED. INF.',
    'TEMPO INTEGRAL':'T. INTEGRAL', 'CENTRO EDUCACIONAL':'C. EDUC.',
    'ASSENTAMENTO':'ASSENT.', 'COMUNIDADE':'COMUN.', 'RESIDENCIAL':'RES.',
    'ENTRONCAMENTO':'ENTRONC.', 'MONSENHOR':'MONS.', 'VEREADOR':'VER.',
    'SÃO JOÃO':'S. JOÃO', 'SAO JOAO':'S. JOAO', 'CACHOEIRO DE ITAPEMIRIM':'CACH. DE ITAPEMIRIM',
    'SÃO GABRIEL DA PALHA':'S. GABRIEL DA PALHA', 'SAO GABRIEL DA PALHA':'S. GABRIEL DA PALHA',
    'BARRA DE SÃO FRANCISCO':'BARRA DE S. FRANCISCO','BARRA DE SAO FRANCISCO':'BARRA DE S. FRANCISCO',
    'SÃO DOMINGOS DO NORTE':'S. DOMINGOS DO NORTE','SAO DOMINGOS DO NORTE':'S. DOMINGOS DO NORTE',
    'CONCEIÇÃO DA BARRA':'CONC. DA BARRA','CONCEICAO DA BARRA':'CONC. DA BARRA',
    'VENDA NOVA DO IMIGRANTE':'V. NOVA DO IMIGRANTE', 'SANTA MARIA DE JETIBÁ':'STA. MARIA DE JETIBÁ',
    'SANTA MARIA DE JETIBA':'STA. MARIA DE JETIBA', 'MIMOSO DO SUL':'MIMOSO DO SUL',
    'PREFEITO':'PREF.', 'PREFEITA':'PREF.', 'ENGENHEIRO':'ENG.', 'ENGENHEIRA':'ENG.',
}
RE_ABREV=re.compile(r'\b(?:'+ '|'.join(map(re.escape,sorted(DE_PARA,key=len,reverse=True)))+r')\b',re.I)
NOMES={'cliente':'Cliente','amostra':'Identificação da amostra','logradouro':'Endereço da coleta'}

@lru_cache(maxsize=64)
def fonte(familia,negrito,italico,tamanho):
    estilo=('Bold' if negrito else 'Regular')+(' Italic' if italico else '')
    try:
        path=subprocess.check_output(['fc-match','-f','%{file}',f'{familia}:style={estilo}'],text=True,timeout=5).strip()
        return ImageFont.truetype(path,tamanho)
    except (OSError,subprocess.SubprocessError) as e:
        raise ValueError('Não foi possível medir a fonte. Instale Fontconfig e a fonte do modelo no servidor.') from e

def abreviar(s):
    return RE_ABREV.sub(lambda m: DE_PARA[m[0].upper()] if m[0].isupper() else DE_PARA[m[0].upper()].title(),s)

def opcoes(k,s):
    if k not in {'logradouro','bairro','cidade','cliente','amostra'}: return (s,)
    normal=' '.join(s.split())
    curto=abreviar(normal)
    if k=='cidade': return tuple(dict.fromkeys((s,normal,curto)))
    partes=curto.split()
    ignorar={'RUA','SAO','SÃO','SANTO','SANTA','DAS','DOS','VILA','ALTO','BAIXO','BARRA','JARDIM','NOVA','NOVO'}
    indices=[i for i,p in enumerate(partes) if (0 if k=='bairro' else 1)<i<len(partes)-1 and p.isalpha() and len(p)>2 and p.upper() not in ignorar]
    versoes=[s,normal,curto]
    for i in sorted(indices,key=lambda i:(-len(partes[i]),i)):
        partes[i]=partes[i][0]+'.'; versoes.append(' '.join(partes))
    if k=='logradouro' and len(partes)>=5 and partes[0].upper() in {'RUA','AV.','TV.','AL.'} and partes[1].isalpha() and partes[1].upper() not in ignorar:
        partes[1]=partes[1][0]+'.'
        versoes.append(' '.join(partes))
    return tuple(dict.fromkeys(versoes))

def largura(r,texto):
    pr=r.find(A+'rPr'); latin=pr.find(A+'latin')
    f=fonte(latin.get('typeface'),pr.get('b')=='1',pr.get('i')=='1',int(pr.get('sz')))
    # A fonte é medida a 100 pixels por ponto para não arredondar tamanhos fracionários.
    advance=f.getlength(texto); box=f.getbbox(texto)
    return (max(advance,box[2])-min(0,box[0]))/100 + max(0,len(texto)-1)*int(pr.get('spc','0'))/100

def encaixar(shape,edicoes):
    body=shape.find(P+'txBody'); prop=body.find(A+'bodyPr'); p=body.findall(A+'p')
    if len(p)!=1 or p[0].find(A+'br') is not None:
        raise ValueError('O modelo deve ter uma única linha em cada caixa editável.')
    ext=shape.find(f'{P}spPr/{A}xfrm/{A}ext'); dims=(int(ext.get('cx'))-int(prop.get('lIns','91440'))-int(prop.get('rIns','91440')))/12700
    # Folga para diferença de métrica entre Calibri, Carlito e renderizadores.
    limite=dims-max(1.3,dims*.035)
    runs=p[0].findall(A+'r')
    vars={t:i for i,(t,k,txt) in enumerate(edicoes)}
    escolhas=[opcoes(k,txt) for t,k,txt in edicoes]
    med={}
    for r in runs:
        t=r.find(A+'t'); ix=vars.get(t)
        med[t]={txt:largura(r,txt) for txt in ((t.text or '',) if ix is None else escolhas[ix])}
    combinacoes=sorted(product(*escolhas),key=lambda xs:sum(op.index(x) for x,op in zip(xs,escolhas)))
    for combo in combinacoes:
        total=sum(w[(t.text or '') if t not in vars else combo[vars[t]]] for t,w in med.items())
        if total<=limite:
            # Impede a quebra automática e que a caixa cresça no arquivo exportado.
            prop.set('wrap','none')
            for child in list(prop):
                if child.tag in {A+'spAutoFit',A+'normAutofit',A+'noAutofit'}: prop.remove(child)
            prop.insert(0,prop.makeelement(A+'noAutofit'))
            return combo
    k=edicoes[0][1]
    raise ValueError(f'{NOMES.get(k,k)} não cabe em uma linha no modelo. Use uma abreviação que preserve a informação; o arquivo não foi gerado.')
