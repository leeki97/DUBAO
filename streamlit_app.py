"""DUBAO V2.8; research-only, no changes to legacy app.py."""
from pathlib import Path
from html import escape
from datetime import datetime,timezone
import os,json
import pandas as pd
import streamlit as st
from physics_mos_v2.v25 import parse_ifs
from physics_mos_v2.v26 import profile_rows,cloud_diagnostic,terrain_diagnostic,optical_scenario,extinction_from_visibility
from dubao_sources import fetch_ifs,fetch_products,decode_product,fetch_profile,fetch_upwind,fetch_dem,fetch_network,fetch_context,fetch_network_flow
from physics_mos_v2.v27 import merge_extras,hourly_fields
from physics_mos_v2.v28 import enrich,NEW_FIELDS,REGIONS,REGION_NAMES,TERRAIN_NAMES,season
from dubao_ui import hour_table,overview_cards,local_time
from dubao_bulletin import daily_bulletins,bulletin_html,bulletin_text
ROOT=Path(__file__).parent
st.set_page_config(page_title="DUBAO • Bảng dự báo sân bay",page_icon="✈",layout="wide",initial_sidebar_state="collapsed")
st.markdown("<style>"+(ROOT/"dubao_ui.css").read_text()+"</style>",unsafe_allow_html=True)
sites={a['code']:a for a in json.loads((ROOT/'airports_v25.json').read_text())}
vvtx_dem=json.loads((ROOT/'vvtx_dem.json').read_text())
c1,c2,c3=st.columns([2,1,1])
with c1:code=st.selectbox("Sân bay",list(sites),format_func=lambda c:f"{c} · {sites[c]['name']}")
with c2:horizon=st.selectbox("Thời hạn",options=[24,48,72],index=1,format_func=lambda h:f"{h} giờ")
with c3:
    st.caption("Dữ liệu trực tiếp")
    if st.button("↻ Tải lại",type="primary",use_container_width=True):st.cache_data.clear()
a=sites[code]
st.markdown(f'<div class="dubao-hero"><div class="dubao-kicker">DUBAO / {escape(code)}</div><h1>{escape(a["name"])}</h1><div class="dubao-status">Physics-MOS V2.8 · Bản tin tự động · MOS chưa huấn luyện</div><p>{a["lat"]:.4f}°N &nbsp; {a["lon"]:.4f}°E · Dự báo mô hình phục vụ nghiên cứu, không thay thế METAR / TAF.</p></div>',unsafe_allow_html=True)
@st.cache_data(ttl=300,max_entries=64,show_spinner=False)
def get_live(lat,lon,icao):
    payload=fetch_ifs(lat,lon); result=parse_ifs(payload,icao);extra=hourly_fields(payload,NEW_FIELDS);result['rows']=[{**r,**extra.get(r['valid_utc'],{})} for r in merge_extras(result['rows'],payload)];return result
@st.cache_data(ttl=900,max_entries=2,show_spinner=False)
def get_upwind(dem,site):return fetch_context(dem,site)
@st.cache_data(ttl=86400,max_entries=22,show_spinner=False)
def get_dem(site):return fetch_dem(site)
@st.cache_data(ttl=900,max_entries=2,show_spinner=False)
def get_network():return fetch_network(list(sites.values()))
@st.cache_data(ttl=900,max_entries=2,show_spinner=False)
def get_network_flow():return fetch_network_flow(list(sites.values()))
@st.cache_data(ttl=600,max_entries=16,show_spinner=False)
def get_profile(lat,lon):
    j=fetch_profile(lat,lon);return profile_rows(j),j.get('elevation')
@st.cache_data(ttl=300,max_entries=64,show_spinner=False)
def get_old(url,key,icao):
    p=fetch_products(url,key,icao);return p['name'],p['captured'],decode_product(p['body'])
def setting(name):
    if os.getenv(name):return os.environ[name]
    try:return st.secrets.get(name,'')
    except Exception:return ''
FORECAST_START=pd.Timestamp.now(tz="Asia/Ho_Chi_Minh").floor("h")
def frame(rows,h):
    d=pd.DataFrame(rows)
    if d.empty:return d
    d['Giờ ICT']=pd.to_datetime(d['valid_utc'],utc=True).dt.tz_convert('Asia/Ho_Chi_Minh')
    return d[d['Giờ ICT']>=FORECAST_START].head(h)
def n(v,unit='',digits=1):
    return f"{v:,.{digits}f} {unit}" if pd.notna(v) else '—'
def metric_grid(items):
    for start in range(0,len(items),3):
        group=items[start:start+3]
        for col,(label,value) in zip(st.columns(len(group)),group):col.metric(label,value)
d=pd.DataFrame();prof={};grid_z=None;result=None
try:
    with st.spinner("Đang đọc ECMWF IFS…"):result=get_live(a['lat'],a['lon'],code)
    d=frame(result['rows'],horizon)
except Exception as exc:st.error(f"Không tải được IFS ({type(exc).__name__}). Không thay bằng dữ liệu giả.")
if not d.empty:
    st.caption("Giờ Việt Nam (UTC+7) · Chọn một giờ để đồng bộ toàn bộ các phần.")
    selected=st.selectbox("Giờ dự báo",list(range(len(d))),format_func=lambda i:d.iloc[i]['Giờ ICT'].strftime('%d/%m %H:%M ICT'))
    r=d.iloc[selected].to_dict()
else:r={}
dem={'arp':{'elevation_m':result.get('grid_elevation_m') if result else None,'height_kind':'Cao độ điểm mô hình, không phải ARP'},'points':[]}
if not d.empty:
    try:prof,grid_z=get_profile(a['lat'],a['lon'])
    except Exception:pass
    try:dem=vvtx_dem if code=='VVTX' else get_dem(a)
    except Exception:pass
    site_meta={**a,'code':code}
    st.caption(f"{REGION_NAMES[REGIONS[code]]} · {TERRAIN_NAMES[a['terrain']]} · {season(code,r['Giờ ICT'].month)}")
upwind={};regional={};g=pd.DataFrame();combined=pd.DataFrame()
radius=st.session_state.get('drop_radius',10)
if not d.empty:
    try:
        with st.spinner("Đang đọc địa hình và hoàn lưu…"):upwind,regional=get_upwind(dem,site_meta)
    except Exception:pass
    guidance=enrich(result['rows'],prof,grid_z,dem,upwind,site_meta,radius,regional)
    g=frame(guidance,horizon)
    extra_cols=['valid_utc','weather_model','cloud_candidate_lower_ft','cloud_candidate_upper_ft','vis_terrain_scenario_m','fog_status','low_cloud_screen','flow_850','mslp_grad_e_hpa_100km','mslp_grad_n_hpa_100km']
    combined=d.merge(g[extra_cols],on='valid_utc',how='left',validate='one_to_one')
live,hourly,terrain,network,old,science=st.tabs(["Bảng giờ","Bản tin & biểu đồ","Mây · địa hình","22 sân bay","Đối chiếu","Phương pháp"])
with live:
    if d.empty:st.warning("Chưa có giờ dự báo hợp lệ.")
    else:
        st.subheader(f"Dự báo {code} · {r['Giờ ICT'].strftime('%d/%m %H:%M')} ICT")
        selected_row=combined.iloc[min(selected,len(combined)-1)].to_dict()
        st.markdown(overview_cards(selected_row),unsafe_allow_html=True)
        st.caption("ECMWF IFS 9 km · VIS nguồn. Dấu — là thiếu dữ liệu; khoảng mây là mẫu profile 0,25°, không phải trần mây. Chưa xác minh giờ khởi tạo.")
        st.subheader("Bảng dự báo từng giờ")
        days=list(dict.fromkeys(local_time(x).date() for x in combined.to_dict('records')))
        f1,f2=st.columns([1,1])
        with f1:day=st.selectbox("Chọn ngày",['Tất cả']+days,format_func=lambda x:x if isinstance(x,str) else x.strftime('%d/%m/%Y'))
        with f2:mode=st.selectbox("Nhóm số liệu",['Gọn','Tổng hợp','Mây · gió','Nhiệt · mưa'])
        records=combined.to_dict('records')
        if day!='Tất cả':records=[x for x in records if local_time(x).date()==day]
        st.markdown('<div class="db-legend">Màu tầm nhìn: <span class="db-vis very-low">&lt; 1 km</span><span class="db-vis low">1–&lt;3 km</span><span class="db-vis reduced">3–&lt;5 km</span><span class="db-vis normal">≥5 km</span></div>',unsafe_allow_html=True)
        st.caption("Màu chỉ hỗ trợ đọc số liệu, không phải ngưỡng khai thác. Hàng xanh nhạt là giờ đang chọn. Mưa là tổng giờ trước; * khoảng độ cao mẫu AGL, không phải ceiling.")
        st.markdown(hour_table(records,r['valid_utc'],mode),unsafe_allow_html=True)
        export=combined if day=='Tất cả' else combined[combined['Giờ ICT'].dt.date==day]
        st.download_button("Tải CSV theo ngày đã chọn",export.to_csv(index=False),f"{code}_DUBAO_V28.csv","text/csv")
        with st.expander("Thông số chi tiết giờ đã chọn"):
            metric_grid([('Mật độ khí mô hình',n(r.get('density_kg_m3'),'kg/m³',3)),('Độ cao mật độ ISA',n(r.get('density_altitude_ft'),'ft',0)),('Áp suất mô hình',n(r.get('surface_pressure'),'hPa')),('Độ cao ngưng kết LCL',n(r.get('lcl_ft_agl'),'ft AGL',0)),('Mây thấp mô hình',n(r.get('cloud_cover_low'),'%',0)),('Gió giật',n(r.get('wind_gusts_10m'),'kt'))])
            if code=='VVTX':
                st.markdown("**Gió đường băng · Bắc thực**")
                st.dataframe([{'Hướng thực (°)':heading,'Ngược (kt)':r.get(f'rwy{i}_headwind_kt'),'Xuôi (kt)':r.get(f'rwy{i}_tailwind_kt'),'Ngang (kt)':r.get(f'rwy{i}_crosswind_kt'),'Giật ngang (kt)':r.get(f'rwy{i}_gust_cross_kt')} for i,heading in enumerate([128.79,308.80],1)],hide_index=True)
            st.caption("Mật độ ISA không phải hiệu năng sân bay; gió giật ngang giả định cùng hướng trung bình.")
        if result['qc']:st.warning("Có trường thiếu hoặc ngoài miền hợp lệ; giữ giá trị trống.")
        with st.expander("Kiểm tra nguồn dữ liệu"):st.json({k:v for k,v in result.items() if k!='rows'})
with hourly:
    st.subheader(f"Dự báo vật lý theo giờ · {code}")
    if d.empty:st.warning("Không có dữ liệu IFS hợp lệ.")
    else:
        st.caption("Bối cảnh khí hậu và hoàn lưu, tín hiệu sương mù, lớp mây mẫu và biểu đồ diễn biến.")
        if not upwind:st.warning("Không có dữ liệu thượng lưu hợp lệ; không tính kịch bản VIS địa hình.")
        else:st.caption(f"Thượng lưu {len(upwind)}/8 điểm · hoàn lưu {len(regional)}/4 điểm")
        with st.expander("Thiết lập kịch bản vật lý"):
            st.slider("Bán kính giọt giả định (µm)",min_value=3,max_value=30,value=10,step=1,key='drop_radius')
            st.caption("10 µm chỉ là lựa chọn minh họa, không phải hệ số đã huấn luyện. Khối khí lý tưởng không trộn, không trao đổi nhiệt với mặt đất.")
        cur=g.iloc[min(selected,len(g)-1)].to_dict()
        st.subheader("Bản tin nhận định hình thế và diễn biến từng ngày")
        st.caption("Bản tin tự động từ IFS 9 km, profile 0,25° và các gradient vùng hợp lệ. Dữ liệu cao không 3 giờ gốc có thể được API nội suy theo giờ; không khẳng định front, bão hay hoàn lưu mùa chỉ từ các tín hiệu này.")
        reports=daily_bulletins(combined.to_dict('records'),site_meta)
        st.markdown(bulletin_html(reports),unsafe_allow_html=True)
        st.download_button("Tải bản tin sân bay (TXT)",bulletin_text(code,reports),f"{code}_ban_tin_DUBAO.txt","text/plain")
        st.markdown("#### Biểu đồ diễn biến")
        var=st.selectbox("Yếu tố hiển thị",['Tầm nhìn (m)','Nhiệt độ (°C)','Gió (kt)','Mưa (mm)','Mây thấp (%)'])
        col={'Tầm nhìn (m)':'visibility','Nhiệt độ (°C)':'temperature_2m','Gió (kt)':'wind_speed_10m','Mưa (mm)':'precipitation','Mây thấp (%)':'cloud_cover_low'}[var]
        if combined[col].notna().any():st.line_chart(combined.set_index('Giờ ICT')[[col]].rename(columns={col:var}),height=240,color='#17877e')
        else:st.info("Thiếu dữ liệu yếu tố đã chọn.")
        st.markdown("#### Tín hiệu tại giờ đang chọn")
        st.write(cur['season']+' · '+cur['flow_850']+' · '+cur['weather_model'])
        metric_grid([('Gió 10 m',n(cur['wind_kt'],'kt')),('Hướng gió',n(cur['wind_direction_deg'],'°',0)),('Gió giật',n(cur['gust_kt'],'kt')),('Biến áp 3h',n(cur['pressure_trend_3h_hpa'],'hPa')),('CAPE mô hình',n(cur['cape_jkg'],'J/kg',0)),('Shear vector 10–100 m',n(cur['shear_10_100_s1'],'s⁻¹',3))])
        metric_grid([('Gradient MSLP Đông',n(cur['mslp_grad_e_hpa_100km'],'hPa/100 km',2)),('Gradient MSLP Bắc',n(cur['mslp_grad_n_hpa_100km'],'hPa/100 km',2)),('Phân kỳ gió 10 m',n(cur['div10_s1'],'s⁻¹',6))])
        st.caption(f'Đọc {len(regional)}/4 điểm hoàn lưu cách 150 km; gradient sai phân trung tâm, không xác định tâm bão hoặc front.')
        st.caption('Hoàn lưu 850 hPa tại điểm, biến áp 3 giờ và lịch mùa là dấu hiệu bối cảnh, không xác nhận front/bão. Shear mô hình không phải cảnh báo LLWS.')
        st.info(cur['fog_status']+" · "+cur['low_cloud_screen'])
        metric_grid([('VIS IFS',n(cur['vis_ifs_m'],'m',0)),('MOR khối khí',n(cur['parcel_mor_m'],'m',0)),('VIS kịch bản thấp',n(cur['vis_terrain_scenario_m'],'m',0)),
            ('LWC khối khí',n(cur['parcel_lwc_gm3'],'g/m³',4)),('Chênh cao chuyển tải',n(cur['parcel_dz_m'],'m',0)),('Chiều cao PBL mô hình',n(cur['pbl_m'],'m',0))])
        st.caption("VIS kịch bản thấp = min(VIS IFS, MOR khối khí), chỉ khi khối khí có nước lỏng ngưng kết. Đây là hai ước lượng thay thế, không phải cộng extinction; không thay giá trị VIS gốc. Không có condensate không chứng minh không có sương mù.")
        st.markdown("#### Diễn biến tầm nhìn")
        names={'vis_ifs_m':'VIS IFS gốc (m)','vis_terrain_scenario_m':'VIS kịch bản thấp (m)'}
        cols=[k for k in names if g[k].notna().any()]
        if cols:st.line_chart(g.set_index('Giờ ICT')[cols].rename(columns=names),height=260)
        st.markdown("#### Mây thấp và LCL")
        names2={'cloud_candidate_lower_ft':'Cận dưới mẫu (ft)','cloud_candidate_upper_ft':'Cận trên mẫu (ft)','lcl_ft_agl':'LCL (ft AGL)'}
        cc=[k for k in names2 if g[k].notna().any()]
        if cc:st.line_chart(g.set_index('Giờ ICT')[cc].rename(columns=names2),height=245)
        st.caption("Cận lấy mẫu pressure-level 0,25° không phải ceiling. Ngưỡng 1000 ft chỉ để căn cứ xem xét mô hình, không phải giới hạn khai thác.")
        st.markdown("#### Số liệu chuyên sâu")
        names3={'Giờ ICT':'Giờ ICT','fog_status':'Tín hiệu sương mù','low_cloud_screen':'Mây thấp (sàng lọc)','vis_ifs_m':'VIS IFS (m)','vis_terrain_scenario_m':'VIS kịch bản (m)','parcel_mor_m':'MOR khối khí (m)','parcel_lwc_gm3':'LWC (g/m³)','cloud_candidate_lower_ft':'Mây cận dưới (ft)','cloud_candidate_upper_ft':'Mây cận trên (ft)','lcl_ft_agl':'LCL (ft)','rh_pct':'RH (%)','wind_kt':'Gió (kt)','precip_mm':'Mưa (mm/h trước)','pbl_m':'PBL (m)','parcel_status':'Trạng thái khối khí','upwind_bearing_deg':'Hướng thượng lưu (°)','parcel_dz_m':'Δz (m)','weather_model':'Hiện tượng WMO IFS','season':'Mùa khí hậu','flow_850':'Hoàn lưu 850 hPa','wind_direction_deg':'Hướng gió (°)','gust_kt':'Gió giật (kt)','shear_10_100_s1':'Shear (s⁻¹)','pressure_trend_3h_hpa':'ΔMSLP 3h (hPa)','cape_jkg':'CAPE (J/kg)','cloud_low_pct':'Mây thấp (%)','mslp_grad_e_hpa_100km':'Gradient MSLP E (hPa/100km)','mslp_grad_n_hpa_100km':'Gradient MSLP N (hPa/100km)','div10_s1':'Phân kỳ 10m (s⁻¹)'}
        with st.expander("Bảng chẩn đoán vật lý đầy đủ"):
            st.dataframe(g[list(names3)].rename(columns=names3),hide_index=True,height=450)
        st.download_button("Tải CSV chẩn đoán từng giờ",g.to_csv(index=False),f"{code}_Physics_V28_r{radius}um.csv","text/csv")
        with st.expander("Cách đọc trạng thái và điều kiện áp dụng"):
            st.markdown("IFS mã 45/48: tín hiệu từ mã thời tiết mô hình, không phải METAR. VIS < 1000 m + RH ≥ 95% + không mưa: sàng lọc gần bão hòa. Hỗ trợ bức xạ: bức xạ sóng ngắn bằng 0 trong giờ trước, T giảm trong 1 giờ, RH ≥95%, không mưa, gió ≤8 kt. Đây là ngưỡng nghiên cứu, không phải hệ số fit VVTX. DIRECTION_MISMATCH / NO_UPWIND / NO_SECTOR: không đủ thông tin để chuyển tải. NO_CONDENSATE: khối khí giả định không tạo nước lỏng. Không suy ra loại sương mù thực tế hoặc xác suất.")
with terrain:
    st.subheader("Tầm nhìn và trần mây")
    if d.empty:st.info("Chưa có dữ liệu mô hình.")
    else:
        vis=r.get('visibility');beta=extinction_from_visibility(vis)
        metric_grid([('VIS mô hình',n(vis,'m',0)),('Suy giảm quang tương đương',n(beta,'m⁻¹',6)),('Mây thấp IFS',n(r.get('cloud_cover_low'),'%',0))])
        st.caption("β = −ln(0,05)/VIS; chỉ là hệ số tương đương MOR, không khẳng định VIS mô hình là MOR quan trắc. Không cộng thêm sương mù vào VIS mặc định.")
        if dem['points']:
            p=prof.get(r.get('valid_utc'),[])
            cd=cloud_diagnostic(p,dem['arp']['elevation_m'],grid_z)
            st.markdown("#### Lớp mây tiềm năng theo profile")
            if cd['status']=='MODEL_LAYER_CANDIDATE':
                lower=n(cd['lower_ft'],'ft',0);upper=n(cd['upper_ft'],'ft',0)
                st.info(f"Khoảng lấy mẫu model tầng mây đầu tiên: {lower} — {upper} AGL · {cd['pressure_hpa']} hPa · phân suất mây {cd['fraction_pct']}%. Cận dưới thiếu nếu không có mẫu bên dưới.")
            elif cd['status']=='NO_SAMPLED_LAYER':st.info("Không thấy tầng vượt ngưỡng tại các mức đã lấy mẫu; không có nghĩa trời quang hoặc không có ceiling.")
            else:st.warning("Không đủ profile cao không để chẩn đoán lớp mây.")
            st.caption("Profile ECMWF IFS 0,25° (1000/975/950/925/900/850/700 hPa), riêng với IFS 9 km. Ngưỡng nghiên cứu 62,5% không phải BKN/OVC tại sân bay. LCL không phải ceiling.")
            if p:st.dataframe(pd.DataFrame(p).rename(columns={'p':'hPa','z':'Cao độ MSL (m)','t':'T (°C)','rh':'RH (%)','cloud':'Mây (%)','wind':'Gió (kt)','dir':'Hướng (°)'}),hide_index=True)
            st.markdown(f"#### Địa hình {code}")
            st.caption("Cao độ tham chiếu: "+str(dem['arp']['elevation_m'])+" m; "+dem['arp'].get('height_kind','ARP AIP VVTX'))
            geo=terrain_diagnostic(dem,r.get('wind_direction_10m'),r.get('wind_speed_10m'),p,grid_z)
            if geo:
                metric_grid([('Hướng thượng lưu',n(geo['bearing_deg'],'°',1)),('Nền cao nhất lấy mẫu',n(geo['ridge_msl_m'],'m MSL',0)),('Chênh cao so ARP',n(geo['relief_m'],'m',0)),('Khoảng cách điểm cao',n(geo['ridge_distance_km'],'km',0)),('w động học (sườn đến sân)',n(geo['kinematic_w_ms'],'m/s',3)),('Fr hướng tâm (proxy)',n(geo['fr_radial'],'',2))])
                if geo.get('n2_s2') is not None:st.caption(f"N² khô = {geo['n2_s2']:.3e} s⁻², lớp {geo['bottom_m']:.0f}–{geo['top_m']:.0f} m MSL. Fr chỉ hiện khi lớp ổn định kẹp độ cao điểm cản.")
            else:st.info("Gió lặng hoặc thiếu hướng; không xác định được địa hình thượng lưu.")
            points=pd.DataFrame([x for x in dem['points'] if x['km']>0]);pts=points.pivot(index='bearing',columns='km',values='elevation_m').rename(columns=lambda x:f'{x:g} km')
            st.line_chart(pts,height=220,x_label='Phương vị Bắc thực (°)',y_label='Cao độ (m MSL)')
            st.caption("DEM Copernicus GLO-90 qua Open-Meteo, 25 điểm ở 8 hướng (VVTX dùng 49 điểm / 16 hướng), bán kính 5/15/30 km. Giá trị cao nhất chỉ trong mẫu, không phải đỉnh địa hình tuyệt đối. w = U·Δh/Δx; Fr hướng tâm là proxy, không dự báo rotor hay mức độ nguy hiểm.")
        else:st.info("DEM chưa tải được; không suy ra hiệu ứng địa hình. Tab dự báo vẫn hiển thị trường nền.")
        with st.expander("Thử độ nhạy quang học sương mù (kịch bản, không phải dự báo)"):
            st.caption("Chọn LWC và bán kính giọt giả định. Không dùng kết quả này để thay VIS IFS; cộng extinction chỉ hợp lệ nếu thành phần độc lập và chưa được tính trong IFS.")
            a1,a2=st.columns(2)
            lwc=a1.number_input("LWC giả định (g/m³)",min_value=0.,max_value=2.,value=0.,step=.01)
            radius=a2.number_input("Bán kính giọt giả định (µm)",min_value=1.,max_value=50.,value=10.,step=1.)
            o=optical_scenario(vis,lwc,radius)
            metric_grid([('MOR do giọt giả định',n(o['mor_droplet_m'],'m',0)),('MOR nếu cộng độc lập',n(o['mor_if_independent_m'],'m',0))])
            st.caption("βgiọt = 3LWC/(2ρw re), ρw = 1000 kg/m³, hiệu suất triệt tiêu ≈2. Không có LWC mô hình/quan trắc nên không có hiệu chỉnh VIS tự động.")
with network:
    st.subheader("Mạng 22 điểm dự báo SANBAY")
    st.caption("22 điểm SANBAY gồm dân dụng và quân sự; mã/tọa độ kế thừa. Bảng mạng dùng IFS 9 km; bản tin dùng thêm gió 850 hPa riêng nếu tải được; chọn sân bay ở đầu trang để xem chẩn đoán DEM/gradient vùng chi tiết. Cache 15 phút.")
    if st.button("Tải dự báo 22 sân bay",type="primary") or st.session_state.get("network_loaded"):
        st.session_state["network_loaded"]=True
        try:
            with st.spinner("Đọc IFS cho 22 điểm…"):net=frame(get_network(),99999)
            if not net.empty:
                net=net[net['Giờ ICT']<FORECAST_START+pd.Timedelta(hours=horizon)]
                valid_net=net[net[['visibility','temperature_2m','wind_speed_10m']].notna().any(axis=1)]
                st.success(f"Đã nhận {valid_net['code'].nunique()}/22 điểm có trường dự báo nền hợp lệ")
                net=valid_net
                try:
                    with st.spinner("Đang đọc gió 850 hPa toàn mạng…"):flow_rows=get_network_flow()
                    flow_df=pd.DataFrame(flow_rows)
                    if not flow_df.empty:
                        net=net.merge(flow_df,on=['code','valid_utc'],how='left',validate='one_to_one')
                        st.caption(f"Gió 850 hPa: {net.loc[net['wind_speed_850hPa'].notna(),'code'].nunique()}/22 điểm có ít nhất một giờ hợp lệ (IFS 0,25°).")
                    else:st.warning("Thiếu cao không; bản tin chỉ dùng trường bề mặt.")
                except Exception:st.warning("Không tải được gió 850 hPa toàn mạng; bản tin chỉ dùng trường bề mặt.")
                st.subheader("Bản tin nhận định & diễn biến 22 sân bay")
                st.caption("Mỗi bản tin gồm bối cảnh mùa–địa hình, diễn biến áp suất, gió và mã WMO. Tổng giờ có thể ít hơn 24 ở ngày đầu/cuối; không suy diễn hình thế chính thức.")
                present=[c for c in sites if c in set(net['code'])]
                network_reports={c:daily_bulletins(net[net['code']==c].to_dict('records'),sites[c]) for c in present}
                if present:
                    bulletin_site=st.selectbox("Sân bay xem bản tin",present,format_func=lambda c:f"{c} · {sites[c]['name']}",index=present.index(code) if code in present else 0)
                    st.markdown(bulletin_html(network_reports[bulletin_site]),unsafe_allow_html=True)
                    all_text="\n\n".join(bulletin_text(c,network_reports[c]) for c in present)
                    missing=[c for c in sites if c not in present]
                    if missing:all_text+="\nThiếu dữ liệu: "+", ".join(missing)
                    st.download_button("Tải bản tin toàn bộ 22 sân bay (TXT)",all_text,"DUBAO_22_ban_tin.txt","text/plain")
                else:st.warning("Không có bản tin hợp lệ trong khoảng đã chọn.")
                st.markdown("#### Bảng tổng hợp toàn mạng")
                sm=net.groupby('code').agg(VIS_min_m=('visibility','min'),Gio_giat_max_kt=('wind_gusts_10m','max'),May_thap_max_pct=('cloud_cover_low','max'),So_gio=('valid_utc','count')).reset_index()
                sm['Khu vực']=sm['code'].map(lambda c:REGION_NAMES[REGIONS[c]])
                st.dataframe(sm,hide_index=True)
                st.dataframe(net.rename(columns={'code':'Sân bay','visibility':'VIS (m)','wind_speed_10m':'Gió (kt)','wind_direction_10m':'Hướng (°)','wind_gusts_10m':'Giật (kt)','temperature_2m':'T (°C)','cloud_cover_low':'Mây thấp (%)','weather_model':'Hiện tượng IFS'}),hide_index=True,height=400)
                st.download_button("Tải CSV toàn mạng",net.to_csv(index=False),"DUBAO_22_IFS_V28.csv","text/csv")
            else:st.warning("Không có giờ dự báo.")
        except Exception as exc:st.warning(f"Không tải được mạng ({type(exc).__name__}). Không thay bằng dữ liệu giả.")
with old:
    st.subheader("Sản phẩm SANBAY đã lưu")
    st.caption("Chỉ đọc kho hiện có; không coi VIS gốc sản phẩm là IFS thuần, không dùng làm ground truth.")
    u,k=setting("SUPABASE_URL"),setting("SUPABASE_PUBLISHABLE_KEY")
    if not u or not k:st.warning("Chưa cấu hình khóa đọc Supabase.")
    else:
        try:
            name,captured,rows=get_old(u,k,code);st.success("Đã đọc kho sản phẩm Supabase (read-only).")
            st.write("Tên sản phẩm:",name,"| Giờ ghi:",captured);old_d=frame(rows,horizon)
            if old_d.empty:st.warning("Không còn giờ dự báo hiện tại.")
            else:
                st.line_chart(old_d.set_index("Giờ ICT")[["vis_raw_m","vis_processed_m"]],height=260)
                if not d.empty:
                    match=d[["valid_utc","visibility"]].merge(old_d[["valid_utc","vis_processed_m"]],on="valid_utc",how="inner")
                    if not match.empty:
                        match["Giờ ICT"]=pd.to_datetime(match["valid_utc"],utc=True).dt.tz_convert("Asia/Ho_Chi_Minh")
                        st.line_chart(match.set_index("Giờ ICT")[["visibility","vis_processed_m"]].rename(columns={"visibility":"IFS hiện tại (m)","vis_processed_m":"SANBAY cũ (m)"}),height=240)
                        st.caption("Đối chiếu cùng giờ hiệu lực, có thể khác chu kỳ mô hình; không phải kiểm định quan trắc.")
                st.dataframe(old_d,hide_index=True);st.download_button("Tải CSV sản phẩm",old_d.to_csv(index=False),f"{code}_legacy.csv","text/csv")
        except Exception as exc:st.warning(f"Không đọc được kho ({type(exc).__name__}); không sửa bảng nguồn.")
with science:
    st.subheader("Phương pháp và giới hạn")
    st.markdown("- Vật lý: Magnus pha nước, Bolton LCL, khí lý tưởng ẩm, ISA; quang học MOR và triệt tiêu giọt; nhiệt độ thế và N² khô; địa hình DEM.\n- Tầm nhìn nguồn vẫn là IFS nguyên bản. Kịch bản khối khí thượng lưu theo từng giờ được hiển thị riêng, không tự động thay VIS; không cộng extinction.\n- Trần mây chưa xác định; khoảng lớp mây từ profile không phải ceiling sân bay.\n- MOS chưa huấn luyện; không áp dụng hệ số cũ chưa kiểm chứng, không công bố RMSE/MAE/POD/FAR khi thiếu đối chứng.\n- Không suy diễn RVR, LLWS, microburst, icing hoặc cảnh báo khai thác từ dữ liệu không đủ.")
    st.markdown("[ECMWF Forecast API](https://open-meteo.com/en/docs/ecmwf-api) · [Copernicus DEM qua Elevation API](https://open-meteo.com/en/docs/elevation-api) · [FAA AIM 7-1-14](https://www.faa.gov/air_traffic/publications/aim_html/chap7_section_1.html) · [AIP VVTX 19/03/2026](https://aim.vatm.vn/images/stories/vnaic.vn/SanPhamDichVu/AIPVietNam/AIP/2026-03-19-AIRAC/html/eAIP/VV-AD-2.VVTX-en-GB.html)")
st.caption("DUBAO · Physics-MOS V2.8 · 22 điểm dự báo · Dữ liệu mô hình nghiên cứu · Không phục vụ quyết định khai thác bay.")
