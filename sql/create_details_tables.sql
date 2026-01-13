-- Table pour les détails des tiers
CREATE TABLE anomalies_data_quality_tiers_full (
    ID INT IDENTITY(1,1) PRIMARY KEY,
    Type VARCHAR(50) NOT NULL,        -- 'Client' ou 'Frs'
    Entity VARCHAR(50) NOT NULL,
    Code_Tiers VARCHAR(50) NOT NULL,
    Nom_tiers VARCHAR(255),
    Code_Postal VARCHAR(50),
    Ville VARCHAR(255),
    Pays VARCHAR(50),
    Categorie_SS_cat VARCHAR(255),
    SirenSiret VARCHAR(50),
    Label_erreur VARCHAR(255) NOT NULL,
    AnomalyID VARCHAR(50) NOT NULL,
    FOREIGN KEY (AnomalyID) REFERENCES anomalies_data_quality(ID)
);

-- Table pour les détails des transactions
CREATE TABLE anomalies_data_quality_transactions (
    ID INT IDENTITY(1,1) PRIMARY KEY,
    Type VARCHAR(50) NOT NULL,        -- 'Sales' ou 'Purchases'
    Entity VARCHAR(50) NOT NULL,
    DocumentNo VARCHAR(50) NOT NULL,
    BusinessLine VARCHAR(255),
    ODS VARCHAR(255),
    SalesPersonCode VARCHAR(50),
    SourceNo VARCHAR(50),
    Label_erreur VARCHAR(255) NOT NULL,
    AnomalyID VARCHAR(50) NOT NULL,
    FOREIGN KEY (AnomalyID) REFERENCES anomalies_data_quality(ID)
);
