select *
from database_name.schema_name.DimCustomer dc 
where SalesPersonCode is null or SalesPersonCode = ''
AND blocked = 0