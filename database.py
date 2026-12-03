
import os
import psycopg2
from dotenv import load_dotenv

# Load environment variables from the project folder
load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), ".env"))

def get_db_connection():
    try:
        password = os.getenv("DB_PASSWORD")

        if not password:
            print("ERROR: PostgreSQL password was not loaded from .env")
            return None

        connection = psycopg2.connect(
            host=os.getenv("DB_HOST", "localhost"),
            database=os.getenv("DB_NAME", "Skywatcherdb"),
            user=os.getenv("DB_USER", "postgres"),
            password=password,
            port=os.getenv("DB_PORT", "5432")
        )

        print("Database connected successfully!")
        return connection

    except Exception as error:
        print("DATABASE ERROR:", repr(error))
        return None
