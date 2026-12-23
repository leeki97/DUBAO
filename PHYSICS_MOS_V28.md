# DUBAO Physics-MOS V2.8 — 22 điểm SANBAY
23/12/2026. Nghiên cứu, không cần quan trắc; chưa kiểm định khí tượng thực tế.
Danh mục đúng 22 điểm của airports.py / airports_v25.json (gồm sân bay dân dụng và quân sự, không phải danh sách 22 cảng hàng không dân dụng quốc gia). Giữ nguyên tên, mã, tọa độ cũ; ngoài VVTX chưa xác minh từng ARP hoặc runway từ AIP. Không thay SANBAY, không ghi Supabase.

## Đối chiếu legacy
Đọc meteorology.py (`_fog_trend_strength`, `calibrate_visibility_and_wind`, `process_forecast_models`), synoptic.py/circulation.py (logic hoàn lưu, nhận diện nhiều điểm), visibility_regions.py/visibility_stations.py (chỉ mô hình tại trạm tương ứng), airports.py. Kế thừa danh mục, ý tưởng xu thế ẩm/gió/hoàn lưu, phân nhóm địa hình và kho sản phẩm cũ. Không tái sử dụng các boost VIS 1800–4200 m, cận VIS, fog_bias_km, wind_cap_kmh, hệ số mùa 1.2/1.25, cây hồi quy thiếu hồ sơ huấn luyện/đánh giá độc lập. Không áp dụng mô hình trạm khác cho sân bay không có quan trắc. Kho cũ chỉ đối chiếu theo UTC cùng giờ dự báo; chu kỳ có thể khác, không phải đối chứng.
 
## Kiến trúc
- Nền: IFS 9 km tại mỗi điểm, 24/48/72 giờ (UTC -> ICT); giữ VIS, nhiệt độ, Td, tốc độ/hướng/gió giật, phân suất mây thấp, mưa, mã WMO, CAPE, MSLP, PBL. Mã WMO là sản phẩm dẫn xuất của API, không phải mã METAR. CAPE không xác định có dông.
- Độ cao: VVTX ARP 19 m AIP đã kiểm tra V2.6. Các điểm còn lại chỉ DEM GLO-90 tại tọa độ danh mục, không phải cao độ ARP xác minh. Profile 0.25° lấy 1000,975,950,925,900,850,700 hPa, nếu API từ chối dùng 1000,925,850,700. Loại mức dưới địa hình; khoảng giữa các mẫu phân suất mây >=62.5% cho ứng viên lớp đầu tiên, không phải đáy/trần mây BKN/OVC chính thức. LCL Bolton chỉ cho khối khí nâng đoạn nhiệt.
- DEM 8 hướng mỗi 45°, 5/15/30 km + tâm (25 điểm); VVTX giữ mẫu 49 điểm. Tám điểm thượng lưu 15 km, WMO gió từ hướng đến, chọn sector gần nhất, kiểm tra tương hợp ±45°. Dịch chuyển khối khí theo phương pháp V2.7 (p1, T*, q_total, điều chỉnh bão hòa, LWC); dùng cao độ điểm IFS nguồn và cao độ DEM đích, không áp lại hiệu chỉnh nhiệt độ đã có. MOR giọt = -ln(0.05)/(3 LWC / (2 rho_w re)), LWC kg/m³, re m (10 µm giả định điều chỉnh được); kịch bản min(VIS IFS,MOR), không tự thay VIS gốc, không cộng extinction. Không tính lạnh dưới 0°C, thiếu dữ liệu hay không phù hợp hướng gió. Không phỏng đoán quỹ đạo thật.
- Gió: u=-U sin(theta), v=-U cos(theta), U m/s = kt/1.943844; shear 10–100m = hypot(du,dv)/90 s^-1, gió cùng thời điểm, không phải LLWS. Tốc độ gió và giật nguồn giữ nguyên, không áp trần gió. Chênh giật = gust - U (kt) khi gust>=U. w địa hình = U tan(slope) xấp xỉ U delta_h/delta_x (m/s), Fr_proxy = U/(N H) khi hợp lệ, chưa mô phỏng dòng qua núi. Không suy diễn rotor, gió giật đường băng chưa xác minh hướng đường băng.
- Hình thế: 4 điểm cardinal ±150 km, gradient MSLP_E=(pE-pW)/3 và MSLP_N=(pN-pS)/3 (hPa/100 km); div10=(uE-uW+vN-vS)/300000 (s^-1). Sai phân trung tâm trên khoảng 300 km là proxy trường theo vùng, không dự báo tâm bão/front. Biến áp 3 giờ = MSLP(t)-MSLP(t-3h) hPa, kiểm tra UTC liên tục. Hướng 850 hPa Bắc–Đông/Nam–Tây chỉ mô tả gió, không khẳng định hoàn lưu mùa đang hoạt động; loại mức dưới model ground.  
- Mùa: 6 vùng Bắc Bộ, Bắc Trung Bộ, duyên hải Trung Bộ, cực Nam Trung Bộ, Tây Nguyên, Nam Bộ; lịch mùa định tính theo tháng ICT. Cửa sổ tháng là lựa chọn phân loại khí hậu sơ bộ, không ngưỡng hiệu chỉnh fit. Không suy luận mưa chỉ vì mùa mưa; yêu cầu trường dự báo trực tiếp. Sương mù bức xạ/bình lưu/địa hình dùng dấu hiệu V2.7. 
- Bảng mạng 22 điểm batch riêng: VIS min, max gust, max low cloud (%) trong khoảng được chọn; tải CSV giờ. Từng sân bay chọn riêng để nạp đầy đủ profile, DEM và hoàn lưu, tránh 22 lượt truy vấn extended đồng thời. Kho Supabase read-only hiện có; không sửa schema.
- Hạn chế: sản phẩm API liên tục không có chu kỳ chạy xác minh; ghép 9 km với 0.25° theo giờ, không khẳng định cùng cycle. Không dùng các ngưỡng khai thác CAT, RVR, ceiling, cảnh báo dông/icing/LLWS như số liệu quan trắc. Không có sai số thực tế hoặc xác suất MOS. Các ca test chỉ kiểm thử phần mềm, không xác nhận độ chính xác dự báo.
 
## Tài liệu
- https://open-meteo.com/en/docs/ecmwf-api
- https://open-meteo.com/en/docs (Pressure levels, WMO codes)
- https://open-meteo.com/en/docs/elevation-api
- https://openjicareport.jica.go.jp/pdf/11596897_02.pdf (phân vùng khí hậu tổng quát, không phải thống kê riêng sân bay)
- PHYSICS_MOS_V26.md và PHYSICS_MOS_V27.md (đơn vị và công thức vật lý nền).
 
## Tests
`python -m unittest discover -s tests -v`: 101 ca gồm 20 ca mới, kiểm tra danh mục 22 điểm x 12 tháng, DEM, áp suất gradient, shear, các trường hợp thiếu dữ liệu, batch mapping, cao độ mây địa phương và kịch bản ngưng kết. Xem test-results-v28.txt.
