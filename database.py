from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

DATABASE_URL = "postgresql://postgres:postgresql@localhost:5432/resume_saas"

engine = create_engine(
    DATABASE_URL,
    echo=False  # Set True if you want to see SQL queries in terminal
)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)

Base = declarative_base()


# Dependency for FastAPI routes (we'll use later)
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
