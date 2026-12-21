import os
import warnings
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

from sklearn.model_selection import train_test_split, StratifiedKFold, cross_val_predict
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.pipeline import Pipeline
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    roc_auc_score, f1_score, precision_score, recall_score, confusion_matrix
)

warnings.filterwarnings("ignore")

OUT_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_PATH = os.path.join(OUT_DIR, "dataset_bt1.tsv")

COLUMNS = [
    "ApplicationKey", "SourceApplicationID", "CurrentStatusKey", "StatusCode", "StatusName",
    "DaNop", "DaNop_20",
    "GenderKey", "GenderName", "EducationLevelKey", "EducationLevelName",
    "ApplicantTypeKey", "ApplicantTypeName", "ProvinceKey", "ProvinceName",
    "NationalityKey", "NationalityName", "ReligionKey", "ReligionName",
    "CreatedYear", "CreatedMonth", "CreatedQuarter",
    "SoNganhDangKy", "HasTrucTuyen", "HasTuXa", "StudyModeCombo",
    "PrimaryProgramKey", "PrimaryProgramName",
    "TongSoKenh", "CoKenh", "CoHinhThuc", "SoKenh", "SoHinhThuc",
    "PrimaryChannelKey", "PrimaryChannelName"
]

def load_dataset():
    rows = []
    with open(DATA_PATH, "r", encoding="utf-8-sig") as f:
        for line in f:
            line = line.rstrip("\r\n")
            if not line or line.startswith("Changed database context"):
                continue
            parts = line.split("|")
            if len(parts) == len(COLUMNS):
                rows.append(parts)
    df = pd.DataFrame(rows, columns=COLUMNS)
    int_cols = [
        "ApplicationKey", "SourceApplicationID", "CurrentStatusKey", "StatusCode",
        "DaNop", "DaNop_20", "GenderKey", "EducationLevelKey", "ApplicantTypeKey",
        "ProvinceKey", "NationalityKey", "ReligionKey",
        "CreatedYear", "CreatedMonth", "CreatedQuarter",
        "SoNganhDangKy", "HasTrucTuyen", "HasTuXa", "StudyModeCombo",
        "PrimaryProgramKey", "TongSoKenh", "CoKenh", "CoHinhThuc",
        "SoKenh", "SoHinhThuc", "PrimaryChannelKey"
    ]
    for c in int_cols:
        df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0).astype(int)
    assert (df["ApplicationKey"] > 0).all(), "Found ApplicationKey <= 0!"
    assert df["ApplicationKey"].is_unique, "Duplicate ApplicationKey found!"
    assert df["SourceApplicationID"].is_unique, "Duplicate SourceApplicationID found!"
    return df

def build_models(cat_cols, num_cols):
    pre = ColumnTransformer(
        transformers=[
            ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=True), cat_cols),
            ("num", StandardScaler(), num_cols),
        ],
        remainder="drop",
    )
    lr = Pipeline([
        ("pre", pre),
        ("clf", LogisticRegression(class_weight="balanced", max_iter=1000, random_state=42)),
    ])
    rf = Pipeline([
        ("pre", pre),
        ("clf", RandomForestClassifier(
            n_estimators=200, max_depth=12, class_weight="balanced",
            random_state=42, n_jobs=-1
        )),
    ])
    return lr, rf

def eval_experiment(df_sub, target_col, cat_cols, num_cols, exp_name):
    X = df_sub[cat_cols + num_cols].copy()
    y = df_sub[target_col].values
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, stratify=y, random_state=42
    )
    lr, rf = build_models(cat_cols, num_cols)
    results = []
    fitted = {}
    for model_name, model in [("LogisticRegression", lr), ("RandomForest", rf)]:
        model.fit(X_train, y_train)
        prob = model.predict_proba(X_test)[:, 1]
        pred = (prob >= 0.5).astype(int)
        tn, fp, fn, tp = confusion_matrix(y_test, pred).ravel()
        results.append({
            "KichBan": exp_name,
            "Target": target_col,
            "SoMau": len(df_sub),
            "TyLeDuong_Pct": round(float(y.mean()) * 100, 2),
            "MoHinh": model_name,
            "ROC_AUC": round(float(roc_auc_score(y_test, prob)), 4),
            "F1_Lop1": round(float(f1_score(y_test, pred, zero_division=0)), 4),
            "Precision_Lop1": round(float(precision_score(y_test, pred, zero_division=0)), 4),
            "Recall_Lop1": round(float(recall_score(y_test, pred, zero_division=0)), 4),
            "TN": int(tn), "FP": int(fp), "FN": int(fn), "TP": int(tp),
        })
        fitted[model_name] = model
    return results, fitted

def main():
    df = load_dataset()
    print(f"Loaded clean dataset: {len(df)} rows, DaNop=1: {df['DaNop'].sum()} ({df['DaNop'].mean()*100:.2f}%)")

    # Tập chính: loại StatusCode == 0 (CurrentStatusKey == 1)
    df_main = df[df["CurrentStatusKey"] != 1].copy().reset_index(drop=True)
    print(f"Main dataset (excl StatusCode=0): {len(df_main)} rows, DaNop=1: {df_main['DaNop'].sum()} ({df_main['DaNop'].mean()*100:.2f}%)")

    cat_clean = ["GenderKey", "EducationLevelKey", "ProvinceKey", "PrimaryProgramKey", "StudyModeCombo", "CreatedMonth", "CreatedQuarter"]
    num_clean = ["SoNganhDangKy", "HasTrucTuyen", "HasTuXa", "TongSoKenh", "CoKenh", "CoHinhThuc", "SoKenh", "SoHinhThuc"]
    cat_plus_lowcov = cat_clean + ["ApplicantTypeKey", "NationalityKey", "ReligionKey"]
    cat_with_year = cat_clean + ["CreatedYear"]

    all_res = []
    # 1. Mô hình chính (sạch, loại StatusCode=0, không CreatedYear, không đưa feature độ phủ <45%)
    res_main, fitted_main = eval_experiment(df_main, "DaNop", cat_clean, num_clean, "1_Chinh_LoaiTT0_KhongNam")
    all_res.extend(res_main)

    # 2. So sánh thêm feature độ phủ thấp (Doituong, QuocTich, TonGiao)
    res_lowcov, _ = eval_experiment(df_main, "DaNop", cat_plus_lowcov, num_clean, "2_LoaiTT0_ThemDoituongQuocTichTonGiao")
    all_res.extend(res_lowcov)

    # 3. So sánh toàn bộ 32,810 hồ sơ (gồm StatusCode=0, không CreatedYear)
    res_all, _ = eval_experiment(df, "DaNop", cat_clean, num_clean, "3_ToanBo_CoTT0_KhongNam")
    all_res.extend(res_all)

    # 4. Kiểm chứng rò rỉ theo năm (có CreatedYear)
    res_leak, _ = eval_experiment(df_main, "DaNop", cat_with_year, num_clean, "4_KiemChungRoRi_CoCreatedYear")
    all_res.extend(res_leak)

    # 5. Nhãn phụ DaNop_20 (StatusCode = 20)
    res_20, _ = eval_experiment(df_main, "DaNop_20", cat_clean, num_clean, "5_NhanPhu_DaNop20_LoaiTT0")
    all_res.extend(res_20)

    res_df = pd.DataFrame(all_res)
    res_df.to_csv(os.path.join(OUT_DIR, "ket_qua_bt1.csv"), index=False, encoding="utf-8-sig")
    print("\n=== KET QUA CAC MO HINH ===")
    print(res_df.to_string(index=False))

    # Feature importance từ RandomForest trên kịch bản chính
    rf_pipe = fitted_main["RandomForest"]
    ohe = rf_pipe.named_steps["pre"].named_transformers_["cat"]
    cat_names = list(ohe.get_feature_names_out(cat_clean))
    feat_names = cat_names + num_clean
    importances = rf_pipe.named_steps["clf"].feature_importances_

    # Ánh xạ tên dễ đọc cho key phổ biến
    maps = {
        "GenderKey": dict(zip(df["GenderKey"].astype(str), df["GenderName"])),
        "EducationLevelKey": dict(zip(df["EducationLevelKey"].astype(str), df["EducationLevelName"])),
        "ProvinceKey": dict(zip(df["ProvinceKey"].astype(str), df["ProvinceName"])),
        "PrimaryProgramKey": dict(zip(df["PrimaryProgramKey"].astype(str), df["PrimaryProgramName"])),
        "StudyModeCombo": {"0": "Chưa chọn", "1": "Chỉ Trực tuyến", "2": "Chỉ Từ xa", "3": "Cả Trực tuyến & Từ xa"},
    }
    readable = []
    for fn in feat_names:
        label = fn
        for col, mp in maps.items():
            prefix = col + "_"
            if fn.startswith(prefix):
                code = fn[len(prefix):]
                label = f"{col}: {mp.get(code, code)}"
                break
        readable.append(label)

    fi_df = pd.DataFrame({
        "FeatureRaw": feat_names,
        "FeatureLabel": readable,
        "Importance": importances
    }).sort_values("Importance", ascending=False).reset_index(drop=True)
    fi_df.to_csv(os.path.join(OUT_DIR, "feature_importance_bt1.csv"), index=False, encoding="utf-8-sig")

    # Dự đoán xác suất nộp (out-of-fold 5-fold CV cho tập chính, và score cho tập StatusCode=0 bằng RF chính)
    # Chọn model có ROC-AUC cao hơn giữa LR và RF trên kịch bản chính
    main_lr_auc = [r["ROC_AUC"] for r in res_main if r["MoHinh"] == "LogisticRegression"][0]
    main_rf_auc = [r["ROC_AUC"] for r in res_main if r["MoHinh"] == "RandomForest"][0]
    best_name = "RandomForest" if main_rf_auc >= main_lr_auc else "LogisticRegression"
    print(f"\nBest non-leaky model on main dataset: {best_name} (LR AUC={main_lr_auc}, RF AUC={main_rf_auc})")

    lr_cv, rf_cv = build_models(cat_clean, num_clean)
    best_cv = rf_cv if best_name == "RandomForest" else lr_cv
    skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    oof_probs = cross_val_predict(
        best_cv, df_main[cat_clean + num_clean], df_main["DaNop"],
        cv=skf, method="predict_proba", n_jobs=-1
    )[:, 1]
    df_main["XacSuatNop"] = np.round(oof_probs, 4)

    # Fit trên toàn bộ df_main để dự đoán cho nhóm StatusCode=0 (chưa nhập liệu)
    best_full = fitted_main[best_name]
    best_full.fit(df_main[cat_clean + num_clean], df_main["DaNop"])
    df_tt0 = df[df["CurrentStatusKey"] == 1].copy().reset_index(drop=True)
    df_tt0["XacSuatNop"] = np.round(best_full.predict_proba(df_tt0[cat_clean + num_clean])[:, 1], 4)

    df_pred = pd.concat([df_main, df_tt0], ignore_index=True).sort_values("ApplicationKey")
    df_pred["LaTrangThai0"] = (df_pred["CurrentStatusKey"] == 1).astype(int)
    df_pred["NhomUuTien"] = pd.cut(
        df_pred["XacSuatNop"],
        bins=[-0.01, 0.35, 0.65, 1.01],
        labels=["Thap (<35%)", "Trung binh (35-65%)", "Cao (>65%)"]
    )
    out_pred = df_pred[[
        "ApplicationKey", "SourceApplicationID", "CurrentStatusKey", "StatusName",
        "LaTrangThai0", "XacSuatNop", "NhomUuTien", "DaNop", "DaNop_20"
    ]]
    out_pred.to_csv(os.path.join(OUT_DIR, "du_doan_ho_so.csv"), index=False, encoding="utf-8-sig")
    print(f"Saved du_doan_ho_so.csv: {len(out_pred)} rows")

    # Các bảng phụ (Mục 9) — tính trên tập sạch loại StatusCode=0 và kèm số liệu toàn bộ
    # 1. Theo năm
    by_year = df.groupby("CreatedYear").agg(
        TongHoSo=("ApplicationKey", "count"),
        SoTrangThai0=("CurrentStatusKey", lambda s: (s == 1).sum()),
        SoDaNop=("DaNop", "sum"),
        SoDaNop20=("DaNop_20", "sum"),
    ).reset_index()
    by_year["TyLeTrangThai0_Pct"] = (by_year["SoTrangThai0"] * 100.0 / by_year["TongHoSo"]).round(2)
    by_year["TyLeDaNop_Pct"] = (by_year["SoDaNop"] * 100.0 / by_year["TongHoSo"]).round(2)
    by_year.to_csv(os.path.join(OUT_DIR, "bang_phu_theo_nam.csv"), index=False, encoding="utf-8-sig")

    # 2. Theo tỉnh (trên tập loại TT0, lọc tỉnh có >= 30 hồ sơ để có ý nghĩa thống kê)
    by_prov = df_main.groupby(["ProvinceKey", "ProvinceName"]).agg(
        TongHoSo=("ApplicationKey", "count"),
        SoDaNop=("DaNop", "sum"),
    ).reset_index()
    by_prov["TyLeDaNop_Pct"] = (by_prov["SoDaNop"] * 100.0 / by_prov["TongHoSo"]).round(2)
    by_prov = by_prov.sort_values("TongHoSo", ascending=False)
    by_prov.to_csv(os.path.join(OUT_DIR, "bang_phu_theo_tinh.csv"), index=False, encoding="utf-8-sig")

    # 3. Theo ngành (trên tập loại TT0)
    by_prog = df_main.groupby(["PrimaryProgramKey", "PrimaryProgramName"]).agg(
        TongHoSo=("ApplicationKey", "count"),
        SoDaNop=("DaNop", "sum"),
    ).reset_index()
    by_prog["TyLeDaNop_Pct"] = (by_prog["SoDaNop"] * 100.0 / by_prog["TongHoSo"]).round(2)
    by_prog = by_prog.sort_values("TongHoSo", ascending=False)
    by_prog.to_csv(os.path.join(OUT_DIR, "bang_phu_theo_nganh.csv"), index=False, encoding="utf-8-sig")

    # 4. Theo kênh tuyển sinh (trên tập loại TT0)
    by_ch = df_main.groupby(["PrimaryChannelKey", "PrimaryChannelName"]).agg(
        TongHoSo=("ApplicationKey", "count"),
        SoDaNop=("DaNop", "sum"),
    ).reset_index()
    by_ch["TyLeDaNop_Pct"] = (by_ch["SoDaNop"] * 100.0 / by_ch["TongHoSo"]).round(2)
    by_ch = by_ch.sort_values("TongHoSo", ascending=False)
    by_ch.to_csv(os.path.join(OUT_DIR, "bang_phu_theo_kenh.csv"), index=False, encoding="utf-8-sig")

    # 5. Vẽ 3 biểu đồ PNG minh họa cho báo cáo
    plt.rcParams["font.sans-serif"] = ["Segoe UI", "Arial", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False

    # Chart 1: Tỷ lệ nộp & trạng thái 0 theo năm
    fig, ax1 = plt.subplots(figsize=(9, 4.8), dpi=140)
    x = np.arange(len(by_year))
    ax1.bar(x - 0.18, by_year["TyLeDaNop_Pct"], width=0.35, color="#1f4e79", label="Tỷ lệ Đã nộp (DaNop=1) %")
    ax1.bar(x + 0.18, by_year["TyLeTrangThai0_Pct"], width=0.35, color="#d97706", label="Tỷ lệ Chưa nhập liệu (TT0) %")
    ax1.set_xticks(x)
    ax1.set_xticklabels(by_year["CreatedYear"].astype(str))
    ax1.set_ylabel("Tỷ lệ (%)")
    ax1.set_ylim(0, 95)
    ax1.set_title("Tỷ lệ hồ sơ Đã nộp vs Chưa nhập liệu theo năm tạo (Kiểm chứng rò rỉ năm)")
    for i, (v1, v2) in enumerate(zip(by_year["TyLeDaNop_Pct"], by_year["TyLeTrangThai0_Pct"])):
        ax1.text(i - 0.18, v1 + 1.5, f"{v1:.1f}%", ha="center", va="bottom", fontsize=8)
        ax1.text(i + 0.18, v2 + 1.5, f"{v2:.1f}%", ha="center", va="bottom", fontsize=8)
    ax1.legend()
    ax1.grid(axis="y", linestyle="--", alpha=0.4)
    plt.tight_layout()
    plt.savefig(os.path.join(OUT_DIR, "bieu_do_01_ty_le_nop_theo_nam.png"))
    plt.close()

    # Chart 2: So sánh mô hình chính (LR vs RF)
    main_df = res_df[res_df["KichBan"] == "1_Chinh_LoaiTT0_KhongNam"]
    metrics = ["ROC_AUC", "F1_Lop1", "Precision_Lop1", "Recall_Lop1"]
    labels = ["ROC-AUC", "F1 (Lớp 1)", "Precision (Lớp 1)", "Recall (Lớp 1)"]
    lr_vals = [main_df[main_df["MoHinh"] == "LogisticRegression"][m].values[0] for m in metrics]
    rf_vals = [main_df[main_df["MoHinh"] == "RandomForest"][m].values[0] for m in metrics]

    fig, ax = plt.subplots(figsize=(8.2, 4.6), dpi=140)
    xm = np.arange(len(metrics))
    ax.bar(xm - 0.18, lr_vals, width=0.35, color="#3b82f6", label="Logistic Regression (balanced)")
    ax.bar(xm + 0.18, rf_vals, width=0.35, color="#10b981", label="Random Forest (depth=12, 200 trees)")
    ax.set_xticks(xm)
    ax.set_xticklabels(labels)
    ax.set_ylim(0, 1.05)
    ax.set_ylabel("Điểm số")
    ax.set_title("So sánh hiệu năng mô hình chính (Loại TT0, Không dùng CreatedYear)")
    for i, (v1, v2) in enumerate(zip(lr_vals, rf_vals)):
        ax.text(i - 0.18, v1 + 0.02, f"{v1:.3f}", ha="center", fontsize=8.5)
        ax.text(i + 0.18, v2 + 0.02, f"{v2:.3f}", ha="center", fontsize=8.5)
    ax.legend()
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    plt.tight_layout()
    plt.savefig(os.path.join(OUT_DIR, "bieu_do_02_so_sanh_mo_hinh.png"))
    plt.close()

    # Chart 3: Top 12 đặc trưng ảnh hưởng mạnh nhất (Random Forest)
    top_fi = fi_df.head(12).iloc[::-1]
    fig, ax = plt.subplots(figsize=(9.5, 5.2), dpi=140)
    ax.barh(top_fi["FeatureLabel"], top_fi["Importance"], color="#1f4e79")
    ax.set_xlabel("Mức độ quan trọng (Feature Importance)")
    ax.set_title("Top 12 yếu tố ảnh hưởng mạnh nhất đến khả năng nộp hồ sơ (Random Forest)")
    for i, v in enumerate(top_fi["Importance"]):
        ax.text(v + 0.002, i, f"{v:.3f}", va="center", fontsize=8)
    ax.grid(axis="x", linestyle="--", alpha=0.4)
    plt.tight_layout()
    plt.savefig(os.path.join(OUT_DIR, "bieu_do_03_top_yeu_to_anh_huong.png"))
    plt.close()

    print("\nTop 10 features (RandomForest):")
    print(fi_df.head(10)[["FeatureLabel", "Importance"]].to_string(index=False))

    print("\nTop 8 provinces (excl TT0, n>=100):")
    print(by_prov[by_prov["TongHoSo"] >= 100].head(8).to_string(index=False))

    print("\nTop 8 programs (excl TT0, n>=100):")
    print(by_prog[by_prog["TongHoSo"] >= 100].head(8).to_string(index=False))

    print("\nChannels (excl TT0):")
    print(by_ch.to_string(index=False))

if __name__ == "__main__":
    main()
