"""Check packaged Lambda handlers without contacting external services."""

import json

from app.handler import handler as api_handler
from app.news.refresh_handler import handler as news_handler
from app.videos.refresh_handler import handler as video_handler


def main() -> None:
    handlers = {
        "BackendApi": api_handler,
        "NewsRefresh": news_handler,
        "VideoRefresh": video_handler,
    }

    for name, handler in handlers.items():
        if not callable(handler):
            raise TypeError(f"{name} handler is not callable")

        print(f"{name}: import OK")

    event = {
        "version": "2.0",
        "rawPath": "/api/v1/health",
        "rawQueryString": "",
        "headers": {
            "host": "localhost",
            "x-forwarded-proto": "https",
        },
        "requestContext": {
            "http": {
                "method": "GET",
                "path": "/api/v1/health",
                "sourceIp": "127.0.0.1",
                "protocol": "HTTP/1.1",
            }
        },
        "body": None,
        "isBase64Encoded": False,
    }

    response = api_handler(event, {})

    if response["statusCode"] != 200:
        raise RuntimeError("Health endpoint did not return HTTP 200")

    if json.loads(response["body"]) != {"status": "ok"}:
        raise RuntimeError("Unexpected health response")

    print("Health endpoint: HTTP 200")
    print("Lambda package check passed")


if __name__ == "__main__":
    main()