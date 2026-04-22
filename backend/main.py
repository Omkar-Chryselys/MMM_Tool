from fastapi import FastAPI
from tasks import train_mmm_model, optimise_mmm_model
from celery.result import AsyncResult
from tasks import celery_app
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from jobhistory import Base
from database import engine
from database import SessionLocal
from jobhistory import ExperimentHistory, JobHistory, JobTaskHistory
from config import APP_CONFIG, SERVER_CONFIG, S3_CONFIG
from storage.storage_factory import get_storage
from fastapi import UploadFile, File, Form, HTTPException
import pandas as pd
import os
from sqlalchemy.orm import Session
from werkzeug.utils import secure_filename
import secrets
from datetime import datetime
from schemas.train_schema import TrainRequest
from schemas.create_experiment_schema import createExperimentRequest
from schemas.create_new_run_schema import createNewRunRequest
from schemas.download_schema import DownloadResultsRequest
from schemas.copyfilerequest import CopyRequest
from schemas.results_json_creation import ResultsJsonCreation
from schemas.optimise_schema import OptimiseRequest
from services.mmm_trainer import MMMTrainer
from services.mmm_model_results import resultsJsonCreation
from fastapi import HTTPException
from sqlalchemy.exc import SQLAlchemyError, IntegrityError
import json
import zipfile
from fastapi import Query
from typing import Optional
import traceback

##--------------##
# Genai agent
from marketing_mix_agent.main import router as mmx_router
##------------##

app = FastAPI(title=APP_CONFIG["name"])

app.add_middleware(
    CORSMiddleware,
    allow_origins=[SERVER_CONFIG["frontend_url"]],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

#----------------#
# added genai app as router in this main baCkend app
app.include_router(mmx_router, prefix="/mmx")
#----------------#


Base.metadata.create_all(bind=engine)

def generate_run_id(model_run_id):
    """
    Creates a timestamp-based short unique run ID.
    Example: a9f3b21c_20260303_131522
    """
    if not model_run_id:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        random_part = secrets.token_hex(4)  # 8 characters
        return f"{random_part}_{timestamp}"
    else:
        random_part = secrets.token_hex(4)  # 8 characters
        return f"Model_{random_part}"

def resolve_latest_run_id(user_id: str, input_file_name: str) -> str | None:
    base_dir = os.path.join("user_data", user_id)
    if not os.path.isdir(base_dir):
        return None

    latest = None
    latest_mtime = -1.0

    for root, _, files in os.walk(base_dir):
        if input_file_name in files and os.path.basename(root) == "data":
            file_path = os.path.join(root, input_file_name)
            try:
                mtime = os.path.getmtime(file_path)
            except OSError:
                continue
            if mtime > latest_mtime:
                latest_mtime = mtime
                # root = .../<run_id>/data
                latest = os.path.basename(os.path.dirname(root))

    return latest

@app.post("/create-experiment")
def createExperiment(request: createExperimentRequest):
    db = SessionLocal()
    try:
        model_id = generate_run_id(model_run_id=True)
        storage = get_storage()

        model_prefix = storage.create_user_folder(request.user_id, model_id)
        # model_prefix will be: "MMM_App/user_data/{model_id}/"

        default_run = JobHistory(
            id=model_id,
            model_name=request.model_name,
            user_id=request.user_id,
            run_status="WIP",
            segments=0,
            model_setup_json=request.payload
        )

        db.add(default_run)
        db.commit()
        db.refresh(default_run)

        req_dict = request.dict()
        req_dict["id"] = model_id
        req_dict["model_path"] = model_prefix

        payload_key = f"{model_prefix}payload.json"
        storage.upload_json(payload_key, req_dict["payload"])

        return req_dict

    except SQLAlchemyError as e:
        db.rollback()
        raise HTTPException(status_code=500, detail="Database error")

    except Exception as e:
        db.rollback()
        model = db.query(ExperimentHistory).filter(
            ExperimentHistory.id == request.id
        ).first()

        if model:
            model.model_status = "FAILURE"
            model.result_json = {"error": str(e)}
            db.commit()

        raise HTTPException(status_code=500, detail=str(e))

    finally:
        db.close()


# @app.post("/create-new-run")
# def createNewRun(request: createNewRunRequest):
#     db = SessionLocal()
#     try:
#         run_id = generate_run_id(model_run_id=False)
        
#         default_run = JobHistory(
#             id=request.model_id,
#             model_name = request.model_name,
#             run_id=run_id,  
#             user_id=request.user_id,
#             run_status="WIP",
#             segments=0,
#             model_setup_json = request.payload      
#         )

#         db.add(default_run)
#         db.commit()
#         db.refresh(default_run)

#         request = request.dict()
#         request['run_id'] = run_id

#         storage = get_storage()
#         default_run_path = storage.create_user_folder(request["user_id"], request["model_id"] + "/" + run_id)
#         file_path = os.path.join(default_run_path, "payload.json")

#         with open(file_path, "w") as f:
#             json.dump(request["payload"], f, indent=4)

#         return request

#     except SQLAlchemyError as e:
#         db.rollback()
#         print("❌ ERROR OCCURRED")
#         print(str(e))
#         raise HTTPException(status_code=500, detail="Database error")

#     except Exception as e:
#         db.rollback()
#         print("❌ ERROR OCCURRED")
#         print(str(e))
#         model = db.query(ExperimentHistory).filter(
#             ExperimentHistory.id == request.run_id
#         ).first()

#         if model:
#             model.model_status = "FAILURE"
#             model.result_json = {"error": str(e)}
#             db.commit()

#         raise HTTPException(status_code=500, detail=str(e))

#     finally:
#         db.close()


@app.post("/upload")
async def upload_file(
    user_id: str = Form(...),
    model_id: str = Form(...),
    file: UploadFile = File(...)
):
    try:
        # 🔹 Validate file type
        if not file.filename.endswith(".csv"):
            raise HTTPException(status_code=400, detail="Only CSV files are allowed")

        # 🔹 Sanitize filename
        filename = secure_filename(file.filename)

        # 🔹 Create user folder
        # runId = generate_run_id(model_run_id=False)
        storage = get_storage()
        user_path = storage.create_user_folder(user_id, model_id + "/data")
        
        file_path = os.path.join(user_path, filename)

        # 🔹 Save file
        with open(file_path, "wb") as buffer:
            content = await file.read()
            buffer.write(content)

        # 🔹 Read CSV safely
        df = pd.read_csv(file_path)
        columns = df.columns.tolist()

        return {
            "message": "File uploaded successfully",
            "file_name": filename,
            "columns": columns #,
            # "runId": runId
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
        
@app.post("/train")
def train_model(request: TrainRequest):
    db = SessionLocal()
    try:
        
        # Create folder
        # storage = get_storage()
        # base_storage = storage.create_user_folder(request.user_id, request.model_id)
        base_storage = f"s3://{S3_CONFIG['bucket']}/{S3_CONFIG['user_data']}{request.model_id}/"
        
        # Normalize filename same way as upload
        file_name = secure_filename(request.input_file_name)
        # input_file_path = str(os.path.join(base_storage, "data", file_name))
        input_file_path = f"s3://{S3_CONFIG['bucket']}/{S3_CONFIG['user_data']}{request.model_id}/{file_name}"
        print("------------------------ inout file path --------------")
        print(input_file_path)
         
        # if not os.path.exists(input_file_path):
        #     # Fallback: in case files were stored directly under run_id
        #     alt_path = str(os.path.join(base_storage, file_name))
        #     if os.path.exists(alt_path):
        #         input_file_path = alt_path
        #     else:
        #         try:
        #             data_dir = os.path.join(base_storage, "data")
        #             available = os.listdir(data_dir) if os.path.isdir(data_dir) else []
        #         except OSError:
        #             available = []
        #         detail = f"Input file not found. Looked for {input_file_path} and {alt_path}. Available in data/: {available}"
        #         raise HTTPException(status_code=404, detail=detail)
        
        model_run = db.query(JobHistory).filter(
            JobHistory.id == request.model_id
            # JobHistory.run_id == request.run_id
        ).first()

        if model_run:
            model_run.run_status = "Running"
            model_run.segments = 4
            model_run.model_setup_json = request.dict()
            db.commit()

        base_payload = request.dict()
        base_payload["input_file_path"] = input_file_path
        base_payload["targetColumn"] = base_payload["selectedDependents"][0]
        if len(base_payload["selectedSegments"]) > 0:
            base_payload["segmentColumn"] = base_payload["selectedSegments"][0]
            base_payload["selectedSegments"] = ["segment"]
        else: base_payload["segmentColumn"] = None        
        base_payload["channelColumns"] = base_payload["selectedChannels"]
        base_payload["controlColumns"] = base_payload["selectedControls"]
        base_payload["idColumn"] = base_payload["idColumn"]
        base_payload["monthColumn"] = base_payload["monthColumn"]

        column_mapping = {}
        column_mapping["target"] = base_payload["targetColumn"]
        column_mapping["segment"] = base_payload["segmentColumn"]        
        column_mapping["customer_id"] = base_payload["idColumn"]        
        column_mapping["month"] = base_payload["monthColumn"]

        base_payload["columnMapping"] = column_mapping

        variants = MMMTrainer.build_variant_payloads(base_payload)
        
        tasks = []
        for payload in variants:
            task_id = payload["task_id"]
            model_task = JobTaskHistory(
                id = request.model_id,
                model_name = request.model_name,
                user_id=request.user_id,
                task_id=task_id,
                task_status="Pending",
                task_parameters_json=payload
            )
            db.add(model_task)
            db.commit()
            db.refresh(model_task)

            payload["total_runs"] = len(variants)       
            # Trigger Celery
            task = train_mmm_model.delay(payload)
            tasks.append(
                {
                    "model_id": request.model_id,
                    "task_id": task.task_id,
                    "decay": payload.get("bulkDecayMin"),
                    "curvature": payload.get("bulkCurvatureMin"),
                }
            )
        print("----------------------------- model start ----------------")
        print({"model_id": base_payload["model_id"], "tasks": tasks})
        return {"model_id": base_payload["model_id"], "tasks": tasks}

    except SQLAlchemyError as e:
        db.rollback()
        print("❌ ERROR OCCURRED")
        print(str(e))
        print(request.dict())
        traceback.print_exc()   # 🔥 prints full stack trace
        raise HTTPException(status_code=500, detail="Database error")

    except Exception as e:
        db.rollback()
        print("❌ ERROR OCCURRED")
        print(str(e))
        print(request.dict())
        model = db.query(JobHistory).filter(
            JobHistory.id == request.model_id
        ).first()

        if model:
            model.run_status = "Failed"
            model.result_json = {"error": str(e)}
            db.commit()

        traceback.print_exc()   # 🔥 prints full stack trace

        raise HTTPException(status_code=500, detail=str(e))

    finally:
        db.close()

@app.post("/resultsjsoncreation")
def result_json_creation(request: ResultsJsonCreation):
    db = SessionLocal()
    try:
        s3_ptah = f"s3://{S3_CONFIG['bucket']}/{S3_CONFIG['user_data']}{request.model_id}/kedro_outputs"
        print("------------------------ inout file path --------------")
        print(s3_ptah)
        payload = {}
        payload["s3path"] = s3_ptah
        payload["modelingApproach"] = request.modelingApproach

        resultsJson = resultsJsonCreation(payload).build_segment_models_json()        

        print("----------------------------")
        print(resultsJson)

        return resultsJson

    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))

    finally:
        db.close()

@app.get("/status/{model_id}")
def get_status(model_id: str):
    db = SessionLocal()
    tasks = db.query(JobTaskHistory).filter(
        JobTaskHistory.id == model_id
    ).all()
    print("Tasks length: " + str(len(tasks)))

    tasks_failed = db.query(JobTaskHistory).filter(
        JobTaskHistory.id == model_id,
        JobTaskHistory.task_status == 'Failed'
    ).all()
    print("Failed Tasks length: " + str(len(tasks_failed)))

    tasks_success = db.query(JobTaskHistory).filter(
        JobTaskHistory.id == model_id,
        JobTaskHistory.task_status == 'Success'
    ).all()
    print("Success Tasks length: " + str(len(tasks_success)))

    if len(tasks)==0:
        status = 'WIP'
    if len(tasks)>0:
        status = 'In Progress'
    if (len(tasks)>0) & (len(tasks_failed)>0):
        status = 'Failed'
    if (len(tasks)>0) & (len(tasks_success) == len(tasks)):
        status = 'Success'

    model_run = db.query(JobHistory).filter(
        JobHistory.id == model_id
    ).first()

    if model_run:
        model_run.run_status = status
        db.commit()
    return {"model_id": model_id, "model_status": status}

# @app.get("/experiments")
# def get_all_experiments():
#     db = SessionLocal()
#     exps = db.query(ExperimentHistory).all()
#     # exps = db.query(ExperimentHistory).filter(ExperimentHistory.user_id == user_id).all()
#     outout =  [
#         {
#             "id": exp.id,
#             "model_name": exp.model_name,
#             "user_id": exp.user_id,
#             "model_status": exp.model_status,
#             "createdDate": exp.createdDate,
#             "segments": exp.segments,
#             "modelsTrained": exp.modelsTrained
#         }
#         for exp in exps
#     ]
#     return outout

@app.get("/jobs")
def get_all_jobs(experimentId: Optional[str] = Query(None, alias="experimentId"), runId: Optional[str] = Query(None, alias="runId")):
    db = SessionLocal()
    # jobs = db.query(JobHistory).all()
    if experimentId is None:
        # jobs = db.query(JobHistory).filter(JobHistory.id == experimentId).all()
        jobs = db.query(JobHistory).all()
        outout =  [
            {
                "id": job.id,
                "model_name": job.model_name,
                # "run_id": job.run_id,
                "user_id": job.user_id,
                "run_status": job.run_status,
                "createdDate": job.createdDate,
                "segments": job.segments,
                "model_setup" : job.model_setup_json
            }
            for job in jobs
        ]
    else:
        jobs = db.query(JobHistory).filter(
            JobHistory.id == experimentId).all()
        outout =  [
            {
                "id": job.id,
                "model_name": job.model_name,
                # "run_id": job.run_id,
                "user_id": job.user_id,
                "run_status": job.run_status,
                "createdDate": job.createdDate,
                "segments": job.segments,
                "model_setup" : job.model_setup_json
            }
            for job in jobs
        ]
        outout = outout[0]
    return outout

@app.post("/updatemodelsetup")
def update_model_setup(request: TrainRequest):
    db = SessionLocal()
    try:
        model_run = db.query(JobHistory).filter(
            JobHistory.id == request.model_id
        ).first()
        if model_run:
            model_run.model_setup_json = request.dict()
            db.commit()        

        return request

    except SQLAlchemyError as e:
        db.rollback()
        print("❌ ERROR OCCURRED")
        print(str(e))
        print(request.dict())
        traceback.print_exc()   # 🔥 prints full stack trace
        raise HTTPException(status_code=500, detail="Database error")

    except Exception as e:
        db.rollback()
        print("❌ ERROR OCCURRED")
        print(str(e))
        print(request.dict())
        model = db.query(JobHistory).filter(
            JobHistory.id == request.model_id
        ).first()

        if model:
            model.model_setup_json = {"error": str(e)}
            db.commit()

        traceback.print_exc()   # 🔥 prints full stack trace

        raise HTTPException(status_code=500, detail=str(e))

    finally:
        db.close()

@app.post("/upload-s3")
async def upload_to_s3(
    file: UploadFile = File(..., description="CSV file"),
    filename: Optional[str] = Form(None, description="Override filename"),
    overwrite: bool = Form(False)
):
    """Upload CSV directly to s3://gpnvs/MMM_App/"""
    if not filename:
        filename = file.filename
    
    if not filename.endswith('.csv'):
        raise HTTPException(400, "Only CSV files allowed")
    
    # Read file content
    content = await file.read()
    
    # Upload to S3
    storage = get_storage()
    s3_path = storage.upload_csv(filename, content, overwrite)
    
    # Validate (optional)
    df = storage.get_input_csv(filename)
    list_of_files = storage.list_inputs()
    print("------------- s3 files --------------------")
    print(list_of_files)
    
    return {
        "success": True,
        "s3_path": s3_path,
        "filename": filename,
        "rows": len(df),
        "columns": df.columns.tolist()
    }

@app.get("/s3-files")
def list_s3_files():
    """List all MMM_App/ files + metadata"""
    storage = get_storage()
    return storage.list_files_detailed()


@app.get("/s3-files-summary")
def s3_files_summary():
    """UI: Total files + quick stats (no heavy analysis)"""
    storage = get_storage()
    
    no_of_files = storage.get_file_count()
    
    summary = {
        "total_files": no_of_files
    }
    
    return summary

@app.post("/s3-copy-to-model")
def copy_to_model_folder(request: CopyRequest):
    """Copy base file → user_data/{model_id}/"""
    storage = get_storage()
    
    # Use experimentId (primary) or model_id
    model_id = request.experimentId or request.model_id
    filename = request.finalname
    
    if not model_id or not filename:
        raise HTTPException(400, "experimentId and finalname required")
    
    # Copy + analyze
    response = storage.copy_file(model_id, filename)
    return response

@app.post("/optimise")
def optimise_model(request: OptimiseRequest):
    """Endpoint to trigger optimization after all tasks complete"""
    db = SessionLocal()
    try:
        # Hardcoded payload for now. When frontend is ready, replace this block
        # with values from `request` (e.g., request.optimization_config).
        hardcoded_optimization_config = {
            "segment_variable": "segment",
            "segment_level": "High",
            "solver": {
                "method": "COBYLA",
                "maxiter": 2000,
                "tol": 0.000001,
                "catol": 0.000001,
                "rhobeg": 50.0,
                "disp": False,
            },
            "budget": {
                "enforce_total": False,
                "enforcement_mode": "band",
                "total_budget_spend": 10000,
                "tolerance": 0.001,
            },
            "channel_bounds": {
                "default": {
                    "min_multiplier": 0.5,
                    "max_multiplier": 1.5,
                },
                "overall": {},
                "per_segment": {},
            },
        }

        source_task_id = request.source_task_id or f"{request.model_id}_v1"

        model_run = db.query(JobHistory).filter(
            JobHistory.id == request.model_id
        ).first()
        if model_run:
            model_run.run_status = "Optimizing"
            db.commit()

        # Load base payload from the source training task (preferred) or from model setup
        base_payload = None
        source_task = db.query(JobTaskHistory).filter(
            JobTaskHistory.id == request.model_id,
            JobTaskHistory.task_id == source_task_id
        ).first()
        if source_task and source_task.task_parameters_json:
            base_payload = dict(source_task.task_parameters_json)
        elif model_run and model_run.model_setup_json:
            base_payload = dict(model_run.model_setup_json)
        else:
            raise HTTPException(status_code=404, detail="No training payload found for optimization")

        # Ensure input file path exists
        if not base_payload.get("input_file_path"):
            file_name = (
                base_payload.get("input_file_name")
                or base_payload.get("inputFileName")
                or base_payload.get("input_file")
            )
            if not file_name:
                raise HTTPException(status_code=400, detail="input_file_name missing in training payload")
            file_name = secure_filename(file_name)
            base_payload["input_file_path"] = (
                f"s3://{S3_CONFIG['bucket']}/{S3_CONFIG['user_data']}{request.model_id}/{file_name}"
            )

        base_payload["user_id"] = request.user_id
        base_payload["model_id"] = request.model_id
        if request.model_name:
            base_payload["model_name"] = request.model_name

        base_payload["optimization_config"] = hardcoded_optimization_config

        optimisation_task_id = f"{source_task_id}_{hardcoded_optimization_config['segment_level']}"

        base_payload["task_id"] = optimisation_task_id
        base_payload["source_task_id"] = source_task_id

        model_task = db.query(JobTaskHistory).filter(
            JobTaskHistory.id == request.model_id,
            JobTaskHistory.task_id == optimisation_task_id
        ).first()

        if model_task:
            model_task.task_status = "Pending"
            model_task.task_parameters_json = base_payload
            db.commit()
        else:
            model_task = JobTaskHistory(
                id=request.model_id,
                model_name=request.model_name or (model_run.model_name if model_run else None),
                user_id=request.user_id,
                task_id=optimisation_task_id,
                task_status="Pending",
                task_parameters_json=base_payload
            )
            db.add(model_task)
            db.commit()
            db.refresh(model_task)
        print("----------------------------- optimization start ----------------")
        print("whole payload",base_payload)   
        task = optimise_mmm_model.delay(base_payload)
        return {
            "model_id": request.model_id,
            "task_id": task.task_id,
            "optimization_task_id": optimisation_task_id,
        }

    except SQLAlchemyError as e:
        db.rollback()
        raise HTTPException(status_code=500, detail="Database error")

    except Exception as e:
        db.rollback()
        model = db.query(JobHistory).filter(
            JobHistory.id == request.model_id
        ).first()

        if model:
            model.run_status = "Failed"
            model.result_json = {"error": str(e)}
            db.commit()

        raise HTTPException(status_code=500, detail=str(e))

    finally:
        db.close()
