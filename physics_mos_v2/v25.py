"""Physics-only operational research layer; no local empirical calibration.
Surface pressure is at the model-returned elevation, not airport QFE/QNH.
Time series from continuous IFS has no verified init time.
"""
from datetime import datetime, timezone, timedelta
import math
from .physics import finite, humidity, lcl_m, pressure, runway, KT

FIELDS = {
    'temperature_2m': ('°C', -80,60), 'dew_point_2m': ('°C',-80,60),
    'visibility': ('m',0,200000), 'cloud_cover_low': ('%',0,100),
    'surface_pressure': ('hPa',300,1100), 'wind_speed_10m': ('kn',0,250),
    'wind_direction_10m': ('°',0,360), 'wind_gusts_10m': ('kn',0,250),
}
RUNWAYS_VVTX = (128.79,308.80)  # AIP 2026-03-19, true headings
UTC = timezone.utc

def utc_hour(s):
    if not isinstance(s,str): raise ValueError('Thiếu giờ UTC')
    dt = datetime.strptime(s,'%Y-%m-%dT%H:%M').replace(tzinfo=UTC)
    if dt.strftime('%Y-%m-%dT%H:%M') != s or dt.minute != 0: raise ValueError('Giờ không hợp lệ')
    return dt

def parse_ifs(payload, airport):
    if not isinstance(payload,dict) or payload.get('utc_offset_seconds') != 0: raise ValueError('Nguồn không phải UTC')
    h, u = payload.get('hourly'), payload.get('hourly_units')
    if not isinstance(h,dict) or not isinstance(u,dict) or not isinstance(h.get('time'),list) or not 1 <= len(h['time']) <= 400:
        raise ValueError('Thiếu chuỗi thời gian hoặc đơn vị')
    ts = [utc_hour(t) for t in h['time']]
    if any(b-a != timedelta(hours=1) for a,b in zip(ts,ts[1:])): raise ValueError('Chuỗi không liên tục theo giờ')
    faults = {}
    for k,(unit,_,_) in FIELDS.items():
        if u.get(k)!=unit or not isinstance(h.get(k),list) or len(h[k])!=len(ts):
            faults[k]='missing_or_inconsistent_series'
    def get(k,i):
        if isinstance(faults.get(k),str): return None
        v=h[k][i]; _,lo,hi=FIELDS[k]
        if finite(v) and lo<=v<=hi: return v
        faults[k]=faults.get(k,0)+1; return None
    rows=[]
    for i,t in enumerate(ts):
        row={k:get(k,i) for k in FIELDS}
        T,Td,P,W,D,G=(row[k] for k in ('temperature_2m','dew_point_2m','surface_pressure','wind_speed_10m','wind_direction_10m','wind_gusts_10m'))
        if finite(T,Td) and Td>T:
            faults['dewpoint_above_temperature']=faults.get('dewpoint_above_temperature',0)+1
            Td=row['dew_point_2m']=None
        if finite(W,G) and G<W:
            faults['gust_below_mean']=faults.get('gust_below_mean',0)+1
            G=row['wind_gusts_10m']=None
        row.update(valid_utc=t.isoformat(),rh_pct=None,lcl_ft_agl=None,density_kg_m3=None,density_altitude_ft=None,
                   gust_factor=G/W if finite(G,W) and W>0 else None)
        if finite(T,Td) and -45<=Td<=T<=60:
            row['rh_pct']=humidity(T,Td);row['lcl_ft_agl']=lcl_m(T,Td)/.3048
            if finite(P):
                try:
                    p=pressure(P,T,Td)
                    row['density_kg_m3']=p['density_kg_m3']
                    if -1000/.3048<=p['density_altitude_ft']<=11000/.3048:
                        row['density_altitude_ft']=p['density_altitude_ft']
                except ValueError: pass
        if airport=='VVTX' and finite(W) and (W==0 or finite(D)):
            for i_rw,hdg in enumerate(RUNWAYS_VVTX,1):
                x=runway(W/KT,D,hdg)
                row[f'rwy{i_rw}_headwind_kt']=x['headwind_kt']
                row[f'rwy{i_rw}_tailwind_kt']=x['tailwind_kt']
                row[f'rwy{i_rw}_crosswind_kt']=abs(x['crosswind_from_right_kt'])
                row[f'rwy{i_rw}_gust_cross_kt']=abs(runway(G/KT,D,hdg)['crosswind_from_right_kt']) if finite(G) and (G==0 or finite(D)) else None
        rows.append(row)
    return {'rows':rows,'qc':faults,'grid_elevation_m':payload.get('elevation') if finite(payload.get('elevation')) else None,
            'grid_lat':payload.get('latitude'),'grid_lon':payload.get('longitude'),'mode':'PHYSICS_ONLY','mos_status':'NOT_TRAINED'}

