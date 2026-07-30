"""Errors raised by the notify package."""


class NotifyError(Exception):
    pass


class NoRecipientsError(NotifyError):
    def __init__(self):
        super().__init__("notify: no chat tool is enabled")
