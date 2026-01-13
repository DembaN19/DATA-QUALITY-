-- country = vide
select *
from database_name.schema_name.DimCustomer dc 
where CountryRegionCode is null or CountryRegionCode = ''
AND blocked = 0