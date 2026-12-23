"""Read-only HTTPS sources; no database writes or private raw data exposure."""
import base64, json, zlib, urllib.request, urllib.parse, urllib.error
from datetime import datetime, timezone, timedelta
from physics_mos_v2.v25 import FIELDS
from physics_mos_v2.physics import finite,humidity
from urllib.parse import urlsplit
MAX_RESPONSE=8_000_000
def get_json(url, params, headers=None):
    req=urllib.request.Request(url+'?'+urllib.parse.urlencode(params),headers={'Accept':'application/json',**(headers or {})})
    with urllib.request.urlopen(req,timeout=18) as r:
        b=r.read(MAX_RESPONSE+1)
        if len(b)>MAX_RESPONSE: raise ValueError('Nguồn quá lớn')
        return json.loads(b)
def fetch_ifs(lat,lon):
    from physics_mos_v2.v27 import EXTRA_FIELDS
    from physics_mos_v2.v28 import NEW_FIELDS
    return get_json('https://api.open-meteo.com/v1/forecast',dict(latitude=lat,longitude=lon,models='ecmwf_ifs',hourly=','.join([*FIELDS,*EXTRA_FIELDS,*NEW_FIELDS]),wind_speed_unit='kn',timezone='GMT',forecast_days=4))
def validate_config(url,key):
    url=url.rstrip('/')
    u=urlsplit(url)
    if u.scheme!='https' or not u.hostname or not u.hostname.endswith('.supabase.co') or u.username or u.password or u.port or u.path or u.query or u.fragment: raise ValueError('Project URL không hợp lệ')
    if not isinstance(key,str) or not key.startswith('sb_publishable_'): raise ValueError('Chỉ chấp nhận publishable key hiện đại (không dùng secret/service_role)')
    return url
def fetch_products(url,key,code):
    url=validate_config(url,key)
    data=get_json(url+'/rest/v1/sanbay_runs',{'select':'name,captured,body','name':f'like.site-v1-{code}-*','order':'captured.desc','limit':'1'}, {'apikey':key})
    if not isinstance(data,list) or len(data)!=1 or not data[0]['name'].startswith(f'site-v1-{code}-'): raise ValueError('Không tìm thấy sản phẩm sân bay')
    return data[0]
def decode_product(body):
    if not isinstance(body,str) or len(body)>2_000_000: raise ValueError('Payload không hợp lệ')
    d=zlib.decompressobj(); content=d.decompress(base64.b64decode(body,validate=True),20_000_001)
    if len(content)>20_000_000 or not d.eof or d.unused_data: raise ValueError('Dữ liệu nén quá lớn hoặc không hoàn chỉnh')
    rows=json.loads(content)
    if not isinstance(rows,list) or not 1<=len(rows)<=1000: raise ValueError('Sản phẩm không hợp lệ')
    result=[];seen=set()
    for r in rows:
        t=datetime.fromisoformat(r['forecast_time'])
        if t.tzinfo is None: t=t.replace(tzinfo=timezone(timedelta(hours=7)))
        t=t.astimezone(timezone.utc)
        if t in seen: raise ValueError('Giờ sản phẩm trùng')
        seen.add(t)
        def valid(k,lo,hi):
            v=r.get(k);return v if finite(v) and lo<=v<=hi else None
        unit=r.get('wind_unit');factor={'kmh':1/1.852,'ms':1/0.5144444444444445,'m/s':1/0.5144444444444445,'kn':1,'kt':1}.get(unit)
        result.append({'valid_utc':t.isoformat(),'vis_raw_m':valid('visibility_raw',0,200000),'vis_processed_m':valid('visibility_m',0,200000),
            'temp_c':valid('temperature_2m',-80,60),'td_c':valid('dew_point_2m',-80,60),
            'wind_kt':r['wind_speed_10m']*factor if factor and valid('wind_speed_10m',0,500) is not None else None,
            'source_label':r.get('vis_source') if isinstance(r.get('vis_source'),str) else 'Không rõ'})
    return sorted(result,key=lambda r:r['valid_utc'])

def fetch_profile(lat,lon):
    from physics_mos_v2.v26 import PROFILE_FIELDS
    params=dict(latitude=lat,longitude=lon,models='ecmwf_ifs025',hourly=','.join(PROFILE_FIELDS),wind_speed_unit='kn',timezone='GMT',forecast_days=4)
    try:return get_json('https://api.open-meteo.com/v1/forecast',params)
    except urllib.error.HTTPError as exc:
        if exc.code!=400:raise
        params['hourly']=','.join(k for k in PROFILE_FIELDS if k.endswith(('_1000hPa','_925hPa','_850hPa','_700hPa')))
        return get_json('https://api.open-meteo.com/v1/forecast',params)

def fetch_upwind(dem):
    from physics_mos_v2.v27 import UP_FIELDS,upstream_points,upstream_rows
    points=upstream_points(dem)
    j=get_json('https://api.open-meteo.com/v1/forecast',dict(latitude=','.join(str(p['lat']) for p in points),longitude=','.join(str(p['lon']) for p in points),models='ecmwf_ifs',hourly=','.join(UP_FIELDS),wind_speed_unit='kn',timezone='GMT',forecast_days=4))
    return upstream_rows(j,points)

def fetch_dem(site):
    from physics_mos_v2.v28 import dem_points,make_dem
    points=dem_points(site['lat'],site['lon'])
    j=get_json('https://api.open-meteo.com/v1/elevation',dict(latitude=','.join(str(p['lat']) for p in points),longitude=','.join(str(p['lon']) for p in points)))
    return make_dem(site,points,j.get('elevation'))
def fetch_network(sites):
    # One batch, only minimal fields, distinct airport coordinates; no 22x extended API calls.
    from physics_mos_v2.v27 import hourly_fields
    from physics_mos_v2.v28 import WX
    fields={k:FIELDS[k] for k in ('visibility','wind_speed_10m','wind_direction_10m','wind_gusts_10m','temperature_2m','dew_point_2m','cloud_cover_low')}
    fields.update({'pressure_msl':('hPa',800,1150),'precipitation':('mm',0,1000)})
    fields['weather_code']=('wmo code',0,99)
    j=get_json('https://api.open-meteo.com/v1/forecast',dict(latitude=','.join(str(p['lat']) for p in sites),longitude=','.join(str(p['lon']) for p in sites),models='ecmwf_ifs',hourly=','.join(fields),wind_speed_unit='kn',timezone='GMT',forecast_days=4))
    if not isinstance(j,list) or len(j)!=len(sites):raise ValueError('network count')
    out=[]
    for i,(p,a) in enumerate(zip(sites,j)):
        if ('location_id' in a and a['location_id']!=i) or not finite(a.get('latitude'),a.get('longitude')) or abs(a['latitude']-p['lat'])>.2 or abs(a['longitude']-p['lon'])>.2:continue
        for t,r in hourly_fields(a,fields).items():
            T,Td=r.get('temperature_2m'),r.get('dew_point_2m')
            rh=humidity(T,Td) if finite(T,Td) and -45<=Td<=T<=60 else None
            out.append({'code':p['code'],'valid_utc':t,**r,'rh_pct':rh,'weather_model':WX.get(r['weather_code'],'Thiếu / mã khác')})
    return out

def fetch_context(dem,site):
    from physics_mos_v2.v27 import UP_FIELDS,upstream_points,upstream_rows
    from physics_mos_v2.v28 import regional_points,regional_rows,REGIONAL_FIELDS
    local=upstream_points(dem);regional=regional_points(site['lat'],site['lon']);points=local+regional
    fields={**UP_FIELDS,**REGIONAL_FIELDS}
    j=get_json('https://api.open-meteo.com/v1/forecast',dict(latitude=','.join(str(p['lat']) for p in points),longitude=','.join(str(p['lon']) for p in points),models='ecmwf_ifs',hourly=','.join(fields),wind_speed_unit='kn',timezone='GMT',forecast_days=4))
    if not isinstance(j,list) or len(j)!=len(points) or any('location_id' in a and a['location_id']!=i for i,a in enumerate(j)):raise ValueError('context count/order')
    return upstream_rows(j[:len(local)],local),regional_rows(j[len(local):],regional)

def fetch_network_flow(sites):
    """850-hPa network batch, return only above-ground valid levels; separate IFS025 source."""
    from physics_mos_v2.v27 import hourly_fields
    fields={'wind_speed_850hPa':('kn',0,250),'wind_direction_850hPa':('°',0,360),'geopotential_height_850hPa':('m',-1000,20000)}
    j=get_json('https://api.open-meteo.com/v1/forecast',dict(latitude=','.join(str(p['lat']) for p in sites),longitude=','.join(str(p['lon']) for p in sites),models='ecmwf_ifs025',hourly=','.join(fields),wind_speed_unit='kn',timezone='GMT',forecast_days=4))
    if not isinstance(j,list) or len(j)!=len(sites):raise ValueError('network profile count')
    out=[]
    for i,(p,a) in enumerate(zip(sites,j)):
        if ('location_id' in a and a['location_id']!=i) or not finite(a.get('latitude'),a.get('longitude'),a.get('elevation')) or abs(a['latitude']-p['lat'])>.3 or abs(a['longitude']-p['lon'])>.3:continue
        for t,r in hourly_fields(a,fields).items():
            if finite(r['geopotential_height_850hPa']) and r['geopotential_height_850hPa']>a['elevation']:
                out.append({'code':p['code'],'valid_utc':t,**r})
    return out
