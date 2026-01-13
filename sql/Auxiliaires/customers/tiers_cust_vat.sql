SELECT *
FROM database_name.schema_name.DimCustomer dc 
WHERE VATRegistrationNo IS NULL OR VATRegistrationNo = ''
AND blocked = 0
