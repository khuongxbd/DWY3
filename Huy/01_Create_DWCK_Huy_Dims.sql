-- ============================================================================
-- DDL cho DB đích DWCK (5 bảng Dimension do Huy phụ trách)
-- Nguồn tham chiếu: CCETuyensinh (.\SQLEXPRESS)
-- Tài liệu chuẩn: Document 3.docx & repo mẫu khuongxbd/DWY3
-- ============================================================================

IF DB_ID(N'DWCK') IS NULL
BEGIN
    CREATE DATABASE DWCK;
END
GO

USE DWCK;
GO

-- 1. DimTonGiao
IF OBJECT_ID(N'dbo.DimTonGiao', N'U') IS NOT NULL
    DROP TABLE dbo.DimTonGiao;
GO
CREATE TABLE dbo.DimTonGiao (
    ReligionKey  INT           NOT NULL PRIMARY KEY,
    ReligionCode INT           NULL,
    ReligionName NVARCHAR(100) NOT NULL
);
GO

-- 2. DimTinh
IF OBJECT_ID(N'dbo.DimTinh', N'U') IS NOT NULL
    DROP TABLE dbo.DimTinh;
GO
CREATE TABLE dbo.DimTinh (
    ProvinceKey       INT           NOT NULL PRIMARY KEY,
    ProvinceCode      INT           NULL,
    ProvinceName      NVARCHAR(180) NOT NULL,
    ProvinceAdminCode NVARCHAR(50)  NULL
);
GO

-- 3. DimNganh
IF OBJECT_ID(N'dbo.DimNganh', N'U') IS NOT NULL
    DROP TABLE dbo.DimNganh;
GO
CREATE TABLE dbo.DimNganh (
    ProgramKey          INT           NOT NULL PRIMARY KEY,
    ProgramCode         INT           NULL,
    ProgramName         NVARCHAR(300) NOT NULL,
    ProgramNameOnDegree NVARCHAR(300) NULL,
    ProgramNameEnglish  NVARCHAR(500) NULL,
    ProgramTypeCode     INT           NULL,
    IsDeleted           BIT           NOT NULL
);
GO

-- 4. DimNhanVien
IF OBJECT_ID(N'dbo.DimNhanVien', N'U') IS NOT NULL
    DROP TABLE dbo.DimNhanVien;
GO
CREATE TABLE dbo.DimNhanVien (
    EmployeeKey    INT           NOT NULL PRIMARY KEY,
    UserCode       INT           NULL,
    EmployeeName   NVARCHAR(300) NOT NULL,
    DepartmentName NVARCHAR(200) NULL,
    SourceAccount  NVARCHAR(50)  NULL
);
GO

-- 5. DimTime
IF OBJECT_ID(N'dbo.DimTime', N'U') IS NOT NULL
    DROP TABLE dbo.DimTime;
GO
CREATE TABLE dbo.DimTime (
    TimeKey    INT          NOT NULL PRIMARY KEY,
    [Hour]     INT          NULL,
    [Minute]   INT          NULL,
    [Second]   INT          NULL,
    TimePeriod NVARCHAR(50) NOT NULL
);
GO
