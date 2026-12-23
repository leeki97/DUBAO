"""DUBAO V2.7; research-only, no changes to legacy app.py."""
from pathlib import Path
from html import escape
from datetime import datetime,timezone
import os,json
import pandas as pd
import streamlit as st
from physics_mos_v2.v25 import parse_ifs
from physics_mos_v2.v26 import profile_rows,cloud_diagnostic,terrain_diagnostic,optical_scenario,extinction_from_visibility
from dubao_sources import fetch_ifs,fetch_products,decode_product,fetch_profile,fetch_upwind
from physics_mos_v2.v27 import merge_extras,hourly_guidance
ROOT=Path(__file__).parent
st.set_page_config(page_title="DUBAO • Khí tượng hàng không",page_icon="✈",layout="wide",initial_sidebar_state="collapsed")
st.markdown("""<style>
.stMainBlockContainer{max-width:1440px;padding-top:4rem;padding-bottom:3rem}
[data-testid="stMetric"]{background:#fff;border:1px solid #dbe5ee;border-radius:16px;padding:16px 17px;box-shadow:0 3px 12px #1838540a}
[data-testid="stMetricLabel"]{color:#506379;font-size:.85rem}
[data-testid="stMetricValue"]{color:#122b46;font-weight:720;font-size:clamp(1.25rem,2.2vw,2rem)}
.dubao-hero{background:linear-gradient(115deg,#092b45,#17586e);color:#fff;padding:26px 30px;border-radius:18px;margin:0 0 18px;box-shadow:0 8px 25px #103c4d22}
.dubao-hero h1{font-size:clamp(1.8rem,4vw,3rem);margin:.3rem 0;color:white;line-height:1.14}
.dubao-hero p{color:#cbe3ea;margin:.5rem 0 0;font-size:.93rem}
.dubao-kicker{color:#9ed4db;font-size:.76rem;font-weight:700;letter-spacing:.13em}
.dubao-status{display:inline-block;background:#ffffff17;border:1px solid #ffffff30;border-radius:20px;padding:5px 13px;font-size:.78rem;color:#d6f2ef}
[data-testid="stTabs"] [role="tablist"]{gap:.5rem;overflow-x:auto}
[data-testid="stTabs"] button[role="tab"]{padding:.65rem .8rem;font-weight:600;white-space:nowrap}
@media(max-width:640px){.stMainBlockContainer{padding-left:1rem;padding-right:1rem;padding-top:3.75rem}.dubao-hero{padding:20px 18px;border-radius:12px}.dubao-hero h1{font-size:1.85rem}[data-testid="stMetric"]{padding:12px;border-radius:12px}[data-testid="stMetricValue"]{font-size:1.35rem}.stTabs button[role="tab"]{font-size:.8rem;padding:.4rem!important}[data-testid="stHorizontalBlock"]{flex-wrap:wrap;gap:.6rem}[data-testid="stHorizontalBlock"]>[data-testid="stColumn"]{min-width:min(100%,140px);flex:1 1 140px;width:auto!important}}
</style>""",unsafe_allow_html=True)
sites={a['code']:a for a in json.loads((ROOT/'airports_v25.json').read_text())}
dem=json.loads((ROOT/'vvtx_dem.json').read_text())
c1,c2,c3=st.columns([2,1,1])
with c1:code=st.selectbox("Sân bay",list(sites),format_func=lambda c:f"{c} · {sites[c]['name']}")
with c2:horizon=st.selectbox("Thời hạn",options=[24,48,72],index=1,format_func=lambda h:f"{h} giờ")
with c3:
    st.caption("Dữ liệu trực tiếp")
    if st.button("↻ Tải lại",type="primary",use_container_width=True):st.cache_data.clear()
a=sites[code]
st.markdown(f'<div class="dubao-hero"><div class="dubao-kicker">DUBAO / {escape(code)}</div><h1>{escape(a["name"])}</h1><div class="dubao-status">Physics-MOS V2.7 · Chưa huấn luyện MOS</div><p>{a["lat"]:.4f}°N &nbsp; {a["lon"]:.4f}°E · Dự báo mô hình phục vụ nghiên cứu, không thay thế METAR / TAF.</p></div>',unsafe_allow_html=True)
@st.cache_data(ttl=300,max_entries=64,show_spinner=False)
def get_live(lat,lon,icao):
    payload=fetch_ifs(lat,lon); result=parse_ifs(payload,icao);result['rows']=merge_extras(result['rows'],payload);return result
@st.cache_data(ttl=900,max_entries=2,show_spinner=False)
def get_upwind():return fetch_upwind(dem)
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
def frame(rows,h):
    d=pd.DataFrame(rows)
    if d.empty:return d
    d['Giờ ICT']=pd.to_datetime(d['valid_utc'],utc=True).dt.tz_convert('Asia/Ho_Chi_Minh')
    return d[d['Giờ ICT']>=pd.Timestamp.now(tz='Asia/Ho_Chi_Minh').floor('h')].head(h)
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
    st.caption("Chọn giờ để đồng bộ các chẩn đoán vật lý và địa hình; thời gian ICT (UTC+7).")
    selected=st.selectbox("Giờ dự báo",list(range(len(d))),format_func=lambda i:d.iloc[i]['Giờ ICT'].strftime('%d/%m %H:%M ICT'))
    r=d.iloc[selected].to_dict()
else:r={}
if code=='VVTX' and not d.empty:
    try:prof,grid_z=get_profile(a['lat'],a['lon'])
    except Exception:pass
live,hourly,terrain,old,science=st.tabs(["Tổng quan","Sương mù từng giờ","Mây · Tầm nhìn · Địa hình","Kho SANBAY","Phương pháp"])
with live:
    st.subheader("Dự báo theo giờ")
    if d.empty:st.warning("Chưa có giờ dự báo hợp lệ.")
    else:
        metric_grid([('Tầm nhìn IFS',n(r.get('visibility'),'m',0)),('Nhiệt độ',n(r.get('temperature_2m'),'°C')),('Gió 10 m',n(r.get('wind_speed_10m'),'kt')),('Điểm sương',n(r.get('dew_point_2m'),'°C')),('Độ ẩm',n(r.get('rh_pct'),'%',0)),('LCL',n(r.get('lcl_ft_agl'),'ft AGL',0))])
        st.caption("ECMWF IFS 9 km qua Open-Meteo · VIS nguyên bản · Giờ khởi tạo không xác minh được từ API liên tục.")
        var=st.selectbox("Biểu đồ diễn biến",['Tầm nhìn (m)','Nhiệt độ (°C)','Gió (kt)','LCL (ft)'])
        col={'Tầm nhìn (m)':'visibility','Nhiệt độ (°C)':'temperature_2m','Gió (kt)':'wind_speed_10m','LCL (ft)':'lcl_ft_agl'}[var]
        st.line_chart(d.set_index('Giờ ICT')[[col]].rename(columns={col:var}),height=265,color='#177e96')
        st.markdown("#### Chẩn đoán lớp thấp")
        metric_grid([('Mật độ khí mô hình',n(r.get('density_kg_m3'),'kg/m³',3)),('Độ cao mật độ ISA',n(r.get('density_altitude_ft'),'ft',0)),('Áp suất mô hình',n(r.get('surface_pressure'),'hPa'))])
        if code=='VVTX':
            st.markdown("**Gió đường băng · Bắc thực**")
            st.dataframe([{'Hướng thực (°)':heading,'Ngược (kt)':r.get(f'rwy{i}_headwind_kt'),'Xuôi (kt)':r.get(f'rwy{i}_tailwind_kt'),'Ngang (kt)':r.get(f'rwy{i}_crosswind_kt'),'Giật ngang (kt)':r.get(f'rwy{i}_gust_cross_kt')} for i,heading in enumerate([128.79,308.80],1)],hide_index=True)
        st.caption("Mật độ ISA tại điểm mô hình không phải hiệu năng sân bay; gió giật ngang giả định cùng hướng trung bình.")
        with st.expander("Bảng dự báo đầy đủ & tải CSV"):
            st.dataframe(d,hide_index=True);st.download_button("Tải CSV dự báo",d.to_csv(index=False),f"{code}_IFS_Physics_V27.csv","text/csv")
        if result['qc']:st.warning("Có trường thiếu hoặc ngoài miền hợp lệ; giữ giá trị trống.")
        with st.expander("Kiểm tra nguồn dữ liệu"):st.json({k:v for k,v in result.items() if k!='rows'})
with hourly:
    st.subheader("Dự báo vật lý theo giờ · VVTX")
    if code!='VVTX':st.info("Chẩn đoán V2.7 đang ưu tiên VVTX. Chọn VVTX để xem.")
    elif d.empty:st.warning("Không có dữ liệu IFS hợp lệ.")
    else:
        st.caption("VIS IFS gốc, tín hiệu sương mù, lớp mây lấy mẫu và kịch bản chuyển tải khối khí theo địa hình. Không có xác suất MOS.")
        try:
            with st.spinner("Đang đọc tám điểm thượng lưu IFS…"):upwind=get_upwind()
        except Exception:upwind={}
        if not upwind:st.warning("Không có dữ liệu thượng lưu hợp lệ. Không tính kịch bản VIS địa hình.")
        else:st.success(f"Đã đọc {len(upwind)}/8 sector thượng lưu · cách ARP 15 km")
        radius=st.slider("Bán kính giọt giả định (µm) — kịch bản quang học",min_value=3,max_value=30,value=10,step=1)
        st.caption("10 µm là lựa chọn minh họa có thể thay đổi, không phải hệ số VVTX được huấn luyện. Mô hình khối khí đoạn nhiệt ẩm lý tưởng, không có trộn, mưa rơi hoặc trao đổi nhiệt bề mặt.")
        guidance=hourly_guidance(result['rows'],prof,grid_z,dem,upwind,radius)
        g=frame(guidance,horizon)
        cur=g.iloc[min(selected,len(g)-1)].to_dict()
        st.markdown("#### Tín hiệu tại giờ đang chọn")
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
        st.markdown("#### Bảng từng giờ")
        names3={'Giờ ICT':'Giờ ICT','fog_status':'Tín hiệu sương mù','low_cloud_screen':'Mây thấp (sàng lọc)','vis_ifs_m':'VIS IFS (m)','vis_terrain_scenario_m':'VIS kịch bản (m)','parcel_mor_m':'MOR khối khí (m)','parcel_lwc_gm3':'LWC (g/m³)','cloud_candidate_lower_ft':'Mây cận dưới (ft)','cloud_candidate_upper_ft':'Mây cận trên (ft)','lcl_ft_agl':'LCL (ft)','rh_pct':'RH (%)','wind_kt':'Gió (kt)','precip_mm':'Mưa (mm/h trước)','pbl_m':'PBL (m)','parcel_status':'Trạng thái khối khí','upwind_bearing_deg':'Hướng thượng lưu (°)','parcel_dz_m':'Δz (m)'}
        st.dataframe(g[list(names3)].rename(columns=names3),hide_index=True,height=450)
        st.download_button("Tải CSV chẩn đoán từng giờ",g.to_csv(index=False),f"VVTX_Physics_V27_r{radius}um.csv","text/csv")
        with st.expander("Cách đọc trạng thái và điều kiện áp dụng"):
            st.markdown("IFS mã 45/48: tín hiệu từ mã thời tiết mô hình, không phải METAR. VIS < 1000 m + RH ≥ 95% + không mưa: sàng lọc gần bão hòa. Hỗ trợ bức xạ: bức xạ sóng ngắn bằng 0 trong giờ trước, T giảm trong 1 giờ, RH ≥95%, không mưa, gió ≤8 kt. Đây là ngưỡng nghiên cứu, không phải hệ số fit VVTX. DIRECTION_MISMATCH / NO_UPWIND / NO_SECTOR: không đủ thông tin để chuyển tải. NO_CONDENSATE: khối khí giả định không tạo nước lỏng. Không suy ra loại sương mù thực tế hoặc xác suất.")
with terrain:
    st.subheader("Tầm nhìn và trần mây")
    if d.empty:st.info("Chưa có dữ liệu mô hình.")
    else:
        vis=r.get('visibility');beta=extinction_from_visibility(vis)
        metric_grid([('VIS mô hình',n(vis,'m',0)),('Suy giảm quang tương đương',n(beta,'m⁻¹',6)),('Mây thấp IFS',n(r.get('cloud_cover_low'),'%',0))])
        st.caption("β = −ln(0,05)/VIS; chỉ là hệ số tương đương MOR, không khẳng định VIS mô hình là MOR quan trắc. Không cộng thêm sương mù vào VIS mặc định.")
        if code=='VVTX':
            p=prof.get(r.get('valid_utc'),[])
            cd=cloud_diagnostic(p,19,grid_z)
            st.markdown("#### Lớp mây tiềm năng theo profile")
            if cd['status']=='MODEL_LAYER_CANDIDATE':
                lower=n(cd['lower_ft'],'ft',0);upper=n(cd['upper_ft'],'ft',0)
                st.info(f"Khoảng lấy mẫu model tầng mây đầu tiên: {lower} — {upper} AGL · {cd['pressure_hpa']} hPa · phân suất mây {cd['fraction_pct']}%. Cận dưới thiếu nếu không có mẫu bên dưới.")
            elif cd['status']=='NO_SAMPLED_LAYER':st.info("Không thấy tầng vượt ngưỡng tại các mức đã lấy mẫu; không có nghĩa trời quang hoặc không có ceiling.")
            else:st.warning("Không đủ profile cao không để chẩn đoán lớp mây.")
            st.caption("Profile ECMWF IFS 0,25° (1000/925/850/700 hPa), riêng với IFS 9 km. Ngưỡng nghiên cứu 62,5% không phải BKN/OVC tại sân bay. LCL không phải ceiling.")
            if p:st.dataframe(pd.DataFrame(p).rename(columns={'p':'hPa','z':'Cao độ MSL (m)','t':'T (°C)','rh':'RH (%)','cloud':'Mây (%)','wind':'Gió (kt)','dir':'Hướng (°)'}),hide_index=True)
            st.markdown("#### Địa hình VVTX")
            geo=terrain_diagnostic(dem,r.get('wind_direction_10m'),r.get('wind_speed_10m'),p,grid_z)
            if geo:
                metric_grid([('Hướng thượng lưu',n(geo['bearing_deg'],'°',1)),('Nền cao nhất lấy mẫu',n(geo['ridge_msl_m'],'m MSL',0)),('Chênh cao so ARP',n(geo['relief_m'],'m',0)),('Khoảng cách điểm cao',n(geo['ridge_distance_km'],'km',0)),('w động học (sườn đến sân)',n(geo['kinematic_w_ms'],'m/s',3)),('Fr hướng tâm (proxy)',n(geo['fr_radial'],'',2))])
                if geo.get('n2_s2') is not None:st.caption(f"N² khô = {geo['n2_s2']:.3e} s⁻², lớp {geo['bottom_m']:.0f}–{geo['top_m']:.0f} m MSL. Fr chỉ hiện khi lớp ổn định kẹp độ cao điểm cản.")
            else:st.info("Gió lặng hoặc thiếu hướng; không xác định được địa hình thượng lưu.")
            points=pd.DataFrame([x for x in dem['points'] if x['km']>0]);pts=points.pivot(index='bearing',columns='km',values='elevation_m').rename(columns=lambda x:f'{x:g} km')
            st.line_chart(pts,height=220,x_label='Phương vị Bắc thực (°)',y_label='Cao độ (m MSL)')
            st.caption("DEM Copernicus GLO-90 qua Open-Meteo, 49 điểm lấy mẫu 23/12/2026; 16 hướng × 5/15/30 km. Giá trị cao nhất chỉ trong mẫu, không phải đỉnh địa hình tuyệt đối. w = U·Δh/Δx; Fr hướng tâm là proxy, không dự báo rotor hay mức độ nguy hiểm.")
        else:st.info("Chẩn đoán DEM và profile hiện chỉ cấu hình ưu tiên VVTX.")
        with st.expander("Thử độ nhạy quang học sương mù (kịch bản, không phải dự báo)"):
            st.caption("Chọn LWC và bán kính giọt giả định. Không dùng kết quả này để thay VIS IFS; cộng extinction chỉ hợp lệ nếu thành phần độc lập và chưa được tính trong IFS.")
            a1,a2=st.columns(2)
            lwc=a1.number_input("LWC giả định (g/m³)",min_value=0.,max_value=2.,value=0.,step=.01)
            radius=a2.number_input("Bán kính giọt giả định (µm)",min_value=1.,max_value=50.,value=10.,step=1.)
            o=optical_scenario(vis,lwc,radius)
            metric_grid([('MOR do giọt giả định',n(o['mor_droplet_m'],'m',0)),('MOR nếu cộng độc lập',n(o['mor_if_independent_m'],'m',0))])
            st.caption("βgiọt = 3LWC/(2ρw re), ρw = 1000 kg/m³, hiệu suất triệt tiêu ≈2. Không có LWC mô hình/quan trắc nên không có hiệu chỉnh VIS tự động.")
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
                st.dataframe(old_d,hide_index=True);st.download_button("Tải CSV sản phẩm",old_d.to_csv(index=False),f"{code}_legacy.csv","text/csv")
        except Exception as exc:st.warning(f"Không đọc được kho ({type(exc).__name__}); không sửa bảng nguồn.")
with science:
    st.subheader("Phương pháp và giới hạn")
    st.markdown("- Vật lý: Magnus pha nước, Bolton LCL, khí lý tưởng ẩm, ISA; quang học MOR và triệt tiêu giọt; nhiệt độ thế và N² khô; địa hình DEM.\n- Tầm nhìn nguồn vẫn là IFS nguyên bản. Kịch bản khối khí thượng lưu theo từng giờ được hiển thị riêng, không tự động thay VIS; không cộng extinction.\n- Trần mây chưa xác định; khoảng lớp mây từ profile không phải ceiling sân bay.\n- MOS chưa huấn luyện; không áp dụng hệ số cũ, không công bố RMSE/MAE/POD/FAR khi thiếu đối chứng.\n- Không suy diễn RVR, LLWS, microburst, icing, dông hoặc cảnh báo khai thác từ dữ liệu không đủ.")
    st.markdown("[ECMWF Forecast API](https://open-meteo.com/en/docs/ecmwf-api) · [Copernicus DEM qua Elevation API](https://open-meteo.com/en/docs/elevation-api) · [FAA AIM 7-1-14](https://www.faa.gov/air_traffic/publications/aim_html/chap7_section_1.html) · [AIP VVTX 19/03/2026](https://aim.vatm.vn/images/stories/vnaic.vn/SanPhamDichVu/AIPVietNam/AIP/2026-03-19-AIRAC/html/eAIP/VV-AD-2.VVTX-en-GB.html)")
st.caption("DUBAO · Physics-MOS V2.7 · Dữ liệu mô hình nghiên cứu · Không phục vụ quyết định khai thác bay.")
