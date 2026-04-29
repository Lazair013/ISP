import logging
import threading
import uuid

_local = threading.local()


def get_request_id() -> str | None:
    return getattr(_local, 'request_id', None)


class RequestIDMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request_id = request.headers.get('X-Request-ID') or str(uuid.uuid4())
        _local.request_id = request_id
        request.request_id = request_id

        response = self.get_response(request)

        response['X-Request-ID'] = request_id
        _local.request_id = None
        return response


class RequestIDLogFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = get_request_id() or '-'
        return True
