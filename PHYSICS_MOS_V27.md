# DUBAO Physics-MOS V2.7 — VVTX
23/12/2026. Bản nghiên cứu không dùng quan trắc và chưa huấn luyện MOS. Không sử dụng làm căn cứ quyết định khai thác hàng không. Không thay đổi SANBAY hoặc Supabase.

## Nguồn và đồng bộ
Open-Meteo ECMWF IFS 9 km bề mặt, các trường bức xạ sóng ngắn (W/m²), mưa tích lũy giờ trước (mm), mã WMO, PBL (m), gió 100 m (kt, °). Profile IFS 0.25° sử dụng riêng; ghép theo giờ UTC chứ không khẳng định cùng chu kỳ chạy. Tám điểm DEM Copernicus GLO-90 cách ARP VVTX 15 km, mỗi 45°; độ cao để dịch chuyển khối khí lấy từ metadata của điểm dự báo IFS, không áp thêm DEM lên nhiệt độ đã downscale. ARP 19 m. Lấy điểm gần hướng gió đến, kiểm tra gió ở điểm nguồn cùng hướng trong ±45°; gió lặng hoặc thiếu dữ liệu không tính. Chưa mô phỏng quỹ đạo hoặc độ trễ vận chuyển.

## Kịch bản nhiệt động
- Δz = z_ARP - z_source (m). Áp suất hydrostatic p1=p0 exp(-g Δz/(Rd Tv0)); p hPa; Tv0 K.
- T* = T0 (p1/p0)^(Rd/cp) (K), đoạn nhiệt khô. q_total = q(Td,p0), kg/kg, giả thiết không có nước lỏng ban đầu.
- Nếu chưa bão hòa: qv=q_total, ql=0. Nếu bão hòa: giải cp(T−T*) + Lv(qsat(T,p1)−q_total)=0 bằng chia đôi; ql=max(0,q_total−qsat). cp=1004 J/(kg K), Lv≈2.5e6 J/kg (xấp xỉ hằng), Rd≈287 J/(kg K).
- LWC = rho_air ql (kg/m³; hiển thị g/m³); rho=p/(Rd T(1+0.608 qv−ql)), áp suất Pa.
- Giả thiết cân bằng ẩm tức thì ở áp suất cuối, không entrainment, không lắng giọt, không trao đổi nhiệt với mặt đất, không băng; giới hạn đầu vào và dịch chuyển 1500 m là hàng rào kiểm tra số chứ không là tuyên bố miền sai số. Không tính khi dịch chuyển khô cho T<0°C. Không có kết quả từ khối khí không có nghĩa trời quang.

## Quang học và tầm nhìn
beta = 3 LWC/(2 rho_water re) (m^-1), rho_water≈1000 kg/m³, re (m). MOR=−ln(0.05)/beta (m); hiệu suất triệt tiêu xấp xỉ 2. Bán kính giọt mặc định 10 µm chỉ là giả định kịch bản, chỉnh được. Kịch bản thấp min(VIS_IFS, MOR_parcel) chỉ hiển thị khi có ngưng kết; không gộp beta với VIS nền (rủi ro đếm đôi). Đây không phải cận tin cậy, không phải VIS đã hiệu chuẩn và không phải RVR. Nếu không đủ dữ liệu hiển thị thiếu, không bịa số. VIS IFS gốc luôn giữ nguyên.

## Sàng lọc từng giờ
- Mã WMO 45/48 từ IFS, VIS <1000 m (ngưỡng sương mù theo quy ước), RH≥95%, không mưa, hạ nhiệt so với giờ trước, SW=0 và gió≤8 kt cho tín hiệu hỗ trợ bức xạ. Hai ngưỡng RH/gió là điều kiện sàng lọc minh bạch chưa hiệu chuẩn, không phải xác suất hay tiêu chí xác nhận. SW=0 không tự chứng minh cân bằng bức xạ âm; chưa có thông lượng bề mặt. Mưa/VIS thấp có thể có nhiều nguyên nhân.
- Kịch bản địa hình dựa vào nhiệt động ở trên; không kết luận loại sương mù. Các dấu hiệu được hiển thị riêng để không cộng hiệu chỉnh trùng.
- LCL (ft AGL) không đồng nhất trần mây. Chẩn đoán profile V2.6 dùng mức áp suất mẫu ở trên địa hình, ngưỡng phân suất mây 62.5% là sàng lọc; hiển thị khoảng cao độ mẫu, không phải BKN/OVC từ cảm biến. Mốc 1000 ft chỉ sàng lọc mây thấp, không kết luận minima. Thiếu mẫu dưới không gán 0 ft.
- Địa hình: giữ w xấp xỉ động học và Fr_proxy V2.6, không suy ra cảnh báo rotor/LLWS. Không sử dụng lại để nhân VIS lần hai.

## Tài liệu
- https://open-meteo.com/en/docs/ecmwf-api
- https://open-meteo.com/en/docs/elevation-api
- https://www.weather.gov/safety/fog
- https://www.faa.gov/air_traffic/publications/aim_html/chap7_section_1.html
- PHYSICS_MOS_V26.md — chi tiết profile, DEM và MOR.

## Kiểm thử và giới hạn
Chạy python -m unittest discover -s tests -v. 81 kiểm thử phần mềm gồm 21 ca V2.7 mới, xem test-results-v27.txt. Không phải kiểm định dự báo bằng METAR/AWOS; không công bố RMSE, POD, FAR, xác suất hoặc độ chính xác nếu không có quan trắc. Mọi hiệu chỉnh residual MOS vẫn tắt. 
