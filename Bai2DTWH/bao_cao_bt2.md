# BÁO CÁO BÀI TOÁN 2: DỰ ĐOÁN KÊNH / HÌNH THỨC TUYỂN SINH THEO NHÓM HỌC SINH

## 1. Mục tiêu & Tóm tắt dữ liệu đầu vào (Bước 1 & 2)
- **Nguồn dữ liệu**: Data Warehouse `TuyenSinh_DW` trên SQL Server (`.\SQLEXPRESS`), đối chiếu chéo với bảng nguồn `CCETuyensinh.dbo.Dangky`.
- **Quy mô dữ liệu**:
  - `FactHoSo`: **32,811** hồ sơ (0 dòng trùng `ApplicationKey`).
  - `FactKenhTuyenSinh`: **50,285** dòng (0 dòng trùng cặp `ApplicationKey × ChannelKey`).
  - `FactHoSoNganh`: **45,125** dòng (0 dòng trùng `ApplicationKey × ProgramKey × StudyModeKey`).
  - Số hồ sơ có ít nhất 1 kênh: **21,121** hồ sơ (**64.37%**).
  - Trung bình số kênh mỗi hồ sơ: **1.533** kênh/hồ sơ (tính trên nhóm có chọn kênh: **2.381** kênh/hồ sơ).

## 2. Kiểm chứng độ phủ theo năm & Đối chiếu bảng nguồn `Dangky`
| Năm | Tổng hồ sơ | Có kênh | Thiếu kênh | Tỷ lệ có kênh (%) | Tất cả cột nguồn NULL | Không chọn (0/False) |
|---:|---:|---:|---:|---:|---:|---:|
| 0 | 1 | 0 | 1 | 0.00% | 0 | 0 |
| 2018 | 808 | 468 | 340 | 57.92% | 2 | 338 |
| 2019 | 1,837 | 1,081 | 756 | 58.85% | 0 | 756 |
| 2020 | 3,690 | 3,088 | 602 | 83.69% | 0 | 602 |
| 2021 | 3,166 | 2,837 | 329 | 89.61% | 0 | 329 |
| 2022 | 3,744 | 3,370 | 374 | 90.01% | 0 | 374 |
| 2023 | 4,927 | 4,425 | 502 | 89.81% | 0 | 502 |
| 2024 | 4,214 | 3,734 | 480 | 88.61% | 7 | 473 |
| 2025 | 6,249 | 1,398 | 4,851 | 22.37% | 4,674 | 177 |
| 2026 | 4,175 | 720 | 3,455 | 17.25% | 3,407 | 48 |

### Phát hiện quan trọng & Quyết định phạm vi năm
1. **Không có lỗi ETL**: `CoGiaTri1NhungThieuETL = 0` ở tất cả các năm — các dòng thiếu trong `FactKenhTuyenSinh` không phải do ETL bỏ sót giá trị `= 1`.
2. **Nguyên nhân thiếu ~24.66% dữ liệu (8,090 dòng NULL)**: Tập trung ở **2025 (4,674 dòng NULL)** và **2026 (3,407 dòng NULL)** khiến tỷ lệ có kênh giảm mạnh xuống 22.37% (2025) và 17.25% (2026), khác với giả thuyết ban đầu là 2018–2019 (vốn có độ phủ 57.9%–58.9% và thiếu kênh do thí sinh không chọn).
3. **Quyết định phạm vi dữ liệu**: Áp dụng **Phương án (b)** giữ toàn bộ **32,810** hồ sơ hợp lệ (loại 1 dòng `CreatedDateKey = 0`) và gắn nhãn `KhongChonKenh = 1` cho hồ sơ không có kênh, **đồng thời** chạy đánh giá đối chứng trên tập sạch **2018–2024** (`RF_KhongNam_2018_2024`) và kiểm tra tổng quát hóa theo thời gian (`RF_Temporal_Test2024`).

## 3. Top 15 Kênh/Hình thức phổ biến nhất (tách theo `ChannelGroup`)
| Hạng | ChannelKey | ChannelName | ChannelGroup | Số lượt chọn |
|---:|---:|---|---|---:|
| 1 | 4 | Google | Kenh | 9,955 |
| 2 | 14 | Google | Hinhthuc | 8,459 |
| 3 | 9 | Người quen | Kenh | 8,183 |
| 4 | 16 | Facebook | Hinhthuc | 7,931 |
| 5 | 19 | Người quen | Hinhthuc | 6,114 |
| 6 | 6 | Facebook | Kenh | 4,414 |
| 7 | 18 | Tờ rơi | Hinhthuc | 2,476 |
| 8 | 8 | Tờ rơi | Kenh | 2,115 |
| 9 | 11 | Đơn vị liên kết | Hinhthuc | 171 |
| 10 | 1 | Đơn vị liên kết | Kenh | 164 |
| 11 | 20 | VnExpress | Hinhthuc | 58 |
| 12 | 12 | Báo Thanh Niên | Hinhthuc | 48 |
| 13 | 13 | Báo Tuổi Trẻ | Hinhthuc | 42 |
| 14 | 15 | Thanh Niên Online | Hinhthuc | 40 |
| 15 | 2 | Báo Thanh Niên | Kenh | 31 |

> Lưu ý thiết kế: Các tên trùng nhau giữa 2 nhóm như **Google**, **Facebook**, **Người quen**, **Tờ rơi**, **Đơn vị liên kết**, **Báo Thanh Niên** được tách nhãn độc lập theo `ChannelGroup` (ví dụ `Kenh_Google` vs `Hinhthuc_Google`).

## 4. Kết quả huấn luyện & Đánh giá mô hình (`MultiOutputClassifier + RandomForestClassifier`)
Chia train/test 80/20 phân tầng theo `(CreatedYear, KhongChonKenh)`: Train = **26,248**, Test = **6,562**. Tất cả cột kênh và tổng số kênh đều bị loại khỏi tập đặc trưng đầu vào để tránh rò rỉ.

| Phiên bản mô hình | Micro-F1 | Macro-F1 | Hamming Loss | Ghi chú |
|---|---:|---:|---:|---|
| `RF_CoNam_Full` | 0.4092 | 0.1356 | 0.0938 | Có biến `CreatedYear` (nhạy theo năm thiếu dữ liệu 2025–2026) |
| `RF_KhongNam_Full` | 0.3992 | 0.1287 | 0.0952 | **Mô hình chính** dùng gợi ý theo tỉnh/ngành (tránh rò rỉ theo năm) |
| `RF_KhongNam_2018_2024` | 0.2924 | 0.1037 | 0.1226 | Tập sạch đủ dữ liệu kênh |
| `RF_Temporal_Test2024` | 0.2645 | 0.0794 | 0.1372 | Train 2018–2023, Test 2024 |

### Precision / Recall / F1 từng kênh (mô hình `RF_KhongNam_Full`)
| Nhãn | Precision | Recall | F1 | Support |
|---|---:|---:|---:|---:|
| Kenh_Google | 0.6000 | 0.3335 | 0.4287 | 1,979 |
| Hinhthuc_Google | 0.6609 | 0.0460 | 0.0861 | 1,651 |
| Kenh_NguoiQuen | 0.7083 | 0.4468 | 0.5480 | 1,636 |
| Hinhthuc_Facebook | 0.3333 | 0.0006 | 0.0013 | 1,570 |
| Hinhthuc_NguoiQuen | 0.6459 | 0.1087 | 0.1861 | 1,242 |
| Kenh_Facebook | 0.0000 | 0.0000 | 0.0000 | 872 |
| Hinhthuc_ToRoi | 0.0000 | 0.0000 | 0.0000 | 476 |
| Kenh_ToRoi | 0.0000 | 0.0000 | 0.0000 | 394 |
| Hinhthuc_DonViLienKet | 0.0000 | 0.0000 | 0.0000 | 36 |
| Kenh_DonViLienKet | 0.0000 | 0.0000 | 0.0000 | 37 |
| Hinhthuc_Vnexpress | 0.0000 | 0.0000 | 0.0000 | 11 |
| Hinhthuc_BaoThanhNien | 0.0000 | 0.0000 | 0.0000 | 8 |
| Hinhthuc_BaoTuoiTre | 0.0000 | 0.0000 | 0.0000 | 10 |
| Hinhthuc_ThanhNienOnline | 0.0000 | 0.0000 | 0.0000 | 6 |
| Kenh_BaoThanhNien | 0.0000 | 0.0000 | 0.0000 | 6 |
| KhongChonKenh | 0.8999 | 0.7351 | 0.8092 | 2,337 |

## 5. Gợi ý kênh hiệu quả theo Tỉnh/Thành và theo Ngành (trích mẫu Top 10)
Chi tiết đầy đủ nằm trong `goi_y_kenh_theo_tinh.csv` và `goi_y_kenh_theo_nganh.csv`.

## 6. Hạn chế & Khuyến nghị
1. **Mất cân bằng nhãn (Class Imbalance)**: Các kênh hiếm (Báo Thanh Niên, Báo Tuổi Trẻ, VnExpress, Đơn vị liên kết có support < 40 trên tập test) đạt F1 = 0.0 khi dùng ngưỡng mặc định 0.5; vì vậy sản phẩm gợi ý sử dụng **xác suất dự đoán (`predict_proba`)** để xếp hạng kênh thay vì chỉ dựa vào nhãn nhị phân 0/1.
2. **Thiếu dữ liệu nguồn 2025–2026**: Cần rà soát lại form thu thập dữ liệu `Dangky` giai đoạn 2025–2026 để khắc phục tình trạng `NULL` hàng loạt các cột `Kenh*`/`Hinhthuc*`.
3. **Tổng quát hóa theo thời gian**: Thị hiếu kênh thay đổi mạnh (Google/Facebook tăng, tờ rơi giảm), nên khi triển khai thực tế cần bỏ `CreatedYear` khỏi đặc trưng và huấn luyện lại định kỳ theo dữ liệu gần nhất.
