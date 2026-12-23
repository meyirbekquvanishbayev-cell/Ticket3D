import os
from celery import Celery
os.environ.setdefault('DJANGO_SETTINGS_MODULE','core.settings')
app=Celery('ticket3d',broker=os.getenv('REDIS_URL','redis://redis:6379/0'))
app.conf.beat_schedule={'expire-holds':{'task':'core.celery.expire_holds','schedule':60}}
@app.task
def expire_holds():
    from django.utils import timezone
    from .models import SessionSeat
    return SessionSeat.objects.filter(status='held',hold_expires_at__lte=timezone.now()).update(status='free',order=None,hold_expires_at=None)
