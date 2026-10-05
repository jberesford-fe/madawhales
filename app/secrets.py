import hmac
import os


def get_auth_pairs():
    """Get all valid username/password pairs from Hugging Face secrets."""

    return [
        (
            os.getenv("Username1_admin_password"),
            os.getenv("Password1_admin_password"),
        ),
        (
            os.getenv("username2_stu_stp"),
            os.getenv("Password2_stu_stp"),
        ),
        (
            os.getenv("username3_mada2026_Whaleshark26"),
            os.getenv("Password3_mada2026_Whaleshark26"),
        ),
    ]


def check_credentials(input_user: str, input_pwd: str) -> bool:
    """Return True if the supplied username/password matches any valid pair."""

    for user, pwd in get_auth_pairs():

        # Ignore pairs that haven't been configured
        if not user or not pwd:
            continue

        username_matches = hmac.compare_digest(
            input_user or "",
            user,
        )

        password_matches = hmac.compare_digest(
            input_pwd or "",
            pwd,
        )

        if username_matches and password_matches:
            return True

    return False