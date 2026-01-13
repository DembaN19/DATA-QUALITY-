from datetime import datetime
import logging as logger
from pathlib import Path
from src.utils import *
from src.setup import *
from src.pipelines.truncate_pipeline import run_truncate_pipeline
from src.pipelines.reload_pipeline import run_reload_pipeline
from src.pipelines.snapshot_pipeline import run_snapshot_pipeline

def main():
    start_timestamp = datetime.now()
    logger.info(f'Start timestamp: {datetime.now()}')

    ## get config file
    conf = ConfigFactory.parse_file(config_file)
    
    # Database connection parameters
    server = conf.get('db_dwh.server')
    database = conf.get('db_dwh.database')
    username = conf.get('db_dwh.username')
    password = conf.get('db_dwh.password')
    schema = conf.get('db_dwh.schema_table')
    table = conf.get('db_dwh.table_name')
    logger.info(f"Using schema: {schema} and table: {table}")
    
    # Get SQL file paths
    tiers_cust_country = conf.get('sql_path.tiers_cust_country')
    tiers_cust_postal = conf.get('sql_path.tiers_cust_postal')
    tiers_cust_siret = conf.get('sql_path.tiers_cust_siret')
    tiers_cust_vat = conf.get('sql_path.tiers_cust_vat')
    tiers_cust_vendor = conf.get('sql_path.tiers_cust_vendor')
    
    tiers_vendor_cat = conf.get('sql_path.tiers_vendor_cat')
    tiers_vendor_sscat = conf.get('sql_path.tiers_vendor_sscat')
    tiers_vendor_country = conf.get('sql_path.tiers_vendor_country')
    tiers_vendor_postal = conf.get('sql_path.tiers_vendor_postal')
    tiers_vendor_siret = conf.get('sql_path.tiers_vendor_siret')
    tiers_vendor_vat = conf.get('sql_path.tiers_vendor_vat')

   
    # Create database connection
    conn, _ = build_sql_pymssql(server, database, username, password)
    
    try:
        # First, truncate all tables
        run_truncate_pipeline(conn, schema)
        
        ### Get dataframes and their metadata
        dataframes_metadata = [
            # DimCustomer anomalies
            (running_queries_sql_path(server, database, username, password, tiers_cust_country),
             {'source': 'DimCustomer', 'anomaly_type': 'Missing Country', 'default_message': 'No country'}),
            
            (running_queries_sql_path(server, database, username, password, tiers_cust_postal),
             {'source': 'DimCustomer', 'anomaly_type': 'Missing PostCode', 'default_message': 'No postal code'}),
            
            (running_queries_sql_path(server, database, username, password, tiers_cust_siret),
             {'source': 'DimCustomer', 'anomaly_type': 'Missing/Invalid SIREN', 'default_message': 'No SIREN'}),
            
            (running_queries_sql_path(server, database, username, password, tiers_cust_vat),
             {'source': 'DimCustomer', 'anomaly_type': 'Missing/Invalid TVA', 'default_message': 'No VAT'}),
             
            (running_queries_sql_path(server, database, username, password, tiers_cust_vendor),
             {'source': 'DimCustomer', 'anomaly_type': 'Missing SalesPersonCode', 'default_message': 'No vendor'}),

            # DimVendor anomalies
            (running_queries_sql_path(server, database, username, password, tiers_vendor_cat),
             {'source': 'DimVendor', 'anomaly_type': 'Missing Category', 'default_message': 'No category'}),
            
            (running_queries_sql_path(server, database, username, password, tiers_vendor_sscat),
             {'source': 'DimVendor', 'anomaly_type': 'Missing SubCategory', 'default_message': 'No SubCategory'}),
            
            (running_queries_sql_path(server, database, username, password, tiers_vendor_country),
             {'source': 'DimVendor', 'anomaly_type': 'Missing Country', 'default_message': 'No country'}),
            
            (running_queries_sql_path(server, database, username, password, tiers_vendor_postal),
             {'source': 'DimVendor', 'anomaly_type': 'Missing PostCode', 'default_message': 'No postal code'}),
            
            (running_queries_sql_path(server, database, username, password, tiers_vendor_siret),
             {'source': 'DimVendor', 'anomaly_type': 'Missing/Invalid SIREN', 'default_message': 'No SIREN'}),
            
            (running_queries_sql_path(server, database, username, password, tiers_vendor_vat),
             {'source': 'DimVendor', 'anomaly_type': 'Missing/Invalid TVA', 'default_message': 'No VAT'}),

          
        ]
        
        # Run reload pipeline without correction
        run_reload_pipeline(conn, dataframes_metadata, schema, table)

        # Run histo pipeline
        run_snapshot_pipeline()

    except Exception as e:
        logger.error(f'Error in main process: {str(e)}')
        raise
    finally:
        conn.close()

    # Time duration
    end_timestamp = datetime.now()
    logger.info(f'Traitement finished timestamp: {end_timestamp}')
    traitement_duration = diff_time(start_timestamp, end_timestamp)
    logger.info(f'Duration job: {traitement_duration[0]}h:{traitement_duration[1]}m:{traitement_duration[2]}s')

if __name__ == "__main__":
    try:   
        ## add function to push log into table sql
        project_name = Path.cwd().name
        conf = ConfigFactory.parse_file(config_file)
        start_time = log_execution(conf.get('db_dwh.password'), project_name, status="Running")
        main()
        log_execution(conf.get('db_dwh.password'), project_name, status="Success", start_time=start_time)
    except Exception as e:
        log_execution(conf.get('db_dwh.password'), project_name, status="Error", message=str(e), start_time=start_time)
