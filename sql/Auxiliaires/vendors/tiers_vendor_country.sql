SELECT *
FROM database_name.schema_name.DimVendor dv
where CountryRegionCode is null or CountryRegionCode = ''
and vendorpostinggroup   not in  ('SAL','SALARIES','SALARIE')
