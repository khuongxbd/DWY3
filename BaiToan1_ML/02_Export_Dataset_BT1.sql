-- ============================================================================
-- BÀI TOÁN 1: Xuất dataset sạch cấp hồ sơ (Grain: 1 dòng = 1 ApplicationKey)
-- Loại ApplicationKey = 0; tổng hợp ngành từ FactHoSoNganh và kênh từ FactKenhTuyenSinh
-- ============================================================================
SET NOCOUNT ON;
USE DWCK;
GO

;WITH NganhAgg AS (
    SELECT
        fn.ApplicationKey,
        COUNT(*) AS SoNganhDangKy,
        MAX(CASE WHEN fn.StudyModeKey = 1 THEN 1 ELSE 0 END) AS HasTrucTuyen,
        MAX(CASE WHEN fn.StudyModeKey = 2 THEN 1 ELSE 0 END) AS HasTuXa,
        MIN(fn.ProgramKey) AS PrimaryProgramKey
    FROM dbo.FactHoSoNganh fn
    WHERE fn.ApplicationKey > 0
    GROUP BY fn.ApplicationKey
),
KenhAgg AS (
    SELECT
        fk.ApplicationKey,
        COUNT(*) AS TongSoKenh,
        MAX(CASE WHEN dk.ChannelGroup = N'Kenh' THEN 1 ELSE 0 END) AS CoKenh,
        MAX(CASE WHEN dk.ChannelGroup = N'Hinhthuc' THEN 1 ELSE 0 END) AS CoHinhThuc,
        SUM(CASE WHEN dk.ChannelGroup = N'Kenh' THEN 1 ELSE 0 END) AS SoKenh,
        SUM(CASE WHEN dk.ChannelGroup = N'Hinhthuc' THEN 1 ELSE 0 END) AS SoHinhThuc,
        MIN(fk.ChannelKey) AS PrimaryChannelKey
    FROM dbo.FactKenhTuyenSinh fk
    LEFT JOIN dbo.DimKenhTuyenSinh dk ON dk.ChannelKey = fk.ChannelKey
    WHERE fk.ApplicationKey > 0
    GROUP BY fk.ApplicationKey
)
SELECT
    f.ApplicationKey,
    f.SourceApplicationID,
    f.CurrentStatusKey,
    ISNULL(st.StatusCode, -1) AS StatusCode,
    ISNULL(st.StatusName, N'Không xác định') AS StatusName,
    CASE WHEN f.CurrentStatusKey IN (7, 8, 9) THEN 1 ELSE 0 END AS DaNop,
    CASE WHEN f.CurrentStatusKey = 7 THEN 1 ELSE 0 END AS DaNop_20,
    f.GenderKey,
    ISNULL(gt.GenderName, N'Không xác định') AS GenderName,
    f.EducationLevelKey,
    ISNULL(td.EducationLevelName, N'Không xác định') AS EducationLevelName,
    f.ApplicantTypeKey,
    ISNULL(dt.TypeName, N'Không xác định') AS ApplicantTypeName,
    f.ProvinceKey,
    ISNULL(t.ProvinceName, N'Không xác định') AS ProvinceName,
    f.NationalityKey,
    ISNULL(qt.NationalityName, N'Không xác định') AS NationalityName,
    f.ReligionKey,
    ISNULL(tg.ReligionName, N'Không xác định') AS ReligionName,
    f.CreatedDateKey / 10000 AS CreatedYear,
    (f.CreatedDateKey / 100) % 100 AS CreatedMonth,
    (( (f.CreatedDateKey / 100) % 100 ) - 1) / 3 + 1 AS CreatedQuarter,
    ISNULL(na.SoNganhDangKy, 0) AS SoNganhDangKy,
    ISNULL(na.HasTrucTuyen, 0) AS HasTrucTuyen,
    ISNULL(na.HasTuXa, 0) AS HasTuXa,
    CASE
        WHEN ISNULL(na.HasTrucTuyen, 0) = 1 AND ISNULL(na.HasTuXa, 0) = 1 THEN 3
        WHEN ISNULL(na.HasTrucTuyen, 0) = 1 THEN 1
        WHEN ISNULL(na.HasTuXa, 0) = 1 THEN 2
        ELSE 0
    END AS StudyModeCombo,
    ISNULL(na.PrimaryProgramKey, 0) AS PrimaryProgramKey,
    ISNULL(dn.ProgramName, N'Không xác định') AS PrimaryProgramName,
    ISNULL(ka.TongSoKenh, 0) AS TongSoKenh,
    ISNULL(ka.CoKenh, 0) AS CoKenh,
    ISNULL(ka.CoHinhThuc, 0) AS CoHinhThuc,
    ISNULL(ka.SoKenh, 0) AS SoKenh,
    ISNULL(ka.SoHinhThuc, 0) AS SoHinhThuc,
    ISNULL(ka.PrimaryChannelKey, 0) AS PrimaryChannelKey,
    ISNULL(dk.ChannelName, N'Không xác định') AS PrimaryChannelName
FROM dbo.FactHoSo f
LEFT JOIN dbo.DimTrangthai st ON st.StatusKey = f.CurrentStatusKey
LEFT JOIN dbo.DimGioitinh gt ON gt.GenderKey = f.GenderKey
LEFT JOIN dbo.DimTrinhdo td ON td.EducationLevelKey = f.EducationLevelKey
LEFT JOIN dbo.DimDoituong dt ON dt.ApplicantTypeKey = f.ApplicantTypeKey
LEFT JOIN dbo.DimTinh t ON t.ProvinceKey = f.ProvinceKey
LEFT JOIN dbo.DimQuocTich qt ON qt.NationalityKey = f.NationalityKey
LEFT JOIN dbo.DimTonGiao tg ON tg.ReligionKey = f.ReligionKey
LEFT JOIN NganhAgg na ON na.ApplicationKey = f.ApplicationKey
LEFT JOIN dbo.DimNganh dn ON dn.ProgramKey = na.PrimaryProgramKey
LEFT JOIN KenhAgg ka ON ka.ApplicationKey = f.ApplicationKey
LEFT JOIN dbo.DimKenhTuyenSinh dk ON dk.ChannelKey = ka.PrimaryChannelKey
WHERE f.ApplicationKey > 0
ORDER BY f.ApplicationKey;
GO
