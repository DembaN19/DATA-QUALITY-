-- siret/tva = vide
SELECT *
FROM database_name.schema_name.DimCustomer dc 
WHERE (
    (SirenSiret IS NULL OR SirenSiret = '' OR LEN(SirenSiret) NOT IN (9, 14))
    AND CountryRegionCode = 'FR'
)
AND blocked = 0
