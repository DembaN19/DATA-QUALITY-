-- code postal = vide
SELECT * 
FROM database_name.schema_name.DimCustomer dc
WHERE PostCode IS NULL
   OR LTRIM(RTRIM(PostCode)) = ''               -- vide ou uniquement espaces
   OR PATINDEX('%[0-9A-Za-z]%', PostCode) = 0  -- pas d'alphanumérique
   OR PostCode like '%[A-Za-z]%'
AND blocked = 0
AND CountryRegionCode = 'FR'