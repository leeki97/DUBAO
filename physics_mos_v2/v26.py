"""VVTX physics diagnostics. No MOS fit, no certified ceiling/RVR.
IFS025 pressure profiles are separate from surface IFS 9 km.
"""
from math import log, sqrt, radians, cos, sin, atan2, degrees
from .physics import finite, es_hpa, humidity, lcl_m, G, RD, RV, FT, KT, fog_beta, mor_m
from .v25 import utc_hour
LEVELS=(1000,975,950,925,900,850,700)
PROFILE_FIELDS={f'{x}_{p}hPa':unit for p in LEVELS for x,unit in (
    ('temperature','°C'),('relative_humidity','%'),('geopotential_height','m'),
    ('cloud_cover','%'),('wind_speed','kn'),('wind_direction','°'))}
CLOUD_FRACTION=62.5 # research threshold comparable to 5/8; not observed okta
def profile_rows(payload):
    if not isinstance(payload,dict) or payload.get('utc_offset_seconds')!=0: raise ValueError('Profile UTC invalid')
    h=payload.get('hourly',{});u=payload.get('hourly_units',{})
    ts=[utc_hour(x) for x in h.get('time',[])]
    if not ts or len(ts)>400 or any((b-a).total_seconds()!=3600 for a,b in zip(ts,ts[1:])): raise ValueError('Profile time invalid')
    def read(k,i,lo,hi):
        v=h.get(k)
        if u.get(k)!=PROFILE_FIELDS[k] or not isinstance(v,list) or len(v)!=len(ts):return None
        x=v[i];return x if finite(x) and lo<=x<=hi else None
    out={}
    for i,t in enumerate(ts):
        out[t.isoformat()]=[{'p':p,'z':read(f'geopotential_height_{p}hPa',i,-1000,20000),
           't':read(f'temperature_{p}hPa',i,-100,60),'rh':read(f'relative_humidity_{p}hPa',i,0,100),
           'cloud':read(f'cloud_cover_{p}hPa',i,0,100),'wind':read(f'wind_speed_{p}hPa',i,0,250),
           'dir':read(f'wind_direction_{p}hPa',i,0,360)} for p in LEVELS]
    return out
def cloud_diagnostic(profile,site_z=19,grid_z=None):
    """First widespread cloud-fraction pressure level; bound is sampling interval only.
    No operational ceiling. Below surface levels excluded using both site and model terrain.
    """
    if not finite(site_z,grid_z):return {'status':'MISSING_GRID_ELEVATION','lower_ft':None,'upper_ft':None}
    surface=max(site_z,grid_z)
    valid=[p for p in profile if finite(p.get('z')) and p['z']>surface]
    if any(a['z']>=b['z'] for a,b in zip(valid,valid[1:])):return {'status':'INVALID_PROFILE','lower_ft':None,'upper_ft':None}
    prev=None
    for p in valid:
        c=p.get('cloud')
        if not finite(c):
            prev=None;continue
        if c>=CLOUD_FRACTION:
            return {'status':'MODEL_LAYER_CANDIDATE','lower_ft':(prev['z']-site_z)*FT if prev else None,
                'upper_ft':(p['z']-site_z)*FT,'pressure_hpa':p['p'],'fraction_pct':c,'rh_pct':p.get('rh')}
        prev=p
    return {'status':'NO_SAMPLED_LAYER' if valid and all(finite(p.get('cloud')) for p in valid) else 'MISSING_PROFILE',
            'lower_ft':None,'upper_ft':None}
def stability(profile,site_z,grid_z):
    if not finite(site_z,grid_z):return None
    p=[x for x in profile if finite(x.get('z'),x.get('t'),x.get('p')) and x['z']>max(site_z,grid_z)]
    if len(p)<2:return None
    a,b=p[:2]
    if b['z']<=a['z'] or a['p']<=b['p']:return None
    th=lambda x:(x['t']+273.15)*(1000/x['p'])**(RD/1004)
    t1,t2=th(a),th(b)
    n2=G*(t2-t1)/((t1+t2)/2*(b['z']-a['z']))
    return {'n2_s2':n2,'n_s1':sqrt(n2) if n2>0 else None,'bottom_m':a['z'],'top_m':b['z']}
def terrain_diagnostic(dem,direction,speed,profile=None,grid_z=None):
    if not finite(speed,direction) or speed<=0 or not 0<=direction<=360:return None
    center=dem['arp']['elevation_m']
    bearing=min([p['bearing'] for p in dem['points'] if finite(p.get('bearing'))],key=lambda b:abs((b-direction+180)%360-180))
    points=sorted([p for p in dem['points'] if p['bearing']==bearing and finite(p.get('elevation_m'),p.get('km')) and p['km']>0],key=lambda p:p['km'])
    if not points:return None
    ridge=max(points,key=lambda p:p['elevation_m'])
    relief=max(0,ridge['elevation_m']-center)
    near=points[0]
    slope=(center-near['elevation_m'])/(near['km']*1000)
    speed_ms=speed/KT
    result={'bearing_deg':bearing,'ridge_msl_m':ridge['elevation_m'],'ridge_distance_km':ridge['km'],'relief_m':relief,
            'inflow_slope':slope,'kinematic_w_ms':speed_ms*slope,'fr_radial':None,'fr_note':'No valid stable layer or barrier'}
    stab=stability(profile or [],center,grid_z)
    if stab:result.update(stab)
    # This uses 10 m radial speed, not measured barrier-normal wind; only a screening proxy.
    if stab and stab['n_s1'] and relief>0 and stab['bottom_m']<=ridge['elevation_m']<=stab['top_m']:
        result['fr_radial']=speed_ms/(stab['n_s1']*relief)
        result['fr_note']='radial screening only, not mountain-wave prediction'
    return result
def extinction_from_visibility(vis_m):
    """MOR-equivalent beta; no claim that model visibility is measured MOR."""
    return -log(.05)/vis_m if finite(vis_m) and vis_m>0 else None
def optical_scenario(vis_m,lwc_gm3,r_um):
    """Separate hypothetical fog-droplet component; no added extinction by default."""
    if not finite(lwc_gm3,r_um) or lwc_gm3<0 or r_um<=0:raise ValueError('Invalid optical inputs')
    beta=fog_beta(lwc_gm3/1000,r_um*1e-6)
    base=extinction_from_visibility(vis_m)
    return {'beta_ifs_m1':base,'beta_droplet_m1':beta,'mor_droplet_m':mor_m(beta),
            'mor_if_independent_m':mor_m(base+beta) if base is not None else None}
