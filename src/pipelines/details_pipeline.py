from datetime import datetime
import logging as logger
import pandas as pd
from typing import Dict, List, Optional
import uuid

def escape_sql_string(value: str) -> str:
    """Escape special characters in SQL string values"""
    if value is None:
        return 'NULL'
    # Remplacer les apostrophes par deux apostrophes pour SQL Server
    return str(value).replace("'", "''")


def get_existing_anomaly_ids(conn, schema: str, table: str) -> set:
    """Récupère les AnomalyID existants dans une table"""
    cursor = conn.cursor()
    sql = f"SELECT DISTINCT AnomalyID FROM {schema}.{table}"
    cursor.execute(sql)
    return {row[0] for row in cursor.fetchall() if row[0] is not None}

def get_tiers_details(conn, new_anomalies: List[Dict], schema) -> pd.DataFrame:
    """Get details for customer/vendor anomalies using SQL Server compatible syntax"""
    if not new_anomalies:
        logger.info("No new anomalies to process for tiers details")
        return pd.DataFrame()
    
    # Récupérer les AnomalyID existants
    existing_ids = get_existing_anomaly_ids(conn, schema, 'anomalies_data_quality_tiers_full')
    
    # Filtrer pour ne garder que les nouvelles anomalies
    new_anomalies = [a for a in new_anomalies if a['ID'] not in existing_ids]
    if not new_anomalies:
        logger.info("All anomalies already processed for tiers details")
        return pd.DataFrame()
    
    cursor = conn.cursor()
    all_results = []
    
    # Séparer les anomalies par type
    customer_anomalies = [a for a in new_anomalies if a['Source'] == 'DimCustomer']
    vendor_anomalies = [a for a in new_anomalies if a['Source'] == 'DimVendor']
    
    logger.info(f"Processing details for {len(customer_anomalies)} customer and {len(vendor_anomalies)} vendor anomalies")
    
    cursor = conn.cursor()
    all_results = []
    
    # Optimisation: Une seule requête pour tous les clients avec VALUES
    if customer_anomalies:
        # Construire la liste des IDs pour la clause IN
        anomaly_ids = [str(a['ID']) for a in customer_anomalies]
        ids_str = ','.join([f"'{id}'" for id in anomaly_ids])
        
        customer_sql = f"""
            SELECT 
                'Client' as Type,
                c.Entity,
                c.No as Code_Tiers,
                c.Name as Nom_tiers,
                c.PostCode as Code_Postal,
                c.City as Ville,
                c.CountryRegionCode as Pays,
                '' as Categorie_SS_cat,
                c.VATRegistrationNo as TVA,
                c.SirenSiret,
                a.AnomalyType as Label_erreur,
                a.ID as AnomalyID,
                c.Typologie 
            FROM {schema}.anomalies_data_quality_full a
            INNER JOIN schema_name.DimCustomer c 
                ON c.No = a.AnomalousValue 
                AND c.Entity = a.Entity
        """
        cursor.execute(customer_sql)
        all_results.extend(cursor.fetchall())
        logger.info(f"Processed {len(customer_anomalies)} customer anomalies in one query")
    
    # Optimisation: Une seule requête pour tous les fournisseurs avec VALUES
    if vendor_anomalies:
        # Construire la liste des IDs pour la clause IN
        anomaly_ids = [str(a['ID']) for a in vendor_anomalies]
        ids_str = ','.join([f"'{id}'" for id in anomaly_ids])
        
        vendor_sql = f"""
            SELECT 
                'Frs' as Type,
                v.Entity,
                v.No as Code_Tiers,
                v.Name as Nom_tiers,
                v.PostCode as Code_Postal,
                v.City as Ville,
                v.CountryRegionCode as Pays,
                concat(v.CategoryCode, ' - ', v.SubCategoryCode) as Categorie_SS_cat,
                v.VATRegistrationNo as TVA,
                v.SirenSiret,
                a.AnomalyType as Label_erreur,
                a.ID as AnomalyID,
                '' as Typologie
            FROM schema_name.DimVendor v
            INNER JOIN {schema}.anomalies_data_quality_full a 
                ON v.No = a.AnomalousValue 
                AND v.Entity = a.Entity
        """
        cursor.execute(vendor_sql)
        all_results.extend(cursor.fetchall())
        logger.info(f"Processed {len(vendor_anomalies)} vendor anomalies in one query")
    
    columns = [
        "Type", "Entity", "Code_Tiers", "Nom_tiers", "Code_Postal", 
        "Ville", "Pays", "Categorie_SS_cat", "TVA", "SirenSiret", 
        "Label_erreur", "AnomalyID", "Typologie"
    ]
    df = pd.DataFrame(all_results, columns=columns)
    cursor.close()
    
    return df


def generate_unique_detail_id():
    """Génère un ID unique pour les détails"""
    return str(uuid.uuid4())

def insert_tiers_details(conn, df: pd.DataFrame, schema: str) -> None:
    """Insert details into the anomalies_data_quality_tiers_full table"""
    if df.empty:
        return
    
    # Vérifier et filtrer les lignes avec AnomalyID non null
    df = df[df['AnomalyID'].notna() & (df['AnomalyID'] != '') & (df['AnomalyID'] != 'None')]
    if df.empty:
        logger.warning("No valid records to insert after removing NULL AnomalyIDs")
        return
    
    # Générer des IDs uniques pour chaque ligne
    df['ID'] = [generate_unique_detail_id() for _ in range(len(df))]
    
    # Log des IDs filtrés pour débogage
    logger.info(f"Generated {len(df)} unique IDs for tiers details")
        
    cursor = conn.cursor()
    try:
        # Prepare SQL statement for tiers
        sql = f"""
        INSERT INTO {schema}.anomalies_data_quality_tiers_full
        (ID, Type, Entity, Code_Tiers, Nom_tiers, Code_Postal, 
         Ville, Pays, Categorie_SS_cat, TVA, SirenSiret, Label_erreur, AnomalyID, Typologie)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        
        # Convert DataFrame to list of tuples
        values = df[[
            'ID', 'Type', 'Entity', 'Code_Tiers', 'Nom_tiers', 'Code_Postal',
            'Ville', 'Pays', 'Categorie_SS_cat', 'TVA', 'SirenSiret', 'Label_erreur', 'AnomalyID', 'Typologie'
        ]].values.tolist()
        
        # Insert records in batches
        batch_size = 10000
        for i in range(0, len(values), batch_size):
            batch = values[i:i + batch_size]
            cursor.executemany(sql, batch)
            conn.commit()
            logger.info(f"Inserted batch of {len(batch)} tiers details")
        
        logger.info(f"Successfully inserted {len(values)} tiers details")
        
    except Exception as e:
        logger.error(f"Error inserting tiers details: {str(e)}")
        conn.rollback()
        raise
    finally:
        cursor.close()

def process_details(conn, new_anomalies: List[Dict], schema: str) -> None:
    """Process and insert details for newly detected anomalies"""
    try:
        if not new_anomalies:
            logger.info("No new anomalies to process for details")
            return
            
        logger.info(f"Starting details processing for {len(new_anomalies)} new anomalies")
        
        # Get tiers details
        tiers_df = get_tiers_details(conn, new_anomalies, schema)
        logger.info(f"Length of tiers_df: {len(tiers_df)}")
        if not tiers_df.empty:
            logger.info(f"Found {len(tiers_df)} tiers details")
            insert_tiers_details(conn, tiers_df, schema)
      
        
        logger.info("Finished details processing")
        
    except Exception as e:
        logger.error(f"Error in details processing: {str(e)}")
        raise
