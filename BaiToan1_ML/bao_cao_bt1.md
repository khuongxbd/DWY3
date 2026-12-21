# BÁO CÁO BÀI TOÁN 1 — DỰ ĐOÁN HỒ SƠ CÓ ĐI ĐẾN BƯỚC "NỘP" HAY KHÔNG

**Người thực hiện**: Nguyễn Huy  
**Nguồn dữ liệu**: `DWCK.dbo.FactHoSo`, `FactHoSoNganh`, `FactKenhTuyenSinh` và các bảng `Dim*` (đồng bộ theo repo `khuongxbd/DWY3`, nguồn gốc `CCETuyensinh`)  
**Công cụ**: SQL Server (`.\SQLEXPRESS`), Python (`pandas`, `scikit-learn`, `matplotlib`)

---

## 1. Kiểm chứng dữ liệu trước khi huấn luyện (Mục 11)

### 1.1. Kiểm tra trùng dòng và dòng Unknown trên `FactHoSo`
- Tổng số dòng trong `DWCK.dbo.FactHoSo`: **32,811** dòng = **1** dòng Unknown (`ApplicationKey = 0`) + **32,810** hồ sơ hợp lệ (`ISNULL(del,0) = 0`).
- Số `SourceApplicationID` duy nhất: **32,810** → **0 dòng trùng lặp (`duplicate = 0`)**.
- Đã loại bỏ `ApplicationKey = 0` trước khi huấn luyện và dự đoán.

### 1.2. Xác nhận mapping `CurrentStatusKey <-> DimTrangthai`
| `CurrentStatusKey` | `StatusCode` | `StatusName` | Số hồ sơ | Tỷ lệ (%) | `DaNop` (Chính) | `DaNop_20` (Phụ) |
|---:|---:|---|---:|---:|---:|---:|
| 1 | 0 | Chưa nhập liệu | 11,012 | 33.56% | 0 | 0 |
| 2 | 1 | Hoàn thành nhập liệu | 28 | 0.09% | 0 | 0 |
| 3 | 2 | Nộp đăng ký Online | 2 | 0.01% | 0 | 0 |
| 4 | 5 | Chưa xử lý | 842 | 2.57% | 0 | 0 |
| 6 | 15 | Đồng ý nộp hồ sơ | 11,610 | 35.39% | 0 | 0 |
| **7** | **20** | **Đã nộp hồ sơ** | **1,917** | **5.84%** | **1** | **1** |
| **8** | **25** | **Đang kiểm tra** | **7,243** | **22.08%** | **1** | **0** |
| **9** | **27** | **Mở khóa dò** | **156** | **0.48%** | **1** | **0** |

- **Xác nhận khớp 100%**: `CurrentStatusKey IN (7, 8, 9)` tương ứng chính xác `StatusCode IN (20, 25, 27)`.
- Toàn tập (`32,810` hồ sơ): `DaNop = 1` có **9,316** hồ sơ (**28.39%**); `DaNop_20 = 1` có **1,917** hồ sơ (**5.84%**).
- Tập chính sau khi loại `StatusCode = 0` (`21,798` hồ sơ): `DaNop = 1` có **9,316** hồ sơ (**42.74%** — cân bằng tốt); `DaNop_20 = 1` có **1,917** hồ sơ (**8.79%**).

### 1.3. Kiểm tra rò rỉ theo năm tạo hồ sơ (`CreatedYear`) và trạng thái 0 (`Chưa nhập liệu`)
| Năm tạo (`CreatedYear`) | Tổng hồ sơ | Số `DaNop = 1` | Tỷ lệ `DaNop` (%) | Số trạng thái 0 (`Chưa nhập liệu`) | Tỷ lệ TT0 (%) |
|---:|---:|---:|---:|---:|---:|
| 2018 | 808 | 492 | 60.89% | 127 | 15.72% |
| 2019 | 1,837 | 999 | 54.38% | 279 | 15.19% |
| 2020 | 3,690 | 412 | 11.17% | 1,456 | 39.46% |
| **2021** | **3,166** | **14** | **0.44%** | **1,395** | **44.06%** |
| **2022** | **3,744** | **8** | **0.21%** | **1,773** | **47.36%** |
| **2023** | **4,927** | **19** | **0.39%** | **2,240** | **45.46%** |
| **2024** | **4,214** | **21** | **0.50%** | **2,032** | **48.22%** |
| **2025** | **6,249** | **4,170** | **66.73%** | **1,153** | **18.45%** |
| **2026** | **4,175** | **3,181** | **76.19%** | **557** | **13.34%** |

- **Phát hiện quan trọng**: Tỷ lệ `DaNop` lệch cực mạnh theo giai đoạn hệ thống (`2021–2024` chỉ `0.21%–0.50%`, trong khi `2025–2026` đạt `66.73%–76.19%`).
- **Quyết định xử lý**: **LOẠI `CreatedYear`** khỏi tập đặc trưng chính (chỉ giữ tính mùa vụ `CreatedMonth`, `CreatedQuarter`), tránh để mô hình học thuộc "năm → nhãn".

### 1.4. Độ phủ đặc trưng trên `FactHoSo` thật (Toàn bộ vs Loại trạng thái 0)
| Tập dữ liệu | Số hồ sơ | `GenderKey` | `EducationLevelKey` | `ApplicantTypeKey` | `ProvinceKey` | `NationalityKey` | `ReligionKey` |
|---|---:|---:|---:|---:|---:|---:|---:|
| Toàn bộ (`ApplicationKey > 0`) | 32,810 | 91.44% | 94.63% | 32.93% | 64.15% | 19.22% | 29.23% |
| **Loại trạng thái 0 (`CurrentStatusKey <> 1`)** | **21,798** | **89.99%** | **96.75%** | **40.95%** | **89.10%** | **28.93%** | **37.44%** |
| Chỉ trạng thái 0 (`CurrentStatusKey = 1`) | 11,012 | 94.32% | 90.43% | 17.05% | 14.75% | 0.00% | 12.98% |

- Độ phủ 2 Fact liên kết trên `32,810` hồ sơ: `FactHoSoNganh` phủ **32,467/32,810 (98.95%)**, `FactKenhTuyenSinh` phủ **21,121/32,810 (64.37%)**.
- **Quyết định xử lý**:
  1. **Loại trạng thái 0 (`Chưa nhập liệu`)** khỏi tập huấn luyện chính vì 85.25% thiếu tỉnh, 100% thiếu quốc tịch và 87% thiếu tôn giáo — nếu giữ lại mô hình sẽ đoán dựa vào việc form bị bỏ trống.
  2. **Loại các cột rò rỉ/không hợp lệ bắt buộc**: `EthnicityKey`, `SubmitDateKey`, `DiemXT`, `DiemTT`, `DTB10`, `DTB12`, `DTB4`, `ApplicantKey`, `ApplicationKey`.
  3. **Tập đặc trưng chính**: `GenderKey`, `EducationLevelKey`, `ProvinceKey`, `PrimaryProgramKey`, `StudyModeCombo`, `CreatedMonth`, `CreatedQuarter`, `SoNganhDangKy`, `HasTrucTuyen`, `HasTuXa`, `TongSoKenh`, `CoKenh`, `CoHinhThuc`, `SoKenh`, `SoHinhThuc`. Ba cột độ phủ thấp (`ApplicantTypeKey`, `NationalityKey`, `ReligionKey`) được tách kiểm chứng riêng ở kịch bản 2 để so sánh.

---

## 2. Kết quả huấn luyện & so sánh mô hình (Stratified 80/20, `random_state=42`)

Chi tiết lưu tại [ket_qua_bt1.csv](file:///e:/Data%20Warehouse/BaiToan1_ML/ket_qua_bt1.csv):

| Kịch bản | Target | Số mẫu | Mô hình | ROC-AUC | F1 (Lớp 1) | Precision (Lớp 1) | Recall (Lớp 1) | Confusion Matrix `(TN / FP / FN / TP)` |
|---|---|---:|---|---:|---:|---:|---:|---|
| **1. Chính (Loại TT0, Không Năm)** | `DaNop` | 21,798 | Logistic Regression | **0.9762** | **0.9219** | 0.9127 | **0.9313** | `2331 / 166 / 128 / 1735` |
| **1. Chính (Loại TT0, Không Năm)** | `DaNop` | 21,798 | **Random Forest** | **0.9776** | **0.9258** | **0.9597** | 0.8943 | `2427 / 70 / 197 / 1666` |
| 2. Loại TT0 + Đối tượng/Quốc tịch/Tôn giáo | `DaNop` | 21,798 | Logistic Regression | 0.9771 | 0.9207 | 0.9103 | 0.9313 | `2326 / 171 / 128 / 1735` |
| 2. Loại TT0 + Đối tượng/Quốc tịch/Tôn giáo | `DaNop` | 21,798 | Random Forest | 0.9814 | 0.9301 | 0.9584 | 0.9034 | `2424 / 73 / 180 / 1683` |
| 3. Toàn bộ (Có TT0, Không Năm) | `DaNop` | 32,810 | Logistic Regression | 0.9843 | 0.8927 | 0.8393 | 0.9533 | `4359 / 340 / 87 / 1776` |
| 3. Toàn bộ (Có TT0, Không Năm) | `DaNop` | 32,810 | Random Forest | 0.9850 | 0.9234 | 0.9312 | 0.9157 | `4573 / 126 / 157 / 1706` |
| 4. Kiểm chứng rò rỉ (Có `CreatedYear`) | `DaNop` | 21,798 | Random Forest | 0.9855 | 0.9367 | 0.9569 | 0.9173 | `2420 / 77 / 154 / 1709` |
| 5. Nhãn phụ `DaNop_20` (StatusCode=20) | `DaNop_20` | 21,798 | Logistic Regression | 0.9727 | 0.6751 | 0.5370 | 0.9086 | `3677 / 300 / 35 / 348` |
| 5. Nhãn phụ `DaNop_20` (StatusCode=20) | `DaNop_20` | 21,798 | Random Forest | 0.9727 | 0.7492 | 0.6581 | 0.8695 | `3804 / 173 / 50 / 333` |

**Nhận xét mô hình**:
- Trên kịch bản chính (sạch, không rò rỉ năm, loại TT0), **Random Forest** đạt **ROC-AUC = 0.9776**, **F1 = 0.9258** với **Precision rất cao (95.97%)** — phù hợp để lọc nhóm hồ sơ chắc chắn nộp/ưu tiên xử lý. **Logistic Regression** đạt **Recall cao hơn (93.13%)** — phù hợp nếu ưu tiên không bỏ sót hồ sơ tiềm năng.
- Khi dùng nhãn phụ `DaNop_20` (mất cân bằng nặng: 8.79% lớp dương), F1 giảm còn `0.7492` (RF) và `0.6751` (LR), cho thấy gộp trạng thái `20, 25, 27` làm nhãn chính ổn định và đúng quy trình nghiệp vụ hơn.
- File dự đoán [du_doan_ho_so.csv](file:///e:/Data%20Warehouse/BaiToan1_ML/du_doan_ho_so.csv) đã chấm điểm **out-of-fold (5-fold CV)** cho toàn bộ `21,798` hồ sơ chính (không rò rỉ dữ liệu train) và chấm điểm bổ sung cho `11,012` hồ sơ TT0 (có cột `LaTrangThai0` để lọc), kèm phân nhóm `NhomUuTien` (`Cao >65%`, `Trung binh 35-65%`, `Thap <35%`).

---

## 3. Yếu tố ảnh hưởng & Bảng phụ theo Tỉnh / Ngành / Kênh

### 3.1. Top yếu tố ảnh hưởng mạnh nhất (Random Forest)
1. Nhóm kênh tuyển sinh: `CoKenh` (0.145), `SoKenh` (0.129), `CoHinhThuc` (0.102), `SoHinhThuc` (0.086), `TongSoKenh` (0.086).
2. Nhóm ngành & hình thức đào tạo: `SoNganhDangKy` (0.067), `StudyModeCombo: Cả Trực tuyến & Từ xa` (0.053), `HasTuXa` (0.038), `StudyModeCombo: Chỉ Trực tuyến` (0.035).
3. Nhân khẩu học: `GenderKey: Không xác định` (0.044), `ProvinceKey`, `EducationLevelKey`.

### 3.2. Tóm tắt bảng phụ (tập loại TT0, `n = 21,798`)
- **Theo Tỉnh/Thành** ([bang_phu_theo_tinh.csv](file:///e:/Data%20Warehouse/BaiToan1_ML/bang_phu_theo_tinh.csv)):
  - Cao nhất (nhóm ≥ 500 hồ sơ): **Bến Tre (60.69%, 460/758)**, **Đà Nẵng (42.43%, 944/2,225)**, **TP. HCM (40.43%, 773/1,912)**.
  - Thấp hơn cần tăng cường tư vấn: **Quảng Nam (30.91%, 570/1,844)**, **Quảng Ngãi (33.33%, 452/1,356)**, **Đắk Lắk (38.12%)**, **Bình Định (38.80%)**.
- **Theo Ngành** ([bang_phu_theo_nganh.csv](file:///e:/Data%20Warehouse/BaiToan1_ML/bang_phu_theo_nganh.csv)):
  - Tỷ lệ nộp rất cao: **Ngôn ngữ Anh (văn bằng 2) — mã 49 (91.45%, 4,362/4,770)**, **Ngôn ngữ Anh (văn bằng 2) 2024 — mã 33 (92.03%, 277/301)**.
  - Tỷ lệ nộp thấp cần rà soát: **Ngôn ngữ Anh — mã 10 (15.82%, 308/1,947)**, **Luật (Bằng 2) — mã 13 (15.24%, 158/1,037)**, **Luật — mã 12 (8.85%)**, **Quản trị kinh doanh TX — mã 8 (1.46%)**, **Kế toán — mã 6 (1.43%)**.
- **Theo Kênh tuyển sinh** ([bang_phu_theo_kenh.csv](file:///e:/Data%20Warehouse/BaiToan1_ML/bang_phu_theo_kenh.csv)):
  - Nhóm có khai báo kênh: **Đơn vị liên kết (40.00%, 52/130)** và **Người quen (17.87%, 270/1,511)** chuyển đổi tốt hơn rõ rệt so với **Google (7.05%, 477/6,769)**, **Facebook (7.08%, 162/2,288)** và **Tờ rơi (7.45%, 88/1,181)**.
  - Nhóm không khai báo kênh (`PrimaryChannelKey = 0`): **84.91% (8,232/9,695)** — xem mục Hạn chế bên dưới.

---

## 4. Hạn chế dữ liệu & Khuyến nghị nghiệp vụ (Quan trọng khi vấn đáp)

1. **Rò rỉ gián tiếp từ sự thay đổi quy trình nhập liệu (Workflow/Schema Drift)**:
   - Dù đã loại `CreatedYear` và `StatusCode = 0`, mô hình vẫn đạt ROC-AUC `~0.978` vì 2 biến đại diện ngầm cho giai đoạn 2025–2026:
     - Hồ sơ giai đoạn 2025–2026 phần lớn do cán bộ nhập/tiếp nhận trực tiếp nên **không tick khảo sát kênh (`CoKenh = 0`)** → nhóm này có tỷ lệ nộp `84.91%`, cao gấp ~12 lần nhóm có tick Google/Facebook (`~7%`).
     - Các mã ngành mới mở năm 2024–2026 (`ProgramKey = 49, 31..53`) cũng gắn chặt với giai đoạn có tỷ lệ nộp cao.
   - **Khuyến nghị**: Khi triển khai thực tế cho mùa tuyển sinh mới, cần chuẩn hóa bắt buộc thu thập kênh ở mọi luồng nhập hồ sơ và đánh giá lại mô hình trên riêng nhóm hồ sơ cùng quy trình (`2025–2026`) để tránh lệch phân phối.
2. **Định danh người đăng ký (`ApplicantKey`)**: Hiện `ETLFactHoSo.ktr` nối `DimApplicant` theo `CAST(d.id AS VARCHAR)` nên chưa khử trùng cùng 1 thí sinh nộp nhiều form; cần đồng bộ khóa SHA-256 ở bản nâng cấp.
3. **Ứng dụng tư vấn ngay**: Lọc các hồ sơ đang ở trạng thái `15 (Đồng ý nộp hồ sơ)` hoặc `5 (Chưa xử lý)` trong `du_doan_ho_so.csv` có `XacSuatNop` thuộc nhóm `Trung binh (35-65%)` và `Cao (>65%)` để đội tư vấn gọi nhắc nộp hồ sơ trước, đặc biệt tập trung vào nhóm đăng ký qua **Google/Facebook** và các tỉnh **Quảng Nam, Quảng Ngãi**.

---

## 5. Danh sách file bàn giao (`e:\Data Warehouse\BaiToan1_ML\`)
- `01_Build_DWCK_And_Verify_BT1.sql` & `01_KetQua_KiemChung_BT1.txt` (SQL dựng DWCK khớp `DWY3` + 4 kiểm chứng Mục 11)
- `02_Export_Dataset_BT1.sql` & `03_train_bt1.py` (Pipeline trích xuất & huấn luyện Python)
- `ket_qua_bt1.csv` (Bảng đánh giá ROC-AUC, F1, Precision, Recall, Confusion Matrix)
- `du_doan_ho_so.csv` (Xác suất nộp & phân nhóm ưu tiên cho 32,810 hồ sơ)
- `bang_phu_theo_nam.csv`, `bang_phu_theo_tinh.csv`, `bang_phu_theo_nganh.csv`, `bang_phu_theo_kenh.csv`, `feature_importance_bt1.csv`
- 3 biểu đồ PNG: `bieu_do_01_ty_le_nop_theo_nam.png`, `bieu_do_02_so_sanh_mo_hinh.png`, `bieu_do_03_top_yeu_to_anh_huong.png`
- `bao_cao_bt1.md` (Báo cáo này)
