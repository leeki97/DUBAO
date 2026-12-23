# DUBAO Physics-MOS V2.6 (VVTX)
Ngày 23/12/2026. Giữ nguyên app.py, bộ xử lý cũ và quyền Supabase. Entry streamlit_app.py.

## Vật lý chuẩn và giả định
* VIS IFS 9 km (m): giữ nguyên trường nguồn. Hệ số quang học tương đương MOR beta=-ln(0.05)/VIS (m^-1) nếu VIS>0. Đây là quy đổi quy ước, không phải kết luận về cảm biến hoặc RVR. VIS=0 không chia cho 0.
* Triệt tiêu giọt sương beta=3 LWC/(2 rho_w r_e), với LWC kg/m³, rho_w=1000 kg/m³, r_e m, xấp xỉ hiệu suất triệt tiêu 2 cho giọt đủ lớn. MOR=2.9957/beta. LWC và r_e do người dùng nhập là kịch bản, không phải hệ số đã huấn luyện/trường thực. Không cộng vào VIS mặc định vì nguy cơ đếm đôi sương mù. Nếu beta=0, MOR riêng không hữu hạn (để trống).
* Trần mây: LCL Bolton chỉ là độ cao ngưng kết khối khí. Profile IFS 0.25° ở 1000/925/850/700 hPa; bỏ mức dưới địa hình sân và điểm lưới. Dùng ngưỡng phân suất mây nghiên cứu 62.5% để chọn mức đầu tiên; khoảng giữa hai mức lấy mẫu không phải khoảng tin cậy hay ceiling BKN/OVC. Nếu không có mức bên dưới có dữ liệu, giữ cận dưới thiếu. Không thấy lớp tại mẫu không có nghĩa không có mây.
* DEM: Copernicus GLO-90 qua Open-Meteo Elevation API, lấy 49 điểm 23/12/2026, tâm ARP và 16 hướng mỗi 22.5° tại 5/15/30 km. Các điểm là mẫu thưa, không đảm bảo bắt được đỉnh/sườn. AIP ARP 19 m; DEM tại tâm 18 m. Không hiệu chỉnh T/pressure đã được Open-Meteo downscale lần nữa.
* Chẩn đoán địa hình: tìm hướng gần nhất hướng gió đến; H=max(0,z_max-z_ARP), độ dốc hướng vào sân từ điểm 5 km, w=U delta_h/delta_x (m/s). Không phải vận tốc thẳng đứng đo được. N²=g/theta_mean * delta_theta/delta_z (s^-2), theta=T_K (1000/p_hPa)^(Rd/cp), khô, hai mức hợp lệ đầu tiên. Fr_proxy=U_10m/(N H) chỉ khi N>0 và lớp kẹp độ cao điểm cản; không đo được U vuông góc dãy núi, không suy ra sóng núi/rotor, không làm cảnh báo. Gió lặng và trường thiếu để trống.
* Các đại lượng IFS 0.25° và 9 km tách biệt; chỉ ghép theo thời điểm UTC để hiển thị chẩn đoán, không coi cùng phiên hoặc cùng độ phân giải. Không có số liệu đối chứng nên không hiệu chỉnh residual hay công bố độ chính xác thực tế.

## Nguồn
- https://open-meteo.com/en/docs/ecmwf-api
- https://open-meteo.com/en/docs/elevation-api
- https://www.faa.gov/air_traffic/publications/aim_html/chap7_section_1.html
- https://journals.ametsoc.org/view/journals/mwre/152/2/MWR-D-23-0170.1.xml
- https://aim.vatm.vn/images/stories/vnaic.vn/SanPhamDichVu/AIPVietNam/AIP/2026-03-19-AIRAC/html/eAIP/VV-AD-2.VVTX-en-GB.html

## Kiểm thử
python -m unittest discover -s tests -v (60 ca phần mềm; không phải kiểm định khí tượng quan trắc).
