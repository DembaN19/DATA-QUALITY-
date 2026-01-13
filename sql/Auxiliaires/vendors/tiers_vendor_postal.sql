-- code postal = vide

select *
from database_name.schema_name.DimVendor dv
WHERE PostCode IS NULL
   OR LTRIM(RTRIM(PostCode)) = ''               -- vide ou uniquement espaces
   OR PATINDEX('%[0-9A-Za-z]%', PostCode) = 0  -- pas d'alphanumérique
   OR PostCode like '%[A-Za-z]%'
and vendorpostinggroup   not in  ('SAL','SALARIES','SALARIE')
and countryregioncode = 'FR'
