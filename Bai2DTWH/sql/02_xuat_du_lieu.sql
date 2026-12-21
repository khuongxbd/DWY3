-- ============================================================================
-- BƯỚC 2: XUẤT 4 BẢNG DỮ LIỆU TỪ TuyenSinh_DW RA CSV (UTF-8)
-- ============================================================================
USE TuyenSinh_DW;
GO

-- 1. fact_hoso.csv
SELECT
    ApplicationKey,
    CreatedDateKey,
    GenderKey,
    EducationLevelKey,
    ApplicantTypeKey,
    ProvinceKey,
    NationalityKey,
    ReligionKey
FROM dbo.FactHoSo;

-- 2. fact_kenh.csv
SELECT
    ApplicationKey,
    ChannelKey
FROM dbo.FactKenhTuyenSinh;

-- 3. dim_kenh.csv
SELECT
    ChannelKey,
    ChannelName,
    ChannelGroup,
    SourceColumn
FROM dbo.DimKenhTuyenSinh;

-- 4. fact_hoso_nganh.csv
SELECT
    ApplicationKey,
    ProgramKey,
    StudyModeKey
FROM dbo.FactHoSoNganh;
