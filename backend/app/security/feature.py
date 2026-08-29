from abc import ABC, abstractmethod

from app.security.context import SecurityContext


class SecurityFeature(ABC):

    def __init__(
        self,
        name: str,
        enabled: bool = True,
    ):
        self.name = name
        self.enabled = enabled


    def enable(self) -> None:
        self.enabled = True


    def disable(self) -> None:
        self.enabled = False


    def should_check(
        self,
        context: SecurityContext,
    ) -> bool:
        return True


    @abstractmethod
    def check(
        self,
        context: SecurityContext,
    ) -> None:
        pass
