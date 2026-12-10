"""Celery application configuration and queue definitions."""
import os
from celery import Celery

# Broker and backend from environment
BROKER_URL = os.environ.get(
    "CELERY_BROKER_URL",
    f"amqp://{os.environ.get('RABBITMQ_USER', 'guest')}:{os.environ.get('RABBITMQ_PASSWORD', 'guest')}"
    f"@{os.environ.get('RABBITMQ_HOST', 'rabbitmq')}:{os.environ.get('RABBITMQ_PORT', '5672')}//"
)
RESULT_BACKEND = os.environ.get(
    "CELERY_RESULT_BACKEND",
    f"redis://{os.environ.get('REDIS_HOST', 'redis')}:{os.environ.get('REDIS_PORT', '6379')}/1"
)

app = Celery("ai_platform", broker=BROKER_URL, backend=RESULT_BACKEND)

app.conf.update(
    # Serialization
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",

    # Reliability
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_reject_on_worker_lost=True,

    # Retry
    task_default_retry_delay=30,
    task_max_retries=3,

    # Time limits
    task_soft_time_limit=300,   # 5 min soft
    task_time_limit=600,        # 10 min hard

    # Queue routing
    task_routes={
        "ai_platform_runtime.workers.tasks.parse_document": {"queue": "document.extract"},
        "ai_platform_runtime.workers.tasks.embed_chunks": {"queue": "document.embedding"},
        "ai_platform_runtime.workers.tasks.index_vectors": {"queue": "document.index"},
        "ai_platform_runtime.workers.tasks.process_attachment": {"queue": "document.extract"},
        "ai_platform_runtime.workers.tasks.process_knowledge_doc": {"queue": "document.extract"},
    },

    # Dead letter
    task_queues_default_exchange="default",
    task_default_queue="default",
)

# Queue definitions for RabbitMQ
QUEUE_DEFINITIONS = [
    "default",
    "document.extract",
    "document.embedding",
    "document.index",
    "document.retry",
    "document.dlq",
]
