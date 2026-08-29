from app.security.context import SecurityContext
from app.security.feature import SecurityFeature


class PublicSecurity(SecurityFeature):

    def __init__(self):
        super().__init__(
            "public",
            True,
        )

        self.public_routes = {
            ("GET", "/health"),

            ("POST", "/api/users"),

            # Pricing/plan catalogue is public so new businesses can choose a plan during onboarding.
            ("GET", "/api/subscription-plans"),

            # Initial password creation after user registration.
            ("POST", "/api/authentication/credentials"),

            ("POST", "/api/authentication/login/password"),
            ("POST", "/api/authentication/login/email/request"),
            ("POST", "/api/authentication/login/email/verify"),

            ("POST", "/api/authentication/password-reset/request"),
            ("POST", "/api/authentication/password-reset/confirm"),

            # Separate System Administrator two-step authentication.
            ("POST", "/api/system-admin/auth/login"),
            ("POST", "/api/system-admin/auth/verify-otp"),
        }


    def add(
        self,
        method: str,
        path: str,
    ) -> None:
        self.public_routes.add(
            (method.upper(), path)
        )


    def remove(
        self,
        method: str,
        path: str,
    ) -> None:
        self.public_routes.discard(
            (method.upper(), path)
        )


    def check(
        self,
        context: SecurityContext,
    ) -> None:

        if (
            context.method,
            context.path,
        ) in self.public_routes:
            context.is_public = True


public_security = PublicSecurity()
