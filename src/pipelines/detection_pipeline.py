import uuid
import pandas as pd
from datetime import datetime
import logging as logger
from typing import Dict, List

def generate_unique_id(entity: str, source: str, anomaly_type: str, anomalous_value: str) -> str:
    """Generate a unique UUID based on the entity, source, anomaly type and anomalous value"""
    # Combine all relevant information to create a unique string
    unique_string = f"{entity}_{source}_{anomaly_type}_{anomalous_value}"
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, unique_string))

def process_anomaly_detection(df: pd.DataFrame, metadata: Dict) -> List[Dict]:
    """
    Process a dataframe to detect anomalies based on metadata
    Returns a list of dictionaries ready to be inserted into anomalies_data_quality
    """
    anomalies = []
    seen_ids = set()  # Pour suivre les IDs déjà générés
    
    for _, row in df.iterrows():
        # Get the appropriate ID column based on the source
        anomalous_value = ""
        if metadata["source"] == "DimCustomer":
            anomalous_value = str(row.get("No", ""))
        elif metadata["source"] == "DimVendor":
            anomalous_value = str(row.get("No", ""))
        elif metadata["source"] in ["MasterGLSales", "MasterGLPurchase"]:
            anomalous_value = str(row.get("DocumentNo", ""))

        entity = str(row.get("Entity", ""))
        # Générer l'ID unique
        anomaly_id = generate_unique_id(entity, metadata["source"], metadata["anomaly_type"], anomalous_value)
        
        # Skip si l'ID a déjà été généré dans ce batch
        if anomaly_id in seen_ids:
            continue
            
        seen_ids.add(anomaly_id)
        
        anomaly = {
            "ID": anomaly_id,
            "Entity": entity,
            "Source": metadata["source"],
            "AnomalyType": metadata["anomaly_type"],
            "AnomalousValue": anomalous_value,
            "DetectionDate": datetime.now(),
            "Status": "Start",
            "CorrectionDate": None,
            "CorrectedValue": None,
            "Owner": "Equipe Correction",
            "Comments": metadata["default_message"],
            "Priority": "High"
        }
        anomalies.append(anomaly)
    
    return anomalies

def escape_sql_string(value: str) -> str:
    """Escape special characters in SQL string values"""
    if value is None:
        return 'NULL'
    # Remplacer les apostrophes par deux apostrophes pour SQL Server
    return str(value).replace("'", "''")

def check_anomalies_exist(cursor, anomalies: List[Dict], schema: str, table: str) -> set:
    """Check which anomalies already exist based on key fields using SQL Server compatible syntax"""
    if not anomalies:
        return set()

    # Extract unique IDs for efficient querying
    ids = [a["ID"] for a in anomalies]
    
    # Prepare the query with table value constructor for better performance
    id_values = ",".join([f"('{escape_sql_string(id_)}')" for id_ in ids])
    key_values = ",".join(
        [f"('{escape_sql_string(a['Entity'])}', '{escape_sql_string(a['Source'])}', "
         f"'{escape_sql_string(a['AnomalyType'])}', '{escape_sql_string(a['AnomalousValue'])}')" 
         for a in anomalies]
    )
    
    sql = f"""
    SELECT ID FROM {schema}.{table}
    WHERE ID IN (SELECT v FROM (VALUES {id_values}) AS t(v))
    OR EXISTS (
        SELECT 1 FROM (VALUES {key_values}) AS k(Entity, Source, AnomalyType, AnomalousValue)
        WHERE {schema}.{table}.Entity = k.Entity
        AND {schema}.{table}.Source = k.Source
        AND {schema}.{table}.AnomalyType = k.AnomalyType
        AND {schema}.{table}.AnomalousValue = k.AnomalousValue
        AND {schema}.{table}.Status != 'Corrected'
    )
    """
    
    cursor.execute(sql)
    return {row[0] for row in cursor.fetchall()}

def insert_anomalies(conn, anomalies: List[Dict], schema, table) -> None:
    """
    Insère uniquement les nouvelles anomalies dans la table anomalies_data_quality_full de manière optimisée.
    Utilise executemany pour une insertion plus rapide.
    """
    if not anomalies:
        return

    cursor = conn.cursor()
    inserted_count = 0
    batch_size = 5000  # Taille du lot pour la vérification d'existence

    try:
        # Traitement par lots avec une seule transaction par lot
        for i in range(0, len(anomalies), batch_size):
            batch = anomalies[i:i + batch_size]
            
            # Vérifie les anomalies existantes dans le batch
            existing_ids = check_anomalies_exist(cursor, batch, schema, table)
            
            # Filtrer les nouvelles anomalies
            new_anomalies = [a for a in batch if a["ID"] not in existing_ids]
            
            if new_anomalies:
                # Préparer les données pour executemany
                sql = f"""
                INSERT INTO {schema}.{table} 
                (ID, Entity, Source, AnomalyType, AnomalousValue, DetectionDate, Status, 
                 CorrectionDate, CorrectedValue, Owner, Comments, Priority)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """
                
                values = [
                    (a['ID'],
                     a['Entity'],
                     a['Source'],
                     a['AnomalyType'],
                     a['AnomalousValue'],
                     a['DetectionDate'].strftime('%Y-%m-%d %H:%M:%S'),
                     a['Status'],
                     a['CorrectionDate'].strftime('%Y-%m-%d %H:%M:%S') if a['CorrectionDate'] else None,
                     a['CorrectedValue'],
                     a['Owner'],
                     a['Comments'],
                     a['Priority'])
                    for a in new_anomalies
                ]
                
                cursor.executemany(sql, values)
                inserted_count += len(new_anomalies)
                logger.info(f"Batch {i // batch_size + 1}: Inserted {len(new_anomalies)} rows")
                
                # Commit après chaque lot principal
                conn.commit()
        
        logger.info(
            f"Optimized data insertion completed on {schema}.{table}. "
            f"Total rows inserted: {inserted_count} at {datetime.now()}"
        )
        
    except Exception as e:
        logger.error(f"Error in optimized insertion: {str(e)}")
        conn.rollback()
        raise
    finally:
        cursor.close()

def run_detection_pipeline(conn, dataframes_metadata: List[tuple], schema, table) -> None:
    """
    Run the detection pipeline for all dataframes
    dataframes_metadata: List of tuples (dataframe, metadata)
    """
    logger.info("Starting anomaly detection pipeline")
    batch_size = 1000  # Traiter par lots de 1000
    all_anomalies = []
    
    for df, metadata in dataframes_metadata:
        logger.info(f"Processing {metadata['source']} - {metadata['anomaly_type']}")
        
        try:
            # Process anomalies par lots
            total_rows = len(df)
            for offset in range(0, total_rows, batch_size):
                df_batch = df.iloc[offset:offset + batch_size]
                if df_batch.empty:
                    break
                    
                anomalies = process_anomaly_detection(df_batch, metadata)
                if anomalies:
                    # Insérer les anomalies par lots
                    insert_anomalies(conn, anomalies, schema, table)
                    logger.info(f"Inserted {len(anomalies)} anomalies for {metadata['source']} - {metadata['anomaly_type']}")
                    all_anomalies.extend(anomalies)
                
        except Exception as e:
            logger.error(f"Error processing {metadata['source']} - {metadata['anomaly_type']}: {str(e)}")
            continue
    
    # Récupérer la liste des anomalies détectées lors du run courant
    current_run_ids = {a["ID"] for a in all_anomalies}
    logger.info(f"Detected {len(current_run_ids)} anomalies in current run")
    
    # Récupérer les anomalies actives par lots
    cursor = conn.cursor()
    active_anomalies = {}
    offset = 0
    
    while True:
        sql_select = f"""
        SELECT ID, Entity, Source, AnomalyType, AnomalousValue 
        FROM {schema}.{table} 
        WHERE Status = 'Start'
        ORDER BY ID
        OFFSET {offset} ROWS FETCH NEXT {batch_size} ROWS ONLY
        """
        cursor.execute(sql_select)
        batch = cursor.fetchall()
        if not batch:
            break
        active_anomalies.update({row[0]: row[1:] for row in batch})
        offset += batch_size
    
    logger.info(f"Found {len(active_anomalies)} active anomalies in database")
    
    # Identifier celles qui ne sont plus détectées
    to_correct_ids = set(active_anomalies.keys()) - current_run_ids
    
    if to_correct_ids:
        logger.info(f"Found {len(to_correct_ids)} potential corrections")
        
        # Vérifier et mettre à jour les anomalies par lots
        final_corrections = list(to_correct_ids)
        for i in range(0, len(final_corrections), batch_size):
            batch = final_corrections[i:i + batch_size]
            
            # Log des anomalies du lot courant
            for anomaly_id in batch:
                entity, source, anomaly_type, anomalous_value = active_anomalies[anomaly_id]
                logger.info(f"  Entity: {entity}, Source: {source}, Type: {anomaly_type}, Value: {anomalous_value}")
            
            # Mise à jour du lot
            update_sql = f"""
            UPDATE {schema}.{table}
            SET Status = %s,
                CorrectionDate = %s,
                CorrectedValue = %s,
                Comments = %s
            WHERE ID IN ({','.join(['%s'] * len(batch))})
            """
            today = datetime.now()
            params = ["Corrected", today, "OK", "Corrected - Record no longer anomalous"] + batch
            cursor.execute(update_sql, params)
            conn.commit()
            logger.info(f"Successfully marked {len(batch)} anomalies as corrected (batch {i//batch_size + 1})")
    else:
        logger.info("No anomalies to correct found")
    
    cursor.close()
    
    # Process details for all anomalies par lots
    if all_anomalies:
        from .details_pipeline import process_details
        # Traiter les détails par lots de 1000 anomalies
        for i in range(0, len(all_anomalies), batch_size):
            batch = all_anomalies[i:i + batch_size]
            process_details(conn, batch, schema)
            logger.info(f"Processed details for batch {i//batch_size + 1} ({len(batch)} anomalies)")
    
    logger.info("Finished anomaly detection pipeline")
