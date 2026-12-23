"""Multi-airport physics guidance. Seasonal context is qualitative, no trained weights."""
from math import radians,sin,cos,asin,atan2,degrees,hypot
from datetime import datetime,timedelta,timezone
from .physics import finite,KT
from .v27 import hourly_guidance,circular_distance,hourly_fields
REGIONS={
 'VVMC':'north','VVYB':'north','VVKP':'north','VVNB':'north','VNHL':'north','VVGL':'north','VVCI':'north',
 'VVTX':'north_central','VVVH':'north_central','VVDH':'north_central',
 'VVDN':'central_coast','VVCA':'central_coast','VVPC':'central_coast','VVTH':'central_coast','VVCR':'central_coast',
 'VVPR':'south_coast','VVPT':'south_coast','VVPL':'highlands','VVBM':'highlands','VVBH':'south','VVTS':'south','VVCT':'south'}
REGION_NAMES={'north':'Bắc Bộ','north_central':'Bắc Trung Bộ','central_coast':'Duyên hải Trung Bộ','south_coast':'Cực Nam Trung Bộ','highlands':'Tây Nguyên','south':'Nam Bộ'}
TERRAIN_NAMES={'valley_basin':'Thung lũng / vùng trũng','delta':'Đồng bằng / đô thị','coastal':'Ven biển','highland':'Cao nguyên'}
WX={0:'Quang mây theo mã IFS',1:'Ít mây',2:'Mây thay đổi',3:'Nhiều mây',45:'Sương mù',48:'Sương mù đóng băng (mã mô hình)',51:'Mưa phùn nhẹ',53:'Mưa phùn vừa',55:'Mưa phùn mạnh',56:'Mưa phùn đóng băng nhẹ',57:'Mưa phùn đóng băng mạnh',61:'Mưa nhẹ',63:'Mưa vừa',65:'Mưa mạnh',66:'Mưa đóng băng nhẹ',67:'Mưa đóng băng mạnh',71:'Tuyết nhẹ',73:'Tuyết vừa',75:'Tuyết mạnh',77:'Hạt tuyết',80:'Mưa rào nhẹ',81:'Mưa rào vừa',82:'Mưa rào mạnh',85:'Tuyết rào nhẹ',86:'Tuyết rào mạnh',95:'Dông (mã IFS)',96:'Dông kèm mưa đá nhẹ (mã IFS)',99:'Dông kèm mưa đá mạnh (mã IFS)'}
NEW_FIELDS={'pressure_msl':('hPa',800,1150),'cape':('J/kg',0,12000),'cloud_cover':('%',0,100),'rain':('mm',0,1000),'showers':('mm',0,1000)}
def season(code,month):
    r=REGIONS[code]
    if not 1<=month<=12:raise ValueError('month')
    if r=='north':
        return 'Đông lạnh / gió mùa Đông Bắc' if month in (11,12,1) else 'Cuối đông – xuân / nồm ẩm, mưa phùn' if month in (2,3,4) else 'Mùa nóng ẩm / đối lưu' if 5<=month<=9 else 'Chuyển mùa thu'
    if r=='north_central':
        return 'Mùa mưa thu / không khí lạnh' if 9<=month<=12 else 'Mùa lạnh – nồm ẩm' if month<=4 else 'Mùa nóng / phơn và đối lưu'
    if r=='central_coast':
        return 'Mùa mưa thu đông / gió Đông Bắc' if 9<=month<=12 else 'Mùa khô tương đối' if month<=4 else 'Mùa nóng / gió Tây Nam'
    if r=='south_coast':
        return 'Mùa khô tương đối / gió Đông Bắc' if month in (11,12,1,2,3,4) else 'Mùa nóng ẩm / mưa biến thiên ven biển'
    return 'Mùa mưa / gió Tây Nam và đối lưu' if 5<=month<=10 else 'Mùa khô / đêm lạnh ở cao nguyên' if r=='highlands' else 'Mùa khô / gió Đông Bắc'
def destination(lat,lon,bearing,km):
    a,b,t=radians(lat),radians(lon),radians(bearing);d=km/6371.0
    c=asin(sin(a)*cos(d)+cos(a)*sin(d)*cos(t));e=b+atan2(sin(t)*sin(d)*cos(a),cos(d)-sin(a)*sin(c))
    return round(degrees(c),6),round((degrees(e)+180)%360-180,6)
def dem_points(lat,lon):
    p=[dict(lat=lat,lon=lon,bearing=None,km=0)]
    for b in range(0,360,45):
        for km in (5,15,30):
            y,x=destination(lat,lon,b,km);p.append(dict(lat=y,lon=x,bearing=b,km=km))
    return p
def make_dem(site,points,elevations):
    if len(points)!=25 or not isinstance(elevations,list) or len(elevations)!=len(points) or not all(finite(x) and -500<=x<=9000 for x in elevations):raise ValueError('DEM invalid')
    return {'source':'Copernicus GLO-90 via Open-Meteo','arp':{'lat':site['lat'],'lon':site['lon'],'elevation_m':site.get('elevation_m',elevations[0]),'height_kind':'AIP' if 'elevation_m' in site else 'DEM tại tọa độ danh mục, không phải ARP xác minh'},'points':[{**p,'elevation_m':z} for p,z in zip(points,elevations)]}
def uv(w,d):
    if not finite(w) or w<0:return None
    if w==0:return (0.,0.)
    if not finite(d) or not 0<=d<=360:return None
    return (-w*sin(radians(d))/KT,-w*cos(radians(d))/KT)
def vector_shear(row):
    a=uv(row.get('wind_speed_10m'),row.get('wind_direction_10m'));b=uv(row.get('wind_speed_100m'),row.get('wind_direction_100m'))
    return hypot(b[0]-a[0],b[1]-a[1])/90 if a is not None and b is not None else None
def flow(profile):
    p=next((x for x in profile if x['p']==850),{})
    d,w=p.get('dir'),p.get('wind')
    if not finite(d,w) or w<=0:return 'Thiếu / lặng 850 hPa'
    if circular_distance(d,45)<=45:return 'Gió tầng 850 hPa từ Bắc–Đông'
    if circular_distance(d,225)<=45:return 'Gió tầng 850 hPa từ Nam–Tây'
    return 'Gió tầng 850 hPa khác'
def enrich(rows,prof,grid_z,dem,upwind,site,r_um=10,regional=None):
    out=hourly_guidance(rows,prof,grid_z,dem,upwind,r_um);bytime={r['valid_utc']:r for r in rows}
    for g,r in zip(out,rows):
        t=datetime.fromisoformat(r['valid_utc']);p=prof.get(r['valid_utc'],[])
        p3=bytime.get((t-timedelta(hours=3)).isoformat(),{}).get('pressure_msl')
        msl=r.get('pressure_msl')
        wx=r.get('weather_code');w=r.get('wind_speed_10m');gust=r.get('wind_gusts_10m')
        g.update(regional_gradient(regional or {},r['valid_utc']))
        g.update(season=season(site['code'],t.astimezone(timezone(timedelta(hours=7))).month),flow_850=flow([a for a in p if finite(a.get('z'),grid_z) and a['z']>grid_z]),
          weather_model=WX.get(wx,'Thiếu / mã không hỗ trợ'),pressure_trend_3h_hpa=msl-p3 if finite(msl,p3) else None,
          pressure_msl_hpa=msl,cape_jkg=r.get('cape'),wind_direction_deg=r.get('wind_direction_10m'),gust_kt=gust,
          gust_excess_kt=gust-w if finite(gust,w) and gust>=w else None,shear_10_100_s1=vector_shear(r),cloud_low_pct=r.get('cloud_cover_low'))
    return out

REGIONAL_FIELDS={'pressure_msl':NEW_FIELDS['pressure_msl'],'wind_speed_10m':('kn',0,250),'wind_direction_10m':('°',0,360)}
def regional_points(lat,lon):
    return [dict(bearing=b,km=150,lat=y,lon=x) for b in (0,90,180,270) for y,x in [destination(lat,lon,b,150)]]
def regional_rows(items,points):
    if not isinstance(items,list) or len(items)!=4:raise ValueError('regional count')
    out={}
    for j,p in zip(items,points):
        if not finite(j.get('latitude'),j.get('longitude')) or abs(j['latitude']-p['lat'])>.2 or abs(j['longitude']-p['lon'])>.2:continue
        out[p['bearing']]=hourly_fields(j,REGIONAL_FIELDS)
    return out
def regional_gradient(regional,t):
    """Centered finite differences at ±150 km, regional field proxy, not a front detection."""
    a=[regional.get(b,{}).get(t,{}) for b in (0,90,180,270)]
    pn,pe,ps,pw=[x.get('pressure_msl') for x in a]
    g={'mslp_grad_e_hpa_100km':(pe-pw)/3 if finite(pe,pw) else None,
       'mslp_grad_n_hpa_100km':(pn-ps)/3 if finite(pn,ps) else None,'div10_s1':None}
    uv4=[uv(x.get('wind_speed_10m'),x.get('wind_direction_10m')) for x in a]
    if all(x is not None for x in uv4):
        n,e,s,w=uv4;g['div10_s1']=(e[0]-w[0]+n[1]-s[1])/300000
    return g
