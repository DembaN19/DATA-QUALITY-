from src.utils import *
from datetime import datetime
from src.setup import *


def run_snapshot_pipeline():
    logger.info("Starting snapshot pipeline")
    ## get config file
    conf = ConfigFactory.parse_file(config_file)

    # Database connection parameters
    server = conf.get('db_dwh.server')
    database = conf.get('db_dwh.database')
    username = conf.get('db_dwh.username')
    password = conf.get('db_dwh.password')
    query = conf.get('sql_path.histo_data_quality')
    table_name_histo = conf.get('db_dwh.table_name_histo')
    schema_name_histo = conf.get('db_dwh.schema_table_histo')

    df_histo = running_queries_sql_path(server, database, username, password, query)

    df_histo['DateAnomaly'] = datetime.now().strftime("%Y-%m-%d")

    insert_data_into_db_sqlachemy(
        df_histo,
        schema_name_histo + '.' + table_name_histo,
        server,
        database,
        username,
        password,
        10000
    )
    logger.info("Snapshot pipeline completed")
