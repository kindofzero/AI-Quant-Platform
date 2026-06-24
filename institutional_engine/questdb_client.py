
import logging

import pandas as pd

logging.basicConfig(level=logging.INFO)

class QuestDBClient:
    def __init__(self, host="http://localhost:9000"):
        self.host = host

    def insert_ticks(self, df, table_name="ticks"):
        logging.info(f"Inserting {len(df)} ticks into {table_name} via ILP...")
        # Stub for line protocol insertion
        return True

    def fetch_data(self, query):
        logging.info(f"Executing query: {query}")
        # url = f"{self.host}/exec"
        # response = requests.get(url, params={'query': query})
        return pd.DataFrame()

if __name__ == "__main__":
    client = QuestDBClient()
    logging.info("QuestDB client loaded.")
