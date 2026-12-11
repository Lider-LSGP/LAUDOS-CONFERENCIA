from pathlib import Path
from datetime import date, timedelta
from io import BytesIO
from zipfile import ZipFile, ZIP_DEFLATED
from html import escape
import os, unicodedata
import pandas as pd
import streamlit as st
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from agenda import FERIADOS_2026, endereco, planejar
from rotas import estimate, maps_link, origem

HERE=Path(__file__).resolve().parent

def norm(s):
    return ''.join(c for c in unicodedata.normalize('NFD',s.casefold()) if not unicodedata.combining(c))

@st.cache_data
def catalogo():
    d=pd.read_csv(HERE/'escolas.csv',dtype=str,keep_default_na=False)
    return {r['id']:r for r in d.to_dict('records')}

@st.cache_data(ttl=3600,show_spinner=False)
def rota(addr):
    return estimate(addr)

def avaliar(fila,base,fechados,schoolmap):
    resultados=[]; disponivel={}; bloqueados=set()
    for i,r in sorted(enumerate(fila),key=lambda par:(par[1]['dia'],par[0])):
        school=schoolmap[r['id']]; dia=r['dia']; num=f'{base+i:08d}'
        addr=origem(school)
        res=dict(numero=num,escola=school['cliente'],endereco=endereco(school),dia=dia,mapa=maps_link(addr))
        try:
            if dia in bloqueados:
                raise ValueError('Resolva a pendência da coleta anterior desta data para calcular a sequência da equipe.')
            if not school['logradouro'].strip() or not school['numero_end'].strip():
                raise ValueError('O cadastro não informa logradouro ou número suficiente para confirmar a rota.')
            mins,km=rota(addr)
            res.update(rota=mins,km=km)
            pronto=disponivel.get(dia)
            if pronto is not None:
                m_volta,_=rota_inversa(addr)
                pronto+=timedelta(minutes=m_volta)
            p=planejar(dia,mins,fechados,pronto)
            res.update(p)
            disponivel[dia]=p['entrada']+timedelta(minutes=10)
        except ValueError as e:
            res.pop('coleta',None)
            res['erro']=str(e)
            bloqueados.add(dia)
        resultados.append((i,res))
    return [r for _,r in sorted(resultados)]

@st.cache_data(ttl=3600,show_spinner=False)
def rota_inversa(addr):
    from rotas import LAB
    return estimate(LAB,destino=addr)

def pdf(r):
    buf=BytesIO(); doc=SimpleDocTemplate(buf,title='Planejamento de coleta',topMargin=50)
    styles=getSampleStyleSheet(); styles['Title'].textColor=colors.HexColor('#0F4C5C')
    story=[Paragraph('PLANEJAMENTO DE COLETA',styles['Title']),Paragraph('Previsão operacional — não comprova execução e não é laudo laboratorial.',styles['Heading3']),Spacer(1,14)]
    specs=[('Número de referência',r['numero']),('Escola',r['escola']),('Endereço',r['endereco']),('Data informada da execução',r['dia'].strftime('%d/%m/%Y'))]
    if 'erro' in r: specs.append(('Pendência',r['erro']))
    else:
        specs.extend([('Rota estimada da escola ao HSL',f"{r['rota']} min · {r['km']:.1f} km (sem trânsito)"),('Coleta sugerida',r['coleta'].strftime('%d/%m/%Y %H:%M')),('Entrada prevista no HSL',r['entrada'].strftime('%d/%m/%Y %H:%M')),('Término estimado — 24 a 48 horas úteis',f"{r['fim_inicio']:%d/%m/%Y %H:%M} a {r['fim_limite']:%d/%m/%Y %H:%M}"),('Emissão se o término ocorrer no início da janela',f"{r['emissao_prevista']:%d/%m/%Y} ou {r['emissao_alternativa']:%d/%m/%Y}")])
    for label,val in specs:
        story.extend([Paragraph(f'<b>{escape(label)}</b>',styles['Normal']),Paragraph(escape(val),styles['BodyText']),Spacer(1,10)])
    doc.build(story); return buf.getvalue()

st.set_page_config(page_title='Coletas em lote',page_icon='💧',layout='wide')
st.markdown('''<style>.block-container{max-width:1150px;padding-top:2.2rem} [data-testid="stMetric"]{border:1px solid #7c88953b;border-radius:12px;padding:12px 16px}</style>''',unsafe_allow_html=True)
st.title('Coletas em lote')
st.caption('Selecione as escolas e as datas. O sistema organiza a sequência, as rotas e as janelas de laboratório.')
schools=catalogo(); fila=st.session_state.setdefault('fila',[])
base=st.number_input('Número inicial',min_value=1,max_value=99999999,value=30995,step=1)
a,b=st.columns([2,1]);
with a:
    ids=sorted(schools,key=lambda k:norm(schools[k]['cliente']))
    escolhidas=st.multiselect('Busque uma ou mais escolas',ids,format_func=lambda k:f"{schools[k]['cliente']} · {schools[k]['cidade']}",placeholder='Digite o nome da escola')
with b:
    dia=st.date_input('Data de execução / coleta',value=None,format='DD/MM/YYYY')
if st.button('Adicionar ao lote',type='primary',disabled=not (escolhidas and dia)):
    added=0
    for k in escolhidas:
        item={'id':k,'dia':dia}
        if item not in fila and len(fila)<50: fila.append(item); added+=1
    if added: st.success(f'{added} unidade(s) adicionada(s).')
    else: st.info('Nenhuma unidade nova. Verifique duplicatas ou o limite de 50 itens.')
if not os.getenv('GOOGLE_ROUTES_API_KEY'):
    st.info('A estimativa automática exige uma configuração única da chave Google Routes no servidor. Sem chave, não são inventados horários nem durações.')

st.subheader('Fila de coletas')
if not fila: st.caption('As escolas adicionadas aparecem aqui.')
for i,r in enumerate(fila):
    sch=schools[r['id']]; c,d,e=st.columns([2.5,1,.7]);
    with c:
        st.text(f"{base+i:08d} · {sch['cliente']}")
        st.caption(endereco(sch))
        if not sch['cep']: st.caption('CEP não informado na fonte.')
    with d: st.write(r['dia'].strftime('%d/%m/%Y'))
    with e:
        if st.button('Remover',key=f"rm-{r['id']}-{r['dia']}"):
            fila.pop(i); st.rerun()
assinatura=(base,tuple((r['id'],r['dia']) for r in fila))
if st.button('Calcular programação do lote',disabled=not fila,type='primary'):
    if base+len(fila)-1>99999999: st.error('A sequência ultrapassa oito dígitos.')
    else:
        with st.spinner('Conferindo rotas e calendário…'):
            result=avaliar(fila,base,FERIADOS_2026,schools)
        st.session_state['result']=(assinatura,result)
if st.session_state.get('result',(None,))[0]==assinatura:
    result=st.session_state['result'][1]
    st.subheader('Programação estimada')
    ok=sum('erro' not in r for r in result)
    l,m=st.columns(2); l.metric('Com programação',ok); m.metric('Pendências',len(result)-ok)
    for r in result:
        with st.expander(f"{r['numero']} · {r['escola']}",expanded=len(result)<4):
            if 'erro' in r: st.warning(r['erro'])
            else:
                st.write(f"Coleta **{r['coleta']:%H:%M}** · Entrada **{r['entrada']:%H:%M}** · Rota **{r['rota']} min**")
                st.write(f"Término: **{r['fim_inicio']:%d/%m %H:%M}** a **{r['fim_limite']:%d/%m %H:%M}**")
            st.link_button('Conferir origem e destino no mapa',r['mapa'],key='mapa-'+r['numero'])
    out=BytesIO()
    with ZipFile(out,'w',ZIP_DEFLATED) as z:
        for r in result: z.writestr(f"planejamento_{r['numero']}.pdf",pdf(r))
    st.download_button('Baixar programação do lote (ZIP)',out.getvalue(),'planejamento_coletas.zip','application/zip')
st.caption('Cadastro inicial: SEDU-ES 2025 e SEME Vitória. Calendário de Vitória de 2026. A programação não substitui registros reais do HSL.')
