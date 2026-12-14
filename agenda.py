from datetime import date, datetime, time, timedelta

FERIADOS_2026={date.fromisoformat('2026-'+d) for d in '01-01 04-03 04-13 04-21 05-01 06-04 09-07 09-08 10-12 11-02 11-15 11-20 12-25'.split()}
JORNADA=((time(8),time(12)),(time(13),time(17)))

def janelas(d,fechamentos):
    if d.year!=2026: raise ValueError(f'Calendário não cadastrado para {d.year}.')
    if d.weekday()<5 and d not in fechamentos:
        for ini,fim in JORNADA: yield datetime.combine(d,ini),datetime.combine(d,fim)

def somar_util(inicio,minutos,fechamentos):
    d=inicio.date()
    for _ in range(45):
        for a,b in janelas(d,fechamentos):
            a=max(a,inicio)
            if a>=b: continue
            n=int((b-a).total_seconds()/60)
            if minutos<=n: return a+timedelta(minutes=minutos)
            minutos-=n
        d+=timedelta(days=1)
    raise ValueError('Sem janela no calendário cadastrado.')

def planejar(d,rota,fechamentos,nao_antes=None,folga=10,turnos_escolares=None):
    if not 1<=rota<=360: raise ValueError('Duração de rota fora do intervalo de 1 a 360 min.')
    turnos=list(janelas(d,fechamentos))
    if not turnos: raise ValueError('O HSL está fechado nessa data. A data informada não foi alterada.')
    primeiro=max(datetime.combine(d,time(8)),nao_antes or datetime.min)
    for minuto in range(8*60,17*60,10):
        coleta=datetime.combine(d,time(minuto//60,minuto%60))
        if coleta<primeiro or not any(a<=coleta<b for a,b in turnos): continue
        if turnos_escolares is not None and not any(a<=coleta.time()<b for a,b in turnos_escolares): continue
        chegada=coleta+timedelta(minutes=rota+folga)
        entrada=next((max(a,chegada) for a,b in turnos if chegada<b),None)
        if entrada is None or entrada-coleta>timedelta(hours=6): continue
        inicio=somar_util(entrada,1440,fechamentos)
        limite=somar_util(entrada,2880,fechamentos)
        proximo=inicio.date()+timedelta(days=1)
        while not list(janelas(proximo,fechamentos)): proximo+=timedelta(days=1)
        return dict(coleta=coleta,entrada=entrada,fim_inicio=inicio,fim_limite=limite,emissao_prevista=inicio.date(),emissao_alternativa=proximo)
    raise ValueError('Não há janela para esta coleta no dia, dado o tempo de rota ou as coletas anteriores.')

def endereco(r):
    numero=f" (Nº {r['numero_end']})" if r['numero_end'] else ''
    bairro=f", - {r['bairro']}" if r['bairro'] else ''
    cep=f" - CEP: {r['cep']}" if r['cep'] else ''
    return f"{r['logradouro']}{numero}{bairro}  -  {r['cidade']} - ES{cep}"
