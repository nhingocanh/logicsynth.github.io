# LogicSynth v2.0 · VJU 35

Từ bảng chân lý hoặc hàm Boolean đến SOP/POS, sơ đồ cổng, mô phỏng thời gian và Verilog. Giữ giao diện v1.1. Kết hợp nền VJU P0 với thư viện thuật toán, CLI, bộ kiểm thử và chứng minh Lean của LogicSynth_DeTai35.

## Chạy từ mã nguồn

Cài Python 3.12, Node.js 22 kèm npm và kết nối mạng lần đầu. Giải nén, mở thư mục chứa README này.

- Windows chạy `START_LOGICSYNTH.bat`. Nếu vừa sửa frontend, chạy lại `powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\start.ps1` để build.
- Linux hoặc macOS chạy `bash scripts/start.sh`, dùng `bash scripts/run.sh` cho các lần sau.
- Docker có thể dùng `docker compose up --build`. Chưa xác minh Docker và Windows trong phiên kiểm tra Linux.

Truy cập http://127.0.0.1:8000 và xem OpenAPI ở /docs. Ứng dụng không yêu cầu tài khoản. Sau cài đặt có thể chạy offline. Backend và frontend dùng chung origin. Mở riêng index.html hoặc dùng GitHub Pages sẽ thiếu API. Không đưa node_modules, .venv hoặc dist lên Git.

## Điều khiển v2.0

- Trên màn hình rộng từ 1200 px, kéo đường phân cách bên trái hoặc phải. Dùng Tab và phím mũi tên để chỉnh độ rộng, giữ Shift để thay đổi nhanh hơn. Nhấp đúp hoặc nhấn Enter để khôi phục. Trình duyệt lưu kích thước riêng cho mỗi bên.
- Trong phần chi phí và độ trễ cổng, kéo ngang trên giá trị để chỉnh từng 0,1 hoặc giữ Shift để chỉnh từng đơn vị. Có thể nhập số trực tiếp. Chạy lại để áp dụng.
- Trên sơ đồ, kéo cổng để sắp xếp, kéo nền để di chuyển, kéo phần trăm thu phóng để đổi tỷ lệ. Nhấp đúp vào phần trăm để vừa khung.
- Mở tệp JSON, CSV hoặc PLA bằng nút nhập dự án. PLA mặc định dùng kiểu fd của Espresso. Web hỗ trợ 1–16 đầu vào và tối đa 16 đầu ra.
- Chế độ Tự động dùng bảng phủ bitmask cho tối đa 512 cột và 256 ứng viên khi còn thời gian. Nếu vượt giới hạn, ứng dụng dùng nhánh cận có giới hạn tài nguyên. Hàm mục tiêu có ba tùy chọn gồm ưu tiên literal, ưu tiên số term và tổng hai đại lượng.
- Với SOP đến 6 biến có cặp ON kề nhau chưa được phủ chung, ứng dụng thêm cube phủ cặp đó vào mạch đối chiếu, kiểm tra tương đương và hiển thị sóng Bù cùng trục thời gian khi cả hai sơ đồ có tối đa 500 nút. Bản bù phục vụ so sánh hazard tĩnh 1 khi một đầu vào thay đổi. Mã Verilog xuất từ web vẫn là mạch đang chọn.

## Dòng lệnh

Sau khi cài các thư viện Python, chạy tại thư mục gốc bằng Python của môi trường đã cài đặt.

```bash
python -m logicsynth.cli -n 3 --maxterms 0,2,4 --form POS --library nor
python -m logicsynth.cli --pla benchmarks/data/rd53.pla --objective literals --json
python -m logicsynth.cli -n 3 -m 1,3,6,7 --verilog out.v --testbench tb.v
```

Web dùng /api/analyze và /api/simulate với netlist thực tế. API tương thích /api/synthesize và CLI duy trì định dạng của Đề tài 35. Với yêu cầu cũ chứa mode, /api/simulate chỉ so sánh SOP một đầu ra theo trễ đơn vị và từ chối POS hoặc nhiều đầu ra. Tùy chọn greedy của CLI chỉ áp dụng cho chế độ cũ trên bài nhỏ tối ưu literal.

## Demo 90 giây

1. Nhập `F=AB+A'C` trong Nhập hàm Bool. Chọn SOP, AND/OR/NOT, delay từng cổng bằng 1, nhấn Chạy.
2. Mở Mạch logic. Bật B, C, A theo thứ tự rồi tắt A. Đợi mỗi lần chuyển ổn định. Cuộn xuống ngay dưới sơ đồ.
3. Trên giản đồ, A đổi tại t=1. AB giảm ở 2, A'C tăng ở 3 và F xuống 0 trong [3,4). Tua đến 3,5 để thấy mức thấp trên mạch, rồi chọn Về cuối. Xung vẫn xuất hiện dù bảng chân lý ổn định đúng.
4. Đặt trễ NOT bằng 0, áp dụng lại cấu hình và lặp lại. Hai nhánh đến đồng thời, xung biến mất. Độ trễ là đơn vị mô hình, không phải đo phần cứng.

Mô hình transport tính các cạnh của netlist theo thứ tự tô-pô, gom cạnh cùng thời điểm trước khi tính cổng. Độ phân giải 10⁻⁶, tối đa 20.000 sự kiện, sơ đồ tương tác đến 500 nút. Chỉ xét lần đổi gần nhất từ trạng thái ổn định, không mô phỏng quán tính, nhiễu hay nhiều lần bấm chồng lấn. X trên bảng là điều kiện không ràng buộc, không phải mức điện áp. Một chuyển tiếp không có xung không chứng minh mạch miễn hazard.

## Kiểm thử và đối chứng

Trong môi trường Python đã kích hoạt, cài `python -m pip install -r requirements-dev.txt` rồi `python -m playwright install --with-deps chromium`. Cài Yosys, Icarus Verilog (iverilog, vvp) và elan cho Lean v4.19.0. Trong lean chạy `lake build`. Không cần Mathlib. Phần logic không phụ thuộc Espresso.

Lấy mã tham chiếu từ https://github.com/classabbyamp/espresso-logic tại commit 85265139e9598852f9388d293658a1977a829a01. Chạy make trong espresso-src, đặt biến môi trường ESPRESSO trỏ tới đường dẫn tuyệt đối bin/espresso. Nguồn, ngày và giới hạn giấy phép xem benchmarks/data/NOTICE.txt. 30 PLA từ tlex và examples được đếm theo literal đầu vào trên mỗi cube phân biệt. Để tái lập toàn bộ trên Linux, chạy từ thư mục gốc

```bash
ESPRESSO=/absolute/path/to/espresso bash scripts/reproduce.sh
```

Mỗi mạch chạy 5 lần. Ngân sách tìm kiếm LogicSynth là 0,75 giây mỗi lần, thời gian tổng có thể dài hơn do dựng và kiểm tra nghiệm. Espresso tính cả khởi tạo tiến trình. Xem cột trạng thái tối ưu riêng với kết quả tương đương.

Lệnh tạo bằng chứng cục bộ trong evidence, docs và benchmarks, cập nhật dữ liệu thực nghiệm dashboard. Thời gian phụ thuộc máy. Nếu chỉ kiểm thử nhanh, dùng `python -m pytest tests` và `cd frontend && npm ci && npm test && npm run build`. Icarus thiếu sẽ làm bỏ qua kiểm thử HDL chuyên biệt, không đủ để nghiệm thu đầy đủ.

## Cấu trúc và giới hạn

- backend/engine chứa parser, QM, hai bộ giải phủ và Karnaugh. backend/circuit.py, verification.py, verilog.py thực hiện ánh xạ, kiểm chứng và xuất mã. backend/main.py cung cấp API.
- frontend/src/main.tsx quản lý workspace, timing.ts tính chuyển tiếp, TimingPanel.tsx vẽ sóng. scripts/check_hazard.py kiểm tra thao tác trên browser. tests/test_academic.py dùng oracle độc lập.
- Biến đầu tiên là MSB. Với nhiều đầu ra, khai báo dont_care theo từng output. Tối ưu literal rồi số term. Chi phí cổng dùng để so sánh các netlist. Tối ưu chung đầy đủ giới hạn n≤7 và ngân sách. pool_optimal chỉ là tối ưu trên tập ứng viên hạn chế. Chỉ proven_optimal xác nhận tối ưu toàn cục trong mô hình đã chọn. N1 kiểm chứng mọi hàng cho từng đầu vào được xử lý, không hứa tối giản chính xác mọi hàm n=16.
- Dự án lưu ở trình duyệt. Xuất JSON trước khi đổi thiết bị.

## Đưa lên GitHub và review

Giữ lịch sử Git của nhóm nếu đã có. Sao chép nội dung thư mục này vào thư mục gốc của bản clone, bao gồm .github và .gitignore. Tạo nhánh riêng, kiểm tra git diff, chỉ stage các tệp liên quan và commit bằng tài khoản thật. Push nhánh, mở pull request theo mẫu. Nếu tạo kho mới, khởi tạo main với README trước để có nhánh đích. Không upload tệp ZIP làm mã nguồn.

Bảo vệ main, yêu cầu ít nhất một người khác duyệt và các job core, frontend, browser, formal thành công. Người duyệt tải nhánh, đối chiếu test, chạy lại ca lỗi, kiểm tra giải thích toán, xác nhận không còn chỗ trống trong Lean rồi review trên GitHub. Sau khi được duyệt mới merge. Chỉ gắn tag v2.0 vào bản nộp thực tế khi thống nhất, không ghi đè tag có sẵn. Giữ lịch sử phân công và khai báo AI theo quy định môn học.
