import json, math, os
from urllib.parse import urlencode
from urllib.request import Request, urlopen

LAB='Rua Doutor Américo de Oliveira, 120, loja 02, Consolação, Vitória, ES, CEP 29045-560, Brasil'

def origem(row):
    parts=[row.get(k,'') for k in ('logradouro','numero_end','bairro','cidade')]
    return ', '.join([str(p).strip() for p in parts if str(p).strip()]+['ES',row.get('cep',''),'Brasil']).replace(', ,',',')

def maps_link(address):
    return 'https://www.google.com/maps/dir/?'+urlencode(dict(api=1,origin=address,destination=LAB,travelmode='driving'))

def estimate(address):
    key=os.environ.get('GOOGLE_ROUTES_API_KEY','')
    if not key: raise ValueError('Configure GOOGLE_ROUTES_API_KEY no servidor ou consulte a rota no mapa e informe os minutos manualmente.')
    payload=dict(origin={'address':address},destination={'address':LAB},travelMode='DRIVE',routingPreference='TRAFFIC_UNAWARE',regionCode='BR')
    req=Request('https://routes.googleapis.com/directions/v2:computeRoutes',data=json.dumps(payload).encode(),headers={'Content-Type':'application/json','X-Goog-Api-Key':key,'X-Goog-FieldMask':'routes.duration,routes.distanceMeters,geocodingResults.origin.partialMatch,geocodingResults.destination.partialMatch'})
    try:
        with urlopen(req,timeout=12) as res: obj=json.load(res)
        geo=obj.get('geocodingResults',{})
        if any(geo.get(k,{}).get('partialMatch') for k in ('origin','destination')): raise ValueError('Correspondência parcial de endereço')
        route=obj['routes'][0]
        return math.ceil(float(route['duration'].removesuffix('s'))/60),route['distanceMeters']/1000
    except Exception:
        raise ValueError('A estimativa automática não foi obtida com segurança. Confira os pontos no mapa e informe os minutos.') from None
