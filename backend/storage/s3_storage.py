import boto3
import pandas as pd
import io
from botocore.exceptions import ClientError
from botocore.config import Config
import os
import json
from concurrent.futures import ThreadPoolExecutor, as_completed
from config import S3_CONFIG

class S3Storage:
    def __init__(self):
        self.s3 = boto3.client("s3", region_name="us-east-1", config=Config(max_pool_connections=20))
        # self.bucket = "gpnvs"  # ✅ Changed bucket
        self.bucket = S3_CONFIG["bucket"]
        # self.raw_data_sets = "MMM_App/datasets/"  # ✅ Fixed folder
        self.raw_data_sets = S3_CONFIG["raw_data_sets"]
        # self.user_data = "MMM_App/user_data/"
        self.user_data = S3_CONFIG["user_data"]

    def create_user_folder(self, username: str, model_id: str) -> str:
        """
        Create a logical folder in:
        s3://gpnvs/MMM_App/user_data/{model_id}/
        """
        key = f"{self.user_data}{model_id}/"
        try:
            self.s3.put_object(Bucket=self.bucket, Key=key)
            print(f"Created S3 folder for {username}: s3://{self.bucket}/{key}")
            return key
        except ClientError as e:
            raise RuntimeError(f"S3 folder creation failed: {e}")

    def upload_json(self, key: str, data: dict) -> str:
        try:
            self.s3.put_object(
                Bucket=self.bucket,
                Key=key,
                Body=json.dumps(data, indent=4),
                ContentType="application/json",
            )
            return f"s3://{self.bucket}/{key}"
        except ClientError as e:
            raise RuntimeError(f"S3 JSON upload failed: {e}")
        
    def get_input_csv(self, filename: str = "input.csv") -> pd.DataFrame:
        """Download from s3://gpnvs/MMM_App/{filename}"""
        key = f"{self.raw_data_sets}{filename}"
        try:
            obj = self.s3.get_object(Bucket=self.bucket, Key=key)
            df = pd.read_csv(io.BytesIO(obj["Body"].read()))
            print(f"✅ Loaded {len(df)} rows from s3://{self.bucket}/{key}")
            return df
        except ClientError as e:
            if e.response['Error']['Code'] == "NoSuchKey":
                raise FileNotFoundError(f"Input CSV not found: s3://{self.bucket}/{key}")
            raise

    # def get_file_details(self, filename: str) -> dict:
    #     """Get file metadata + column analysis for frontend popup"""
    #     key = f"{self.raw_data_sets}{filename}"
    #     try:
    #         # 1. Get file metadata
    #         head = self.s3.head_object(Bucket=self.bucket, Key=key)
    #         last_modified = head['LastModified'].strftime('%b %d, %Y')
    #         size_mb = head['ContentLength'] / (1024*1024)
            
    #         # 2. Download + analyze columns
    #         obj = self.s3.get_object(Bucket=self.bucket, Key=key)
    #         if filename.endswith('.csv'):
    #             df = pd.read_csv(io.BytesIO(obj["Body"].read()), nrows=1000)  # Sample
    #         else:  # parquet
    #             df = pd.read_parquet(io.BytesIO(obj["Body"].read()))
            
    #         # 3. Column stats
    #         numeric_cols = df.select_dtypes(include=['number']).shape[1]
    #         categorical_cols = df.select_dtypes(include=['category']).shape[1]
    #         string_cols = df.select_dtypes(include=['object']).shape[1]
            
    #         return {
    #             "filename": filename.replace('.csv', '').replace('.parquet', ''),
    #             "filename_with_ext": filename,
    #             "no_of_numeric_columns": numeric_cols,
    #             "no_of_categorical_columns": categorical_cols,
    #             "no_of_string_columns": string_cols,
    #             "file_updated_date": last_modified,
    #             "file_size_mb": round(size_mb, 2),
    #             "total_rows": len(df),
    #             "total_columns": len(df.columns.tolist()),
    #             "list_of_columns": df.columns.tolist()
    #         }
            
    #     except ClientError as e:
    #         raise FileNotFoundError(f"File analysis failed: {key}")

    
    def get_file_count(self, extensions: list = None) -> int:
        """Fast count using pagination - works with ANY number of files."""
        try:
            paginator = self.s3.get_paginator('list_objects_v2')
            total_count = 0
            
            for page in paginator.paginate(
                Bucket=self.bucket, 
                Prefix=self.raw_data_sets,  # ✅ Make sure this matches your prefix
                Delimiter='/',
                PaginationConfig={'MaxItems': 10000}  # Cap at 10k if needed
            ):
                for obj in page.get('Contents', []):
                    key = obj['Key']
                    if key.endswith('/'):  # Skip folders
                        continue
                    
                    if extensions:
                        _, ext = os.path.splitext(key.lower())
                        if ext not in extensions:
                            continue
                    
                    total_count += 1
            
            print(f"Total files: {total_count}")
            return total_count
            
        except ClientError as e:
            print(f"S3 count error: {e}")
            return 0

    def list_inputs(self, extensions: list = None) -> list:
        try:
            paginator = self.s3.get_paginator("list_objects_v2")
            files = []

            for page in paginator.paginate(
                Bucket=self.bucket,
                Prefix=self.raw_data_sets,
                Delimiter="/"
            ):
                for obj in page.get("Contents", []):
                    key = obj["Key"]
                    if key.endswith("/"):
                        continue

                    if extensions:
                        _, ext = os.path.splitext(key.lower())
                        if ext not in extensions:
                            continue

                    filename = key.replace(self.raw_data_sets, "").strip("/")
                    files.append(filename)

            return sorted(files)

        except ClientError as e:
            print(f"S3 list error: {e}")
            return []


    def get_file_details(self, filename: str) -> dict:
        key = f"{self.raw_data_sets}{filename}"
        try:
            head = self.s3.head_object(Bucket=self.bucket, Key=key)
            last_modified = head["LastModified"].strftime("%b %d, %Y")
            size_mb = head["ContentLength"] / (1024 * 1024)

            obj = self.s3.get_object(Bucket=self.bucket, Key=key)

            if filename.lower().endswith(".csv"):
                df = pd.read_csv(io.BytesIO(obj["Body"].read()), nrows=1000)
            elif filename.lower().endswith(".parquet"):
                df = pd.read_parquet(io.BytesIO(obj["Body"].read()))
            else:
                df = pd.DataFrame()

            numeric_cols = df.select_dtypes(include=["number"]).shape[1]
            categorical_cols = df.select_dtypes(include=["category"]).shape[1]
            string_cols = df.select_dtypes(include=["object"]).shape[1]

            return {
                "filename": filename.replace(".csv", "").replace(".parquet", ""),
                "filename_with_ext": filename,
                "no_of_numeric_columns": numeric_cols,
                "no_of_categorical_columns": categorical_cols,
                "no_of_string_columns": string_cols,
                "file_updated_date": last_modified,
                "file_size_mb": round(size_mb, 2),
                "total_rows": len(df),
                "total_columns": len(df.columns),
                "list_of_columns": df.columns.tolist()
            }

        except ClientError as e:
            raise FileNotFoundError(f"File analysis failed: {key}") from e


    def list_files_detailed(self, extensions: list = [".csv", ".parquet"], max_workers: int = 8) -> list:
        files = self.list_inputs(extensions)
        if not files:
            return []

        details = []
        with ThreadPoolExecutor(max_workers=min(max_workers, len(files))) as executor:
            future_to_file = {
                executor.submit(self.get_file_details, filename): filename
                for filename in files
            }

            for future in as_completed(future_to_file):
                try:
                    detail = future.result()
                    details.append(detail)
                except Exception as e:
                    print(f"Skipping file {future_to_file[future]}: {e}")

        return sorted(details, key=lambda x: x["filename_with_ext"])
        
    def upload_csv(self, filename: str, csv_content: bytes, overwrite: bool = False) -> str:
        """Upload CSV to s3://gpnvs/MMM_App/{filename}"""
        key = f"{self.raw_data_sets}{filename}"
        try:
            # Check if exists (optional)
            if not overwrite:
                try:
                    self.s3.head_object(Bucket=self.bucket, Key=key)
                    raise FileExistsError(f"File exists: s3://{self.bucket}/{key}")
                except ClientError:
                    pass  # File doesn't exist, good
            
            self.s3.put_object(
                Bucket=self.bucket,
                Key=key,
                Body=csv_content,
                ContentType='text/csv'
            )
            print(f"✅ Uploaded {filename} to s3://{self.bucket}/{key}")
            return f"s3://{self.bucket}/{key}"
        except Exception as e:
            raise RuntimeError(f"S3 upload failed: {e}")

    def copy_file(self, dest_model_id: str, dest_filename: str = None) -> dict:
        """
        Copy + infer column types (numeric/categorical/segments)
        """
        source_key = f"{self.raw_data_sets}{dest_filename}"
        dest_key = f"{self.user_data}{dest_model_id}/{dest_filename}"
        print("---------------------key--------------")
        print(source_key)
        print(dest_key)
        
        try:
            # 1. Copy file (unchanged)
            copy_source = {'Bucket': self.bucket, 'Key': source_key}
            self.s3.copy_object(CopySource=copy_source, Bucket=self.bucket, Key=dest_key)
            
            # 2. Download + sample data
            obj = self.s3.get_object(Bucket=self.bucket, Key=source_key)
            if dest_filename.endswith('.csv'):
                df = pd.read_csv(io.BytesIO(obj["Body"].read()), nrows=100)  # Sample 100 rows
            else:
                df = pd.read_parquet(io.BytesIO(obj["Body"].read()))
            
            headers = df.columns.tolist()
            sample_rows = 1000
            
            numeric_columns = []
            categorical_columns = []
            segment_values = {}
            
            for col in headers:
                values = df[col].dropna().astype(str).str.strip()
                
                # Numeric check (matches your JS regex)
                is_numeric = (
                    len(values) > 0 and
                    values.str.match(r'^-?\d*\.?\d+([eE][+-]?\d+)?$', na=False).all()
                )
                
                if is_numeric:
                    numeric_columns.append(col)
                else:
                    categorical_columns.append(col)
                    
                    # Unique values (top 50 like JS)
                    uniq = values.value_counts().head(50).index.tolist()
                    segment_values[col] = uniq
            
            print(f"✅ Copied + analyzed {dest_filename}: {len(numeric_columns)} num, {len(categorical_columns)} cat")
            
            return {
                "dest_key": f"s3://{self.bucket}/{dest_key}",
                "filename": dest_filename,
                "columns": headers,
                "numericColumns": numeric_columns,
                "categoricalColumns": categorical_columns,
                "segmentValues": segment_values,
                "total_rows": len(df),
                "total_columns": len(headers)
            }
            
        except ClientError as e:
            raise RuntimeError(f"S3 copy failed: {e}")

