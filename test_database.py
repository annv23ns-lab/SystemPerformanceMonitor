
from database.connection import DatabaseConnection


def main():
    print("=" * 60)
    print("DATABASE CONNECTION TEST")
    print("=" * 60)

    try:
        result = DatabaseConnection.test_connection()

        print("Connected:", result["connected"])
        print("MySQL Version:", result["server_version"])
        print("Database:", result["database"])

        with DatabaseConnection.transaction() as conn:
            cursor = conn.cursor()

            try:
                cursor.execute("SELECT CURRENT_USER()")
                user = cursor.fetchone()[0]

                print("Current User:", user)

                cursor.execute("SHOW TABLES")
                tables = cursor.fetchall()

                print("\nDatabase Tables:")
                print("-" * 60)

                for table in tables:
                    print(table[0])

                print("-" * 60)
                print("Total Tables:", len(tables))

            finally:
                cursor.close()

        print("\nDatabase connection test completed successfully!")

    except Exception as error:
        print("\nDatabase connection failed!")
        print("Error:", error)
        raise SystemExit(1) from None

    finally:
        print("=" * 60)


if __name__ == "__main__":
    main()
