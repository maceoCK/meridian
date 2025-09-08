#!/usr/bin/env python3
"""Initialize the database with tables and seed data."""

import os
import sys
import time
from pathlib import Path

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent))

from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError

from app.db.base import init_db
from app.db.seed import create_seed_data
from app.models import Base


def wait_for_db(database_url: str, max_retries: int = 30) -> None:
    """Wait for database to be available."""
    engine = create_engine(database_url)
    retries = 0
    
    while retries < max_retries:
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
                print("Database is ready!")
                return
        except OperationalError:
            retries += 1
            print(f"Waiting for database... ({retries}/{max_retries})")
            time.sleep(1)
    
    raise RuntimeError("Database not available after maximum retries")


def main():
    """Main initialization function."""
    # Get database URL
    database_url = os.getenv(
        "DATABASE_URL",
        "postgresql://meridian:meridian@localhost:5432/meridian",
    )
    
    print(f"Connecting to database: {database_url}")
    
    # Wait for database to be available
    wait_for_db(database_url)
    
    # Initialize database (create extensions and tables)
    print("Initializing database schema...")
    init_db()
    print("Database schema created successfully!")
    
    # Create seed data if requested
    if os.getenv("CREATE_SEED_DATA", "false").lower() == "true":
        print("Creating seed data...")
        engine = create_engine(database_url)
        from sqlalchemy.orm import Session
        
        with Session(engine) as db:
            # Check if data already exists
            from app.models import Prompt
            existing_prompts = db.query(Prompt).count()
            if existing_prompts > 0:
                print("Database already contains data. Skipping seed.")
            else:
                create_seed_data(db)
                print("Seed data created successfully!")
    
    print("Database initialization complete!")


if __name__ == "__main__":
    main()