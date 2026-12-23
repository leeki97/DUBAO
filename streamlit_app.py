"""DUBAO V2.5 research UI. Legacy SANBAY app.py remains available separately."""
from pathlib import Path
from datetime import datetime,timezone
import os,json
import pandas as pd
import streamlit as st
from physics_mos_v2.v25 import parse_ifs
from dubao_sources import fetch_ifs,fetch_products,decode_product
st.set_page_config(page_title="DUBAO • Aviation Weather",page_icon="✈",layout="wide")
st.title("DUBAO | Khí tượng hàng không")
st.caption("Physics-MOS V2.5 · Physics-Only · Nghiên cứu, không thay thế METAR / TAF / cảnh báo chính thức")
sites={a['code']:a for a in json.loads((Path(__file__).parent/'airports_v25.json').read_text())}
with st.sidebar:
    code=st.selectbox("Sân bay",list(sites),format_func=lambda c:f"{c} · {sites[c]['name']}")
    horizon=st.select_slider("Thời hạn theo giờ",options=[24,48,72],value=48)
    if st.button("Tải lại dữ liệu",type="primary"): st.cache_data.clear()
    st.caption("VVTX: tọa độ ARP, cao 19 m và hướng thực đường băng theo AIP 19/03/2026. Các sân bay khác từ SANBAY, chưa kiểm chứng AIP.")
@st.cache_data(ttl=300,max_entries=64,show_spinner=False)
def get_live(lat,lon,icao): return parse_ifs(fetch_ifs(lat,lon),icao)
@st.cache_data(ttl=300,max_entries=64,show_spinner=False)
def get_old(url,key,icao):
    p=fetch_products(url,key,icao)
    return p['name'],p['captured'],decode_product(p['body'])
def setting(name):
    if os.getenv(name): return os.environ[name]
    try: return st.secrets.get(name,'')
    except Exception: return ''
def frame(rows,h):
    d=pd.DataFrame(rows)
    if d.empty:return d
    d['Giờ ICT']=pd.to_datetime(d['valid_utc'],utc=True).dt.tz_convert('Asia/Ho_Chi_Minh')
    return d[d['Giờ ICT']>=pd.Timestamp.now(tz='Asia/Ho_Chi_Minh').floor('h')].head(h)
def n(v,unit='',digits=1):
    return f"{v:,.{digits}f} {unit}" if pd.notna(v) else '—'
live,old,science=st.tabs(["Dự báo vật lý IFS","Kho SANBAY / Supabase","Phương pháp & kiểm định"])
a=sites[code]
with live:
    st.subheader(a['name'])
    st.caption(f"Điểm yêu cầu {a['lat']:.4f}°N, {a['lon']:.4f}°E · Nguồn ECMWF IFS qua Open-Meteo")
    try:
        with st.spinner("Đang đọc IFS…"): result=get_live(a['lat'],a['lon'],code)
        d=frame(result['rows'],horizon)
        if d.empty: st.warning("Không có giờ dự báo còn hiệu lực.")
        else:
            st.info("IFS chưa hiệu chỉnh MOS. API liên tục không cung cấp mã phiên khởi tạo đáng tin cậy cho kiểm định lead-time.")
            r=d.iloc[0]
            cols=st.columns(5)
            for col,label,k,unit,p in zip(cols,['Tầm nhìn IFS','Gió 10 m','Nhiệt độ','Độ ẩm','LCL'],['visibility','wind_speed_10m','temperature_2m','rh_pct','lcl_ft_agl'],['m','kt','°C','%','ft AGL'],[0,1,1,1,0]): col.metric(label,n(r[k],unit,p))
            choices={'Tầm nhìn (m)':'visibility','Nhiệt độ (°C)':'temperature_2m','Gió (kt)':'wind_speed_10m','Độ cao LCL (ft)':'lcl_ft_agl'}
            choice=st.selectbox("Biểu đồ",list(choices))
            st.line_chart(d.set_index('Giờ ICT')[choices[choice]],height=260)
            st.markdown("#### Chẩn đoán lớp thấp")
            row_i=st.selectbox("Giờ dự báo",list(range(len(d))),format_func=lambda i:d.iloc[i]['Giờ ICT'].strftime('%d/%m %H:%M ICT'))
            r=d.iloc[row_i]
            c=st.columns(4)
            for col,label,k,unit,p in zip(c,['Mật độ khí mô hình','Độ cao mật độ ISA','Áp suất mô hình','Gió giật / gió TB'],['density_kg_m3','density_altitude_ft','surface_pressure','gust_factor'],['kg/m³','ft','hPa',''],[3,0,1,2]): col.metric(label,n(r.get(k),unit,p))
            if code=='VVTX':
                st.markdown("**Thành phần gió đường băng – hướng Bắc thực**")
                st.dataframe([{'Hướng thực':heading,'Ngược (kt)':r.get(f'rwy{i}_headwind_kt'),'Xuôi (kt)':r.get(f'rwy{i}_tailwind_kt'),'Ngang (kt)':r.get(f'rwy{i}_crosswind_kt'),'Ngang khi giật (kt)':r.get(f'rwy{i}_gust_cross_kt')} for i,heading in enumerate([128.79,308.80],1)],hide_index=True)
            st.caption("LCL không phải ceiling. Mật độ ISA tại điểm mô hình không phải hiệu năng sân bay; gió giật ngang giả định cùng hướng trung bình. Không suy diễn LLWS, RVR, microburst, icing, TS khi thiếu dữ liệu.")
            if result['qc']: st.warning("Có trường thiếu hoặc ngoài miền kiểm tra; để trống thay vì tự điền.")
            with st.expander("Kiểm tra dữ liệu và điểm lưới"): st.json({k:v for k,v in result.items() if k!='rows'})
            st.dataframe(d,hide_index=True)
            st.download_button("Tải CSV dự báo",d.to_csv(index=False),f"{code}_IFS_Physics_V25.csv","text/csv")
    except Exception as exc:
        st.error(f"Không tải được IFS ({type(exc).__name__}). Không thay bằng giá trị giả lập.")
with old:
    st.subheader("Sản phẩm đã lưu của SANBAY")
    st.caption("Chỉ đọc dữ liệu công khai đã xử lý. Không coi tầm nhìn gốc của sản phẩm này là IFS thuần; không dùng để kiểm định MOS.")
    u,k=setting("SUPABASE_URL"),setting("SUPABASE_PUBLISHABLE_KEY")
    if not u or not k: st.warning("Chưa cấu hình Supabase publishable key trong Streamlit Secrets.")
    else:
        try:
            with st.spinner("Đang đọc Supabase…"): name,captured,rows=get_old(u,k,code)
            st.success("Đã đọc kho sản phẩm Supabase (read-only).")
            st.write("Tên sản phẩm:",name,"| Giờ ghi:",captured)
            d=frame(rows,horizon)
            if d.empty: st.warning("Không còn giờ dự báo hiện tại trong phiên đã lưu.")
            else:
                st.line_chart(d.set_index("Giờ ICT")[["vis_raw_m","vis_processed_m"]],height=260)
                st.dataframe(d,hide_index=True);st.download_button("Tải CSV sản phẩm",d.to_csv(index=False),f"{code}_legacy.csv","text/csv")
        except Exception as exc: st.warning(f"Không đọc được kho ({type(exc).__name__}); không sửa bảng nguồn.")
with science:
    st.subheader("Trạng thái phương pháp")
    st.markdown("- Vật lý chuẩn: Magnus (pha nước), Bolton LCL, khí lý tưởng ẩm, ISA và phân giải vectơ gió.\n- MOS: **chưa huấn luyện**. Không sử dụng hệ số cũ hoặc số liệu giả lập để tạo kết quả V2.5.\n- Tầm nhìn: trường IFS nguyên bản. Không áp dụng hiệu chỉnh địa hình thực nghiệm khi chưa có dữ liệu.\n- Không công bố RMSE, MAE, POD, FAR, CSI, ETS hoặc Brier khi thiếu đối chứng.\n- Kho IFS riêng trong Supabase lưu từng phiên, không phải quan trắc. Streamlit không có quyền truy cập kho riêng.")
    st.markdown("[ECMWF IFS qua Open-Meteo](https://open-meteo.com/en/docs/ecmwf-api) · [Single Runs API](https://open-meteo.com/en/docs/single-runs-api)")
