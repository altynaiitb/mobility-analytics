CREATE SCHEMA security;
GO

CREATE TABLE security.UserBorough (
    user_email VARCHAR(200) NOT NULL,
    borough VARCHAR(50) NOT NULL
);
GO

INSERT INTO security.UserBorough (user_email, borough)
VALUES ('replace-with-your-fabric-sign-in@example.com', 'ALL');
GO

CREATE FUNCTION security.fn_zone_access(@zone_key AS INT)
RETURNS TABLE
WITH SCHEMABINDING
AS
RETURN
    SELECT 1 AS allowed
    WHERE EXISTS (
        SELECT 1
        FROM security.UserBorough AS access
        INNER JOIN dbo.DimZone AS zone ON zone.borough = access.borough OR access.borough = 'ALL'
        WHERE access.user_email = USER_NAME() AND zone.zone_key = @zone_key
    );
GO

CREATE SECURITY POLICY security.BoroughPolicy
ADD FILTER PREDICATE security.fn_zone_access(zone_key) ON dbo.FactTaxiDaily,
ADD FILTER PREDICATE security.fn_zone_access(zone_key) ON dbo.FactAirQualityDaily
WITH (STATE = ON);
GO
