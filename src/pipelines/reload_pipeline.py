import uuid
import pandas as pd
from datetime import datetime
import logging as logger
from typing import Dict, List

def generate_unique_id(entity: str, source: str, anomaly_type: str, anomalous_value: str) -> str:
    """Generate a unique UUID based on the entity, source, anomaly type and anomalous value"""
    unique_string = f"{entity}_{source}_{anomaly_type}_{anomalous_value}"
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, unique_string))

def process_anomaly_detection(df: pd.DataFrame, metadata: Dict) -> List[Dict]:
    """
    Process a dataframe to detect anomalies without correction logic
    Returns a list of dictionaries ready to be inserted into anomalies_data_quality
    """
    anomalies = []
    seen_ids = set()
    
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
        anomaly_id = generate_unique_id(entity, metadata["source"], metadata["anomaly_type"], anomalous_value)
        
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

def insert_anomalies(conn, anomalies: List[Dict], schema: str, table: str) -> None:
    """
    Insert new anomalies into the table without checking for existing ones
    """
    if not anomalies:
        return

    cursor = conn.cursor()
    inserted_count = 0
    batch_size = 5000

    try:
        for i in range(0, len(anomalies), batch_size):
            batch = anomalies[i:i + batch_size]
            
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
                for a in batch
            ]
            
            cursor.executemany(sql, values)
            conn.commit()
            inserted_count += len(batch)
            logger.info(f"Batch {i // batch_size + 1}: Inserted {len(batch)} rows")
        
        logger.info(
            f"Data insertion completed on {schema}.{table}. "
            f"Total rows inserted: {inserted_count} at {datetime.now()}"
        )
        
    except Exception as e:
        logger.error(f"Error in insertion: {str(e)}")
        conn.rollback()
        raise
    finally:
        cursor.close()

def run_reload_pipeline(conn, dataframes_metadata: List[tuple], schema: str, table: str) -> None:
    """
    Run the reload pipeline for all dataframes without correction logic
    dataframes_metadata: List of tuples (dataframe, metadata)
    """
    logger.info("Starting reload pipeline")
    
    all_anomalies = []
    
    for df, metadata in dataframes_metadata:
        logger.info(f"Processing {metadata['source']} - {metadata['anomaly_type']}")
        
        try:
            # Process anomalies without correction
            anomalies = process_anomaly_detection(df, metadata)
            
            # Insert into database
            if anomalies:
                insert_anomalies(conn, anomalies, schema, table)
                logger.info(f"Inserted {len(anomalies)} anomalies for {metadata['source']} - {metadata['anomaly_type']}")
                all_anomalies.extend(anomalies)
            else:
                logger.info(f"No anomalies found for {metadata['source']} - {metadata['anomaly_type']}")
                
        except Exception as e:
            logger.error(f"Error processing {metadata['source']} - {metadata['anomaly_type']}: {str(e)}")
            continue
    
    logger.info(f"Detected and inserted {len(all_anomalies)} total anomalies")
    
    # Process details for all anomalies
    if all_anomalies:
        from .details_pipeline import process_details
        process_details(conn, all_anomalies, schema)
    
    logger.info("Finished reload pipeline")
