
import os

import mysql.connector
from dotenv import load_dotenv
from mysql.connector import Error

# Reads the private settings from the .env file
load_dotenv()


def get_db_connection():
    try:
        connection = mysql.connector.connect(
            host=os.getenv("DB_HOST", "localhost"),
            user=os.getenv("DB_USER", "root"),
            password=os.getenv("DB_PASSWORD", ""),
            database=os.getenv("DB_NAME", "smart_toll_db")
        )

        return connection

    except Error as error:
        print("MySQL connection error:", error)
        return None
