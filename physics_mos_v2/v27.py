"""Hourly VVTX physical guidance. Conditional parcel model, no MOS or observation calibration."""
from datetime import datetime,timedelta
from math import exp,log,cos,radians
from .physics import finite,es_hpa,q_kgkg,G,RD,RV,KT,FT,fog_beta,mor_m
from .v25 import utc_hour
from .v26 import cloud_diagnostic,terrain_diagnostic
CP=1004.0
LV=2.5e6
EXTRA_FIELDS={'shortwave_radiation':('W/m²',0,1500),'precipitation':('mm',0,1000),
 'weather_code':('wmo code',0,99),'boundary_layer_height':('m',0,10000),
 'wind_speed_100m':('kn',0,250),'wind_direction_100m':('°',0,360)}
UP_FIELDS={'temperature_2m':('°C',-45,60),'dew_point_2m':('°C',-45,60),
 'surface_pressure':('hPa',300,1100),'wind_speed_10m':('kn',0,250),'wind_direction_10m':('°',0,360)}
def hourly_fields(j,fields):
    if j.get('utc_offset_seconds')!=0:raise ValueError('non UTC')
    h=j.get('hourly',{});u=j.get('hourly_units',{})
    ts=[utc_hour(x) for x in h.get('time',[])]
    if not ts or len(ts)>400 or any((b-a).total_seconds()!=3600 for a,b in zip(ts,ts[1:])):raise ValueError('bad hourly times')
    def val(k,i):
        unit,lo,hi=fields[k];a=h.get(k)
        if u.get(k)!=unit or not isinstance(a,list) or len(a)!=len(ts):return None
        x=a[i];return x if finite(x) and lo<=x<=hi else None
    return {t.isoformat():{k:val(k,i) for k in fields} for i,t in enumerate(ts)}
def merge_extras(rows,payload):
    extra=hourly_fields(payload,EXTRA_FIELDS)
    return [{**r,**extra.get(r['valid_utc'],{})} for r in rows]
def circular_distance(a,b):return abs((a-b+180)%360-180)
def upstream_points(dem):
    return sorted([p for p in dem['points'] if p['km']==15 and p['bearing']%45==0],key=lambda p:p['bearing'])
def upstream_rows(data,points):
    if not isinstance(data,list) or len(data)!=len(points):raise ValueError('upstream count')
    out={}
    for i,(j,p) in enumerate(zip(data,points)):
        if 'location_id' in j and j['location_id']!=i:raise ValueError('upstream ID mismatch')
        z=j.get('elevation')
        if not finite(z,j.get('latitude'),j.get('longitude')) or abs(j['latitude']-p['lat'])>.2 or abs(j['longitude']-p['lon'])>.2:continue
        out[p['bearing']]={'elev_m':z,'dem_m':p['elevation_m'],'km':p['km'],'rows':hourly_fields(j,UP_FIELDS)}
    return out
def saturation_adjustment(temp_c,dew_c,p_hpa,dz_m):
    """Hydrostatic small vertical displacement, dry Poisson temperature, isobaric saturation adjustment.
    Conserves q_total and cp*T+Lv*qv at final pressure; no entrainment, fallout, ice or surface fluxes.
    Initial liquid zero. q in kg/kg, LWC kg/m3. Below freezing not treated.
    """
    if not finite(temp_c,dew_c,p_hpa,dz_m) or not -45<=dew_c<=temp_c<=60 or not 300<=p_hpa<=1100 or abs(dz_m)>1500:return None
    if temp_c<0:return None
    e=es_hpa(dew_c);q=q_kgkg(e,p_hpa)
    tv=(temp_c+273.15)*(1+(.608)*q)
    p1=p_hpa*exp(-G*dz_m/(RD*tv))
    tdry=(temp_c+273.15)*(p1/p_hpa)**(RD/CP)-273.15
    if not 0<=tdry<=60 or p1<300 or p1>1100:return None
    def sat(t):return q_kgkg(es_hpa(t),p1)
    if q<=sat(tdry):t=tdry;ql=0.;qv=q
    else:
        lo,hi=tdry,min(60,tdry+LV*q/CP)
        if CP*(hi-tdry)+LV*(sat(hi)-q)<0:return None
        for _ in range(55):
            mid=(lo+hi)/2
            if CP*(mid-tdry)+LV*(sat(mid)-q)>0:hi=mid
            else:lo=mid
        t=(lo+hi)/2;qv=sat(t);ql=max(0,q-qv)
    rho=p1*100/(RD*(t+273.15)*(1+.608*qv-ql))
    return {'temperature_c':t,'pressure_hpa':p1,'q_total':q,'q_vapor':qv,'q_liquid':ql,'lwc_gm3':rho*ql*1000,
            'rh_pct':100*min(1,(qv*p1/(.622+.378*qv))/es_hpa(t))}
def parcel_scenario(row,upwind,r_um=10,site_z=19):
    """Same-valid-time idealized inflow displacement, not an air trajectory / local forecast."""
    w,d=row.get('wind_speed_10m'),row.get('wind_direction_10m')
    if not finite(w,d,r_um) or w<=0 or r_um<=0 or not upwind:return {'status':'NO_UPWIND'}
    bearing=min(range(0,360,45),key=lambda b:circular_distance(b,d))
    src=upwind.get(bearing)
    if not src:return {'status':'NO_SECTOR'}
    x=src['rows'].get(row['valid_utc'])
    if not x:return {'status':'NO_MATCHED_HOUR'}
    # Source must be flowing broadly toward the airport; angular tolerance = one sector.
    if not finite(x.get('wind_direction_10m'),x.get('wind_speed_10m')) or x['wind_speed_10m']<=0 or circular_distance(x['wind_direction_10m'],bearing)>45:
        return {'status':'DIRECTION_MISMATCH','bearing':bearing}
    if not finite(site_z):return {"status":"NO_SITE_ELEVATION"}
    dz=site_z-src['elev_m']
    a=saturation_adjustment(x.get('temperature_2m'),x.get('dew_point_2m'),x.get('surface_pressure'),dz)
    if a is None:return {'status':'INVALID_PARCEL','bearing':bearing}
    lwc=a['lwc_gm3'];mor=mor_m(fog_beta(lwc/1000,r_um*1e-6))
    raw=row.get('visibility')
    # Alternative estimates, no additive extinction: no automatic correction of operational VIS.
    envelope=min(raw,mor) if finite(raw) and raw>=0 and mor is not None else None
    return {'status':'CONDENSATE' if mor is not None else 'NO_CONDENSATE','bearing':bearing,'dz_m':dz,'source_elev_m':src['elev_m'],
            'source_dem_m':src['dem_m'],'parcel_rh_pct':a['rh_pct'],'lwc_gm3':lwc,'mor_m':mor,'vis_lower_scenario_m':envelope}
def fog_guidance(r,previous,parcel):
    """Transparent research flags; no probability. All thresholds explicitly interpretive."""
    vis=r.get('visibility');rh=r.get('rh_pct');w=r.get('wind_speed_10m');rad=r.get('shortwave_radiation')
    rain=r.get('precipitation');code=r.get('weather_code');t=r.get('temperature_2m')
    delta=None
    if previous and finite(t,previous.get('temperature_2m')) and (datetime.fromisoformat(r['valid_utc'])-datetime.fromisoformat(previous['valid_utc'])).total_seconds()==3600:
        delta=t-previous['temperature_2m']
    moist=finite(rh) and rh>=95
    model_fog=code in (45,48)
    low=finite(vis) and vis<1000
    dry_hour=finite(rain) and rain==0
    rad_support=moist and dry_hour and finite(rad,w,delta) and rad==0 and w<=8 and delta<0
    adv_support=parcel.get('status')=='CONDENSATE'
    if model_fog:status='IFS mã sương mù'
    elif low and moist and dry_hour:status='VIS thấp + gần bão hòa'
    elif low and finite(rain) and rain>0:status='VIS thấp + mưa'
    elif low:status='VIS thấp, nguyên nhân chưa rõ'
    elif rad_support:status='Hỗ trợ sương mù bức xạ'
    elif adv_support:status='Kịch bản ngưng kết địa hình'
    elif moist:status='Gần bão hòa'
    elif not finite(vis,rh):status='Thiếu VIS/RH'
    else:status='Chưa thấy tín hiệu đã xét'
    return {'fog_status':status,'radiation_support':rad_support,'terrain_condensation':adv_support,'cooling_c_h':delta}
def hourly_guidance(rows,profiles,grid_z,dem,upwind,r_um=10):
    out=[];prev=None
    for r in rows:
        p=profiles.get(r['valid_utc'],[])
        site_z=dem['arp']['elevation_m']
        c=cloud_diagnostic(p,site_z,grid_z);geo=terrain_diagnostic(dem,r.get('wind_direction_10m'),r.get('wind_speed_10m'),p,grid_z) if dem['points'] else None
        q=parcel_scenario(r,upwind,r_um,site_z)
        lower,upper=c['lower_ft'],c['upper_ft']
        if c['status']!='MODEL_LAYER_CANDIDATE':low_cloud='Chưa xác định'
        elif finite(upper) and upper<=1000:low_cloud='Mẫu mây ≤1000 ft'
        elif finite(lower) and lower>=1000:low_cloud='Mẫu lớp đầu ≥1000 ft'
        else:low_cloud='Không phân giải ngưỡng 1000 ft'
        out.append({'valid_utc':r['valid_utc'],'vis_ifs_m':r.get('visibility'),'vis_terrain_scenario_m':q.get('vis_lower_scenario_m'),
          'parcel_mor_m':q.get('mor_m'),'parcel_lwc_gm3':q.get('lwc_gm3'),'parcel_status':q['status'],
          'upwind_bearing_deg':q.get('bearing'),'parcel_dz_m':q.get('dz_m'),'parcel_rh_pct':q.get('parcel_rh_pct'),
          'cloud_candidate_lower_ft':lower,'cloud_candidate_upper_ft':upper,'cloud_status':c['status'],'low_cloud_screen':low_cloud,
          'lcl_ft_agl':r.get('lcl_ft_agl'),'rh_pct':r.get('rh_pct'),'wind_kt':r.get('wind_speed_10m'),
          'precip_mm':r.get('precipitation'),'shortwave_wm2':r.get('shortwave_radiation'),
          'pbl_m':r.get('boundary_layer_height'),'weather_code':r.get('weather_code'),
          'terrain_w_ms':geo.get('kinematic_w_ms') if geo else None,'fr_radial':geo.get('fr_radial') if geo else None,
          **fog_guidance(r,prev,q)})
        prev=r
    return out
