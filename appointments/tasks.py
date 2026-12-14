import time

from celery import shared_task


@shared_task
def slow_hello():
    time.sleep(5)
    print("hello from the worker")
