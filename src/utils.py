
import pymssql
from pyhocon import ConfigFactory
import logging as logger
import pandas as pd 
from datetime import datetime
import sys
import os 
import shutil
from pyhocon import ConfigFactory
from decorators.timing import get_time
import re
import smtplib
from urllib.parse import quote_plus
from sqlalchemy import create_engine, text
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from decorators.decrypt import decrypt_params
from dotenv import load_dotenv
import uuid
import traceback


load_dotenv()

# Base functions

def diff_time(start, end):
    diff = end - start
    days, seconds = diff.days, diff.seconds
    hours = days * 24 + seconds // 3600
    minutes = (seconds % 3600) // 60
    seconds = seconds % 60
    return (hours, minutes, seconds)
      
def normalize_column_names(df):
    """
    Normalize column names by removing accents and converting to lowercase.
    """
    accented_characters = {'é': 'e', 'ô': 'o', 'à': 'a', 'û': 'u', 'î': 'i'}
    normalized_columns = []
    for col in df.columns:
        normalized_col = ''
        for char in col:
            normalized_char = accented_characters.get(char, char)
            normalized_col += normalized_char
        normalized_col = normalized_col.replace(' ', '_')
        normalized_col = normalized_col.replace("'", '_')
        normalized_columns.append(normalized_col.lower())
    return normalized_columns

def udf_normalize_value(s):
    # To lowercase and trim
    lower_s = s.strip().lower()
    
    # Remove the following chars ! " # % & ' ( ) * + , : ; < = > ? [ ] ^ {}~]", '', lower_s)
    chars_removed = re.sub(r"[!\"#%&'()*+,:;<=>?[\]^`{}~]", '', lower_s)
    # Replace multiple spaces with a single space
    trailing_removed = re.sub(r'\s+', ' ', chars_removed)
    
    # Remove accents
    a_rem = re.sub(r'[àáâãäå]', 'a', trailing_removed)
    e_rem = re.sub(r'[èéêë]', 'e', a_rem)
    i_rem = re.sub(r'[ìíîï]', 'i', e_rem)
    o_rem = re.sub(r'[òóôõö]', 'o', i_rem)
    u_rem = re.sub(r'[ùúûü]', 'u', o_rem)
    
    return u_rem.upper()

def process_combined_dataframes(dataframes: list, directory: str) -> pd.DataFrame:
    """
    Processes and concatenates DataFrames with common transformations.

    Args:
        dataframes (list): List of DataFrames to be concatenated and processed.
        directory (str): Directory path for logging.

    Returns:
        pd.DataFrame: A processed and concatenated DataFrame.
    """
    if dataframes:
        combined_df = pd.concat(dataframes, ignore_index=True)
        combined_df['load_file'] = pd.to_datetime(combined_df['load_file'])
        combined_df = combined_df.where(pd.notnull(combined_df), None)
        for column in combined_df.columns:
            combined_df[column] = combined_df.apply(udf_normalize_value)
        combined_df = combined_df.fillna('None')
        combined_df.columns = normalize_column_names(combined_df)
        

        logger.info(f"Len of DataFrames found in {directory}: {len(combined_df)}")
        logger.info(f"Number of columns in the compiled DataFrame: {len(combined_df.columns)}")
        return combined_df
    else:
        logger.error("No valid files found in the directory.")
        return pd.DataFrame()



# Personal functions
# Function: insert_data_into_db_aclchemy



# Function to connect to a SQL Server database using pymssql

@decrypt_params
def build_sql_pymssql(server, database, username, password):
    """
    Connects to a SQL Server database using the pymssql library.

    Parameters:
        server (str): The hostname or IP address of the SQL Server.
        database (str): The name of the database to connect to.
        username (str): The username for database authentication.
        password (str): The password for database authentication.

    Returns:
        tuple: A tuple containing:
            - conn (pymssql.Connection): The connection object to the database.
            - cur (pymssql.Cursor): The cursor object for executing SQL queries.

    Raises:
        pymssql.Error: If an error occurs during the connection attempt.
    """
    try:
        # Create a connection to the SQL Server
        conn = pymssql.connect(
            host=rf'{server}',   # Server address or hostname
            user=rf'{username}', # Username for authentication
            password=rf'{password}', # Password for authentication
            database=rf'{database}'  # Target database
        )

        # Create a cursor object to execute SQL queries
        cur = conn.cursor()

        # Log a success message
        logger.info("Successfully connected to the database.")

        # Return the connection and cursor objects
        return conn, cur

    except pymssql.Error as e:
        # Log an error message if the connection fails
        logger.error(f"An error occurred while connecting to the database: {e}")

        # Re-raise the exception to propagate it
        raise e



# Function to inserts data from a Pandas DataFrame into a SQL table using SQLAlchemy.

@decrypt_params
def insert_data_into_db_sqlachemy(
    df: pd.DataFrame,
    table_name_with_schema: str,
    server: str,
    database: str,
    username: str,
    password: str,
    batch_size: int = 10000
):
    def build_sql_sqlalchemy(server, database, username, password):
        try:
            # Encoder le mot de passe pour gérer les caractères spéciaux
            encoded_password = quote_plus(password)
            connection_string = f"mssql+pymssql://{username}:{encoded_password}@{server}/{database}"
            engine = create_engine(connection_string)
            logger.info("Successfully connected to the database.")
            return engine
        except pymssql.Error as e:
            logger.error(f"An error occurred while connecting to the database: {e}")
            raise e
    try:
        schema, table = table_name_with_schema.split('.')
        # Build SQLAlchemy engine
	

        engine = build_sql_sqlalchemy(server, database, username, password)

        with engine.connect() as connection:
            # Fetch the column names and data types of the destination table
            query = text("""
                SELECT COLUMN_NAME, DATA_TYPE, CHARACTER_MAXIMUM_LENGTH
                FROM INFORMATION_SCHEMA.COLUMNS 
                WHERE TABLE_SCHEMA = :schema AND TABLE_NAME = :table
            """)
            result = connection.execute(query, {"schema": schema, "table": table}).fetchall()
            sql_columns_info = result
            sql_columns = [row[0] for row in sql_columns_info]
            sql_column_types = {row[0]: (row[1], row[2]) for row in sql_columns_info}

            # Filter and order DataFrame columns to match the table
            matched_columns = [col for col in sql_columns if col in df.columns]
            if not matched_columns:
                raise ValueError("No matching columns found between DataFrame and SQL table.")

            missing_columns = set(sql_columns) - set(matched_columns)
            extra_columns = set(df.columns) - set(sql_columns)
            logger.info(f"Matched columns: {matched_columns}")
            if missing_columns:
                logger.warning(f"Columns in the table but not in DataFrame: {missing_columns}")
            if extra_columns:
                logger.warning(f"Columns in the DataFrame but not in the table: {extra_columns}")

            # Validate column lengths
            for col in matched_columns:
                sql_dtype, max_length = sql_column_types[col]
                if max_length and sql_dtype in ('char', 'varchar', 'nvarchar'):
                    invalid_rows = df[df[col].astype(str).str.len() > max_length]
                    if not invalid_rows.empty:
                        logger.warning(f"Column '{col}' has rows exceeding the maximum length of {max_length} characters.")
                        logger.warning(f"Invalid rows for column '{col}': {invalid_rows[col]}")

            # Convert DataFrame columns to match SQL table data types
            for col in matched_columns:
                sql_dtype, _ = sql_column_types[col]
                logger.info(f"Converting column '{col}' to SQL type '{sql_dtype}'")
                df[col] = convert_column_dtype(df, col, sql_dtype)

            # Reorder the DataFrame columns to match the SQL table
            df_to_insert = df[matched_columns]

            # Insert data in batches
            logger.info(f"Starting data insertion in table {table}")
            for start in range(0, len(df_to_insert), batch_size):
                batch_df = df_to_insert.iloc[start:start + batch_size]
                batch_df.to_sql(
                    name=table,
                    con=engine,
                    schema=schema,
                    if_exists='append',
                    index=False
                )
                logger.info(f"Inserted batch {start // batch_size + 1} with {len(batch_df)} rows.")

            logger.info(f"Data insertion completed on table {schema}.{table}. Total rows inserted: {len(df_to_insert)} at {datetime.now()}.")

    except Exception as e:
        logger.error(f"Failed to insert data into '{table_name_with_schema}': {e}", exc_info=True)
        raise



# Function: build_sql_pymssql



# Function to connect to a SQL Server database using pymssql

@decrypt_params
def build_sql_pymssql(server, database, username, password):
    """
    Connects to a SQL Server database using the pymssql library.

    Parameters:
        server (str): The hostname or IP address of the SQL Server.
        database (str): The name of the database to connect to.
        username (str): The username for database authentication.
        password (str): The password for database authentication.

    Returns:
        tuple: A tuple containing:
            - conn (pymssql.Connection): The connection object to the database.
            - cur (pymssql.Cursor): The cursor object for executing SQL queries.

    Raises:
        pymssql.Error: If an error occurs during the connection attempt.
    """
    try:
        # Create a connection to the SQL Server
        conn = pymssql.connect(
            host=rf'{server}',   # Server address or hostname
            user=rf'{username}', # Username for authentication
            password=rf'{password}', # Password for authentication
            database=rf'{database}'  # Target database
        )

        # Create a cursor object to execute SQL queries
        cur = conn.cursor()

        # Log a success message
        logger.info("Successfully connected to the database.")

        # Return the connection and cursor objects
        return conn, cur

    except pymssql.Error as e:
        # Log an error message if the connection fails
        logger.error(f"An error occurred while connecting to the database: {e}")

        # Re-raise the exception to propagate it
        raise e
# Function: execute_ps_sql_query



# Function to executes a PostgreSQL SQL query with optional parameters and commits the transaction.

@get_time
def execute_ps_sql_query(conn, query: str, params: tuple = None) -> None:
    """
    Executes a PostgreSQL SQL query with optional parameters and commits the transaction.

    Args:
        conn: The PostgreSQL database connection object.
        query (str): The SQL query to execute.
        params (tuple, optional): A tuple of parameters to safely insert into the SQL query. Defaults to None.

    Returns:
        None

    Side Effects:
        Executes the SQL query on the provided database connection.
        Commits the transaction if successful; rolls back the transaction in case of an error.

    Raises:
        Exception: If an error occurs during the query execution, the error is printed, and the transaction is rolled back.

    Example Usage:
        query = "INSERT INTO users (name, age) VALUES (%s, %s)"
        params = ('John', 30)
        execute_ps_sql_query(conn, query, params)
    """
    try:
        # Create a cursor object to interact with the database.
        cursor = conn.cursor()
        
        # Execute the query with or without parameters.
        if params:
            cursor.execute(query, params)  # Execute with parameters to prevent SQL injection.
        else:
            cursor.execute(query)  # Execute the query as is.
        
        # Commit the transaction to apply the changes to the database.
        conn.commit()
        
        # Log the number of rows affected by the query.
        print(f"Query executed successfully. {cursor.rowcount} row(s) affected.")

    except Exception as e:
        # Handle any exceptions that occur during query execution.
        print(f"Error executing query: {e}")
        
        # Roll back the transaction to undo any changes in case of an error.
        conn.rollback()
    
    finally:
        # Ensure the cursor is closed to free up resources.
        cursor.close()

# Function: map_dtype_to_sql



# Function to maps a pandas dtype to an equivalent SQL data type

@get_time
def map_dtype_to_sql(dtype):
    """
    Maps a pandas dtype to an equivalent SQL data type.

    Parameters:
        dtype (pandas dtype): The data type of a pandas Series or DataFrame column.

    Returns:
        str: The corresponding SQL data type as a string.

    Mapping rules:
        - Object dtype (e.g., strings): Maps to "NVARCHAR(255)".
        - Integer dtype: Maps to "INT".
        - Float dtype: Maps to "FLOAT".
        - Datetime dtype: Maps to "DATETIME".
        - Any other dtype: Defaults to "NVARCHAR(255)".
    """
    # Check if the dtype corresponds to an object (typically strings in pandas)
    if pd.api.types.is_object_dtype(dtype):
        return "NVARCHAR(255)"
    
    # Check if the dtype corresponds to integers
    elif pd.api.types.is_integer_dtype(dtype):
        return "INT"
    
    # Check if the dtype corresponds to floats
    elif pd.api.types.is_float_dtype(dtype):
        return "FLOAT"
    
    # Check if the dtype corresponds to datetime objects
    elif pd.api.types.is_datetime64_any_dtype(dtype):
        return "DATETIME"
    
    # Default case for any other dtype
    else:
        return "NVARCHAR(255)"
# Function: read_sql_file_with_Var



# Function for reading the content of an SQL file, replaces a placeholder with the given entity, and returns the modified query as a string.

@get_time
def read_sql_file_with_Var(file_path: str, entity: str) -> str:
    """
    Reads the content of an SQL file, replaces a placeholder with the given entity, 
    and returns the modified query as a string.

    Args:
        file_path (str): The path to the SQL file to be read.
        entity (str): The entity name to replace the placeholder in the SQL file.

    Returns:
        str: The SQL query with the placeholder replaced by the entity name.

    Raises:
        KeyError: If the placeholder  is not present in the file content 
                  and  is used improperly.

    Side Effects:
        None.
    """
    # Open the SQL file in read mode ('r') and assign the file object to the variable 'file'.
    with open(file_path, 'r') as file:
        # Read the entire content of the file into the variable 'query'.
        query = file.read()
    
    # Replace the placeholder  in the query with the provided entity value.
    return query.format(ent=entity)
# Function: read_sql_file_without_var



# Function for reading the content of an SQL file and returns it as a string.

@get_time
def read_sql_file_without_var(file_path: str) -> str:
    """
    Reads the content of an SQL file and returns it as a string.

    Args:
        file_path (str): The path to the SQL file to be read.

    Returns:
        str: The content of the SQL file as a string.

    Side Effects:
        Logs a message indicating that the file was opened successfully.
    """
    # Open the SQL file in read mode ('r') and assign the file object to the variable 'file'.
    with open(file_path, 'r') as file:
        # Read the entire content of the file and store it in the variable 'query'.
        query = file.read()
        # Log a message indicating the file was opened successfully (for debugging or monitoring).
        logger.info(f"Query {file_path} has been opened successfully!")
    
    # Return the content of the file as a string.
    return query
# Function: send_email_with_attachment



# Function to sends an email with an optional attachment using an SMTP server.

@get_time
def send_email_with_attachment(
    subject: str,
    body: str,
    recipient_list: list,
    smtp_server: str,
    smtp_port: int,
    sender_email: str
) -> None:
    """
    Sends an email with an optional attachment using an SMTP server.

    Args:
        subject (str): The subject of the email.
        body (str): The body content of the email.
        recipient_list (list): A list of recipient email addresses.
        smtp_server (str): The address of the SMTP server.
        smtp_port (int): The port number of the SMTP server (e.g., 25, 587, 465).
        sender_email (str): The sender's email address.

    Returns:
        None

    Side Effects:
        Sends an email to the specified recipients.

    Raises:
        Logs an error if the email fails to send.

    Example Usage:
        send_email_with_attachment(
            subject="Report",
            body="Please find the attached report.",
            recipient_list=["recipient1@example.com", "recipient2@example.com"],
            smtp_server="smtp.example.com",
            smtp_port=587,
            sender_email="sender@example.com"
        )
    """
    # Create the message object
    msg = MIMEMultipart()  # Multi-part message to handle attachments and text
    msg['From'] = sender_email  # Set the sender's email address
    msg['To'] = ', '.join(recipient_list)  # Format the recipient list as a string
    msg['Subject'] = subject  # Set the email subject

    # Attach the message body
    msg.attach(MIMEText(body))  # Attach the email body as plain text

    # Connect to the SMTP server and send the message
    try:
        # Create a connection to the SMTP server
        server = smtplib.SMTP(smtp_server, smtp_port)
        
        # If the port is 587 or 25, initialize TLS for secure communication
        if smtp_port in [587, 25]:
            server.starttls()
        
        # Send the email
        server.sendmail(sender_email, recipient_list, msg.as_string())
        
        # Close the SMTP connection
        server.quit()
        
        # Log success message
        logger.info("Email sent successfully")
    except Exception as e:
        # Log any errors that occur during email sending
        logger.error(f"Failed to send email: {e}")

# Function: convert_column_dtype



# Function Converts a specified column in a DataFrame to match the desired SQL data type

@get_time
def convert_column_dtype(df: pd.DataFrame, column_name: str, sql_dtype: str):
    """
    Converts a specified column in a DataFrame to match the desired SQL data type.

    Parameters:
        df (pd.DataFrame): The pandas DataFrame containing the column to convert.
        column_name (str): The name of the column to convert.
        sql_dtype (str): The target SQL data type (e.g., "NVARCHAR", "INT", "FLOAT", "DATETIME").

    Returns:
        pd.Series: The converted column as a pandas Series.

    Conversion logic:
        - "NVARCHAR" or "VARCHAR": Converts to string.
        - "INT": Converts to integer (non-convertible values are coerced to 0).
        - "FLOAT": Converts to float (non-convertible values are coerced to NaN).
        - "DATETIME": Converts to datetime (non-convertible values are coerced to NaT).
        - Any other SQL type: Returns the column unchanged.
    """
    # Convert to string for SQL types NVARCHAR or VARCHAR
    if sql_dtype.upper() in ["NVARCHAR", "VARCHAR"]:
        return df[column_name].astype(str)

    # Convert to integer for SQL type INT
    elif sql_dtype.upper() == "INT":
        # Use pd.to_numeric with 'coerce' to handle non-numeric values
        return pd.to_numeric(df[column_name], errors='coerce').fillna(0).astype(int)  # Convert to integer

    # Convert to float for SQL type FLOAT
    elif sql_dtype.upper() == "FLOAT":
        # Use pd.to_numeric with 'coerce' to handle non-numeric values
        return pd.to_numeric(df[column_name], errors='coerce')

    # Convert to datetime for SQL type DATETIME
    elif sql_dtype.upper() == "DATETIME":
        # Use pd.to_datetime with 'coerce' to handle invalid date values
        return pd.to_datetime(df[column_name], errors='coerce')

    # Default: Return the column unchanged for unrecognized SQL types
    else:
        return df[column_name]

def read_sql_file(file_path: str) -> str:
    with open(file_path, 'r') as file:
        query = file.read()
        logger.info(f"Query {file} has been opened successfully!")
    return query


def running_queries_sql_path(server, database, username, password, sql_file_path) -> pd.DataFrame:
    """
    This function will return pd.dataframe

    """
    conn, _ = build_sql_pymssql(server, database, username, password)

    try:
        query = read_sql_file(sql_file_path)

        result = pd.read_sql(query, conn)
        logger.info(f"Our query {query}")

    except (pymssql.OperationalError, pymssql.ProgrammingError, pymssql.DatabaseError, pymssql._mssql.MSSQLDatabaseException) as e:
        logger.error(
            f"An error occurred while reading query into the database: {e}")
        raise e
    finally:
        conn.close()

    return result


@decrypt_params
def log_execution(password: str, project_name, status="Running", message=None, start_time=None):
    try:
        # Load configuration
        conf = ConfigFactory.parse_file("src/config.conf")
        database = conf.get('db_dwh.database')
        username = conf.get('db_dwh.username')
        server = conf.get('db_dwh.server')

        with pymssql.connect(server=server, user=username, password=password, database=database) as conn:
            with conn.cursor() as cur:
                # Insert a new record when status is "Running"
                if status == "Running":
                    start_time = datetime.now()
                    unique_id = uuid.uuid4()
                    unique_identifier = f"{project_name}_{start_time}_{unique_id}".replace(" ", "")
                    cur.execute("""
                        INSERT INTO ExecutionLog (project_name, start_date_time, status, id_execution)
                        VALUES (%s, %s, %s, %s)
                    """, (project_name, start_time, status, unique_identifier))
                    conn.commit()
                    return start_time
                
                elif status in ["Success", "Error"]:
                    if not start_time:
                        raise ValueError("start_time is required for status 'Success' or 'Error'")
                    
                    finish_time = datetime.now()
                    duration = finish_time - start_time  # Calculate duration as timedelta
                    duration_str = str(duration)  # Convert timedelta to string (HH:MM:SS)

                    cur.execute("""
                        UPDATE ExecutionLog
                        SET finish_date_time = %s, status = %s, message = %s, duration_time = %s
                        WHERE project_name = %s AND start_date_time = %s
                    """, (finish_time, status, message, duration_str, project_name, start_time))
                    conn.commit()
                else:
                    raise ValueError(f"Invalid status: {status}")

    except Exception as e:
        print(f"Failed to log execution: {e}")
        traceback.print_exc()
