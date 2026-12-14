from datetime import date
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import pandas as pd
import streamlit as st
from motor import render_template
from cadastro import campos, formatar, carregar, salvar

ROOT=Path(__file__).resolve().parent
HASH='555b9b6c7cd03b5e6a04bcb0d7420d9d87d07b9819aabc3551f8884acbff4dd8'
TEMPLATE=(ROOT/'modelo.pptx').read_bytes()

st.set_page_config(page_title='Laudos em lote',page_icon='💧',layout='wide')
st.title('Laudos em lote')
st.caption('Selecione as escolas e a data da execução. Baixe os PPTX preenchidos no modelo 30995.')
schools=pd.read_csv(ROOT/'escolas.csv',dtype=str,keep_default_na=False).set_index('id').to_dict('index')
try:
    for k,v in carregar().items():
        if k in schools: schools[k].update(v)
except Exception:
    st.error('Não foi possível abrir o cadastro de endereços. Confira a conexão configurada.'); st.stop()
ids=sorted(schools,key=lambda k:schools[k]['cliente'].casefold())
label=lambda k:f"{schools[k]['cliente']} · {schools[k]['cidade']} · {k}"
fila=st.session_state.setdefault('fila',[])
a,b=st.columns([2,1])
with a:
    choix=st.multiselect('Pesquisar e selecionar escolas',ids,format_func=label,placeholder='Digite o nome da escola')
with b:
    dia=st.date_input('Data de execução / coleta',value=None,format='DD/MM/YYYY')
if st.button('Adicionar ao lote',type='primary',disabled=not (choix and dia)):
    for k in choix:
        if (k,dia) not in fila and len(fila)<50: fila.append((k,dia))
    st.session_state.pop('saida',None)

st.subheader('Endereços cadastrados')
nomes=dict(zip(campos,['Logradouro','Número','Bairro','Cidade','CEP']))
pend=[dict(escola=label(k),endereco=formatar(schools[k]),faltam=', '.join(nomes[c] for c in campos if not schools[k][c].strip())) for k in ids]
with st.expander('Ver relação de endereços e pendências'):
    st.dataframe(pd.DataFrame(pend),hide_index=True)
    st.download_button('Baixar relação de endereços',pd.DataFrame(pend).to_csv(index=False).encode('utf-8-sig'),'enderecos.csv')
with st.expander('Corrigir ou completar endereço'):
    for k in choix:
        miss=[nomes[c] for c in campos if not schools[k][c].strip()]
        if miss: st.warning(f"{schools[k]['cliente']}: faltam {', '.join(miss)}.")
    k=st.selectbox('Escola para editar',[None]+ids,format_func=lambda k:label(k) if k else 'Escolha uma escola')
    if k:
        with st.form('endereco:'+k):
            vals={c:st.text_input(nomes[c],value=schools[k][c],key=f'{k}:{c}') for c in campos}
            if st.form_submit_button('Salvar no cadastro'):
                import re
                vals={c:v.strip() for c,v in vals.items()}
                if vals['cep'] and not re.fullmatch(r'[0-9]{5}-[0-9]{3}',vals['cep']): st.error('Use CEP no formato 00000-000.')
                else:
                    try: salvar(k,vals); st.session_state.pop('saida',None); st.rerun()
                    except Exception: st.error('Não foi possível salvar o endereço.')
        st.caption(formatar(schools[k]))

st.subheader('Lote em ordem de data')
st.caption('O arquivo será preenchido com a escola, endereço e data de coleta. Informe protocolo e demais datas/horas somente se constarem nos registros. O protocolo sem confirmação sai como PENDENTE; as demais datas e horas faltantes saem com traço, nunca com dados do exemplo.')
rows=[]
for i,(k,d) in enumerate(sorted(fila,key=lambda a:a[1]),1):
    s=schools[k]; key=f'{k}:{d}'; missing=[nomes[c] for c in campos if not s[c].strip()]
    with st.expander(f'{i:02d} · {d:%d/%m/%Y} · {s["cliente"]}',expanded=True):
        st.text(formatar(s))
        if missing: st.warning('Endereço incompleto: '+', '.join(missing)+'. Complete acima antes da exportação.')
        if st.button('Remover da fila',key='rm:'+key):
            fila.remove((k,d)); st.session_state.pop('saida',None); st.rerun()
        v={f:s[f].strip() for f in campos}
        v.update(cliente=s['cliente'],amostra=s['amostra'],coleta_dia=d.strftime('%d/%m/%Y'))
        with st.popover('Adicionar dados já registrados'):
            n=st.text_input('Protocolo do HSL (8 dígitos)',key=key+':n').strip()
            if n and not (len(n)==8 and n.isascii() and n.isdigit()): missing.append('protocolo inválido')
            v['numero']=n or 'PENDENTE'
            for f,title in [('coleta_hora','Hora da coleta'),('entrada_hora','Hora de início')]:
                t=st.time_input(title,value=None,key=key+f); v[f]=t.strftime('%H:%M') if t is not None else '—'
            for f,title in [('entrada_dia','Data de início'),('emissao','Data de emissão')]+[(f'analise_{j}',f'Data da análise {j}') for j in range(1,6)]:
                t=st.date_input(title,value=None,key=key+f,format='DD/MM/YYYY'); v[f]=t.strftime('%d/%m/%y' if f.startswith('analise_') else '%d/%m/%Y') if t is not None else '—'
        rows.append((i,k,d,v,missing))
if not rows: st.info('Adicione escolas à fila para gerar os PPTX.')
assinatura=repr(rows)
if st.button('Gerar lote PPTX',type='primary',disabled=not rows):
    st.session_state.pop('saida',None)
    ready=[r for r in rows if not r[-1]]
    if len(ready)!=len(rows): st.warning('Itens com pendências no cadastro ou protocolo inválido não foram exportados.')
    if ready:
        try:
            buf=BytesIO()
            with ZipFile(buf,'w',ZIP_DEFLATED) as z:
                for i,k,d,values,_ in ready:
                    draft=any(v in ('PENDENTE','—') for v in values.values())
                    name=f'{i:02d}_{d.isoformat()}_{k}'+('_para_conferencia' if draft else '')+'.pptx'
                    z.writestr(name,render_template(TEMPLATE,values,HASH))
            st.session_state['saida']=(assinatura,buf.getvalue(),len(ready))
        except Exception as e: st.error(f'Não foi possível gerar os PPTX: {e}')
saida=st.session_state.get('saida')
if saida and saida[0]==assinatura: st.download_button(f'Baixar ZIP ({saida[2]} PPTX)',saida[1],'laudos_30995.zip','application/zip')
st.caption('Os resultados fixos do modelo não mudam. Antes de usar o arquivo como laudo, confira se correspondem à amostra e valide com o emissor.')
