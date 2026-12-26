# Parent exception class
class BaseError(Exception):
    def __init__(self, message, redirect: bool = False):
        self.message = message
        self.redirect_url = '/' if redirect else None

    def __str__(self):
        return self.message


class IllegalArgumentError(BaseError):
    """A template filter received an unsupported value."""
