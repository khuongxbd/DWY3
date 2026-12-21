-- ============================================================================
-- BƯỚC 1: KIỂM CHỨNG DỮ LIỆU TRÊN SQL SERVER (TuyenSinh_DW / DWCK)
-- Lưu ý: Thay đổi tên Database (USE TuyenSinh_DW hoặc USE DWCK) cho đúng thực tế.
-- ============================================================================
USE TuyenSinh_DW;
GO

-- 1. Đếm số dòng & độ phủ của FactKenhTuyenSinh so với FactHoSo
SELECT
    (SELECT COUNT(*) FROM dbo.FactHoSo) AS TongHoSo,
    (SELECT COUNT(*) FROM dbo.FactKenhTuyenSinh) AS TongDong_FactKenh,
    (SELECT COUNT(DISTINCT ApplicationKey) FROM dbo.FactKenhTuyenSinh) AS SoHoSo_CoItNhat1Kenh,
    CAST(
        (SELECT COUNT(DISTINCT ApplicationKey) FROM dbo.FactKenhTuyenSinh) * 100.0
        / NULLIF((SELECT COUNT(*) FROM dbo.FactHoSo), 0)
        AS DECIMAL(5, 2)
    ) AS TyLeCoKenh_PhanTram;

-- 2. Kiểm tra trùng dòng
-- 2a. Trùng ApplicationKey trong FactHoSo
SELECT ApplicationKey, COUNT(*) AS SoLanXuatHien
FROM dbo.FactHoSo
GROUP BY ApplicationKey
HAVING COUNT(*) > 1;

-- 2b. Trùng cặp (ApplicationKey, ChannelKey) trong FactKenhTuyenSinh
SELECT ApplicationKey, ChannelKey, COUNT(*) AS SoLanXuatHien
FROM dbo.FactKenhTuyenSinh
GROUP BY ApplicationKey, ChannelKey
HAVING COUNT(*) > 1;

-- 3. Thống kê Top 15 ChannelKey phổ biến nhất (tách riêng theo ChannelGroup)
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

-- 3b. Top kênh phổ biến theo từng năm (dựa vào CreatedDateKey = YYYYMMDD)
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

-- 4. Kiểm tra độ phủ kênh theo từng năm
SELECT
    h.CreatedDateKey / 10000 AS Nam,
    COUNT(DISTINCT h.ApplicationKey) AS TongHoSo,
    COUNT(DISTINCT k.ApplicationKey) AS SoHoSoCoKenh,
    COUNT(DISTINCT h.ApplicationKey) - COUNT(DISTINCT k.ApplicationKey) AS SoHoSoThieuKenh,
    CAST(
        COUNT(DISTINCT k.ApplicationKey) * 100.0
        / NULLIF(COUNT(DISTINCT h.ApplicationKey), 0)
        AS DECIMAL(5, 2)
    ) AS TyLeCoKenh_PhanTram
FROM dbo.FactHoSo h
LEFT JOIN dbo.FactKenhTuyenSinh k ON h.ApplicationKey = k.ApplicationKey
GROUP BY h.CreatedDateKey / 10000
ORDER BY Nam;

-- 5. Kiểm tra chéo với bảng nguồn Dangky (cần chỉnh lại tên DB nguồn và cột khóa nếu khác)
-- Mục đích: đối chiếu các hồ sơ không có dòng trong FactKenhTuyenSinh xem nguồn là NULL hay 0 (không chọn).
/*
SELECT TOP 100
    h.ApplicationKey,
    h.CreatedDateKey / 10000 AS Nam,
    dk.*
FROM dbo.FactHoSo h
LEFT JOIN dbo.FactKenhTuyenSinh k ON h.ApplicationKey = k.ApplicationKey
LEFT JOIN NguonDB.dbo.Dangky dk ON h.ApplicationKey = dk.ApplicationKey -- kiểm tra lại tên khóa liên kết
WHERE k.ApplicationKey IS NULL;
*/
