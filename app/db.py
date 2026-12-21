import os
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

url=os.getenv("DATABASE_URL","")
if not url:
    raise RuntimeError("Set DATABASE_URL in .env to your PostgreSQL connection string.")
if url.startswith("postgres://"):
    url=url.replace("postgres://","postgresql+psycopg://",1)
elif url.startswith("postgresql://"):
    url=url.replace("postgresql://","postgresql+psycopg://",1)

parsed_url=make_url(url)
# Require TLS for remote PostgreSQL, but allow local development and CI
# PostgreSQL services that intentionally run without SSL.
connect_args={} if parsed_url.host in {"localhost","127.0.0.1","::1"} else {"sslmode":"require"}
engine=create_engine(url,pool_pre_ping=True,connect_args=connect_args)
SessionLocal=sessionmaker(engine,expire_on_commit=False)

from sqlalchemy.orm import DeclarativeBase
class Base(DeclarativeBase):
    pass
