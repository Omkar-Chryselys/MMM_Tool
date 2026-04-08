import yaml

with open("config.yaml", "r") as file:
    config = yaml.safe_load(file)

APP_CONFIG = config["app"]
SERVER_CONFIG = config["server"]
DB_CONFIG = config["database"]
CELERY_CONFIG = config["celery"]
STORAGE_CONFIG = config["storage"]
S3_CONFIG = config["s3"]