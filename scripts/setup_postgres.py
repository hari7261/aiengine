import asyncio

import asyncpg


ADMIN_DSN = "postgresql://postgres:postgres@localhost:5432/postgres"
APP_USER = "accounting"
APP_PASSWORD = "accounting"
APP_DB = "accounting"


async def main() -> None:
    conn = await asyncpg.connect(ADMIN_DSN)
    try:
        role_exists = await conn.fetchval("select 1 from pg_roles where rolname = $1", APP_USER)
        if not role_exists:
            await conn.execute(f"create role {APP_USER} login password '{APP_PASSWORD}'")
            print(f"Created role {APP_USER}")
        else:
            await conn.execute(f"alter role {APP_USER} with login password '{APP_PASSWORD}'")
            print(f"Updated role {APP_USER}")

        db_exists = await conn.fetchval("select 1 from pg_database where datname = $1", APP_DB)
        if not db_exists:
            await conn.execute(f"create database {APP_DB} owner {APP_USER}")
            print(f"Created database {APP_DB}")
        else:
            print(f"Database {APP_DB} already exists")
    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(main())
