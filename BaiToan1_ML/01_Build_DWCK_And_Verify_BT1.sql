-- ============================================================================
-- BÀI TOÁN 1: Dựng đầy đủ các bảng Dim/Fact trong DWCK (khớp 100% repo DWY3)
-- và chạy 4 kiểm chứng bắt buộc ở Mục 11 trước khi huấn luyện mô hình
-- ============================================================================
SET NOCOUNT ON;
USE DWCK;
GO

-- 1. DimApplicant (rút gọn đúng khóa để khớp JOIN của ETLFactHoSo.ktr)
IF OBJECT_ID(N'dbo.DimApplicant', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.DimApplicant (
        ApplicantKey  INT          NOT NULL PRIMARY KEY,
        ApplicantCode VARCHAR(64)  NOT NULL
    );
END
TRUNCATE TABLE dbo.DimApplicant;
INSERT INTO dbo.DimApplicant (ApplicantKey, ApplicantCode) VALUES (0, 'UNKNOWN');
;WITH CleanApplicant AS (
    SELECT COALESCE(
        CASE WHEN LEN(LTRIM(RTRIM(CMND))) IN (9, 12) AND LTRIM(RTRIM(CMND)) NOT LIKE '%[^0-9]%'
                  AND LTRIM(RTRIM(CMND)) NOT IN ('000000000','111111111','123456789','000000000000','111111111111')
             THEN 'CMND_' + LTRIM(RTRIM(CMND)) END,
        CASE WHEN LEN(LTRIM(RTRIM(Sdt))) IN (10, 11) AND LEFT(LTRIM(RTRIM(Sdt)),1)='0' AND LTRIM(RTRIM(Sdt)) NOT LIKE '%[^0-9]%'
                  AND LTRIM(RTRIM(Sdt)) NOT IN ('0000000000','0123456789','0999999999')
             THEN 'SDT_' + LTRIM(RTRIM(Sdt)) END,
        CASE WHEN LTRIM(RTRIM(Email)) LIKE '%_@_%._%'
             THEN 'EMAIL_' + LOWER(LTRIM(RTRIM(Email))) END,
        CASE WHEN NULLIF(COALESCE(NULLIF(LTRIM(RTRIM(Kodau)),''), NULLIF(LTRIM(RTRIM(Hoten)),'')), '') IS NOT NULL
             THEN 'NAME_' + UPPER(COALESCE(NULLIF(LTRIM(RTRIM(Kodau)),''), NULLIF(LTRIM(RTRIM(Hoten)),'')))
                  + '_' + ISNULL(CONVERT(VARCHAR(10), Ngaisinh, 23), 'NODOB') END
    ) AS RawIdentifier
    FROM CCETuyensinh.dbo.Dangky
),
Hashed AS (
    SELECT DISTINCT CONVERT(VARCHAR(64), HASHBYTES('SHA2_256', RawIdentifier), 2) AS ApplicantCode
    FROM CleanApplicant WHERE RawIdentifier IS NOT NULL
)
INSERT INTO dbo.DimApplicant (ApplicantKey, ApplicantCode)
SELECT ROW_NUMBER() OVER (ORDER BY ApplicantCode), ApplicantCode FROM Hashed;
GO

-- 2. DimTrinhdo
IF OBJECT_ID(N'dbo.DimTrinhdo', N'U') IS NULL
    CREATE TABLE dbo.DimTrinhdo (EducationLevelKey INT NOT NULL PRIMARY KEY, EducationLevelCode INT NULL, EducationLevelName NVARCHAR(300) NOT NULL);
TRUNCATE TABLE dbo.DimTrinhdo;
INSERT INTO dbo.DimTrinhdo VALUES (0, NULL, N'Không xác định');
INSERT INTO dbo.DimTrinhdo
SELECT ROW_NUMBER() OVER (ORDER BY id), CAST(id AS INT), LTRIM(RTRIM(Ten)) FROM CCETuyensinh.dbo.Trinhdo;
GO

-- 3. DimGioitinh
IF OBJECT_ID(N'dbo.DimGioitinh', N'U') IS NULL
    CREATE TABLE dbo.DimGioitinh (GenderKey INT NOT NULL PRIMARY KEY, GenderCode INT NULL, GenderName NVARCHAR(150) NOT NULL);
TRUNCATE TABLE dbo.DimGioitinh;
INSERT INTO dbo.DimGioitinh VALUES (0, NULL, N'Không xác định');
;WITH gt AS (
    SELECT DISTINCT CAST(d.GT AS INT) AS GenderCode,
           COALESCE(dc.Ten, N'Không xác định (Mã ' + CAST(d.GT AS NVARCHAR(20)) + N')') AS GenderName
    FROM CCETuyensinh.dbo.Dangky d
    LEFT JOIN CCETuyensinh.dbo.DChung dc ON dc.Style = 4 AND dc.Value = d.GT
    WHERE d.GT IS NOT NULL
)
INSERT INTO dbo.DimGioitinh
SELECT ROW_NUMBER() OVER (ORDER BY GenderCode), GenderCode, GenderName FROM gt;
GO

-- 4. DimDoituong
IF OBJECT_ID(N'dbo.DimDoituong', N'U') IS NULL
    CREATE TABLE dbo.DimDoituong (ApplicantTypeKey INT NOT NULL PRIMARY KEY, TypeCode INT NULL, TypeName NVARCHAR(300) NOT NULL);
TRUNCATE TABLE dbo.DimDoituong;
INSERT INTO dbo.DimDoituong VALUES (0, NULL, N'Không xác định');
INSERT INTO dbo.DimDoituong
SELECT ROW_NUMBER() OVER (ORDER BY CAST([Value] AS INT)),
       CAST([Value] AS INT),
       CASE WHEN [Value] = 0 THEN N'Chưa xác định' ELSE LTRIM(RTRIM([Ten])) END
FROM CCETuyensinh.dbo.DChung
WHERE [Style] = 1 AND ISNULL([del], 0) = 0;
GO

-- 5. DimQuocTich
IF OBJECT_ID(N'dbo.DimQuocTich', N'U') IS NULL
    CREATE TABLE dbo.DimQuocTich (NationalityKey INT NOT NULL PRIMARY KEY, NationalityCode INT NULL, NationalityName NVARCHAR(100) NOT NULL);
TRUNCATE TABLE dbo.DimQuocTich;
INSERT INTO dbo.DimQuocTich VALUES (0, NULL, N'Không xác định');
INSERT INTO dbo.DimQuocTich
SELECT ROW_NUMBER() OVER (ORDER BY id), CAST(id AS INT), LTRIM(RTRIM(Ten))
FROM CCETuyensinh.dbo.Nuoc WHERE ISNULL(del, 0) = 0;
GO

-- 6. DimHinhThucDaoTao
IF OBJECT_ID(N'dbo.DimHinhThucDaoTao', N'U') IS NULL
    CREATE TABLE dbo.DimHinhThucDaoTao (StudyModeKey INT NOT NULL PRIMARY KEY, StudyModeName NVARCHAR(100) NOT NULL);
TRUNCATE TABLE dbo.DimHinhThucDaoTao;
INSERT INTO dbo.DimHinhThucDaoTao VALUES (0, N'Không xác định'), (1, N'Trực tuyến'), (2, N'Từ xa');
GO

-- 7. DimKenhTuyenSinh (khớp ETLDimKenhTuyenSinh.ktr)
IF OBJECT_ID(N'dbo.DimKenhTuyenSinh', N'U') IS NULL
    CREATE TABLE dbo.DimKenhTuyenSinh (ChannelKey INT NOT NULL PRIMARY KEY, ChannelName NVARCHAR(100) NOT NULL, ChannelGroup NVARCHAR(50) NOT NULL, SourceColumn NVARCHAR(128) NULL);
TRUNCATE TABLE dbo.DimKenhTuyenSinh;
INSERT INTO dbo.DimKenhTuyenSinh VALUES (0, N'Không xác định', N'Không xác định', NULL);
;WITH cols AS (
    SELECT COLUMN_NAME AS SourceColumn, ORDINAL_POSITION
    FROM CCETuyensinh.INFORMATION_SCHEMA.COLUMNS
    WHERE TABLE_SCHEMA = 'dbo' AND TABLE_NAME = 'Dangky'
      AND (COLUMN_NAME LIKE 'Kenh%' OR COLUMN_NAME LIKE 'Hinhthuc%')
      AND COLUMN_NAME NOT IN ('HinhthucDtao', 'Bang1HinhthucDtao')
)
INSERT INTO dbo.DimKenhTuyenSinh (ChannelKey, ChannelName, ChannelGroup, SourceColumn)
SELECT ROW_NUMBER() OVER (ORDER BY ORDINAL_POSITION),
       CASE
           WHEN SourceColumn LIKE '%DVLienket' OR SourceColumn LIKE '%DvLienket' THEN N'Đơn vị liên kết'
           WHEN SourceColumn LIKE '%BaoTNien' THEN N'Báo Thanh Niên'
           WHEN SourceColumn LIKE '%BaoTTre' THEN N'Báo Tuổi Trẻ'
           WHEN SourceColumn LIKE '%Google' THEN N'Google'
           WHEN SourceColumn LIKE '%ThanhnienOL' THEN N'Thanh Niên Online'
           WHEN SourceColumn LIKE '%Facebook' THEN N'Facebook'
           WHEN SourceColumn LIKE '%Bangron' THEN N'Băng rôn'
           WHEN SourceColumn LIKE '%Toroi' THEN N'Tờ rơi'
           WHEN SourceColumn LIKE '%Nguoiquen' THEN N'Người quen'
           WHEN SourceColumn LIKE '%VnExpress' THEN N'VnExpress'
           ELSE SourceColumn
       END,
       CASE WHEN SourceColumn LIKE 'Hinhthuc%' THEN N'Hinhthuc' ELSE N'Kenh' END,
       SourceColumn
FROM cols;
GO

-- 8. FactHoSo (khớp 100% SQL trong ETLFactHoSo.ktr của nhóm trưởng)
IF OBJECT_ID(N'dbo.FactHoSo', N'U') IS NOT NULL DROP TABLE dbo.FactHoSo;
CREATE TABLE dbo.FactHoSo (
    ApplicationKey      INT            NOT NULL PRIMARY KEY,
    SourceApplicationID INT            NULL,
    ApplicantKey        INT            NOT NULL,
    CreatedDateKey      INT            NOT NULL,
    SubmitDateKey       INT            NOT NULL,
    CurrentStatusKey    INT            NOT NULL,
    EducationLevelKey   INT            NOT NULL,
    GenderKey           INT            NOT NULL,
    ApplicantTypeKey    INT            NOT NULL,
    ProvinceKey         INT            NOT NULL,
    NationalityKey      INT            NOT NULL,
    EthnicityKey        INT            NOT NULL,
    ReligionKey         INT            NOT NULL,
    DiemXT              DECIMAL(10, 2) NULL,
    DiemTT              DECIMAL(10, 2) NULL,
    DTB10               DECIMAL(10, 2) NULL,
    DTB12               DECIMAL(10, 2) NULL,
    DTB4                DECIMAL(10, 2) NULL,
    ApplicationCount    INT            NOT NULL
);
INSERT INTO dbo.FactHoSo VALUES (0, NULL, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, NULL, NULL, NULL, NULL, NULL, 0);
;WITH src AS (
    SELECT
        CAST(d.id AS INT) AS SourceApplicationID,
        ISNULL(da.ApplicantKey, 0) AS ApplicantKey,
        CAST(CASE
            WHEN d.Ngaytao IS NOT NULL THEN YEAR(d.Ngaytao)*10000 + MONTH(d.Ngaytao)*100 + DAY(d.Ngaytao)
            WHEN d.Datetao IS NOT NULL THEN YEAR(d.Datetao)*10000 + MONTH(d.Datetao)*100 + DAY(d.Datetao)
            ELSE 0
        END AS INT) AS CreatedDateKey,
        CAST(CASE
            WHEN d.Ngaynop IS NOT NULL AND d.Ngaynop BETWEEN 19000101 AND 21001231 THEN d.Ngaynop
            ELSE 0
        END AS INT) AS SubmitDateKey,
        ISNULL(dt.StatusKey, 0) AS CurrentStatusKey,
        ISNULL(td.EducationLevelKey, 0) AS EducationLevelKey,
        ISNULL(gt.GenderKey, 0) AS GenderKey,
        ISNULL(doit.ApplicantTypeKey, 0) AS ApplicantTypeKey,
        ISNULL(tinh.ProvinceKey, 0) AS ProvinceKey,
        ISNULL(qt.NationalityKey, 0) AS NationalityKey,
        0 AS EthnicityKey,
        ISNULL(tg.ReligionKey, 0) AS ReligionKey,
        CAST(d.DiemXT AS DECIMAL(10, 2)) AS DiemXT,
        CAST(d.DiemTT AS DECIMAL(10, 2)) AS DiemTT,
        CAST(d.DTB10 AS DECIMAL(10, 2)) AS DTB10,
        CAST(d.DTB12 AS DECIMAL(10, 2)) AS DTB12,
        CAST(d.DTB4 AS DECIMAL(10, 2)) AS DTB4,
        CAST(1 AS INT) AS ApplicationCount
    FROM CCETuyensinh.dbo.Dangky d
    LEFT JOIN DWCK.dbo.DimApplicant da     ON da.ApplicantCode      = CAST(d.id AS VARCHAR(50))
    LEFT JOIN DWCK.dbo.DimTrangthai dt     ON dt.StatusCode         = d.Trangthai
    LEFT JOIN DWCK.dbo.DimTrinhdo td       ON td.EducationLevelCode = d.Trinhdo
    LEFT JOIN DWCK.dbo.DimGioitinh gt      ON gt.GenderCode         = d.GT
    LEFT JOIN DWCK.dbo.DimDoituong doit    ON doit.TypeCode         = d.Doituong
    LEFT JOIN DWCK.dbo.DimTinh tinh
        ON REPLACE(REPLACE(REPLACE(REPLACE(REPLACE(REPLACE(
               LOWER(LTRIM(RTRIM(tinh.ProvinceName))),
               N'thành phố ', N''), N'thủ đô ', N''), N'tỉnh ', N''),
               N'tp. ', N''), N'tp ', N''), N' ', N'')
         = CASE
             WHEN LOWER(LTRIM(RTRIM(d.Noisinh))) LIKE N'%đà nẵng%' THEN N'đànẵng'
             WHEN LOWER(LTRIM(RTRIM(d.Noisinh))) LIKE N'%hồ chí minh%'
               OR LOWER(LTRIM(RTRIM(d.Noisinh))) LIKE N'%hcm%' THEN N'hồchíminh'
             WHEN LOWER(LTRIM(RTRIM(d.Noisinh))) LIKE N'%hà nội%' THEN N'hànội'
             WHEN LOWER(LTRIM(RTRIM(d.Noisinh))) LIKE N'%cần thơ%' THEN N'cầnthơ'
             WHEN LOWER(LTRIM(RTRIM(d.Noisinh))) LIKE N'%hải phòng%' THEN N'hảiphòng'
             WHEN LOWER(LTRIM(RTRIM(d.Noisinh))) LIKE N'%bà rịa%' THEN N'bàrịa-vũngtàu'
             WHEN LOWER(LTRIM(RTRIM(d.Noisinh))) LIKE N'%đăk nông%'
               OR LOWER(LTRIM(RTRIM(d.Noisinh))) LIKE N'%đắk nông%' THEN N'đắknông'
             WHEN LOWER(LTRIM(RTRIM(d.Noisinh))) LIKE N'%đắc lắc%'
               OR LOWER(LTRIM(RTRIM(d.Noisinh))) LIKE N'%đăk lăk%'
               OR LOWER(LTRIM(RTRIM(d.Noisinh))) LIKE N'%đắk lắk%' THEN N'đắklắk'
             WHEN LOWER(LTRIM(RTRIM(d.Noisinh))) LIKE N'%tthiên%'
               OR LOWER(LTRIM(RTRIM(d.Noisinh))) LIKE N'%thừa thiên%' THEN N'thừathiênhuế'
             WHEN LOWER(LTRIM(RTRIM(d.Noisinh))) LIKE N'%kontum%'
               OR LOWER(LTRIM(RTRIM(d.Noisinh))) LIKE N'%kon tum%' THEN N'kontum'
             ELSE REPLACE(REPLACE(REPLACE(REPLACE(REPLACE(REPLACE(
                      LOWER(LTRIM(RTRIM(d.Noisinh))),
                      N'thành phố ', N''), N'thủ đô ', N''), N'tỉnh ', N''),
                      N'tp. ', N''), N'tp ', N''), N' ', N'')
           END
    LEFT JOIN DWCK.dbo.DimQuocTich qt      ON qt.NationalityCode    = d.Quoctich
    LEFT JOIN DWCK.dbo.DimTonGiao tg       ON tg.ReligionCode       = d.Tongiao
    WHERE ISNULL(d.del, 0) = 0
)
INSERT INTO dbo.FactHoSo
SELECT ROW_NUMBER() OVER (ORDER BY SourceApplicationID), * FROM src;
GO

-- 9. FactHoSoNganh (khớp ETLFactHoSoNganh.ktr)
IF OBJECT_ID(N'dbo.FactHoSoNganh', N'U') IS NOT NULL DROP TABLE dbo.FactHoSoNganh;
CREATE TABLE dbo.FactHoSoNganh (
    ApplicationKey      INT NOT NULL,
    ProgramKey          INT NOT NULL,
    StudyModeKey        INT NOT NULL,
    SourceApplicationID INT NOT NULL,
    CreatedDateKey      INT NOT NULL,
    ProgramCount        INT NOT NULL
);
;WITH RawNganh AS (
    SELECT d.id AS SourceApplicationID,
           CASE WHEN d.Ngaytao IS NOT NULL THEN CONVERT(INT, CONVERT(CHAR(8), d.Ngaytao, 112))
                WHEN d.Datetao IS NOT NULL THEN CONVERT(INT, CONVERT(CHAR(8), d.Datetao, 112)) ELSE 0 END AS CreatedDateKey,
           CAST(LTRIM(RTRIM(d.NganhTructuyen)) AS NVARCHAR(50)) AS NganhCode, 1 AS StudyModeKey
    FROM CCETuyensinh.dbo.Dangky d
    WHERE ISNULL(d.del, 0) = 0 AND d.NganhTructuyen IS NOT NULL AND LTRIM(RTRIM(CAST(d.NganhTructuyen AS NVARCHAR(50)))) NOT IN (N'', N'0')
    UNION
    SELECT d.id AS SourceApplicationID,
           CASE WHEN d.Ngaytao IS NOT NULL THEN CONVERT(INT, CONVERT(CHAR(8), d.Ngaytao, 112))
                WHEN d.Datetao IS NOT NULL THEN CONVERT(INT, CONVERT(CHAR(8), d.Datetao, 112)) ELSE 0 END AS CreatedDateKey,
           CAST(LTRIM(RTRIM(d.NganhTuxa)) AS NVARCHAR(50)) AS NganhCode, 2 AS StudyModeKey
    FROM CCETuyensinh.dbo.Dangky d
    WHERE ISNULL(d.del, 0) = 0 AND d.NganhTuxa IS NOT NULL AND LTRIM(RTRIM(CAST(d.NganhTuxa AS NVARCHAR(50)))) NOT IN (N'', N'0')
)
INSERT INTO dbo.FactHoSoNganh
SELECT ISNULL(f.ApplicationKey, 0), ISNULL(n.ProgramKey, 0), r.StudyModeKey, r.SourceApplicationID, r.CreatedDateKey, 1
FROM RawNganh r
LEFT JOIN DWCK.dbo.FactHoSo f ON f.SourceApplicationID = r.SourceApplicationID
LEFT JOIN DWCK.dbo.DimNganh n ON CAST(n.ProgramCode AS NVARCHAR(50)) = r.NganhCode;
GO

-- 10. FactKenhTuyenSinh (khớp ETLFactKenhTuyenSinh.ktr)
IF OBJECT_ID(N'dbo.FactKenhTuyenSinh', N'U') IS NOT NULL DROP TABLE dbo.FactKenhTuyenSinh;
CREATE TABLE dbo.FactKenhTuyenSinh (
    ApplicationKey      INT NOT NULL,
    ChannelKey          INT NOT NULL,
    SelectedCount       INT NOT NULL,
    SourceApplicationID INT NOT NULL,
    CreatedDateKey      INT NOT NULL
);
;WITH Unpivoted AS (
    SELECT d.id AS SourceApplicationID,
           CASE WHEN d.Ngaytao IS NOT NULL THEN CONVERT(INT, CONVERT(CHAR(8), d.Ngaytao, 112))
                WHEN d.Datetao IS NOT NULL THEN CONVERT(INT, CONVERT(CHAR(8), d.Datetao, 112)) ELSE 0 END AS CreatedDateKey,
           v.SourceColumn, v.IsSelected
    FROM CCETuyensinh.dbo.Dangky d
    CROSS APPLY (VALUES
        ('KenhDVLienket', d.KenhDVLienket), ('KenhBaoTNien', d.KenhBaoTNien), ('KenhBaoTTre', d.KenhBaoTTre),
        ('KenhGoogle', d.KenhGoogle), ('KenhThanhnienOL', d.KenhThanhnienOL), ('KenhFacebook', d.KenhFacebook),
        ('KenhBangron', d.KenhBangron), ('KenhToroi', d.KenhToroi), ('KenhNguoiquen', d.KenhNguoiquen), ('KenhVnExpress', d.KenhVnExpress),
        ('HinhthucDvLienket', d.HinhthucDvLienket), ('HinhthucBaoTNien', d.HinhthucBaoTNien), ('HinhthucBaoTTre', d.HinhthucBaoTTre),
        ('HinhthucGoogle', d.HinhthucGoogle), ('HinhthucThanhnienOL', d.HinhthucThanhnienOL), ('HinhthucFacebook', d.HinhthucFacebook),
        ('HinhthucBangron', d.HinhthucBangron), ('HinhthucToroi', d.HinhthucToroi), ('HinhthucNguoiquen', d.HinhthucNguoiquen), ('HinhthucVnExpress', d.HinhthucVnExpress)
    ) v(SourceColumn, IsSelected)
    WHERE ISNULL(d.del, 0) = 0 AND v.IsSelected = 1
)
INSERT INTO dbo.FactKenhTuyenSinh
SELECT ISNULL(f.ApplicationKey, 0), ISNULL(k.ChannelKey, 0), 1, u.SourceApplicationID, u.CreatedDateKey
FROM Unpivoted u
LEFT JOIN DWCK.dbo.FactHoSo f ON f.SourceApplicationID = u.SourceApplicationID
LEFT JOIN DWCK.dbo.DimKenhTuyenSinh k ON k.SourceColumn = u.SourceColumn;
GO

-- ============================================================================
-- MỤC 11: 4 KIỂM CHỨNG BẮT BUỘC TRƯỚC KHI TRAIN
-- ============================================================================
SELECT '=== CHECK 1: DUPLICATE & UNKNOWN CHECK ON FactHoSo ===' AS sec;
SELECT
    COUNT(*) AS total_rows_all,
    SUM(CASE WHEN ApplicationKey = 0 THEN 1 ELSE 0 END) AS unknown_rows,
    SUM(CASE WHEN ApplicationKey > 0 THEN 1 ELSE 0 END) AS valid_rows,
    COUNT(DISTINCT CASE WHEN ApplicationKey > 0 THEN SourceApplicationID END) AS distinct_source_ids,
    SUM(CASE WHEN ApplicationKey > 0 THEN 1 ELSE 0 END) - COUNT(DISTINCT CASE WHEN ApplicationKey > 0 THEN SourceApplicationID END) AS duplicate_source_ids
FROM dbo.FactHoSo;
GO

SELECT '=== CHECK 2: MAPPING CurrentStatusKey <-> DimTrangthai ===' AS sec;
SELECT
    f.CurrentStatusKey,
    t.StatusCode,
    t.StatusName,
    COUNT(*) AS so_ho_so,
    CAST(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER() AS DECIMAL(5,2)) AS ty_le_pct,
    CASE WHEN f.CurrentStatusKey IN (7, 8, 9) THEN 1 ELSE 0 END AS DaNop_Chinh,
    CASE WHEN f.CurrentStatusKey = 7 THEN 1 ELSE 0 END AS DaNop_20
FROM dbo.FactHoSo f
LEFT JOIN dbo.DimTrangthai t ON t.StatusKey = f.CurrentStatusKey
WHERE f.ApplicationKey > 0
GROUP BY f.CurrentStatusKey, t.StatusCode, t.StatusName
ORDER BY f.CurrentStatusKey;
GO

SELECT '=== CHECK 3: TY LE DaNop THEO NAM TAO HO SO (KIEM TRA RO RI NAM) ===' AS sec;
SELECT
    CreatedDateKey / 10000 AS CreatedYear,
    COUNT(*) AS tong_ho_so,
    SUM(CASE WHEN CurrentStatusKey IN (7,8,9) THEN 1 ELSE 0 END) AS so_da_nop,
    CAST(SUM(CASE WHEN CurrentStatusKey IN (7,8,9) THEN 1 ELSE 0 END) * 100.0 / COUNT(*) AS DECIMAL(5,2)) AS ty_le_da_nop_pct,
    SUM(CASE WHEN CurrentStatusKey = 1 THEN 1 ELSE 0 END) AS so_trang_thai_0_chua_nhap_lieu,
    CAST(SUM(CASE WHEN CurrentStatusKey = 1 THEN 1 ELSE 0 END) * 100.0 / COUNT(*) AS DECIMAL(5,2)) AS ty_le_tt0_pct
FROM dbo.FactHoSo
WHERE ApplicationKey > 0
GROUP BY CreatedDateKey / 10000
ORDER BY CreatedYear;
GO

SELECT '=== CHECK 4: DO PHU DAC TRUNG TREN FactHoSo THAT (ALL VS LOAI TRANG THAI 0) ===' AS sec;
SELECT
    'ALL (ApplicationKey > 0)' AS subset,
    COUNT(*) AS n,
    CAST(SUM(CASE WHEN GenderKey > 0 THEN 1 ELSE 0 END)*100.0/COUNT(*) AS DECIMAL(5,2)) AS Gender_pct,
    CAST(SUM(CASE WHEN EducationLevelKey > 0 THEN 1 ELSE 0 END)*100.0/COUNT(*) AS DECIMAL(5,2)) AS Edu_pct,
    CAST(SUM(CASE WHEN ApplicantTypeKey > 0 THEN 1 ELSE 0 END)*100.0/COUNT(*) AS DECIMAL(5,2)) AS Doituong_pct,
    CAST(SUM(CASE WHEN ProvinceKey > 0 THEN 1 ELSE 0 END)*100.0/COUNT(*) AS DECIMAL(5,2)) AS Province_pct,
    CAST(SUM(CASE WHEN NationalityKey > 0 THEN 1 ELSE 0 END)*100.0/COUNT(*) AS DECIMAL(5,2)) AS QuocTich_pct,
    CAST(SUM(CASE WHEN ReligionKey > 0 THEN 1 ELSE 0 END)*100.0/COUNT(*) AS DECIMAL(5,2)) AS TonGiao_pct
FROM dbo.FactHoSo WHERE ApplicationKey > 0
UNION ALL
SELECT
    'EXCLUDING StatusCode=0 (CurrentStatusKey <> 1)',
    COUNT(*),
    CAST(SUM(CASE WHEN GenderKey > 0 THEN 1 ELSE 0 END)*100.0/COUNT(*) AS DECIMAL(5,2)),
    CAST(SUM(CASE WHEN EducationLevelKey > 0 THEN 1 ELSE 0 END)*100.0/COUNT(*) AS DECIMAL(5,2)),
    CAST(SUM(CASE WHEN ApplicantTypeKey > 0 THEN 1 ELSE 0 END)*100.0/COUNT(*) AS DECIMAL(5,2)),
    CAST(SUM(CASE WHEN ProvinceKey > 0 THEN 1 ELSE 0 END)*100.0/COUNT(*) AS DECIMAL(5,2)),
    CAST(SUM(CASE WHEN NationalityKey > 0 THEN 1 ELSE 0 END)*100.0/COUNT(*) AS DECIMAL(5,2)),
    CAST(SUM(CASE WHEN ReligionKey > 0 THEN 1 ELSE 0 END)*100.0/COUNT(*) AS DECIMAL(5,2))
FROM dbo.FactHoSo WHERE ApplicationKey > 0 AND CurrentStatusKey <> 1
UNION ALL
SELECT
    'ONLY StatusCode=0 (CurrentStatusKey = 1)',
    COUNT(*),
    CAST(SUM(CASE WHEN GenderKey > 0 THEN 1 ELSE 0 END)*100.0/COUNT(*) AS DECIMAL(5,2)),
    CAST(SUM(CASE WHEN EducationLevelKey > 0 THEN 1 ELSE 0 END)*100.0/COUNT(*) AS DECIMAL(5,2)),
    CAST(SUM(CASE WHEN ApplicantTypeKey > 0 THEN 1 ELSE 0 END)*100.0/COUNT(*) AS DECIMAL(5,2)),
    CAST(SUM(CASE WHEN ProvinceKey > 0 THEN 1 ELSE 0 END)*100.0/COUNT(*) AS DECIMAL(5,2)),
    CAST(SUM(CASE WHEN NationalityKey > 0 THEN 1 ELSE 0 END)*100.0/COUNT(*) AS DECIMAL(5,2)),
    CAST(SUM(CASE WHEN ReligionKey > 0 THEN 1 ELSE 0 END)*100.0/COUNT(*) AS DECIMAL(5,2))
FROM dbo.FactHoSo WHERE ApplicationKey > 0 AND CurrentStatusKey = 1;
GO

SELECT '=== CHECK 5: DO PHU FactHoSoNganh & FactKenhTuyenSinh ===' AS sec;
SELECT
    (SELECT COUNT(*) FROM dbo.FactHoSo WHERE ApplicationKey > 0) AS total_hoso,
    (SELECT COUNT(DISTINCT ApplicationKey) FROM dbo.FactHoSoNganh WHERE ApplicationKey > 0) AS hoso_co_nganh,
    (SELECT COUNT(DISTINCT ApplicationKey) FROM dbo.FactKenhTuyenSinh WHERE ApplicationKey > 0) AS hoso_co_kenh;
GO
