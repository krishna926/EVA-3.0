import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
url=os.getenv("DATABASE_URL","")
if not url: raise RuntimeError("Set DATABASE_URL in .env to your Neon PostgreSQL connection string.")
if url.startswith("postgres://"): url=url.replace("postgres://","postgresql+psycopg://",1)
elif url.startswith("postgresql://"): url=url.replace("postgresql://","postgresql+psycopg://",1)
engine=create_engine(url,pool_pre_ping=True,connect_args={"sslmode":"require"})
SessionLocal=sessionmaker(engine,expire_on_commit=False)
from sqlalchemy.orm import DeclarativeBase
class Base(DeclarativeBase): pass
