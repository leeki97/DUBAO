"""Deterministic research bulletin; no invented synoptic labels or probabilities."""
from collections import Counter,defaultdict
from datetime import timedelta
from dubao_ui import local_time,valid,num
from physics_mos_v2.v28 import WX,REGIONS,REGION_NAMES,TERRAIN_NAMES,season
PHASES=((0,6,'Đêm – rạng sáng'),(6,12,'Buổi sáng'),(12,18,'Buổi chiều'),(18,24,'Buổi tối'))
DIRS=('Bắc','Đông Bắc','Đông','Đông Nam','Nam','Tây Nam','Tây','Tây Bắc')
def numeric(rows,key):
    return [(r,float(r[key])) for r in rows if valid(r.get(key))]
def minmax(rows,key,digits=0):
    x=[v for _,v in numeric(rows,key)]
    if not x:return '—'
    return num(min(x),digits) if min(x)==max(x) else f'{num(min(x),digits)}–{num(max(x),digits)}'
def coverage(rows):
    return f'{local_time(rows[0]):%H:%M}–{local_time(rows[-1]):%H:%M} ICT · {len(rows)}/24 giờ'
def wind_sector(w,d):
    if not valid(w) or w<0:return None
    if w==0:return 'lặng'
    if not valid(d) or not 0<=d<=360:return None
    return DIRS[int((d+22.5)//45)%8]
def dominant_wind(rows,w='wind_speed_10m',d='wind_direction_10m'):
    c=Counter(wind_sector(r.get(w),r.get(d)) for r in rows);c.pop(None,None)
    if not c:return 'chưa đủ dữ liệu'
    direction,count=c.most_common(1)[0]
    if count<=sum(c.values())/2:return 'hướng biến đổi'
    return f'{direction} ({count}/{sum(c.values())} giờ có dữ liệu)'
def weather_text(rows):
    c=Counter(WX[r['weather_code']] for r in rows if valid(r.get('weather_code')) and r['weather_code'] in WX)
    if not c:return 'Chưa có mã thời tiết IFS'
    return '; '.join(f'{label} ({count}h)' for label,count in c.most_common(3))
def vis_min(rows):
    x=numeric(rows,'visibility')
    if not x:return 'Chưa có VIS'
    r,v=min(x,key=lambda pair:pair[1])
    return f'VIS thấp nhất {num(v)} m lúc {local_time(r):%H:%M}'
def rain_total(rows):
    x=numeric(rows,'precipitation')
    if len(x)!=len(rows):return f'Mưa: thiếu dữ liệu ({len(x)}/{len(rows)} giờ)'
    return f'Mưa cộng các khoảng giờ trước: {num(sum(v for _,v in x),1)} mm'
def pressure_text(rows):
    x=numeric(rows,'pressure_msl')
    if len(x)<2:return 'Chưa đủ MSLP để nhận định biến áp'
    a,p=x[0];b,q=x[-1]
    h=(local_time(b)-local_time(a)).total_seconds()/3600
    return f'MSLP {minmax(rows,"pressure_msl",1)} hPa; biến áp {q-p:+.1f} hPa/{h:g} giờ ({local_time(a):%H:%M}–{local_time(b):%H:%M})'
def regional_text(rows):
    east=numeric(rows,'mslp_grad_e_hpa_100km');north=numeric(rows,'mslp_grad_n_hpa_100km')
    # Only actual available selected-site gradient; not extrapolated to network.
    if not east or not north:return None
    return f'Gradient MSLP vùng: E {minmax(rows,"mslp_grad_e_hpa_100km",2)}, N {minmax(rows,"mslp_grad_n_hpa_100km",2)} hPa/100 km.'
def flow_text(rows):
    # Batch 850 wind versus selected-site previously validated diagnostic.
    if any(valid(r.get('wind_speed_850hPa')) for r in rows):
        return 'Gió 850 hPa: '+dominant_wind(rows,'wind_speed_850hPa','wind_direction_850hPa')+'; '+minmax(rows,'wind_speed_850hPa',1)+' kt'
    c=Counter(r.get('flow_850') for r in rows if r.get('flow_850') in ('Gió tầng 850 hPa từ Bắc–Đông','Gió tầng 850 hPa từ Nam–Tây','Gió tầng 850 hPa khác'))
    if not c:return 'Gió 850 hPa: chưa đủ dữ liệu'
    label,count=c.most_common(1)[0]
    return f'{label} ({count}/{sum(c.values())} giờ có dữ liệu)' if count>sum(c.values())/2 else 'Gió 850 hPa: hướng biến đổi'
def phenomenon_times(rows,source='weather_code'):
    categories=[('Sương mù mô hình',{45,48}),('Mưa phùn/mưa/mưa rào',{51,53,55,56,57,61,63,65,66,67,80,81,82}),('Dông theo mã IFS',{95,96,99})]
    result=[]
    for label,codes in categories:
        hits=[local_time(r) for r in rows if r.get(source) in codes]
        if not hits:continue
        groups=[[hits[0]]]
        for t in hits[1:]:
            if t-groups[-1][-1]==timedelta(hours=1):groups[-1].append(t)
            else:groups.append([t])
        spans=[f'{a[0]:%H:%M}–{a[-1]:%H:%M}' if len(a)>1 else f'{a[0]:%H:%M}' for a in groups]
        result.append(label+': '+', '.join(spans))
    return result
def daily_bulletins(rows,site):
    """Summarise only actual valid samples, sorted by UTC; coverage explicitly partial."""
    groups=defaultdict(list)
    for r in sorted(rows,key=local_time):groups[local_time(r).date()].append(r)
    reports=[]
    for day,rr in groups.items():
        # No duplicated valid hours; reject rather than count twice.
        if len({r['valid_utc'] for r in rr})!=len(rr):raise ValueError('duplicate forecast time')
        valid_vis=numeric(rr,'visibility');low=sum(v<1000 for _,v in valid_vis)
        fog=phenomenon_times(rr)
        phases=[]
        for start,end,label in PHASES:
            part=[r for r in rr if start<=local_time(r).hour<end]
            if not part:continue
            phases.append({'label':label,'hours':f'{local_time(part[0]):%H:%M}–{local_time(part[-1]):%H:%M}',
                'text':weather_text(part)+'; '+vis_min(part)+'; gió '+dominant_wind(part)+'; T '+minmax(part,'temperature_2m',1)+' °C.'})
        signals=[]
        if valid_vis:signals.append(f'VIS <1 km: {low}/{len(valid_vis)} giờ có VIS.')
        else:signals.append('Không đủ dữ liệu VIS để sàng lọc.')
        signals.extend(fog)
        rh=numeric(rr,'rh_pct')
        if rh:signals.append(f'RH: {minmax(rr,"rh_pct")}%.')
        if any(r.get('fog_status')=='Hỗ trợ sương mù bức xạ' for r in rr):signals.append('Có giờ thỏa điều kiện sàng lọc sương mù bức xạ của V2.8 (chưa kiểm định).')
        if any(valid(r.get('vis_terrain_scenario_m')) for r in rr):signals.append('Có kịch bản ngưng kết địa hình; không thay VIS IFS.')
        reports.append({'day':day.isoformat(),'coverage':coverage(rr),'hours':len(rr),'weather':weather_text(rr),
          'climate':REGION_NAMES[REGIONS[site['code']]]+' · '+TERRAIN_NAMES.get(site.get('terrain'),'Địa hình chưa phân loại')+' · '+season(site['code'],day.month),
          'synoptic':flow_text(rr)+'; '+pressure_text(rr)+'.','regional':regional_text(rr),
          'summary':vis_min(rr)+f'; T {minmax(rr,"temperature_2m",1)} °C; gió {dominant_wind(rr)}; giật {minmax(rr,"wind_gusts_10m",1)} kt; mây thấp {minmax(rr,"cloud_cover_low")}% mô hình. '+rain_total(rr)+'.',
          'signals':signals,'phases':phases})
    return reports

def bulletin_html(reports,expand_first=True):
    from html import escape
    h=[]
    for i,r in enumerate(reports):
        open_attr=' open' if i==0 and expand_first else ''
        h.append(f'<details class="db-report"{open_attr}><summary><span><b>{escape(r["day"][8:10]+"/"+r["day"][5:7])}</b><small>{escape(r["coverage"])}</small></span><strong>{escape(r["weather"])}</strong><span class="db-chevron" aria-hidden="true">⌄</span></summary><div class="db-report-body">')
        h.append(f'<div class="db-report-context">{escape(r["climate"])}</div><h4>Nhận định hình thế</h4><p>{escape(r["synoptic"])}</p>')
        if r['regional']:h.append(f'<p>{escape(r["regional"])}</p>')
        h.append(f'<h4>Diễn biến dự báo</h4><p>{escape(r["summary"])}</p>')
        for phase in r['phases']:
            h.append(f'<div class="db-phase"><b>{escape(phase["label"])}<small>{escape(phase["hours"])}</small></b><p>{escape(phase["text"])}</p></div>')
        if r['signals']:
            h.append('<h4>Tín hiệu cần lưu ý</h4><ul>'+''.join('<li>'+escape(x)+'</li>' for x in r['signals'])+'</ul>')
        h.append('</div></details>')
    return ''.join(h)
def bulletin_text(code,reports):
    lines=[f'DUBAO · {code} · Bản tin nghiên cứu từ mô hình, không thay thế METAR/TAF.','']
    for r in reports:
        lines.extend([r['day']+' | '+r['coverage'],r['climate'],r['synoptic'],r['regional'] or '',r['weather'],r['summary']])
        lines.extend([f"{p['label']} ({p['hours']}): {p['text']}" for p in r['phases']])
        lines.extend(r['signals']);lines.append('')
    return '\n'.join(lines)
