"""Presentation-only helpers. Numeric forecasts are not modified."""
from html import escape
from math import isfinite
from datetime import datetime, timezone, timedelta
ICT=timezone(timedelta(hours=7))
def valid(v):
    try:return v is not None and not isinstance(v,bool) and isfinite(float(v))
    except (TypeError,ValueError,OverflowError):return False
def num(v,d=0):
    return f'{float(v):,.{d}f}'.replace(',', ' ') if valid(v) else '—'
def visibility_class(v):
    """Display colours only, not aviation operational categories."""
    if not valid(v) or float(v)<0:return 'unknown'
    if v<1000:return 'very-low'
    if v<3000:return 'low'
    if v<5000:return 'reduced'
    return 'normal'
def wx_icon(code):
    if not valid(code):return '—'
    if code in (45,48):return '🌫'
    if code in (95,96,99):return '⛈'
    if code in (71,73,75,77,85,86):return '❄'
    if code in (51,53,55,56,57,61,63,65,66,67,80,81,82):return '🌧'
    if code==0:return '☀'
    if code in (1,2):return '⛅'
    if code==3:return '☁'
    return '—'
def wind_label(speed,direction):
    if not valid(speed) or speed<0:return '—'
    if speed==0:return 'Lặng'
    if not valid(direction) or not 0<=direction<=360:return num(speed,1)+' kt · —'
    names=('B','ĐB','Đ','ĐN','N','TN','T','TB')
    return f'{names[int((direction+22.5)//45)%8]} {num(speed,1)} kt'
def cloud_label(lo,hi):
    if not valid(hi):return 'Chưa xác định'
    if not valid(lo):return f'Mẫu {num(hi)} ft*'
    return f'{num(lo)}–{num(hi)} ft*'
def local_time(r):
    t=datetime.fromisoformat(r['valid_utc'])
    if t.tzinfo is None:raise ValueError('UTC offset required')
    return t.astimezone(ICT)
def cell(label,value,cls=''):
    return f'<td data-label="{escape(label,quote=True)}" class="{cls}">{value}</td>'
def plain(v):
    return escape(str(v)) if v is not None else '—'
def vis_badge(v):
    return f'<span class="db-vis {visibility_class(v)}">{num(v)} m</span>' if valid(v) and v>=0 else '<span class="db-vis unknown">—</span>'
def weather_short(code):
    if code in (45,48):return 'Sương mù'
    if code in (95,96,99):return 'Dông'
    if code in (51,53,55,56,57):return 'Mưa phùn'
    if code in (61,63,65,66,67):return 'Mưa'
    if code in (80,81,82):return 'Mưa rào'
    if code in (71,73,75,77,85,86):return 'Tuyết'
    if code==0:return 'Quang'
    if code==1:return 'Ít mây'
    if code==2:return 'Mây đổi'
    if code==3:return 'Nhiều mây'
    return '—'
def hour_table(rows,selected=None,mode='Gọn'):
    """HTML table with per-day groups, escape untrusted weather text."""
    fields=[('Giờ ICT','time'),('Hiện tượng','wx'),('Tầm nhìn','vis'),('Mây thấp','cloud'),('Gió 10 m','wind')]
    if mode in ('Tổng hợp','Nhiệt · mưa'):fields += [('Nhiệt độ','temp'),('Điểm sương','dew'),('RH','rh'),('Mưa','rain')]
    if mode=='Tổng hợp':fields += [('Gió giật','gust'),('Mây thấp %','cloudpct'),('LCL','lcl'),('VIS kịch bản','scenario')]
    if mode=='Mây · gió':fields += [('Gió giật','gust'),('Mây thấp %','cloudpct'),('LCL','lcl'),('VIS kịch bản','scenario')]
    groups={}
    for r in rows:groups.setdefault(local_time(r).date(),[]).append(r)
    out=[]
    table_class="db-hour-table db-compact" if mode=="Gọn" else "db-hour-table db-wide"
    for day,items in groups.items():
        out.append(f'<section class="db-day"><h3>{day.strftime("%d/%m/%Y")} <small>{len(items)} giờ dự báo</small></h3><div class="db-table-scroll" tabindex="0" role="region" aria-label="Bảng ngày {day.strftime("%d/%m")}"><table class="{table_class}"><thead><tr>'+''.join(f'<th scope="col">{escape(label)}</th>' for label,_ in fields)+'</tr></thead><tbody>')
        for r in items:
            t=local_time(r);g=r.get('wind_gusts_10m')
            vals={'time':f'<strong>{t:%H:%M}</strong>','wx':f'<span class="db-weather">{wx_icon(r.get("weather_code"))}</span><span class="db-wx-full">{plain(r.get("weather_model"))}</span><span class="db-wx-short">{weather_short(r.get("weather_code"))}</span>',
              'vis':vis_badge(r.get('visibility')),'cloud':plain(cloud_label(r.get('cloud_candidate_lower_ft'),r.get('cloud_candidate_upper_ft')))+(f'<small class="db-subval">{num(r.get("cloud_cover_low"))}% mây thấp</small>' if valid(r.get('cloud_cover_low')) else ''),
              'wind':plain(wind_label(r.get('wind_speed_10m'),r.get('wind_direction_10m')))+(f'<small class="db-subval">G {num(g,1)}</small>' if valid(g) and mode=='Gọn' else ''),
              'temp':num(r.get('temperature_2m'),1)+' °C','dew':num(r.get('dew_point_2m'),1)+' °C','rh':num(r.get('rh_pct'))+' %',
              'rain':num(r.get('precipitation'),1)+' mm','gust':num(g,1)+' kt','cloudpct':num(r.get('cloud_cover_low'))+' %',
              'lcl':num(r.get('lcl_ft_agl'))+' ft','scenario':vis_badge(r.get('vis_terrain_scenario_m'))}
            # No unit suffix on missing values.
            vals={k:('—' if v.startswith('— ') else v) for k,v in vals.items()}
            active=' class="db-selected" aria-current="true"' if r['valid_utc']==selected else ''
            out.append(f'<tr{active}>'+''.join(cell(label,vals[k],f'db-{k}') for label,k in fields)+'</tr>')
        out.append('</tbody></table></div></section>')
    return ''.join(out)
def overview_cards(row):
    cards=[('Tầm nhìn IFS',vis_badge(row.get('visibility')),'Dữ liệu mô hình gốc'),
      ('Mây thấp',plain(cloud_label(row.get('cloud_candidate_lower_ft'),row.get('cloud_candidate_upper_ft'))),f'Mây thấp IFS {num(row.get("cloud_cover_low"))}% · không phải ceiling'),
      ('Hiện tượng',f'{wx_icon(row.get("weather_code"))} {plain(row.get("weather_model"))}','Mã thời tiết IFS'),
      ('Gió 10 m',plain(wind_label(row.get('wind_speed_10m'),row.get('wind_direction_10m'))),f'Giật {num(row.get("wind_gusts_10m"),1)} kt'),
      ('Nhiệt độ',num(row.get('temperature_2m'),1)+' °C',f'Điểm sương {num(row.get("dew_point_2m"),1)} °C'),
      ('Độ ẩm',num(row.get('rh_pct'))+' %',f'Mưa giờ trước {num(row.get("precipitation"),1)} mm')]
    return '<div class="db-cards">'+''.join(f'<div class="db-card"><div class="db-label">{escape(label)}</div><div class="db-value">{value}</div><div class="db-note">{escape(note)}</div></div>' for label,value,note in cards)+'</div>'
