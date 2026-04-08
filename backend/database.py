from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from config import DB_CONFIG

# DATABASE_URL = "postgresql://mmm_user:mmm_pass@postgres:5432/mmm_db"
DATABASE_URL = DB_CONFIG["url"]

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(bind=engine)