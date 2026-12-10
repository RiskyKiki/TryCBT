import os

import mysql.connector


class DatabaseConnection:
    HOST = os.environ.get("TRYCBT_DB_HOST", "localhost")
    PORT = int(os.environ.get("TRYCBT_DB_PORT", "3306"))
    USER = os.environ.get("TRYCBT_DB_USER", "root")
    PASSWORD = os.environ.get("TRYCBT_DB_PASSWORD", "")
    DATABASE = os.environ.get("TRYCBT_DB_NAME", "db_trycbt")

    @staticmethod
    def get_connection():
        return mysql.connector.connect(
            host=os.environ.get("TRYCBT_DB_HOST", DatabaseConnection.HOST),
            port=int(os.environ.get("TRYCBT_DB_PORT", str(DatabaseConnection.PORT))),
            user=os.environ.get("TRYCBT_DB_USER", DatabaseConnection.USER),
            password=os.environ.get("TRYCBT_DB_PASSWORD", DatabaseConnection.PASSWORD),
            database=os.environ.get("TRYCBT_DB_NAME", DatabaseConnection.DATABASE),
        )
