import secrets
import string


class PasswordGenerator:

    @staticmethod
    def generate_password(length: int = 12) -> str:
        """
        Generate a secure random password.
        """

        alphabet = (
            string.ascii_letters +
            string.digits +
            "!@#$%^&*()_-+=<>?"
        )

        while True:
            password = ''.join(secrets.choice(alphabet) for _ in range(length))

            if (
                any(c.islower() for c in password)
                and any(c.isupper() for c in password)
                and any(c.isdigit() for c in password)
                and any(c in "!@#$%^&*()_-+=<>?" for c in password)
            ):
                return password