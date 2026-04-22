from sqlalchemy import Column, String, DateTime, JSON, Integer
from sqlalchemy.ext.declarative import declarative_base
from datetime import datetime
import uuid
import secrets

Base = declarative_base()

# class JobHistory(Base):
#     __tablename__ = "model_runs"

#     # id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
#     # id = Column(String, primary_key=True, default=lambda: str(secrets.token_hex(6)))
#     id = Column(String, primary_key=True)
#     model_name = Column(String)
#     run_id = Column(String, primary_key=True)
#     user_id = Column(String)
#     model_status = Column(String)
#     run_status = Column(String)
#     createdDate = Column(DateTime, default=datetime.utcnow)
#     segments = Column(Integer)
#     modelsTrained = Column(Integer)
#     result_json = Column(JSON, nullable=True)
#     run_mmm_model = Column(String)

class ExperimentHistory(Base):
    __tablename__ = "experiments"

    id = Column(String, primary_key=True)
    model_name = Column(String)
    user_id = Column(String)
    model_status = Column(String)
    createdDate = Column(DateTime, default=datetime.utcnow)
    segments = Column(Integer)
    modelsTrained = Column(Integer)

class JobHistory(Base):
    __tablename__ = "model_runs"

    id = Column(String, primary_key=True)
    model_name = Column(String)
    # run_id = Column(String, primary_key=True)
    user_id = Column(String)
    run_status = Column(String)
    createdDate = Column(DateTime, default=datetime.utcnow)
    segments = Column(Integer)
    result_json = Column(JSON, nullable=True)
    model_setup_json = Column(JSON, nullable=True)
    run_mmm_model = Column(String)

class JobTaskHistory(Base):
    __tablename__ = "model_tasks"

    id = Column(String, primary_key=True)
    model_name = Column(String)
    task_id = Column(String, primary_key=True)
    user_id = Column(String)
    task_status = Column(String)
    createdDate = Column(DateTime, default=datetime.utcnow)
    result_json = Column(JSON, nullable=True)
    task_parameters_json = Column(JSON, nullable=True)
