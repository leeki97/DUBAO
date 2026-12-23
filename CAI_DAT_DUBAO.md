# DUBAO — bản sao SANBAY độc lập

Nguồn: https://github.com/leeki97/SANBAY tại commit `1911ccf07031144f5e87faafc0172020692259dc`.

Mã Python, Streamlit, giao diện panel, tài liệu và kiểm thử giữ nguyên theo nguồn. Đây là bản SANBAY gốc tại commit trên, **không phải phiên bản website Physics-MOS V2.5**.

## Chạy web Streamlit

```bash
python -m pip install -r requirements.txt
streamlit run app.py
```

Trên Streamlit Community Cloud chọn repo `leeki97/DUBAO`, nhánh `main`, entrypoint `app.py`. Trong Settings → Secrets cấu hình `SUPABASE_URL` và `SUPABASE_PUBLISHABLE_KEY` (chỉ khóa đọc công khai), không commit tệp bí mật.

## Workflow dự báo

Workflow `.github/workflows/forecast.yml` giữ nguyên lịch và các đầu vào từ SANBAY, nhưng được khóa bởi Repository variable `DUBAO_FORECAST_ENABLED`. Mặc định job bỏ qua; không chạy ghi dữ liệu vào cùng bảng sản phẩm đang dùng bởi SANBAY.

1. Cấu hình dự án hoặc bảng sản phẩm riêng, theo `CAI_DAT_TACH_REPO.md`.
2. Cài Repository secrets `SUPABASE_URL`, `SUPABASE_SECRET_KEY`; nếu kho gốc khác dự án, thêm `SANBAY_RAW_SUPABASE_URL`, `SANBAY_RAW_SUPABASE_SECRET_KEY`. Không đưa khóa bí mật vào code hoặc web.
3. Chỉ khi đã xác nhận kho sản phẩm cách ly, đặt variable `DUBAO_FORECAST_ENABLED=true`.
4. Chạy workflow thủ công với codes=VVTX, xem log, kiểm tra kết quả trước khi dùng tự động.

Không sao chép lịch sử Git, secrets, cài đặt Streamlit hoặc dữ liệu Supabase. Dự báo nghiên cứu chưa kiểm định độc lập; không thay thế bản tin khí tượng hàng không chính thức.
