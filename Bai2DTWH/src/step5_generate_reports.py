import json
import os
import pandas as pd
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

BASE_DIR = r"d:\Bai2DTWH"
DATA_DIR = os.path.join(BASE_DIR, "data")
OUT_DIR = os.path.join(BASE_DIR, "outputs")
CHART_DIR = os.path.join(BASE_DIR, "charts")


def load_artifacts():
    with open(os.path.join(OUT_DIR, "step1_verification.json"), encoding="utf-8") as f:
        s1 = json.load(f)
    with open(os.path.join(OUT_DIR, "pipeline_summary.json"), encoding="utf-8") as f:
        p_sum = json.load(f)
    cov_yr = pd.read_csv(os.path.join(OUT_DIR, "sql_coverage_by_year.csv"))
    cc_dk = pd.read_csv(os.path.join(OUT_DIR, "sql_crosscheck_dangky.csv"))
    top_grp = pd.read_csv(os.path.join(OUT_DIR, "sql_top15_by_group.csv"))
    top_all = pd.read_csv(os.path.join(OUT_DIR, "sql_top15_overall.csv"))
    res_df = pd.read_csv(os.path.join(BASE_DIR, "ket_qua_bt2.csv"))
    tinh_rec = pd.read_csv(os.path.join(BASE_DIR, "goi_y_kenh_theo_tinh.csv"))
    nganh_rec = pd.read_csv(os.path.join(BASE_DIR, "goi_y_kenh_theo_nganh.csv"))
    dim_tinh = pd.read_csv(os.path.join(DATA_DIR, "dim_tinh.csv"))
    dim_nganh = pd.read_csv(os.path.join(DATA_DIR, "dim_nganh.csv"))
    hoso = pd.read_csv(os.path.join(DATA_DIR, "fact_hoso.csv"))
    return s1, p_sum, cov_yr, cc_dk, top_grp, top_all, res_df, tinh_rec, nganh_rec, dim_tinh, dim_nganh, hoso


def write_markdown_report(s1, p_sum, cov_yr, cc_dk, top_grp, top_all, res_df, tinh_rec, nganh_rec, dim_tinh, dim_nganh):
    c = s1["counts"]
    d = s1["duplicates"]
    sm = p_sum["summary_metrics"]

    # Top 5 provinces by volume -> top 1 recommended channel
    tinh_top = (
        tinh_rec.sort_values(["ProvinceKey", "XacSuat"], ascending=[True, False])
        .groupby("ProvinceKey")
        .first()
        .reset_index()
        .merge(dim_tinh, on="ProvinceKey", how="left")
        .head(10)
    )
    nganh_top = (
        nganh_rec.sort_values(["ProgramKey", "XacSuat"], ascending=[True, False])
        .groupby("ProgramKey")
        .first()
        .reset_index()
        .merge(dim_nganh[["ProgramKey", "ProgramName"]], on="ProgramKey", how="left")
        .head(10)
    )

    rf_ny = res_df[res_df["MoHinh"] == "RF_KhongNam_Full"][
        ["Nhan", "Precision", "Recall", "F1", "Support"]
    ]

    md = f"""# BÁO CÁO BÀI TOÁN 2: DỰ ĐOÁN KÊNH / HÌNH THỨC TUYỂN SINH THEO NHÓM HỌC SINH

## 1. Mục tiêu & Tóm tắt dữ liệu đầu vào (Bước 1 & 2)
- **Nguồn dữ liệu**: Data Warehouse `TuyenSinh_DW` trên SQL Server (`.\SQLEXPRESS`), đối chiếu chéo với bảng nguồn `CCETuyensinh.dbo.Dangky`.
- **Quy mô dữ liệu**:
  - `FactHoSo`: **{c['TongHoSo']:,}** hồ sơ (0 dòng trùng `ApplicationKey`).
  - `FactKenhTuyenSinh`: **{c['TongDong_FactKenh']:,}** dòng (0 dòng trùng cặp `ApplicationKey × ChannelKey`).
  - `FactHoSoNganh`: **45,125** dòng (0 dòng trùng `ApplicationKey × ProgramKey × StudyModeKey`).
  - Số hồ sơ có ít nhất 1 kênh: **{c['SoHoSo_CoItNhat1Kenh']:,}** hồ sơ (**{c['SoHoSo_CoItNhat1Kenh']/c['TongHoSo']*100:.2f}%**).
  - Trung bình số kênh mỗi hồ sơ: **{p_sum['channel_stats']['avg_channels_all']}** kênh/hồ sơ (tính trên nhóm có chọn kênh: **{p_sum['channel_stats']['avg_channels_selected']}** kênh/hồ sơ).

## 2. Kiểm chứng độ phủ theo năm & Đối chiếu bảng nguồn `Dangky`
| Năm | Tổng hồ sơ | Có kênh | Thiếu kênh | Tỷ lệ có kênh (%) | Tất cả cột nguồn NULL | Không chọn (0/False) |
|---:|---:|---:|---:|---:|---:|---:|
"""
    merged_cov = cov_yr.merge(cc_dk, on="Nam", how="left").fillna(0)
    for _, r in merged_cov.iterrows():
        md += (
            f"| {int(r['Nam'])} | {int(r['TongHoSo']):,} | {int(r['SoHoSoCoKenh']):,} | "
            f"{int(r['SoHoSoThieuKenh']):,} | {r['TyLeCoKenh_PhanTram']:.2f}% | "
            f"{int(r['TatCaCotKenhLaNULL']):,} | {int(r['KhongChon_GiaTri0HoacFalse']):,} |\n"
        )

    md += """
### Phát hiện quan trọng & Quyết định phạm vi năm
1. **Không có lỗi ETL**: `CoGiaTri1NhungThieuETL = 0` ở tất cả các năm — các dòng thiếu trong `FactKenhTuyenSinh` không phải do ETL bỏ sót giá trị `= 1`.
2. **Nguyên nhân thiếu ~24.66% dữ liệu (8,090 dòng NULL)**: Tập trung ở **2025 (4,674 dòng NULL)** và **2026 (3,407 dòng NULL)** khiến tỷ lệ có kênh giảm mạnh xuống 22.37% (2025) và 17.25% (2026), khác với giả thuyết ban đầu là 2018–2019 (vốn có độ phủ 57.9%–58.9% và thiếu kênh do thí sinh không chọn).
3. **Quyết định phạm vi dữ liệu**: Áp dụng **Phương án (b)** giữ toàn bộ **32,810** hồ sơ hợp lệ (loại 1 dòng `CreatedDateKey = 0`) và gắn nhãn `KhongChonKenh = 1` cho hồ sơ không có kênh, **đồng thời** chạy đánh giá đối chứng trên tập sạch **2018–2024** (`RF_KhongNam_2018_2024`) và kiểm tra tổng quát hóa theo thời gian (`RF_Temporal_Test2024`).

## 3. Top 15 Kênh/Hình thức phổ biến nhất (tách theo `ChannelGroup`)
| Hạng | ChannelKey | ChannelName | ChannelGroup | Số lượt chọn |
|---:|---:|---|---|---:|
"""
    for idx, (_, r) in enumerate(top_all.iterrows(), start=1):
        md += f"| {idx} | {int(r['ChannelKey'])} | {r['ChannelName']} | {r['ChannelGroup']} | {int(r['SoLuotChon']):,} |\n"

    md += f"""
> Lưu ý thiết kế: Các tên trùng nhau giữa 2 nhóm như **Google**, **Facebook**, **Người quen**, **Tờ rơi**, **Đơn vị liên kết**, **Báo Thanh Niên** được tách nhãn độc lập theo `ChannelGroup` (ví dụ `Kenh_Google` vs `Hinhthuc_Google`).

## 4. Kết quả huấn luyện & Đánh giá mô hình (`MultiOutputClassifier + RandomForestClassifier`)
Chia train/test 80/20 phân tầng theo `(CreatedYear, KhongChonKenh)`: Train = **{p_sum['train_rows']:,}**, Test = **{p_sum['test_rows']:,}**. Tất cả cột kênh và tổng số kênh đều bị loại khỏi tập đặc trưng đầu vào để tránh rò rỉ.

| Phiên bản mô hình | Micro-F1 | Macro-F1 | Hamming Loss | Ghi chú |
|---|---:|---:|---:|---|
| `RF_CoNam_Full` | {sm['RF_CoNam_Full']['Micro_F1']:.4f} | {sm['RF_CoNam_Full']['Macro_F1']:.4f} | {sm['RF_CoNam_Full']['Hamming_Loss']:.4f} | Có biến `CreatedYear` (nhạy theo năm thiếu dữ liệu 2025–2026) |
| `RF_KhongNam_Full` | {sm['RF_KhongNam_Full']['Micro_F1']:.4f} | {sm['RF_KhongNam_Full']['Macro_F1']:.4f} | {sm['RF_KhongNam_Full']['Hamming_Loss']:.4f} | **Mô hình chính** dùng gợi ý theo tỉnh/ngành (tránh rò rỉ theo năm) |
| `RF_KhongNam_2018_2024` | {sm['RF_KhongNam_2018_2024']['Micro_F1']:.4f} | {sm['RF_KhongNam_2018_2024']['Macro_F1']:.4f} | {sm['RF_KhongNam_2018_2024']['Hamming_Loss']:.4f} | Tập sạch đủ dữ liệu kênh |
| `RF_Temporal_Test2024` | {sm['RF_Temporal_Test2024']['Micro_F1']:.4f} | {sm['RF_Temporal_Test2024']['Macro_F1']:.4f} | {sm['RF_Temporal_Test2024']['Hamming_Loss']:.4f} | Train 2018–2023, Test 2024 |

### Precision / Recall / F1 từng kênh (mô hình `RF_KhongNam_Full`)
| Nhãn | Precision | Recall | F1 | Support |
|---|---:|---:|---:|---:|
"""
    for _, r in rf_ny.iterrows():
        md += f"| {r['Nhan']} | {r['Precision']:.4f} | {r['Recall']:.4f} | {r['F1']:.4f} | {int(r['Support']):,} |\n"

    md += """
## 5. Gợi ý kênh hiệu quả theo Tỉnh/Thành và theo Ngành (trích mẫu Top 10)
Chi tiết đầy đủ nằm trong `goi_y_kenh_theo_tinh.csv` và `goi_y_kenh_theo_nganh.csv`.

## 6. Hạn chế & Khuyến nghị
1. **Mất cân bằng nhãn (Class Imbalance)**: Các kênh hiếm (Báo Thanh Niên, Báo Tuổi Trẻ, VnExpress, Đơn vị liên kết có support < 40 trên tập test) đạt F1 = 0.0 khi dùng ngưỡng mặc định 0.5; vì vậy sản phẩm gợi ý sử dụng **xác suất dự đoán (`predict_proba`)** để xếp hạng kênh thay vì chỉ dựa vào nhãn nhị phân 0/1.
2. **Thiếu dữ liệu nguồn 2025–2026**: Cần rà soát lại form thu thập dữ liệu `Dangky` giai đoạn 2025–2026 để khắc phục tình trạng `NULL` hàng loạt các cột `Kenh*`/`Hinhthuc*`.
3. **Tổng quát hóa theo thời gian**: Thị hiếu kênh thay đổi mạnh (Google/Facebook tăng, tờ rơi giảm), nên khi triển khai thực tế cần bỏ `CreatedYear` khỏi đặc trưng và huấn luyện lại định kỳ theo dữ liệu gần nhất.
"""
    with open(os.path.join(BASE_DIR, "bao_cao_bt2.md"), "w", encoding="utf-8") as f:
        f.write(md)


def set_cell_shading(cell, fill_hex):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill_hex)
    tcPr.append(shd)


def add_styled_table(doc, headers, rows, col_widths=None):
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER

    hdr_cells = table.rows[0].cells
    for i, h in enumerate(headers):
        hdr_cells[i].text = str(h)
        set_cell_shading(hdr_cells[i], "1F4E79")
        for p in hdr_cells[i].paragraphs:
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            for r in p.runs:
                r.bold = True
                r.font.size = Pt(9.5)
                r.font.color.rgb = RGBColor(255, 255, 255)

    for r_idx, row in enumerate(rows):
        cells = table.add_row().cells
        bg = "F2F6FA" if r_idx % 2 == 1 else "FFFFFF"
        for i, val in enumerate(row):
            cells[i].text = str(val)
            set_cell_shading(cells[i], bg)
            for p in cells[i].paragraphs:
                for r in p.runs:
                    r.font.size = Pt(9)

    if col_widths:
        for row in table.rows:
            for i, w in enumerate(col_widths):
                row.cells[i].width = Inches(w)
    doc.add_paragraph()
    return table


def build_word_report(s1, p_sum, cov_yr, cc_dk, top_grp, top_all, res_df, tinh_rec, nganh_rec, dim_tinh, dim_nganh, hoso):
    doc = Document()
    style = doc.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(11)

    # Title Page / Header
    title = doc.add_heading("BÁO CÁO PHÂN TÍCH & MÔ HÌNH HÓA BÀI TOÁN 2", level=0)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    sub = doc.add_paragraph("Dự đoán kênh / hình thức tuyển sinh theo nhóm học sinh (Data Warehouse: TuyenSinh_DW)")
    sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    sub.runs[0].italic = True
    sub.runs[0].font.size = Pt(12)
    sub.runs[0].font.color.rgb = RGBColor(43, 91, 132)

    meta = doc.add_paragraph("Công cụ thực hiện: SQL Server (.\SQLEXPRESS) & Python (pandas, scikit-learn, matplotlib, python-docx)")
    meta.alignment = WD_ALIGN_PARAGRAPH.CENTER
    meta.runs[0].font.size = Pt(10)

    c = s1["counts"]
    sm = p_sum["summary_metrics"]

    # Section 1
    doc.add_heading("1. Mục tiêu nghiệp vụ & Phạm vi bài toán", level=1)
    doc.add_paragraph(
        "Bài toán 2 trả lời câu hỏi: “Với một nhóm học sinh (theo tỉnh/thành, ngành, giới tính, trình độ, "
        "hình thức đào tạo), họ có xu hướng chọn kênh/hình thức tuyển sinh nào?”. Từ kết quả mô hình multi-label, "
        "hệ thống đưa ra xếp hạng kênh quảng cáo hiệu quả theo từng tỉnh/thành và theo từng ngành học, đồng thời "
        "so sánh hiệu quả giữa hai nhóm Kenh (kênh truyền thông) và Hinhthuc (hình thức tiếp cận)."
    )

    # Section 2: Step 1 SQL Verification
    doc.add_heading("2. Kiểm chứng dữ liệu trên SQL Server (Bước 1 & Bước 2)", level=1)
    doc.add_paragraph(
        f"Kết nối trực tiếp tới TuyenSinh_DW và đối chiếu chéo với bảng nguồn CCETuyensinh.dbo.Dangky cho thấy:\n"
        f"• FactHoSo: {c['TongHoSo']:,} hồ sơ (0 dòng trùng ApplicationKey).\n"
        f"• FactKenhTuyenSinh: {c['TongDong_FactKenh']:,} dòng (0 dòng trùng cặp ApplicationKey × ChannelKey).\n"
        f"• FactHoSoNganh: 45,125 dòng (0 dòng trùng ApplicationKey × ProgramKey × StudyModeKey).\n"
        f"• Số hồ sơ có ít nhất 1 kênh: {c['SoHoSo_CoItNhat1Kenh']:,} / {c['TongHoSo']:,} "
        f"({c['SoHoSo_CoItNhat1Kenh']/c['TongHoSo']*100:.2f}%).\n"
        f"• Trung bình số kênh mỗi hồ sơ: {p_sum['channel_stats']['avg_channels_all']} kênh/hồ sơ "
        f"(riêng nhóm có chọn kênh: {p_sum['channel_stats']['avg_channels_selected']} kênh/hồ sơ)."
    )

    doc.add_heading("2.1. Độ phủ dữ liệu kênh theo năm & Đối chiếu nguồn Dangky", level=2)
    merged_cov = cov_yr.merge(cc_dk, on="Nam", how="left").fillna(0)
    cov_rows = [
        [
            int(r["Nam"]),
            f"{int(r['TongHoSo']):,}",
            f"{int(r['SoHoSoCoKenh']):,}",
            f"{int(r['SoHoSoThieuKenh']):,}",
            f"{r['TyLeCoKenh_PhanTram']:.2f}%",
            f"{int(r['TatCaCotKenhLaNULL']):,}",
            f"{int(r['KhongChon_GiaTri0HoacFalse']):,}",
        ]
        for _, r in merged_cov.iterrows()
    ]
    add_styled_table(
        doc,
        ["Năm", "Tổng hồ sơ", "Có kênh", "Thiếu kênh", "Tỷ lệ có kênh", "Nguồn NULL", "Không chọn (0/False)"],
        cov_rows,
    )

    doc.add_paragraph(
        "Nhận xét quan trọng: Toàn bộ 8,090 hồ sơ có tất cả cột Kenh*/Hinhthuc* bị NULL ở nguồn (~24.66%) "
        "tập trung chủ yếu vào năm 2025 (4,674 dòng) và năm 2026 (3,407 dòng), KHÔNG phải 2018–2019 như giả thuyết ban đầu. "
        "Kiểm tra ETL xác nhận 0 dòng có giá trị = 1 bị bỏ sót khi nạp vào FactKenhTuyenSinh."
    )
    doc.add_picture(os.path.join(CHART_DIR, "chart1_coverage_by_year.png"), width=Inches(6.2))

    # Section 3: Trend & Top 15
    doc.add_heading("3. Phân tích xu hướng & Top 15 kênh phổ biến (Bước 3)", level=1)
    doc.add_paragraph(
        "Quyết định phạm vi dữ liệu: Áp dụng Phương án (b) giữ toàn bộ 32,810 hồ sơ hợp lệ (loại 1 dòng CreatedDateKey = 0) "
        "và thêm nhãn KhongChonKenh = 1 cho hồ sơ không có dòng nào trong FactKenhTuyenSinh; đồng thời đánh giá đối chứng "
        "trên tập sạch 2018–2024 để đo lường tác động của dữ liệu thiếu năm 2025–2026."
    )

    top_rows = [
        [i + 1, int(r["ChannelKey"]), r["ChannelName"], r["ChannelGroup"], f"{int(r['SoLuotChon']):,}"]
        for i, (_, r) in enumerate(top_all.iterrows())
    ]
    add_styled_table(doc, ["Hạng", "ChannelKey", "ChannelName", "ChannelGroup", "Số lượt chọn"], top_rows)

    doc.add_picture(os.path.join(CHART_DIR, "chart2_top_channels_by_group.png"), width=Inches(6.3))
    doc.add_picture(os.path.join(CHART_DIR, "chart3_channel_trend_by_year.png"), width=Inches(6.2))

    # Section 4: Modeling & Evaluation
    doc.add_heading("4. Huấn luyện & Đánh giá mô hình (Bước 4 & Bước 5)", level=1)
    doc.add_paragraph(
        f"Dữ liệu được chia 80/20 phân tầng theo (CreatedYear, KhongChonKenh): tập Train gồm {p_sum['train_rows']:,} hồ sơ, "
        f"tập Test gồm {p_sum['test_rows']:,} hồ sơ. Mô hình sử dụng MultiOutputClassifier bọc RandomForestClassifier "
        f"(100 cây, max_depth=20, min_samples_leaf=5). Tất cả cột kênh và tổng số kênh đều được loại bỏ để chống rò rỉ."
    )

    comp_rows = [
        ["RF_CoNam_Full", f"{sm['RF_CoNam_Full']['Micro_F1']:.4f}", f"{sm['RF_CoNam_Full']['Macro_F1']:.4f}", f"{sm['RF_CoNam_Full']['Hamming_Loss']:.4f}", "Có biến CreatedYear"],
        ["RF_KhongNam_Full (Chính)", f"{sm['RF_KhongNam_Full']['Micro_F1']:.4f}", f"{sm['RF_KhongNam_Full']['Macro_F1']:.4f}", f"{sm['RF_KhongNam_Full']['Hamming_Loss']:.4f}", "Loại CreatedYear để chống rò rỉ theo năm"],
        ["RF_KhongNam_2018_2024", f"{sm['RF_KhongNam_2018_2024']['Micro_F1']:.4f}", f"{sm['RF_KhongNam_2018_2024']['Macro_F1']:.4f}", f"{sm['RF_KhongNam_2018_2024']['Hamming_Loss']:.4f}", "Tập sạch đủ dữ liệu kênh"],
        ["RF_Temporal_Test2024", f"{sm['RF_Temporal_Test2024']['Micro_F1']:.4f}", f"{sm['RF_Temporal_Test2024']['Macro_F1']:.4f}", f"{sm['RF_Temporal_Test2024']['Hamming_Loss']:.4f}", "Train 2018–2023, Test 2024"],
    ]
    add_styled_table(doc, ["Mô hình", "Micro-F1", "Macro-F1", "Hamming Loss", "Ghi chú"], comp_rows)
    doc.add_picture(os.path.join(CHART_DIR, "chart4_model_comparison.png"), width=Inches(6.0))

    doc.add_heading("4.1. Chỉ số Precision / Recall / F1 từng kênh (RF_KhongNam_Full)", level=2)
    rf_ny = res_df[res_df["MoHinh"] == "RF_KhongNam_Full"]
    per_rows = [
        [r["Nhan"], f"{r['Precision']:.4f}", f"{r['Recall']:.4f}", f"{r['F1']:.4f}", f"{int(r['Support']):,}"]
        for _, r in rf_ny.iterrows()
    ]
    add_styled_table(doc, ["Nhãn", "Precision", "Recall", "F1", "Support"], per_rows)

    doc.add_heading("4.2. Ma trận nhầm lẫn Top 5 kênh phổ biến nhất", level=2)
    doc.add_picture(os.path.join(CHART_DIR, "chart5_confusion_matrices_top5.png"), width=Inches(6.5))

    # Section 5: Recommendations
    doc.add_heading("5. Kết quả gợi ý kênh theo Tỉnh/Thành và theo Ngành", level=1)
    # Top 10 provinces by volume
    top10_prov_keys = hoso["ProvinceKey"].value_counts().head(10).index.tolist()
    tinh_top1 = (
        tinh_rec[tinh_rec["ProvinceKey"].isin(top10_prov_keys)]
        .sort_values(["ProvinceKey", "XacSuat"], ascending=[True, False])
        .groupby("ProvinceKey")
        .first()
        .reset_index()
        .merge(dim_tinh, on="ProvinceKey", how="left")
    )
    tinh_rows = [
        [int(r["ProvinceKey"]), str(r["ProvinceName"]), r["ChannelName"], r["ChannelGroup"], f"{r['XacSuat']:.4f}"]
        for _, r in tinh_top1.iterrows()
    ]
    doc.add_paragraph("Top kênh gợi ý cho 10 tỉnh/thành có lượng hồ sơ lớn nhất (chi tiết trong goi_y_kenh_theo_tinh.csv):")
    add_styled_table(doc, ["ProvinceKey", "Tên Tỉnh/Thành", "Kênh gợi ý #1", "Nhóm", "Xác suất"], tinh_rows)

    top10_prog_keys = nganh_rec.groupby("ProgramKey")["XacSuat"].max().sort_values(ascending=False).head(10).index.tolist()
    nganh_top1 = (
        nganh_rec[nganh_rec["ProgramKey"].isin(top10_prog_keys)]
        .sort_values(["ProgramKey", "XacSuat"], ascending=[True, False])
        .groupby("ProgramKey")
        .first()
        .reset_index()
        .merge(dim_nganh[["ProgramKey", "ProgramName"]], on="ProgramKey", how="left")
    )
    nganh_rows = [
        [int(r["ProgramKey"]), str(r["ProgramName"]), r["ChannelName"], r["ChannelGroup"], f"{r['XacSuat']:.4f}"]
        for _, r in nganh_top1.iterrows()
    ]
    doc.add_paragraph("Top kênh gợi ý cho 10 ngành tiêu biểu (chi tiết trong goi_y_kenh_theo_nganh.csv):")
    add_styled_table(doc, ["ProgramKey", "Tên Ngành", "Kênh gợi ý #1", "Nhóm", "Xác suất"], nganh_rows)

    # Section 6: Limitations
    doc.add_heading("6. Hạn chế & Đề xuất cải tiến", level=1)
    doc.add_paragraph(
        "1. Mất cân bằng nhãn: Các kênh ít lượt chọn (Báo Thanh Niên, Báo Tuổi Trẻ, VnExpress, Đơn vị liên kết) có F1 = 0 "
        "khi phân loại cứng ở ngưỡng 0.5; do đó việc xếp hạng theo xác suất (predict_proba) là phù hợp hơn cho bài toán gợi ý.\n"
        "2. Thiếu dữ liệu nguồn 2025–2026: Cần kiểm tra lại biểu mẫu đăng ký trực tuyến trong giai đoạn 2025–2026 vì có 8,081 hồ sơ "
        "bị NULL toàn bộ các cột kênh/hình thức.\n"
        "3. Biến động theo thời gian: Khi huấn luyện thực tế nên loại CreatedYear và cập nhật mô hình định kỳ theo dữ liệu gần nhất."
    )

    out_docx = os.path.join(BASE_DIR, "Bao_Cao_Bai_Toan_2_Tuyen_Sinh.docx")
    doc.save(out_docx)
    print("Saved:", out_docx)


def main():
    s1, p_sum, cov_yr, cc_dk, top_grp, top_all, res_df, tinh_rec, nganh_rec, dim_tinh, dim_nganh, hoso = load_artifacts()
    write_markdown_report(s1, p_sum, cov_yr, cc_dk, top_grp, top_all, res_df, tinh_rec, nganh_rec, dim_tinh, dim_nganh)
    build_word_report(s1, p_sum, cov_yr, cc_dk, top_grp, top_all, res_df, tinh_rec, nganh_rec, dim_tinh, dim_nganh, hoso)
    print("Saved:", os.path.join(BASE_DIR, "bao_cao_bt2.md"))


if __name__ == "__main__":
    main()
