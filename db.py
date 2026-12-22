
import mysql.connector
from mysql.connector import Error


def get_db_connection():
    try:
        connection = mysql.connector.connect(
            host="localhost",
            user="root",
            password="NavDhanu@24",
            database="smart_toll_db"
        )

        return connection

    except Error as error:
        print("MySQL connection error:", error)
        return None
