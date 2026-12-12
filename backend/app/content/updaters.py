"""Interfaces for updating saved content state."""

from collections.abc import Callable
from typing import Protocol, TypeVar

from app.news.state import NewsState
from app.videos.state import VideoState

T = TypeVar("T")


class NewsUpdater(Protocol):
    def update(self, change: Callable[[NewsState], T]) -> T: ...


class VideoUpdater(Protocol):
    def update(self, change: Callable[[VideoState], T]) -> T: ...
