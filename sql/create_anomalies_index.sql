-- Index composite pour optimiser la recherche des anomalies existantes
CREATE NONCLUSTERED INDEX IX_anomalies_data_quality_lookup
ON usp.anomalies_data_quality_full (Entity, Source, AnomalyType, AnomalousValue)
INCLUDE (Status)
WHERE Status != 'Corrected';

-- Statistiques pour améliorer les performances des requêtes
UPDATE STATISTICS usp.anomalies_data_quality;
