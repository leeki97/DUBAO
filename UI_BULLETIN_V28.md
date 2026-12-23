# DUBAO V2.8 — Giao diện di động & bản tin
- Bảng mặc định Gọn hiển thị 5 cột trên màn hình nhỏ, có chú thích lượng mây, gió giật; chế độ chuyên sâu cuộn ngang, giữ cột giờ. Các trường thiếu không thay bằng số giả. Màu VIS chỉ hỗ trợ đọc, không phải minima.
- Bản tin riêng từng sân bay có nhận định bối cảnh mùa/địa hình, MSLP, hướng 850 hPa nếu có, gradient vùng đã tính ở V2.8, diễn biến 4 khoảng giờ ICT và khoảng giờ có mã WMO sương mù/mưa/dông. Dùng chỉ các giờ hợp lệ trong cửa sổ 24/48/72h, không ngoại suy ngày thiếu, không gọi tổng mưa là lượng mưa cả ngày nếu chỉ có vài giờ. 
- Tab 22 sân bay: batch IFS 9 km bổ sung áp suất, mưa, Td; RH Magnus nếu hợp lệ. Batch IFS 0.25° riêng lấy gió và cao độ 850 hPa; lọc mức dưới cao độ model; ghép code + UTC, không giả định cùng cycle. API có thể nội suy theo giờ từ dữ liệu cao không 3 giờ. Nếu nguồn 850 hPa lỗi, dùng trường nền và ghi thiếu. Tải bản tin TXT tất cả sân bay có dữ liệu; ghi tên sân bay thiếu.
- Hình thế là tổng hợp có căn cứ từ trường mô hình, không phải chẩn đoán chính thức front, áp thấp nhiệt đới, bão hoặc xác suất. Không thay đổi công thức vật lý V2.8, không huấn luyện MOS, không ghi Supabase/SANBAY.
- Tài liệu: https://open-meteo.com/en/docs/ecmwf-api ; PHYSICS_MOS_V28.md.
- Kiểm thử Python: 126 ca, gồm 14 ca bản tin mới. Không phải kiểm định dự báo khí tượng thực tế.
