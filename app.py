from pathlib import Path
from datetime import date, timedelta
from io import BytesIO
from zipfile import ZipFile, ZIP_DEFLATED
from html import escape
import os, unicodedata
from contador import ler, editar, reservar_e_gerar
from motor import render_template

HASH='555b9b6c7cd03b5e6a04bcb0d7420d9d87d07b9819aabc3551f8884acbff4dd8'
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

def avaliar(fila,fechados,schoolmap):
    resultados=[]; disponivel={}; bloqueados=set()
    for i,r in sorted(enumerate(fila),key=lambda par:(par[1]['dia'],par[0])):
        school=schoolmap[r['id']]; dia=r['dia']; num=f'{i+1:02d}'
        addr=origem(school)
        res=dict(numero=num,escola=school['cliente'],endereco=endereco(school),dia=dia,mapa=maps_link(addr),cadastro=school)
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

def previa_modelo(r):
    escola=r['cadastro']
    # O marcador visível substitui o identificador oficial, não os trechos fixos.
    v=dict(numero='TESTE',cliente=escola['cliente'],amostra=escola['amostra'],
           coleta_dia=r['coleta'].strftime('%d/%m/%Y'),coleta_hora=r['coleta'].strftime('%H:%M'),
           entrada_dia=r['entrada'].strftime('%d/%m/%Y'),entrada_hora=r['entrada'].strftime('%H:%M'),
           emissao=r['emissao_prevista'].strftime('%d/%m/%Y'))
    for k in ('logradouro','numero_end','bairro','cidade','cep'):
        v[k]=escola[k].strip() or 'N/I'
    for i in range(1,6): v[f'analise_{i}']=r['fim_inicio'].strftime('%d/%m/%y')
    return render_template((HERE/'modelo.pptx').read_bytes(),v,HASH)

def empacotar(result,base):
    out=BytesIO()
    with ZipFile(out,'w',ZIP_DEFLATED) as z:
        for i,r in enumerate(result):
            registro=dict(r,numero=f'{base+i:08d}')
            n=registro['numero']
            z.writestr(f'{n}_planejamento.pdf',pdf(registro))
            if 'erro' not in registro:
                z.writestr(f'{n}_TESTE_30995.pptx',previa_modelo(registro))
    return out.getvalue()

st.set_page_config(page_title='Coletas em lote',page_icon='💧',layout='wide')
st.markdown('''<style>.block-container{max-width:1150px;padding-top:2.2rem} [data-testid="stMetric"]{border:1px solid #7c88953b;border-radius:12px;padding:12px 16px}</style>''',unsafe_allow_html=True)
st.title('Coletas em lote')
st.caption('Selecione as escolas e as datas. O sistema organiza a sequência, as rotas e as janelas de laboratório.')
schools=catalogo(); fila=st.session_state.setdefault('fila',[])
try:
    ultimo,teto=ler()
except Exception:
    st.error('Não foi possível acessar o banco do contador. Não será usada uma sequência alternativa.')
    st.stop()
base=max(ultimo,teto)+1
st.metric('Próxima referência interna',f'{base:08d}' if base<=99999999 else 'Limite atingido')
if not os.getenv('DATABASE_URL'):
    st.caption('Contador local: no Streamlit Cloud, configure PostgreSQL para sobreviver a reinícios da instância.')
with st.expander('Configurar último número interno'):
    st.caption(f'Último configurado: {ultimo:08d}. Reduzir esse valor não reutiliza números já reservados.')
    with st.form('contador'):
        novo=st.number_input('Último número',0,99999999,int(ultimo),step=1)
        if st.form_submit_button('Salvar último número'):
            try:
                editar(int(novo)); st.rerun()
            except Exception: st.error('Não foi possível salvar o contador.')
with st.expander('Modelo de referência 30995'):
    st.download_button('Baixar PPTX base com marcações', (HERE/'modelo.pptx').read_bytes(),'modelo_30995.pptx')
    st.caption('A prévia com dados estimados usa o mesmo PPTX e exibe TESTE no campo de protocolo.')
    st.download_button('Baixar exemplo preenchido (dados fictícios)', (HERE/'exemplo_TESTE_30995.pptx').read_bytes(),'exemplo_TESTE_30995.pptx')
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
ordenada=sorted(fila,key=lambda r:r['dia'])
for i,r in enumerate(ordenada):
    sch=schools[r['id']]; c,d,e=st.columns([2.5,1,.7]);
    with c:
        st.text(f"{i+1:02d} · {sch['cliente']}")
        st.caption(endereco(sch))
        if not sch['cep']: st.caption('CEP não informado na fonte.')
    with d: st.write(r['dia'].strftime('%d/%m/%Y'))
    with e:
        if st.button('Remover',key=f"rm-{r['id']}-{r['dia']}"):
            fila.remove(r); st.rerun()
assinatura=tuple((r['id'],r['dia']) for r in ordenada)
if st.button('Calcular programação do lote',disabled=not fila,type='primary'):
    if base+len(fila)-1>99999999: st.error('A sequência ultrapassa oito dígitos.')
    else:
        with st.spinner('Conferindo rotas e calendário…'):
            result=avaliar(ordenada,FERIADOS_2026,schools)
        st.session_state.pop('arquivo_lote',None)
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
    st.caption('A numeração definitiva do lote só é gravada ao gerar o ZIP. Os PPTX de teste só são criados para itens sem pendências.')
    if st.session_state.get('arquivo_lote',(None,))[0]!=assinatura:
        if st.button('Gerar ZIP e registrar referências'):
            try:
                primeiro,zip_bytes=reservar_e_gerar(len(result),lambda b:empacotar(result,b))
                st.session_state['arquivo_lote']=(assinatura,primeiro,zip_bytes)
                st.rerun()
            except ValueError as e: st.error(str(e))
            except Exception: st.error('Não foi possível gerar o lote. O contador não foi avançado.')
    if st.session_state.get('arquivo_lote',(None,))[0]==assinatura:
        _,primeiro,zip_bytes=st.session_state['arquivo_lote']
        st.success(f'Referências reservadas: {primeiro:08d} a {primeiro+len(result)-1:08d}.')
        st.download_button('Baixar lote (ZIP)',zip_bytes,'coletas_e_testes_30995.zip','application/zip')
st.caption('Cadastro inicial: SEDU-ES 2025 e SEME Vitória. Calendário de Vitória de 2026. A programação não substitui registros reais do HSL.')
