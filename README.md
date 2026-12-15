# Xây dựng ứng dụng hỗ trợ ôn tập bằng Flashcard và theo dõi tiến độ học tập
*Bài tập lớn môn Lập trình Python - Nhóm 5 - Lớp Sư phạm Tin K1*

## 1. Giới thiệu dự án
Dự án xây dựng một phần mềm Desktop hỗ trợ học sinh, sinh viên ôn tập kiến thức thông qua phương pháp Flashcard (Thẻ ghi nhớ). 
Phần mềm giúp người dùng quản lý bộ thẻ, tự động tính toán thuật toán lặp lại ngắt quãng (Spaced Repetition) dựa trên đánh giá của người dùng, từ đó tối ưu hóa việc ghi nhớ và theo dõi tiến độ học tập một cách trực quan.

## 2. Thành viên nhóm (Nhóm 5)
| STT | Họ và Tên | MSSV | Phân công công việc |
| :---: | :--- | :--- | :--- |
| 1 | **Trần Thị Kim Ngân** | 24DH300012 | Nhóm trưởng
| 2 | **Phạm Việt Anh** | 24DH300001 | Thành viên
| 3 | **Ngô Văn Hùng** | 24DH300023 | Thành viên



## 3. Chi tiết kỹ thuật & Công nghệ sử dụng
- **Kiến trúc:** MVC (Model-View-Controller).
- **Cơ sở dữ liệu:** SQLite (Lưu trữ Bộ thẻ, Thẻ, Lịch sử học tập).
- **Xử lý dữ liệu:** 
  - `Pandas`: Xử lý dữ liệu lịch sử học tập (đọc từ SQLite ra DataFrame để tính toán thống kê).
  - `NumPy`: Xử lý mảng tính toán điểm ưu tiên của thuật toán lặp lại.
- **Thuật toán:** Xây dựng thuật toán lặp lại ngắt quãng (dự kiến sử dụng thư viện `py-fsrs`).
- **Trực quan hóa:** Sử dụng các thư viện vẽ biểu đồ (như `Matplotlib`) để vẽ biểu đồ cột/tròn thể hiện mức độ ghi nhớ (Phần nâng cao).

## 4. Các chức năng chính & Bài toán giải quyết
- **Quản lý dữ liệu:** Quản lý danh sách Bộ thẻ (Tên bộ thẻ, Môn học, Chủ đề) và Thẻ (Mặt trước/Câu hỏi, Mặt sau/Đáp án). Hỗ trợ Import/Export qua file CSV.
- **Học tập:** Màn hình hiển thị câu hỏi, lật thẻ và đánh giá (Chưa nhớ / Cần ôn lại / Đã thuộc).
- **Bài toán thuật toán:** Quyết định tần suất xuất hiện lại của các thẻ dựa trên lịch sử học tập.
- **Thống kê:** 
  - Tính tổng số thẻ đã thuộc/chưa thuộc.
  - Tính tiến độ học tập theo ngày/tuần.
  - Vẽ biểu đồ thể hiện mức độ ghi nhớ kiến thức.


## 4. Cấu trúc thư mục 
```text
nhom5-python-sptink1/
│
├── main.py               # File chạy chính
├── model.py              # Xử lý dữ liệu (SQLite, CSV)
├── view.py               # Giao diện (Tkinter/CustomTkinter)
├── controller.py         # Kết nối Model và View
└── data/
    └── the_flashcard.csv # File dữ liệu mẫu (tự tạo sau)

