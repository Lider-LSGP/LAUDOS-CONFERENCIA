import io
import unicodedata
import zipfile
from datetime import date, datetime, timedelta, time
from pathlib import Path
from rotas import LAB, estimate, maps_link, origem

HERE=Path(__file__).resolve().parent
TEMPLATE=(HERE/'modelo.pptx').read_bytes()

from hashlib import sha256
import fitz
import pandas as pd
import streamlit as st
from motor import FIELDS, HOLIDAYS_2026, in_hours, next_day, render_template, suggest, to_pdf, validate

HASH='555b9b6c7cd03b5e6a04bcb0d7420d9d87d07b9819aabc3551f8884acbff4dd8'
KEYS=[k for fields in FIELDS.values() for k in fields if k!='numero']
EXTRA=['os_pagina','fonte_hsl','deslocamento_min']+[f'fim_hora_{i}' for i in range(1,6)]
COLS=EXTRA+KEYS
ADDRESS=['cliente','amostra','logradouro','numero_end','bairro','cidade','cep']
LABELS={'os_pagina':'Referência OS / página','fonte_hsl':'Referência dos registros originais','deslocamento_min':'Deslocamento mínimo (min)','coleta_dia':'Data da coleta','coleta_hora':'Hora real da coleta','entrada_dia':'Data de entrada','entrada_hora':'Hora real de entrada','amostra':'Identificação da amostra','logradouro':'Logradouro','numero_end':'Número','bairro':'Bairro','cidade':'Cidade','cep':'CEP','cliente':'Cliente','emissao':'Data de emissão',**{f'analise_{i}':f'Data do término {i}' for i in range(1,6)},**{f'fim_hora_{i}':f'Hora do término {i}' for i in range(1,6)}}

def read_table(file):
    raw=file.getvalue()
    if file.name.lower().endswith('.xlsx'):
        df=pd.read_excel(io.BytesIO(raw),dtype=str,keep_default_na=False)
    else:
        df=pd.read_csv(io.BytesIO(raw),dtype=str,keep_default_na=False,encoding='utf-8-sig',sep=None,engine='python')
    df.columns=df.columns.str.strip().str.lower()
    for k in df.columns.intersection(COLS):
        df[k]=df[k].astype(str).str.strip()
        if k.endswith('_dia') or k.startswith('analise_') or k=='emissao':
            df[k]=df[k].str.replace(r'^(\d{4})-(\d{2})-(\d{2})(?: 00:00:00)?$',r'\3/\2/\1',regex=True)
        if 'hora' in k:
            df[k]=df[k].str.replace(r'^(\d\d:\d\d):00$',r'\1',regex=True)
    return df

st.set_page_config(page_title='Conferência de laudos',layout='wide',page_icon='💧')
st.title('💧 Conferência de laudos')
st.caption('Ordens de serviço, cadastro e planejamento • Modelo 30995')
with st.sidebar:
    st.header('Configuração')
    st.caption('Modelo 30995 integrado • não é necessário enviar o PPTX.')
    base=st.number_input('Primeiro número do lote',min_value=1,max_value=99999999,value=30995,step=1)
    st.caption('Sequencial por lote. O app não reserva números no sistema do laboratório.')
    os_pdf=st.file_uploader('Ordem de serviço digitalizada (opcional)',type='pdf')
    cad=st.file_uploader('Cadastro próprio de escolas • CSV/XLSX',type=['csv','xlsx'])
    st.download_button('Modelo de cadastro CSV',','.join(ADDRESS)+'\n','cadastro.csv')
    st.markdown('[Consultar lista oficial de EMEFs](https://www.vitoria.es.gov.br/seme/escolas-municipais-de-ensino-fundamental)')
    extra=st.text_area('Fechamentos adicionais do HSL (AAAA-MM-DD, um por linha)',help='Inclua pontos facultativos somente se o HSL fechar. A base incluída cobre Vitória em 2026.')
    closed=HOLIDAYS_2026.copy()
    try:
        closed.update(date.fromisoformat(s.strip()) for s in extra.splitlines() if s.strip())
    except ValueError:
        st.error('Use AAAA-MM-DD para fechamentos.'); st.stop()
    years={2026}

try:
    schools=pd.read_csv(HERE/'escolas.csv',dtype=str,keep_default_na=False)
    if cad:
        complement=read_table(cad)
        if not set(ADDRESS)<=set(complement.columns): raise ValueError('O cadastro complementar precisa das colunas do modelo CSV.')
        complement['fonte']='Cadastro complementar'
        schools=pd.concat([schools,complement],ignore_index=True).fillna('')
except Exception as e:
    st.error(f'Cadastro indisponível: {e}'); st.stop()
st.caption('Cadastro inicial: rede estadual (SEDU 2025) e EMEFs/CMEIs de Vitória. Verifique os campos ausentes ou divergentes na OS.')
def city_key(name):
    return ''.join(c for c in unicodedata.normalize('NFD',name.strip().casefold()) if not unicodedata.combining(c))
keys=schools.cidade.map(city_key)
labels={}
for name in schools.cidade:
    if name: labels[city_key(name)]=name.title()
city=st.selectbox('Município', ['']+sorted(labels),format_func=lambda k:labels.get(k,'Todos'))
pool=schools if not city else schools[keys==city]
idx=st.selectbox('Buscar escola pelo nome',[None]+list(pool.index),format_func=lambda i: 'Selecione uma escola ou preencha manualmente' if i is None else f'{schools.at[i,"cliente"]} • {schools.at[i,"cidade"]} • {schools.at[i,"fonte"]}')
initial=schools.loc[idx,ADDRESS].to_dict() if idx is not None else {}
if initial: st.caption('Endereço cadastrado: '+origem(initial))

s,pl=st.tabs(['Conferência e exportação','Planejamento'])
with pl:
    st.info('Estimativa para agenda, não registro de execução. As sugestões não são copiadas para os relatórios.')
    a=st.date_input('Data planejada da coleta',value=date(2026,12,10))
    ah=st.selectbox('Hora planejada da coleta',[time(h,m) for h in (8,9,10,11,13,14,15,16) for m in range(0,60,10)],index=14,format_func=lambda t:t.strftime('%H:%M'))
    st.caption('Destino: '+LAB)
    adr=st.text_input('Origem para a rota (confira o endereço)',value=origem(initial) if initial else '',key='rota:'+str(idx))
    if adr.strip():
        st.link_button('Conferir rota no mapa',maps_link(adr))
        if st.button('Estimar rota de carro'):
            try: st.session_state['rota']=(adr,*estimate(adr))
            except ValueError as e: st.warning(str(e))
    key=sha256(adr.encode()).hexdigest()[:12]
    route=st.session_state.get('rota')
    if route and route[0]==adr: st.caption(f'Estimativa sem trânsito: {route[1]} min · {route[2]:.1f} km.')
    m=st.number_input('Tempo de deslocamento para planejar (min)',0,360,min(360,route[1]) if route and route[0]==adr else None,key='min:'+key+':'+str(route[1] if route and route[0]==adr else 'manual'))
    if st.button('Calcular janelas',disabled=m is None):
        collected=datetime.combine(a,ah)
        try:
            ready=collected+timedelta(minutes=m)
            entry=ready if in_hours(ready,closed,years) else suggest(ready,1,closed,years)-timedelta(minutes=1)
            if entry-collected>timedelta(hours=6): raise ValueError('Sem entrada possível dentro das 6 horas corridas após a coleta.')
            start=suggest(entry,1440,closed,years); end=suggest(entry,2880,closed,years)
            st.write(f'Entrada mais cedo: **{entry:%d/%m/%Y %H:%M}**')
            st.write(f'Janela estimada de término: **{start:%d/%m/%Y %H:%M} a {end:%d/%m/%Y %H:%M}**')
        except ValueError as e: st.error(str(e))

with s:
    view,form=st.columns([1,2])
    with view:
        st.subheader('Visualizar OS')
        if os_pdf:
            try:
                with fitz.open(stream=os_pdf.getvalue(),filetype='pdf') as doc:
                    p=st.number_input('Página para conferência',1,len(doc),1)
                    st.image(doc[p-1].get_pixmap(matrix=fitz.Matrix(1.5,1.5)).tobytes('png'),width='stretch')
            except Exception as e: st.error(f'Não foi possível abrir a OS: {e}')
    with form:
        st.subheader('Dados conferidos')
        st.caption('Selecione a escola e informe a data manualmente conforme a OS. Confirme os horários e datas de análise nos registros reais. As cinco datas estão na ordem de cima para baixo do modelo.')
        mode=st.radio('Modo',['Individual','Lote'],horizontal=True)
        rows=[]
        try:
            if mode=='Individual':
                signature=sha256(str(initial).encode()).hexdigest()[:12]
                with st.expander('Identificação e endereço',expanded=True):
                    row={k:st.text_input(LABELS[k],value=initial.get(k,''),key=f'{signature}:{k}') for k in ADDRESS}
                with st.expander('Datas, horários e referências',expanded=True):
                    coleta=st.date_input('Data real da coleta',value=None,format='DD/MM/YYYY')
                    row['coleta_dia']=coleta.strftime('%d/%m/%Y') if coleta else ''
                    row.update({k:st.text_input(LABELS[k],key='one:'+k) for k in COLS if k not in ADDRESS and k!='coleta_dia'})
                rows=[row]
            else:
                st.download_button('Modelo de lote CSV',','.join(COLS)+'\n','modelo_lote.csv')
                imp=st.file_uploader('Importar planilha do lote',type=['csv','xlsx'])
                tbl=read_table(imp) if imp else pd.DataFrame([{k:'' for k in COLS}])
                if imp and not set(tbl.columns)&set(COLS): raise ValueError('Nenhuma coluna corresponde ao modelo de lote.')
                tbl=tbl.reindex(columns=COLS,fill_value='')
                key=sha256(imp.getvalue()).hexdigest() if imp else 'manual'
                rows=st.data_editor(tbl,num_rows='dynamic',key=key,width='stretch',column_config={k:st.column_config.TextColumn(LABELS[k]) for k in COLS}).fillna('').to_dict('records')
                rows=[r for r in rows if any(str(v).strip() for v in r.values())]
        except Exception as e: st.error(f'Dados não carregados: {e}')
        filetype=st.radio('Formato',['PPTX para exportar no PowerPoint','PDF experimental (LibreOffice)'],horizontal=True)
        if 'experimental' in filetype: st.warning('A conversão pode trocar fontes ou variar o espaçamento. Para máxima fidelidade, prefira o PowerPoint com as fontes originais instaladas.')
        confirmed=st.checkbox('Conferi os dados e os resultados fixos do modelo com os registros da amostra; este arquivo não é uma reemissão oficial do HSL.')
        if st.button('Validar e gerar para revisão',type='primary',disabled=not (confirmed and rows)):
            st.session_state.pop('artifact',None)
            original=TEMPLATE
            errors=[]; work=[]
            if len(rows)>100 or base+len(rows)-1>99999999: errors.append('Limite: 100 linhas e números de até oito dígitos.')
            for i,row in enumerate(rows,1):
                try: work.append(validate({k:str(v).strip() for k,v in row.items()},closed,years)|{'numero':f'{base+i-1:08d}'})
                except (KeyError,ValueError) as e: errors.append(f'Linha {i}: {e}')
            if not errors:
                try:
                    files={}
                    for fields in work:
                        data=render_template(original,fields,HASH)
                        ext='pdf' if 'experimental' in filetype else 'pptx'
                        if ext=='pdf': data=to_pdf(data)
                        files[f'revisao_{fields["numero"]}.{ext}']=data
                    if len(files)==1 and mode=='Individual': st.session_state.artifact=next(iter(files.items()))
                    else:
                        out=io.BytesIO()
                        with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
                            for name,data in files.items(): z.writestr(name,data)
                        st.session_state.artifact=('lote_para_revisao.zip',out.getvalue())
                except Exception as e: errors.append(f'Exportação interrompida: {e}')
            for e in errors: st.error(e)
        if 'artifact' in st.session_state:
            name,data=st.session_state.artifact
            st.download_button('Baixar última exportação gerada',data,name)
            if name.endswith('.pdf'):
                with fitz.open(stream=data,filetype='pdf') as doc:
                    st.image(doc[0].get_pixmap().tobytes('png'),width='stretch')
