-- cat /ss cat = vide

SELECT *
FROM database_name.schema_name.DimVendor dv 
WHERE CategoryCode IS NULL or CategoryCode = ''
and vendorpostinggroup   not in  ('SAL','SALARIES','SALARIE')
