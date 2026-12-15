from datetime import date
from pathlib import Path
import pandas as pd
import streamlit as st
import os
from agenda import FERIADOS_2026
from contador import ler, editar, reservar_e_gerar, reservar_por_data
from integracao import simular, previsto, pacote, pacote_pdf
from motor import ErroDeEncaixe
from io import BytesIO
from zipfile import ZipFile
from rotas import LAB, origem, mapa, carregar_rotas, salvar_rotas, consultar, detalhe
from expediente import carregar_expedientes, EXPEDIENTE_PADRAO
from carga_operacional import aplicar_csv, modelo_csv
from cadastro import campos, formatar, carregar, salvar

ROOT=Path(__file__).resolve().parent
TEMPLATE=(ROOT/'modelo.pptx').read_bytes()

st.set_page_config(page_title='Laudos em lote',page_icon='💧',layout='wide')
st.title('Laudos em lote')
st.caption('Selecione as escolas e a data da execução. Os trajetos estão integrados. HSL: seg–sex, 08h–12h e 13h–17h.')
schools=pd.read_csv(ROOT/'escolas.csv',dtype=str,keep_default_na=False).set_index('id').to_dict('index')
try:
    rotas=carregar_rotas()
    expedientes=dict.fromkeys(schools,EXPEDIENTE_PADRAO) | carregar_expedientes()
    for k,v in carregar().items():
        if k in schools: schools[k].update(v)
except Exception:
    st.error('Não foi possível abrir o cadastro de endereços. Confira a conexão configurada.'); st.stop()
ids=sorted(schools,key=lambda k:schools[k]['cliente'].casefold())
label=lambda k:f"{schools[k]['cliente']} · {schools[k]['cidade']} · {k}"
fila=st.session_state.setdefault('fila',[])
try:
    ultimo,teto=ler()
except Exception:
    st.error('Banco do contador indisponível. Nenhum número alternativo será usado.'); st.stop()
st.metric('Base mínima da próxima referência',f'{max(ultimo,teto)+1:08d}' if max(ultimo,teto)<99999999 else 'Limite atingido')
with st.expander('Configurações do lote e do laboratório'):
    st.caption('A base é uma referência interna, não um protocolo do HSL. O app não reutiliza referências já gravadas.')
    if not os.getenv('DATABASE_URL'): st.caption('SQLite local. No Streamlit Cloud, configure PostgreSQL para persistência entre reinícios.')
    with st.form('contagem'):
        novo=st.number_input('Número-base interno (primeiro desejado)',1,99999999,min(99999999,max(ultimo,teto)+1),step=1)
        if st.form_submit_button('Salvar número'):
            try:
                if novo<=teto: raise ValueError('A base precisa ser superior ao último número já reservado.')
                editar(int(novo)-1); st.session_state.pop('saida',None); st.rerun()
            except ValueError as e: st.error(str(e))
            except Exception: st.error('Não foi possível salvar o número.')
    extra=st.text_area('Fechamentos adicionais do HSL (AAAA-MM-DD, um por linha)')
    st.caption('Estudo de volume: 00030057 → 00030995 = avanço de 938 em 48 dias corridos (19,54 números/dia). Na prévia, essa média estima o avanço entre datas. No mesmo dia, a sequência avança de um em um. A estimativa não é um protocolo do HSL.')
try: fechados=FERIADOS_2026|{date.fromisoformat(x.strip()) for x in extra.splitlines() if x.strip()}
except ValueError: st.error('Use AAAA-MM-DD nos fechamentos adicionais.'); st.stop()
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

with st.expander('Cadastro operacional — atualização em lote'):
    st.caption('Configuração administrativa, feita uma vez. A operação diária não pede minutos nem expediente.')
    st.write(f'{len(set(expedientes)&set(schools))} de {len(schools)} escolas com janela de coleta cadastrada.')
    st.download_button('Baixar tabela das escolas para cadastro operacional',modelo_csv(schools,rotas,expedientes),'cadastro_operacional.csv','text/csv')
    arq=st.file_uploader('Importar tempos e janelas confirmados de uma vez',type=['csv'])
    if arq and st.button('Validar e salvar cadastro operacional'):
        try:
            qtd=aplicar_csv(arq.getvalue(),schools)
            st.session_state['cad_operacional_ok']=qtd; st.rerun()
        except (ValueError, UnicodeError) as e: st.error(str(e))
        except Exception: st.error('Falha ao gravar cadastro operacional.')
    if 'cad_operacional_ok' in st.session_state: st.success(f"{st.session_state.pop('cad_operacional_ok')} escola(s) atualizada(s).")

with st.expander('Tempos de deslocamento • sem API'):
    st.caption('Destino cadastrado: '+LAB)
    st.download_button('Baixar relação completa de tempos e fontes',(ROOT/'rotas_escolas.csv').read_bytes(),'rotas_escolas.csv','text/csv')
    st.write(f"{sum((origem(s),LAB) in rotas and (LAB,origem(s)) in rotas for s in schools.values())} de {len(schools)} escolas com os dois sentidos cadastrados.")
    rk=st.selectbox('Escola para consultar ou cadastrar tempo',[None]+ids,format_func=lambda k:label(k) if k else 'Selecione a escola',key='rota_escola')
    if rk:
        endereco_rota=origem(schools[rk])
        st.link_button('Ver escola → HSL no mapa',mapa(endereco_rota,LAB))
        st.link_button('Ver HSL → escola no mapa',mapa(LAB,endereco_rota))
        with st.form('rota:'+rk):
            ida=st.number_input('Escola → HSL (minutos)',1,360,value=rotas.get((endereco_rota,LAB),(None,None))[0],step=1)
            volta=st.number_input('HSL → escola (minutos)',1,360,value=rotas.get((LAB,endereco_rota),(None,None))[0],step=1)
            if st.form_submit_button('Salvar tempos para os próximos lotes'):
                if ida is None or volta is None: st.error('Preencha os dois tempos consultados.')
                else:
                    try: salvar_rotas(endereco_rota,int(ida),int(volta)); st.rerun()
                    except Exception: st.error('Não foi possível salvar a rota.')

st.subheader('Lote em ordem de data')
modo=st.radio('Preenchimento',['Simular horários no PPTX','Usar registros reais'],horizontal=True)
fingerprint=repr((sorted(fila,key=lambda r:r[1]),[(k,schools[k]) for k,_ in fila],sorted(fechados),sorted(rotas.items()),expedientes))
if modo.startswith('Simular'):
    st.caption('Saída: PPTX 30995 e PDF sem scanner. Na simulação, o cabeçalho mostra uma referência estimada de oito dígitos. Os horários e números não são registros do HSL.')
    st.caption('Os minutos estimados aparecem no lote. Sem uma janela específica da escola, a simulação usa o expediente do HSL; não confirma o funcionamento real da escola.')
    recalcular=st.button('Recalcular horários',disabled=not fila)
    if fila and (recalcular or st.session_state.get('simulacao',(None,))[0]!=fingerprint):
        st.session_state.pop('saida',None)
        with st.spinner('Calculando rotas e janelas do laboratório…'):
            st.session_state['simulacao']=(fingerprint,simular(fila,schools,fechados,lambda a,b:consultar(rotas,a,b),expedientes))
    sim=st.session_state.get('simulacao',(None,{})); calculos=sim[1] if sim[0]==fingerprint else {}
else: calculos={}
protocolo_vistos=set()
st.caption('O arquivo será preenchido com a escola, endereço e data de coleta. Informe protocolo e demais datas/horas somente se constarem nos registros. O protocolo sem confirmação sai como PENDENTE; as demais datas e horas faltantes saem com traço, nunca com dados do exemplo.')
rows=[]
for i,(k,d) in enumerate(sorted(fila,key=lambda a:a[1]),1):
    s=schools[k]; key=f'{k}:{d}'; missing=[nomes[c] for c in campos if not s[c].strip()]
    with st.expander(f'{i:02d} · {d:%d/%m/%Y} · {s["cliente"]}',expanded=True):
        st.text(formatar(s))
        dur=rotas.get((origem(s),LAB))
        st.caption(f'Escola → HSL: {dur[0]} min estimados. {detalhe(k,origem(s),dur)}' if dur else 'Sem estimativa para o endereço atual.')
        if missing: st.warning('Endereço incompleto: '+', '.join(missing)+'. Complete acima antes da exportação.')
        if st.button('Remover da fila',key='rm:'+key):
            fila.remove((k,d)); st.session_state.pop('saida',None); st.rerun()
        v={f:s[f].strip() for f in campos}
        v.update(cliente=s['cliente'],amostra=s['amostra'],coleta_dia=d.strftime('%d/%m/%Y'))
        if modo.startswith('Simular'):
            p=calculos.get((k,d),{})
            if 'fim' not in p:
                erro=p.get('erro','Calcule a rota e os horários primeiro.')
                st.warning(erro); missing.append(erro)
            else:
                v=previsto(v,p)
                st.write(f"Rota: {p['minutos']} min estimados | Coleta {p['coleta']:%H:%M} → entrada {p['entrada']:%H:%M} | Término {p['fim']:%d/%m/%Y %H:%M} | Emissão {p['emissao']:%d/%m/%Y}")
        else:
            n=st.text_input('Protocolo do HSL (8 dígitos)',key=key+':n').strip()
            if n and (not (len(n)==8 and n.isascii() and n.isdigit()) or n in protocolo_vistos):
                missing.append('protocolo inválido ou repetido'); st.warning('Protocolo inválido ou repetido no lote.')
            if n: protocolo_vistos.add(n)
            v['numero']=n or 'PENDENTE'
            for f,title in [('coleta_hora','Hora da coleta'),('entrada_hora','Hora de início')]:
                t=st.time_input(title,value=None,key=key+f); v[f]=t.strftime('%H:%M') if t is not None else '—'
            for f,title in [('entrada_dia','Data de início'),('emissao','Data de emissão')]+[(f'analise_{j}',f'Data da análise {j}') for j in range(1,6)]:
                t=st.date_input(title,value=None,key=key+f,format='DD/MM/YYYY'); v[f]=t.strftime('%d/%m/%y' if f.startswith('analise_') else '%d/%m/%Y') if t is not None else '—'
        rows.append((i,k,d,v,missing))
if not rows: st.info('Adicione escolas à fila para gerar os PPTX.')
assinatura=repr((modo,rows))
if st.button('Gerar lote PPTX',type='primary',disabled=not rows or st.session_state.get('saida',(None,))[0]==assinatura):
    st.session_state.pop('saida',None)
    st.session_state.pop('saida_pdf',None)
    ready=[r for r in rows if not r[-1]]
    if len(ready)!=len(rows): st.warning('Os itens com pendências não foram exportados nem numerados.')
    if ready:
        try:
            itens=[(k,d,values,True) for _,k,d,values,_ in ready]
            if modo.startswith('Simular'):
                _,zip_bytes=reservar_por_data([d for _,d,_,_ in itens],lambda refs:pacote(TEMPLATE,itens,refs))
            else:
                _,zip_bytes=reservar_e_gerar(len(itens),lambda b:pacote(TEMPLATE,itens,b))
            st.session_state['saida']=(assinatura,zip_bytes,len(itens)); st.rerun()
        except (ErroDeEncaixe,ValueError) as e: st.error(str(e))
        except Exception: st.error('Não foi possível gerar o lote. Verifique o banco e o modelo antes de repetir.')
saida=st.session_state.get('saida')
if saida and saida[0]==assinatura:
    st.download_button(f'Baixar ZIP ({saida[2]} PPTX)',saida[1],'laudos_30995_pptx.zip','application/zip')
    st.caption('O PDF automático usa LibreOffice. Para gerar o PDF com o mesmo mecanismo do modelo, exporte o PPTX pelo PowerPoint.')
    pdf_cache=st.session_state.get('saida_pdf',(None,None))
    if pdf_cache[0] is not saida[1] and st.button('Preparar PDFs do lote'):
        try:
            with st.spinner('Convertendo os mesmos PPTX para PDF…'):
                pdf_cache=(saida[1],pacote_pdf(saida[1]))
                st.session_state['saida_pdf']=pdf_cache
        except (RuntimeError,OSError,ValueError) as e:
            st.error(f'Não foi possível preparar os PDFs: {e} O ZIP de PPTX continua disponível.')
    if pdf_cache[0] is saida[1]:
        nome_zip='laudos_30995_previa_pdf.zip' if modo.startswith('Simular') else 'laudos_30995_revisao_pdf.zip'
        st.download_button(f'Baixar ZIP ({saida[2]} PDF)',pdf_cache[1],nome_zip,'application/zip')
        with ZipFile(BytesIO(pdf_cache[1])) as z:
            nome=st.selectbox('PDF individual',z.namelist(),key='pdf_individual')
            st.download_button(f'Baixar {nome}',z.read(nome),nome,'application/pdf')
st.caption('Os resultados fixos do modelo não mudam. Antes de usar o arquivo como laudo, confira se correspondem à amostra e valide com o emissor.')
