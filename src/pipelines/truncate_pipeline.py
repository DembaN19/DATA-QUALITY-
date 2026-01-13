import logging as logger
from typing import List

def truncate_tables(conn, schema: str, tables: List[str]) -> None:
    """
    Truncate the specified tables in the given schema
    """
    cursor = conn.cursor()
    try:
        for table in tables:
            logger.info(f"Truncating table {schema}.{table}")
            sql = f"TRUNCATE TABLE {schema}.{table}"
            cursor.execute(sql)
            conn.commit()
            logger.info(f"Successfully truncated {schema}.{table}")
            
    except Exception as e:
        logger.error(f"Error truncating tables: {str(e)}")
        conn.rollback()
        raise
    finally:
        cursor.close()

def run_truncate_pipeline(conn, schema: str) -> None:
    """
    Run the truncate pipeline for all relevant tables
    """
    logger.info("Starting truncate pipeline")
    
    # List of tables to truncate
    tables_to_truncate = [
        'anomalies_data_quality_full',
        'anomalies_data_quality_tiers_full'
    ]
    
    try:
        truncate_tables(conn, schema, tables_to_truncate)
        logger.info("Finished truncate pipeline")
        
    except Exception as e:
        logger.error(f"Error in truncate pipeline: {str(e)}")
        raise
