SELECT *
FROM database_name.schema_name.DimVendor dv  
WHERE VATRegistrationNo IS NULL OR VATRegistrationNo = ''
and vendorpostinggroup   not in  ('SAL','SALARIES','SALARIE')
