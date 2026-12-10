from dotenv import load_dotenv

from app import create_app
from app.tasks.celery_app import celery

load_dotenv()

flask_app = create_app()
