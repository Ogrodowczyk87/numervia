"""Read and conditionally update saved news state in S3."""

from collections.abc import Callable
from typing import Any, TypeVar

from app.content.s3_initializer import create_s3_object
from app.content.s3_reader import (
    S3StateUnavailable,
    read_s3_object,
    read_s3_object_with_etag,
)
from app.content.s3_writer import (
    S3StateConflict,
    S3WriteUnavailable,
    write_s3_object,
)
from app.news.state import NewsState
from app.news.store import StateUnavailable

T = TypeVar("T")
MAX_UPDATE_ATTEMPTS = 3


def _parse_state(payload: bytes) -> NewsState:
    state = NewsState.model_validate_json(payload)

    records = [
        state,
        *state.providers.values(),
        *state.feeds.values(),
    ]

    if any(
        record.model_fields_set != set(type(record).model_fields)
        for record in records
    ):
        raise ValueError("Persisted state has missing fields")

    return state


class S3NewsStore:
    def __init__(self, client: Any, bucket: str, key: str):
        self.client = client
        self.bucket = bucket
        self.key = key

    def read(self) -> NewsState:
        try:
            payload = read_s3_object(
                self.client,
                self.bucket,
                self.key,
            )
            return _parse_state(payload)
        except (S3StateUnavailable, ValueError) as error:
            raise StateUnavailable(
                "News state is missing, invalid or unreadable"
            ) from error

    def initialize(self, state: NewsState) -> None:
        try:
            payload = state.model_dump_json().encode()
            _parse_state(payload)

            create_s3_object(
                self.client,
                self.bucket,
                self.key,
                payload,
            )
        except (S3WriteUnavailable, ValueError) as error:
            raise StateUnavailable(
                "News state initialization could not be confirmed"
            ) from error

    def update(self, change: Callable[[NewsState], T]) -> T:
        for attempt in range(MAX_UPDATE_ATTEMPTS):
            try:
                saved = read_s3_object_with_etag(
                    self.client,
                    self.bucket,
                    self.key,
                )
                state = _parse_state(saved.payload)

                result = change(state)

                payload = state.model_dump_json().encode()
                _parse_state(payload)

                write_s3_object(
                    self.client,
                    self.bucket,
                    self.key,
                    payload,
                    saved.etag,
                )

                return result
            except S3StateConflict as error:
                if attempt == MAX_UPDATE_ATTEMPTS - 1:
                    raise StateUnavailable(
                        "News state update stopped after repeated conflicts"
                    ) from error
            except (
                S3StateUnavailable,
                S3WriteUnavailable,
                ValueError,
            ) as error:
                raise StateUnavailable(
                    "News state update could not be confirmed"
                ) from error

        raise StateUnavailable("News state update was not completed")
