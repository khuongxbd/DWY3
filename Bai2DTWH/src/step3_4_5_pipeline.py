import json
import os
import re
import unicodedata
import warnings
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    f1_score,
    hamming_loss,
    multilabel_confusion_matrix,
    precision_score,
    recall_score,
)
from sklearn.model_selection import train_test_split
from sklearn.multioutput import MultiOutputClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

warnings.filterwarnings("ignore")
plt.rcParams["font.sans-serif"] = ["DejaVu Sans", "Arial"]
plt.rcParams["axes.unicode_minus"] = False

BASE_DIR = r"d:\Bai2DTWH"
DATA_DIR = os.path.join(BASE_DIR, "data")
OUT_DIR = os.path.join(BASE_DIR, "outputs")
CHART_DIR = os.path.join(BASE_DIR, "charts")
os.makedirs(OUT_DIR, exist_ok=True)
os.makedirs(CHART_DIR, exist_ok=True)


def slugify_vn(text: str) -> str:
    text = str(text).replace("Đ", "D").replace("đ", "d")
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    text = re.sub(r"[^A-Za-z0-9]+", "", text.title())
    return text


def load_data():
    hoso = pd.read_csv(os.path.join(DATA_DIR, "fact_hoso.csv"))
    kenh = pd.read_csv(os.path.join(DATA_DIR, "fact_kenh.csv"))
    dim_kenh = pd.read_csv(os.path.join(DATA_DIR, "dim_kenh.csv"))
    nganh = pd.read_csv(os.path.join(DATA_DIR, "fact_hoso_nganh.csv"))
    dim_tinh = pd.read_csv(os.path.join(DATA_DIR, "dim_tinh.csv"))
    dim_nganh = pd.read_csv(os.path.join(DATA_DIR, "dim_nganh.csv"))
    return hoso, kenh, dim_kenh, nganh, dim_tinh, dim_nganh


def plot_trend_charts(hoso_valid, kenh, dim_kenh):
    # 1. Coverage by year
    apps_with_kenh = set(kenh["ApplicationKey"].unique())
    hoso_valid = hoso_valid.copy()
    hoso_valid["CoKenh"] = hoso_valid["ApplicationKey"].isin(apps_with_kenh).astype(int)
    cov = (
        hoso_valid.groupby("CreatedYear")
        .agg(TongHoSo=("ApplicationKey", "count"), SoHoSoCoKenh=("CoKenh", "sum"))
        .reset_index()
    )
    cov["TyLeCoKenh"] = (cov["SoHoSoCoKenh"] / cov["TongHoSo"] * 100).round(2)
    cov.to_csv(os.path.join(OUT_DIR, "trend_coverage_by_year.csv"), index=False, encoding="utf-8-sig")

    fig, ax1 = plt.subplots(figsize=(9, 4.8))
    bars = ax1.bar(cov["CreatedYear"].astype(str), cov["TongHoSo"], color="#B0C4DE", label="Tổng hồ sơ")
    ax1.bar(cov["CreatedYear"].astype(str), cov["SoHoSoCoKenh"], color="#2B5B84", label="Hồ sơ có kênh")
    ax1.set_ylabel("Số lượng hồ sơ")
    ax1.set_xlabel("Năm tạo hồ sơ")
    ax2 = ax1.twinx()
    ax2.plot(cov["CreatedYear"].astype(str), cov["TyLeCoKenh"], color="#D9534F", marker="o", linewidth=2.2, label="Tỷ lệ có kênh (%)")
    ax2.set_ylabel("Tỷ lệ có kênh (%)")
    ax2.set_ylim(0, 108)
    for i, v in enumerate(cov["TyLeCoKenh"]):
        ax2.text(i, v + 3, f"{v:.1f}%", ha="center", fontsize=8.5, color="#B52B27", fontweight="bold")
    ax1.set_title("Độ phủ dữ liệu kênh tuyển sinh theo năm (2018–2026)", fontsize=12, fontweight="bold")
    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(lines1 + lines2, labels1 + labels2, loc="upper left", fontsize=8.5)
    plt.tight_layout()
    plt.savefig(os.path.join(CHART_DIR, "chart1_coverage_by_year.png"), dpi=160)
    plt.close()

    # 2. Top channels by ChannelGroup
    kenh_dim = kenh.merge(dim_kenh, on="ChannelKey", how="left")
    grp_counts = (
        kenh_dim.groupby(["ChannelKey", "ChannelName", "ChannelGroup"])
        .size()
        .reset_index(name="SoLuotChon")
        .sort_values("SoLuotChon", ascending=False)
    )
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.8))
    for ax, grp, color in zip(axes, ["Kenh", "Hinhthuc"], ["#2E7D32", "#1565C0"]):
        sub = grp_counts[grp_counts["ChannelGroup"] == grp].head(10).sort_values("SoLuotChon", ascending=True)
        ax.barh(sub["ChannelName"], sub["SoLuotChon"], color=color)
        ax.set_title(f"Nhóm {grp} (Top 10)", fontsize=11, fontweight="bold")
        ax.set_xlabel("Số lượt chọn")
        for idx, val in enumerate(sub["SoLuotChon"]):
            ax.text(val + 120, idx, f"{val:,}", va="center", fontsize=8)
        ax.set_xlim(0, sub["SoLuotChon"].max() * 1.18)
    plt.suptitle("So sánh lượt chọn theo nhóm Kenh vs Hinhthuc", fontsize=12, fontweight="bold")
    plt.tight_layout()
    plt.savefig(os.path.join(CHART_DIR, "chart2_top_channels_by_group.png"), dpi=160)
    plt.close()

    # 3. Trend of Top 5 channels across years
    top5_keys = grp_counts.head(5)["ChannelKey"].tolist()
    ky = kenh_dim.merge(hoso_valid[["ApplicationKey", "CreatedYear"]], on="ApplicationKey", how="inner")
    ky_top5 = ky[ky["ChannelKey"].isin(top5_keys)].copy()
    ky_top5["Label"] = ky_top5["ChannelGroup"] + "_" + ky_top5["ChannelName"]
    pivot_yr = ky_top5.groupby(["CreatedYear", "Label"]).size().unstack(fill_value=0)
    pivot_yr.to_csv(os.path.join(OUT_DIR, "trend_top5_by_year.csv"), encoding="utf-8-sig")

    fig, ax = plt.subplots(figsize=(9.5, 4.8))
    for col in pivot_yr.columns:
        ax.plot(pivot_yr.index.astype(str), pivot_yr[col], marker="o", linewidth=2, label=col)
    ax.set_title("Xu hướng Top 5 kênh/hình thức phổ biến nhất qua các năm", fontsize=12, fontweight="bold")
    ax.set_xlabel("Năm")
    ax.set_ylabel("Số lượt chọn")
    ax.legend(fontsize=8.5, loc="upper left")
    ax.grid(alpha=0.3)
    plt.tight_layout()
    plt.savefig(os.path.join(CHART_DIR, "chart3_channel_trend_by_year.png"), dpi=160)
    plt.close()

    return cov, grp_counts


def build_ml_dataset(hoso, kenh, dim_kenh, nganh):
    # Filter out invalid CreatedDateKey == 0 (1 record)
    hoso = hoso[hoso["CreatedDateKey"] > 19000000].copy()
    hoso["CreatedYear"] = (hoso["CreatedDateKey"] // 10000).astype(int)
    hoso["CreatedMonth"] = ((hoso["CreatedDateKey"] // 100) % 100).astype(int)
    hoso["CreatedQuarter"] = ((hoso["CreatedMonth"] - 1) // 3 + 1).astype(int)

    # Aggregate FactHoSoNganh by ApplicationKey
    nganh_sorted = nganh.sort_values(["ApplicationKey", "ProgramKey", "StudyModeKey"])
    nganh_agg = (
        nganh_sorted.groupby("ApplicationKey")
        .agg(
            ProgramKey=("ProgramKey", "first"),
            StudyModeKey=("StudyModeKey", "first"),
            SoNganh=("ProgramKey", "nunique"),
            CoTrucTuyen=("StudyModeKey", lambda s: int((s == 1).any())),
            CoTuXa=("StudyModeKey", lambda s: int((s == 2).any())),
        )
        .reset_index()
    )
    nganh_agg["ProgramChinh"] = nganh_agg["ProgramKey"]

    df = hoso.merge(nganh_agg, on="ApplicationKey", how="left")
    df["ProgramKey"] = df["ProgramKey"].fillna(0).astype(int)
    df["ProgramChinh"] = df["ProgramChinh"].fillna(0).astype(int)
    df["StudyModeKey"] = df["StudyModeKey"].fillna(0).astype(int)
    df["SoNganh"] = df["SoNganh"].fillna(0).astype(int)
    df["CoTrucTuyen"] = df["CoTrucTuyen"].fillna(0).astype(int)
    df["CoTuXa"] = df["CoTuXa"].fillna(0).astype(int)

    # Build multi-label target: Top 15 ChannelKey + KhongChonKenh
    kenh_dim = kenh.merge(dim_kenh, on="ChannelKey", how="inner")
    top15 = (
        kenh_dim.groupby(["ChannelKey", "ChannelName", "ChannelGroup"])
        .size()
        .reset_index(name="Count")
        .sort_values("Count", ascending=False)
        .head(15)
        .copy()
    )
    top15["LabelCol"] = top15.apply(
        lambda r: f"{r['ChannelGroup']}_{slugify_vn(r['ChannelName'])}", axis=1
    )

    kenh_top15 = kenh_dim[kenh_dim["ChannelKey"].isin(top15["ChannelKey"])].merge(
        top15[["ChannelKey", "LabelCol"]], on="ChannelKey", how="left"
    )
    kenh_top15["Val"] = 1
    y_pivot = (
        kenh_top15.pivot_table(
            index="ApplicationKey", columns="LabelCol", values="Val", aggfunc="max", fill_value=0
        )
        .reset_index()
    )

    # Applications with ANY row in fact_kenh (even outside top 15)
    apps_with_any_kenh = set(kenh["ApplicationKey"].unique())
    df = df.merge(y_pivot, on="ApplicationKey", how="left")
    target_cols = top15["LabelCol"].tolist()
    for c in target_cols:
        df[c] = df[c].fillna(0).astype(int)
    df["KhongChonKenh"] = (~df["ApplicationKey"].isin(apps_with_any_kenh)).astype(int)
    target_cols.append("KhongChonKenh")

    # Channel distribution stats per application
    ch_per_app = kenh.groupby("ApplicationKey").size()
    avg_channels_all = float(df["ApplicationKey"].map(ch_per_app).fillna(0).mean())
    avg_channels_selected = float(ch_per_app.mean())

    return df, target_cols, top15, {
        "avg_channels_all": round(avg_channels_all, 3),
        "avg_channels_selected": round(avg_channels_selected, 3),
    }


def evaluate_model(X_train, X_test, y_train, y_test, cat_cols, num_cols, target_cols, model_name):
    pre = ColumnTransformer(
        transformers=[
            ("cat", OneHotEncoder(handle_unknown="ignore"), cat_cols),
            ("num", "passthrough", num_cols),
        ]
    )
    rf = RandomForestClassifier(
        n_estimators=100,
        max_depth=20,
        min_samples_leaf=5,
        n_jobs=-1,
        random_state=42,
    )
    clf = Pipeline([("pre", pre), ("clf", MultiOutputClassifier(rf))])
    clf.fit(X_train, y_train)
    y_pred = clf.predict(X_test)
    # Predict probabilities for each label
    probs_list = clf.predict_proba(X_test)
    y_prob = np.column_stack(
        [p[:, 1] if p.shape[1] == 2 else np.zeros(len(X_test)) for p in probs_list]
    )

    micro_f1 = float(f1_score(y_test, y_pred, average="micro", zero_division=0))
    macro_f1 = float(f1_score(y_test, y_pred, average="macro", zero_division=0))
    h_loss = float(hamming_loss(y_test, y_pred))

    prec_per = precision_score(y_test, y_pred, average=None, zero_division=0)
    rec_per = recall_score(y_test, y_pred, average=None, zero_division=0)
    f1_per = f1_score(y_test, y_pred, average=None, zero_division=0)
    supports = y_test.sum(axis=0)

    rows = []
    for i, col in enumerate(target_cols):
        rows.append(
            {
                "MoHinh": model_name,
                "Nhan": col,
                "Precision": round(float(prec_per[i]), 4),
                "Recall": round(float(rec_per[i]), 4),
                "F1": round(float(f1_per[i]), 4),
                "Support": int(supports[i]),
                "Micro_F1": round(micro_f1, 4),
                "Macro_F1": round(macro_f1, 4),
                "Hamming_Loss": round(h_loss, 4),
            }
        )

    mcm = multilabel_confusion_matrix(y_test, y_pred)
    return clf, rows, y_prob, mcm, {"Micro_F1": micro_f1, "Macro_F1": macro_f1, "Hamming_Loss": h_loss}


def plot_model_results(summary_metrics, mcm, target_cols, top5_cols):
    # Chart 4: Model Comparison
    fig, ax = plt.subplots(figsize=(8.5, 4.5))
    models = list(summary_metrics.keys())
    x = np.arange(len(models))
    width = 0.25
    micro_vals = [summary_metrics[m]["Micro_F1"] for m in models]
    macro_vals = [summary_metrics[m]["Macro_F1"] for m in models]
    ham_vals = [summary_metrics[m]["Hamming_Loss"] for m in models]

    b1 = ax.bar(x - width, micro_vals, width, label="Micro-F1", color="#2B5B84")
    b2 = ax.bar(x, macro_vals, width, label="Macro-F1", color="#2E7D32")
    b3 = ax.bar(x + width, ham_vals, width, label="Hamming Loss", color="#D9534F")
    for bars in [b1, b2, b3]:
        for bar in bars:
            h = bar.get_height()
            ax.text(bar.get_x() + bar.get_width() / 2, h + 0.01, f"{h:.3f}", ha="center", fontsize=8)
    ax.set_xticks(x)
    ax.set_xticklabels(models, fontsize=9)
    ax.set_ylim(0, 0.85)
    ax.set_title("So sánh hiệu năng mô hình (Có Năm vs Không Năm & Tập 2018–2024)", fontsize=11, fontweight="bold")
    ax.legend()
    plt.tight_layout()
    plt.savefig(os.path.join(CHART_DIR, "chart4_model_comparison.png"), dpi=160)
    plt.close()

    # Chart 5: Confusion matrices for Top 5 channels
    fig, axes = plt.subplots(1, 5, figsize=(15, 3.2))
    for ax, col in zip(axes, top5_cols):
        idx = target_cols.index(col)
        cm = mcm[idx]
        ax.imshow(cm, cmap="Blues")
        for r in range(2):
            for c in range(2):
                ax.text(
                    c, r, f"{cm[r, c]:,}",
                    ha="center", va="center",
                    color="white" if cm[r, c] > cm.max() / 2 else "black",
                    fontsize=9, fontweight="bold"
                )
        ax.set_xticks([0, 1])
        ax.set_yticks([0, 1])
        ax.set_xticklabels(["Dự đoán 0", "Dự đoán 1"], fontsize=7.5)
        ax.set_yticklabels(["Thực tế 0", "Thực tế 1"], fontsize=7.5)
        ax.set_title(col, fontsize=8.5, fontweight="bold")
    plt.suptitle("Ma trận nhầm lẫn Top 5 kênh phổ biến nhất (Mô hình Không có Năm)", fontsize=11, fontweight="bold")
    plt.tight_layout()
    plt.savefig(os.path.join(CHART_DIR, "chart5_confusion_matrices_top5.png"), dpi=160)
    plt.close()


def main():
    hoso, kenh, dim_kenh, nganh, dim_tinh, dim_nganh = load_data()
    df, target_cols, top15, ch_stats = build_ml_dataset(hoso, kenh, dim_kenh, nganh)
    cov_df, grp_counts = plot_trend_charts(df, kenh, dim_kenh)

    # Save top15 metadata
    top15.to_csv(os.path.join(OUT_DIR, "top15_labels_meta.csv"), index=False, encoding="utf-8-sig")

    # Feature sets (strictly NO leakage columns)
    cat_cols = [
        "GenderKey", "EducationLevelKey", "ApplicantTypeKey",
        "ProvinceKey", "NationalityKey", "ReligionKey",
        "ProgramKey", "StudyModeKey",
    ]
    num_cols_no_year = ["CreatedMonth", "CreatedQuarter", "SoNganh", "CoTrucTuyen", "CoTuXa"]
    num_cols_with_year = ["CreatedYear"] + num_cols_no_year

    # Stratified 80/20 split by (CreatedYear + KhongChonKenh)
    strat_key = df["CreatedYear"].astype(str) + "_" + df["KhongChonKenh"].astype(str)
    train_idx, test_idx = train_test_split(
        df.index, test_size=0.2, random_state=42, stratify=strat_key
    )
    train_df = df.loc[train_idx]
    test_df = df.loc[test_idx]
    y_train = train_df[target_cols].values
    y_test = test_df[target_cols].values

    all_rows = []
    summary_metrics = {}

    # 1. Version WITH CreatedYear
    _, rows_wy, _, _, sum_wy = evaluate_model(
        train_df[cat_cols + num_cols_with_year],
        test_df[cat_cols + num_cols_with_year],
        y_train, y_test, cat_cols, num_cols_with_year, target_cols,
        "RF_CoNam_Full"
    )
    all_rows.extend(rows_wy)
    summary_metrics["RF_CoNam_Full"] = sum_wy

    # 2. Version WITHOUT CreatedYear
    clf_ny, rows_ny, y_prob_ny, mcm_ny, sum_ny = evaluate_model(
        train_df[cat_cols + num_cols_no_year],
        test_df[cat_cols + num_cols_no_year],
        y_train, y_test, cat_cols, num_cols_no_year, target_cols,
        "RF_KhongNam_Full"
    )
    all_rows.extend(rows_ny)
    summary_metrics["RF_KhongNam_Full"] = sum_ny

    # 3. Clean years subset (2018-2024) WITHOUT CreatedYear
    df_clean = df[df["CreatedYear"].between(2018, 2024)].copy()
    strat_clean = df_clean["CreatedYear"].astype(str) + "_" + df_clean["KhongChonKenh"].astype(str)
    tr_c, te_c = train_test_split(df_clean.index, test_size=0.2, random_state=42, stratify=strat_clean)
    _, rows_c, _, _, sum_c = evaluate_model(
        df_clean.loc[tr_c, cat_cols + num_cols_no_year],
        df_clean.loc[te_c, cat_cols + num_cols_no_year],
        df_clean.loc[tr_c, target_cols].values,
        df_clean.loc[te_c, target_cols].values,
        cat_cols, num_cols_no_year, target_cols,
        "RF_KhongNam_2018_2024"
    )
    all_rows.extend(rows_c)
    summary_metrics["RF_KhongNam_2018_2024"] = sum_c

    # 4. Temporal split (Train 2018-2023 -> Test 2024) without CreatedYear
    tr_t = df[df["CreatedYear"].between(2018, 2023)]
    te_t = df[df["CreatedYear"] == 2024]
    _, rows_t, _, _, sum_t = evaluate_model(
        tr_t[cat_cols + num_cols_no_year],
        te_t[cat_cols + num_cols_no_year],
        tr_t[target_cols].values,
        te_t[target_cols].values,
        cat_cols, num_cols_no_year, target_cols,
        "RF_Temporal_Test2024"
    )
    all_rows.extend(rows_t)
    summary_metrics["RF_Temporal_Test2024"] = sum_t

    # Save ket_qua_bt2.csv at root d:\Bai2DTWH\ket_qua_bt2.csv
    res_df = pd.DataFrame(all_rows)
    res_df.to_csv(os.path.join(BASE_DIR, "ket_qua_bt2.csv"), index=False, encoding="utf-8-sig")

    # Plot charts 4 & 5
    top5_cols = top15["LabelCol"].head(5).tolist()
    plot_model_results(summary_metrics, mcm_ny, target_cols, top5_cols)

    # Generate recommendations using RF_KhongNam_Full on test_df (or full 2018-2024 / full dataset)
    # Using RF_KhongNam_Full on all valid applications gives complete coverage of all provinces & programs
    probs_all_list = clf_ny.predict_proba(df[cat_cols + num_cols_no_year])
    probs_all = np.column_stack(
        [p[:, 1] if p.shape[1] == 2 else np.zeros(len(df)) for p in probs_all_list]
    )
    label_to_meta = top15.set_index("LabelCol")[["ChannelName", "ChannelGroup"]].to_dict("index")
    channel_cols = top15["LabelCol"].tolist()

    prob_df = pd.DataFrame(probs_all[:, : len(channel_cols)], columns=channel_cols, index=df.index)
    prob_df["ProvinceKey"] = df["ProvinceKey"].values
    prob_df["ProgramKey"] = df["ProgramKey"].values

    # goi_y_kenh_theo_tinh.csv
    prov_mean = prob_df.groupby("ProvinceKey")[channel_cols].mean().reset_index()
    prov_long = prov_mean.melt(id_vars=["ProvinceKey"], var_name="LabelCol", value_name="XacSuat")
    prov_long["ChannelName"] = prov_long["LabelCol"].map(lambda c: label_to_meta[c]["ChannelName"])
    prov_long["ChannelGroup"] = prov_long["LabelCol"].map(lambda c: label_to_meta[c]["ChannelGroup"])
    prov_long["XacSuat"] = prov_long["XacSuat"].round(4)
    prov_out = prov_long[["ProvinceKey", "ChannelName", "ChannelGroup", "XacSuat"]].sort_values(
        ["ProvinceKey", "XacSuat"], ascending=[True, False]
    )
    prov_out.to_csv(os.path.join(BASE_DIR, "goi_y_kenh_theo_tinh.csv"), index=False, encoding="utf-8-sig")

    # goi_y_kenh_theo_nganh.csv
    prog_mean = prob_df.groupby("ProgramKey")[channel_cols].mean().reset_index()
    prog_long = prog_mean.melt(id_vars=["ProgramKey"], var_name="LabelCol", value_name="XacSuat")
    prog_long["ChannelName"] = prog_long["LabelCol"].map(lambda c: label_to_meta[c]["ChannelName"])
    prog_long["ChannelGroup"] = prog_long["LabelCol"].map(lambda c: label_to_meta[c]["ChannelGroup"])
    prog_long["XacSuat"] = prog_long["XacSuat"].round(4)
    prog_out = prog_long[["ProgramKey", "ChannelName", "ChannelGroup", "XacSuat"]].sort_values(
        ["ProgramKey", "XacSuat"], ascending=[True, False]
    )
    prog_out.to_csv(os.path.join(BASE_DIR, "goi_y_kenh_theo_nganh.csv"), index=False, encoding="utf-8-sig")

    # Save summary JSON for bao_cao_bt2.md and Word generator
    pipeline_summary = {
        "total_valid_rows": int(len(df)),
        "train_rows": int(len(train_df)),
        "test_rows": int(len(test_df)),
        "channel_stats": ch_stats,
        "summary_metrics": {k: {mk: round(mv, 4) for mk, mv in v.items()} for k, v in summary_metrics.items()},
        "top5_confusion_matrices": {
            col: mcm_ny[target_cols.index(col)].tolist() for col in top5_cols
        },
    }
    with open(os.path.join(OUT_DIR, "pipeline_summary.json"), "w", encoding="utf-8") as f:
        json.dump(pipeline_summary, f, ensure_ascii=False, indent=2)

    print("=== PIPELINE COMPLETED ===")
    for k, v in pipeline_summary["summary_metrics"].items():
        print(f"  {k}: Micro-F1={v['Micro_F1']}, Macro-F1={v['Macro_F1']}, Hamming={v['Hamming_Loss']}")
    print("Channel stats:", ch_stats)


if __name__ == "__main__":
    main()
