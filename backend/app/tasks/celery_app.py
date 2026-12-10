from celery import Celery

celery = Celery("ipo_guru")
_flask_app = None


class FlaskContextTask(celery.Task):
    abstract = True

    def __call__(self, *args, **kwargs):
        if _flask_app is None:
            raise RuntimeError("Celery has not been initialized with a Flask app.")
        with _flask_app.app_context():
            return self.run(*args, **kwargs)


celery.Task = FlaskContextTask


def init_celery(app):
    global _flask_app
    _flask_app = app
    celery.conf.update(
        broker_url=app.config["CELERY_BROKER_URL"],
        result_backend=app.config["CELERY_RESULT_BACKEND"],
        task_serializer="json",
        result_serializer="json",
        accept_content=["json"],
        task_track_started=True,
        result_expires=86400,
    )
    app.extensions["celery"] = celery
    return celery
