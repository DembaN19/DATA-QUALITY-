-- siret/tva = vide
SELECT *
FROM database_name.schema_name.DimVendor dv 
WHERE (
    (SirenSiret IS NULL OR SirenSiret = '' OR LEN(SirenSiret) NOT IN (9, 14))
    AND CountryRegionCode = 'FR'
)

and vendorpostinggroup   not in  ('SAL','SALARIES','SALARIE')
