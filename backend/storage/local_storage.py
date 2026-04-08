import os

BASE_PATH = "user_data"

class LocalStorage:

    def create_user_folder(self, username: str, runId: str):
        # path = os.path.join(BASE_PATH, username)
        path = os.path.join(BASE_PATH, runId)
        
        if not os.path.exists(path):
            os.makedirs(path)
            print(f"Created folder for {username}")

        return path