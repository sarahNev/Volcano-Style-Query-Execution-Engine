import duckdb
import os

def load_csvs_to_duckdb(file_list):
    """
    Load multiple CSV files into DuckDB tables.
    Each table name is derived from the filename (without extension).
    Returns a DuckDB connection.
    """
    con = duckdb.connect()

    for filename in file_list:
        # Get table name from filename
        base = os.path.splitext(os.path.basename(filename))[0]
        safe_name = base.replace(" ", "_")  # remove spaces for SQL safety
        # Register CSV as a DuckDB table
        con.execute(f"CREATE TABLE {safe_name} AS SELECT * FROM '{filename}'")


    return con

def run(query_str, FILEPATH, OUTPUT_FILEPATH, files_g): #f iles is list
    # List your CSV files here
    files = files_g
    files_path = []
    for x in files:
        files_path.append(FILEPATH+x)

 
    con = load_csvs_to_duckdb(files_path)
    
    result = con.execute(query_str).fetchdf()
    result.to_csv(OUTPUT_FILEPATH, index=False)
