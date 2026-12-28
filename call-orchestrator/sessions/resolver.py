from collections.abc import Mapping
from typing import Protocol

from .config import CallConfig


class CallConfigResolver(Protocol):

    async def resolve(
        self,
        call_sid: str,
    ) -> CallConfig:
        ...


class DefaultCallConfigResolver:

    async def resolve(
        self,
        call_sid: str,
    ) -> CallConfig:

        return CallConfig()


class CallConfigNotFoundError(LookupError):
    pass


class InMemoryCallConfigResolver:

    def __init__(
        self,
        configurations: Mapping[str, CallConfig] | None = None,
    ):

        self._configurations: dict[str, CallConfig] = (
            dict(configurations)
            if configurations is not None
            else {}
        )

    def register(
        self,
        call_sid: str,
        config: CallConfig,
    ) -> None:

        if not call_sid.strip():

            raise ValueError(
                "Call identifier cannot be empty"
            )

        if call_sid in self._configurations:

            raise ValueError(
                f"Configuration already registered: {call_sid}"
            )

        self._configurations[call_sid] = config

    async def resolve(
        self,
        call_sid: str,
    ) -> CallConfig:

        config = self._configurations.get(call_sid)

        if config is None:

            raise CallConfigNotFoundError(
                f"No configuration registered for call: {call_sid}"
            )

        return config

    def unregister(
        self,
        call_sid: str,
    ) -> None:

        self._configurations.pop(call_sid, None)