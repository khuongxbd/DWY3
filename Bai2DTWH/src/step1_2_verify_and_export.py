import json
import os
import pyodbc
import pandas as pd

BASE_DIR = r"d:\Bai2DTWH"
DATA_DIR = os.path.join(BASE_DIR, "data")
OUT_DIR = os.path.join(BASE_DIR, "outputs")
os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(OUT_DIR, exist_ok=True)

def get_connection():
    drivers = [d for d in pyodbc.drivers() if "SQL Server" in d]
    # Prefer ODBC Driver 18 or 17
    driver = None
    for preferred in ["ODBC Driver 18 for SQL Server", "ODBC Driver 17 for SQL Server", "SQL Server"]:
        if preferred in drivers:
            driver = preferred
            break
    if driver is None and drivers:
        driver = drivers[0]
    if driver is None:
        raise RuntimeError("No SQL Server ODBC driver found.")
    conn_str = (
        f"DRIVER={{{driver}}};"
        r"SERVER=.\SQLEXPRESS;"
        "DATABASE=TuyenSinh_DW;"
        "Trusted_Connection=yes;"
        "TrustServerCertificate=yes;"
    )
    return pyodbc.connect(conn_str)


def main():
    conn = get_connection()
    results = {}

    # 1. Row counts & coverage
    q_counts = """
    SELECT
        (SELECT COUNT(*) FROM dbo.FactHoSo) AS TongHoSo,
        (SELECT COUNT(*) FROM dbo.FactKenhTuyenSinh) AS TongDong_FactKenh,
        (SELECT COUNT(DISTINCT ApplicationKey) FROM dbo.FactKenhTuyenSinh) AS SoHoSo_CoItNhat1Kenh,
        CAST(
            (SELECT COUNT(DISTINCT ApplicationKey) FROM dbo.FactKenhTuyenSinh) * 100.0
            / NULLIF((SELECT COUNT(*) FROM dbo.FactHoSo), 0)
            AS DECIMAL(6, 2)
        ) AS TyLeCoKenh_PhanTram;
    """
    df_counts = pd.read_sql(q_counts, conn)
    results["counts"] = df_counts.to_dict(orient="records")[0]
    # Convert Decimal to float/int for JSON
    for k, v in results["counts"].items():
        results["counts"][k] = float(v) if hasattr(v, "as_tuple") else int(v)

    # 2. Duplicate checks
    df_dup_hoso = pd.read_sql(
        "SELECT ApplicationKey, COUNT(*) AS cnt FROM dbo.FactHoSo GROUP BY ApplicationKey HAVING COUNT(*) > 1",
        conn,
    )
    df_dup_kenh = pd.read_sql(
        "SELECT ApplicationKey, ChannelKey, COUNT(*) AS cnt FROM dbo.FactKenhTuyenSinh GROUP BY ApplicationKey, ChannelKey HAVING COUNT(*) > 1",
        conn,
    )
    df_dup_nganh = pd.read_sql(
        "SELECT ApplicationKey, ProgramKey, StudyModeKey, COUNT(*) AS cnt FROM dbo.FactHoSoNganh GROUP BY ApplicationKey, ProgramKey, StudyModeKey HAVING COUNT(*) > 1",
        conn,
    )
    results["duplicates"] = {
        "FactHoSo_dup_ApplicationKey": int(len(df_dup_hoso)),
        "FactKenh_dup_App_Channel": int(len(df_dup_kenh)),
        "FactHoSoNganh_dup_App_Prog_Mode": int(len(df_dup_nganh)),
    }

    # 3. Top 15 ChannelKey overall & by ChannelGroup
    q_top_group = """
    WITH KenhThongKe AS (
        SELECT
            d.ChannelKey,
            d.ChannelName,
            d.ChannelGroup,
            COUNT(*) AS SoLuotChon,
            ROW_NUMBER() OVER (PARTITION BY d.ChannelGroup ORDER BY COUNT(*) DESC) AS ThuHangTrongNhom
        FROM dbo.FactKenhTuyenSinh f
        JOIN dbo.DimKenhTuyenSinh d ON f.ChannelKey = d.ChannelKey
        GROUP BY d.ChannelKey, d.ChannelName, d.ChannelGroup
    )
    SELECT *
    FROM KenhThongKe
    WHERE ThuHangTrongNhom <= 15
    ORDER BY ChannelGroup, ThuHangTrongNhom;
    """
    df_top_group = pd.read_sql(q_top_group, conn)
    df_top_group.to_csv(os.path.join(OUT_DIR, "sql_top15_by_group.csv"), index=False, encoding="utf-8-sig")

    q_top15_overall = """
    SELECT TOP 15
        d.ChannelKey,
        d.ChannelName,
        d.ChannelGroup,
        COUNT(*) AS SoLuotChon
    FROM dbo.FactKenhTuyenSinh f
    JOIN dbo.DimKenhTuyenSinh d ON f.ChannelKey = d.ChannelKey
    GROUP BY d.ChannelKey, d.ChannelName, d.ChannelGroup
    ORDER BY SoLuotChon DESC;
    """
    df_top15_overall = pd.read_sql(q_top15_overall, conn)
    df_top15_overall.to_csv(os.path.join(OUT_DIR, "sql_top15_overall.csv"), index=False, encoding="utf-8-sig")

    # 3b. Top channels by year
    q_by_year = """
    SELECT
        h.CreatedDateKey / 10000 AS Nam,
        d.ChannelGroup,
        d.ChannelKey,
        d.ChannelName,
        COUNT(*) AS SoLuotChon
    FROM dbo.FactKenhTuyenSinh f
    JOIN dbo.FactHoSo h ON f.ApplicationKey = h.ApplicationKey
    JOIN dbo.DimKenhTuyenSinh d ON f.ChannelKey = d.ChannelKey
    GROUP BY h.CreatedDateKey / 10000, d.ChannelGroup, d.ChannelKey, d.ChannelName
    ORDER BY Nam, d.ChannelGroup, SoLuotChon DESC;
    """
    df_by_year = pd.read_sql(q_by_year, conn)
    df_by_year.to_csv(os.path.join(OUT_DIR, "sql_channels_by_year.csv"), index=False, encoding="utf-8-sig")

    # 4. Coverage by year
    q_cov_year = """
    SELECT
        h.CreatedDateKey / 10000 AS Nam,
        COUNT(DISTINCT h.ApplicationKey) AS TongHoSo,
        COUNT(DISTINCT k.ApplicationKey) AS SoHoSoCoKenh,
        COUNT(DISTINCT h.ApplicationKey) - COUNT(DISTINCT k.ApplicationKey) AS SoHoSoThieuKenh,
        CAST(
            COUNT(DISTINCT k.ApplicationKey) * 100.0
            / NULLIF(COUNT(DISTINCT h.ApplicationKey), 0)
            AS DECIMAL(6, 2)
        ) AS TyLeCoKenh_PhanTram
    FROM dbo.FactHoSo h
    LEFT JOIN dbo.FactKenhTuyenSinh k ON h.ApplicationKey = k.ApplicationKey
    GROUP BY h.CreatedDateKey / 10000
    ORDER BY Nam;
    """
    df_cov_year = pd.read_sql(q_cov_year, conn)
    df_cov_year.to_csv(os.path.join(OUT_DIR, "sql_coverage_by_year.csv"), index=False, encoding="utf-8-sig")
    results["coverage_by_year"] = df_cov_year.astype(float).to_dict(orient="records")

    # 5. Cross-check missing-channel applications with CCETuyensinh.dbo.Dangky
    kenh_cols = [
        "KenhDVLienket", "KenhBaoTNien", "KenhBaoTTre", "KenhGoogle",
        "KenhThanhnienOL", "KenhFacebook", "KenhBangron", "KenhToroi",
        "KenhNguoiquen", "KenhVnExpress",
        "HinhthucDvLienket", "HinhthucBaoTNien", "HinhthucBaoTTre", "HinhthucGoogle",
        "HinhthucThanhnienOL", "HinhthucFacebook", "HinhthucBangron", "HinhthucToroi",
        "HinhthucNguoiquen", "HinhthucVnExpress"
    ]
    all_null_cond = " AND ".join([f"dk.{c} IS NULL" for c in kenh_cols])
    any_one_cond = " OR ".join([f"ISNULL(TRY_CAST(dk.{c} AS INT), 0) = 1" for c in kenh_cols])
    q_crosscheck = f"""
    SELECT
        h.CreatedDateKey / 10000 AS Nam,
        COUNT(*) AS TongThieuTrongFactKenh,
        SUM(CASE WHEN dk.id IS NULL THEN 1 ELSE 0 END) AS KhongTimThayTrongDangky,
        SUM(CASE WHEN dk.id IS NOT NULL AND ({all_null_cond}) THEN 1 ELSE 0 END) AS TatCaCotKenhLaNULL,
        SUM(CASE WHEN dk.id IS NOT NULL AND NOT ({all_null_cond}) AND NOT ({any_one_cond}) THEN 1 ELSE 0 END) AS KhongChon_GiaTri0HoacFalse,
        SUM(CASE WHEN dk.id IS NOT NULL AND ({any_one_cond}) THEN 1 ELSE 0 END) AS CoGiaTri1NhungThieuETL
    FROM dbo.FactHoSo h
    LEFT JOIN (SELECT DISTINCT ApplicationKey FROM dbo.FactKenhTuyenSinh) k
        ON h.ApplicationKey = k.ApplicationKey
    LEFT JOIN CCETuyensinh.dbo.Dangky dk
        ON h.SourceApplicationID = dk.id
    WHERE k.ApplicationKey IS NULL
    GROUP BY h.CreatedDateKey / 10000
    ORDER BY Nam;
    """
    df_crosscheck = pd.read_sql(q_crosscheck, conn)
    df_crosscheck.to_csv(os.path.join(OUT_DIR, "sql_crosscheck_dangky.csv"), index=False, encoding="utf-8-sig")
    results["crosscheck_dangky"] = df_crosscheck.fillna(0).astype(int).to_dict(orient="records")

    # =========================================================================
    # STEP 2: Export 4 CSV files (UTF-8) + DimTinh/DimNganh lookups
    # =========================================================================
    exports = {
        "fact_hoso.csv": """
            SELECT ApplicationKey, CreatedDateKey, GenderKey, EducationLevelKey,
                   ApplicantTypeKey, ProvinceKey, NationalityKey, ReligionKey
            FROM dbo.FactHoSo
        """,
        "fact_kenh.csv": """
            SELECT ApplicationKey, ChannelKey
            FROM dbo.FactKenhTuyenSinh
        """,
        "dim_kenh.csv": """
            SELECT ChannelKey, ChannelName, ChannelGroup, SourceColumn
            FROM dbo.DimKenhTuyenSinh
        """,
        "fact_hoso_nganh.csv": """
            SELECT ApplicationKey, ProgramKey, StudyModeKey
            FROM dbo.FactHoSoNganh
        """,
        "dim_tinh.csv": "SELECT ProvinceKey, ProvinceName FROM dbo.DimTinh",
        "dim_nganh.csv": "SELECT ProgramKey, ProgramCode, ProgramName FROM dbo.DimNganh",
    }

    export_stats = {}
    for fname, sql in exports.items():
        df = pd.read_sql(sql, conn)
        out_path = os.path.join(DATA_DIR, fname)
        df.to_csv(out_path, index=False, encoding="utf-8")
        export_stats[fname] = {
            "rows": int(len(df)),
            "cols": list(df.columns),
        }
    results["exports"] = export_stats

    with open(os.path.join(OUT_DIR, "step1_verification.json"), "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)

    conn.close()
    print("=== STEP 1 & 2 COMPLETED ===")
    print("Counts:", results["counts"])
    print("Duplicates:", results["duplicates"])
    print("\nCoverage by year:")
    print(df_cov_year.to_string(index=False))
    print("\nCross-check Dangky:")
    print(df_crosscheck.to_string(index=False))
    print("\nExports:", {k: v["rows"] for k, v in export_stats.items()})


if __name__ == "__main__":
    main()
