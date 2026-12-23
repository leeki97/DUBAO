# DUBAO Physics-MOS V2.5

Chạy dashboard mới bằng `streamlit run streamlit_app.py`. App `app.py` gốc không đổi. Cài dependency từ requirements.txt của repository.

- Dữ liệu trực tiếp: ECMWF IFS qua Open-Meteo, UTC, kn; kiểm tra giờ/đơn vị/miền hợp lệ. Không giả lập.
- VVTX tọa độ ARP 19.9025, 105.4691667, cao 19 m; hướng đường băng thực 128.79/308.80 độ theo AIP 19/03/2026.
- LCL Bolton, RH Magnus pha nước, mật độ khí lý tưởng ẩm và đảo ISA. Nhiệt độ Celsius, áp suất hPa, gió kn; cao ft. Không biến LCL thành ceiling, áp suất điểm mô hình thành QNH/QFE hoặc độ cao mật độ thành hiệu năng bay.
- Không có quan trắc: MOS chưa huấn luyện. Không tự sử dụng hệ số cũ và không công bố chỉ số kiểm định.
- Supabase: chỉ đọc public.sanbay_runs bằng publishable key. Sản phẩm cũ là đối chiếu nguồn, không phải ground truth. Không đọc bảng raw riêng, không ghi Supabase, không thay đổi lịch thu thập.
- Kho riêng sanbay_research_v25.ifs_archive được bảo vệ; vẫn được lịch Supabase thu thập độc lập. Không mở quyền truy cập của kho đó cho Streamlit.

## Cấu hình Streamlit Community Cloud
Repository leeki97/DUBAO, branch main, Main file path streamlit_app.py. Trong Advanced settings → Secrets:
```toml
SUPABASE_URL = "https://<project-ref>.supabase.co"
SUPABASE_PUBLISHABLE_KEY = "sb_publishable_..."
```
Không dùng secret/service_role; không commit secrets.toml. Workflow ghi sản phẩm SANBAY sao chép vẫn bị khóa bởi biến DUBAO_FORECAST_ENABLED.

## Kiểm thử
```bash
python -m unittest discover -s tests -v
```
45 ca kiểm thử phần mềm (29 từ V2.1 và 16 mới). Không phải kiểm định dự báo quan trắc.

Nguồn: https://open-meteo.com/en/docs/ecmwf-api ; https://open-meteo.com/en/docs/single-runs-api ; https://aim.vatm.vn/images/stories/vnaic.vn/SanPhamDichVu/AIPVietNam/AIP/2026-03-19-AIRAC/html/eAIP/VV-AD-2.VVTX-en-GB.html
