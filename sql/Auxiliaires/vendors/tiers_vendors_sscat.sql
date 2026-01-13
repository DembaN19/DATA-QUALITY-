SELECT *
FROM database_name.schema_name.DimVendor dv 
WHERE SubCategoryCode IS NULL or SubCategoryCode = ''
and vendorpostinggroup   not in  ('SAL','SALARIES','SALARIE')
