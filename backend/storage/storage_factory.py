import os
from storage.local_storage import LocalStorage
from storage.s3_storage import S3Storage
from config import STORAGE_CONFIG

def get_storage():
    # storage_type = os.getenv("STORAGE_TYPE", "local")
    storage_type = STORAGE_CONFIG["type"]

    if storage_type == "s3":
        return S3Storage()

    return LocalStorage()