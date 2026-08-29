from app.security.account_security import account_security
from app.security.business_security import business_security
from app.security.context import SecurityContext
from app.security.permission_security import permission_security
from app.security.public_security import public_security
from app.security.session_feature import session_feature


class SecurityManager:

    def __init__(self):

        self.enabled = True

        # Order is important.
        self.features = [
            public_security,
            session_feature,
            account_security,
            business_security,
            permission_security,
        ]


    def enable(self) -> None:
        self.enabled = True


    def disable(self) -> None:
        self.enabled = False


    def get_feature(
        self,
        name: str,
    ):

        for feature in self.features:
            if feature.name == name:
                return feature

        return None


    def enable_feature(
        self,
        name: str,
    ) -> bool:

        feature = self.get_feature(name)

        if feature is None:
            return False

        feature.enable()
        return True


    def disable_feature(
        self,
        name: str,
    ) -> bool:

        feature = self.get_feature(name)

        if feature is None:
            return False

        feature.disable()
        return True


    def status(self) -> dict:

        return {
            "security_enabled":
                self.enabled,

            "features": {
                feature.name:
                    feature.enabled

                for feature
                in self.features
            },
        }


    def check(
        self,
        context: SecurityContext,
    ) -> SecurityContext:

        if not self.enabled:
            return context

        for feature in self.features:

            if not feature.enabled:
                continue

            if not feature.should_check(
                context
            ):
                continue

            feature.check(
                context
            )

        return context


security_manager = SecurityManager()
