import logging

import redis
from rq import Queue, Retry

from app.core.config import get_settings
from app.notifications import channels

log = logging.getLogger("notifications")


def enqueue_delivery(job: dict) -> None:
    """A delivery problem must never undo or fail a completed banking operation."""
    s = get_settings()
    try:
        if s.TASKS_EAGER:
            channels.deliver(job)
        else:
            queue = Queue(s.QUEUE_NAME, connection=redis.Redis.from_url(s.REDIS_URL))
            queue.enqueue(channels.deliver, job, retry=Retry(max=3, interval=[10, 60, 300]),
                          result_ttl=0, failure_ttl=86400)
    except Exception:
        log.exception("could not queue %s notification", job.get("channel"))
