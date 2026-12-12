"""Read and conditionally update saved video state in S3."""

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
from app.videos.state import VideoState
from app.videos.store import VideoStateUnavailable

T = TypeVar("T")
MAX_UPDATE_ATTEMPTS = 3


def _parse_state(payload: bytes) -> VideoState:
    state = VideoState.model_validate_json(payload)

    records = [state, *state.categories.values()]
    if state.budget is not None:
        records.append(state.budget)

    if any(
        record.model_fields_set != set(type(record).model_fields)
        for record in records
    ):
        raise ValueError("Persisted state has missing fields")

    return state


class S3VideoStore:
    def __init__(self, client: Any, bucket: str, key: str):
        self.client = client
        self.bucket = bucket
        self.key = key

    def read(self) -> VideoState:
        try:
            payload = read_s3_object(
                self.client,
                self.bucket,
                self.key,
            )
            return _parse_state(payload)
        except (S3StateUnavailable, ValueError) as error:
            raise VideoStateUnavailable(
                "Video state is missing, invalid or unreadable"
            ) from error

    def initialize(self, state: VideoState) -> None:
        try:
            payload = state.model_dump_json().encode()
            validated = _parse_state(payload)

            if validated.mode == "live" and (
                validated.budget is None
                or validated.quota_confirmed_at is None
            ):
                raise ValueError(
                    "Live mode requires an explicit verified quota configuration"
                )

            create_s3_object(
                self.client,
                self.bucket,
                self.key,
                payload,
            )
        except (S3WriteUnavailable, ValueError) as error:
            raise VideoStateUnavailable(
                "Video state initialization could not be confirmed"
            ) from error

    def update(self, change: Callable[[VideoState], T]) -> T:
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
                    raise VideoStateUnavailable(
                        "Video state update stopped after repeated conflicts"
                    ) from error
            except (
                S3StateUnavailable,
                S3WriteUnavailable,
                ValueError,
            ) as error:
                raise VideoStateUnavailable(
                    "Video state update could not be confirmed"
                ) from error

        raise VideoStateUnavailable("Video state update was not completed")
