from dotenv import load_dotenv

from app import create_app
from app.tasks.celery_app import celery
import app.tasks.report_tasks  # noqa: F401
import app.tasks.rhp_tasks  # noqa: F401

load_dotenv()

flask_app = create_app()
