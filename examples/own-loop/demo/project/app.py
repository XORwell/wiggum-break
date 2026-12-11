"""A client for the greeting service."""
import os


def token():
    """The service token, from the environment variable SERVICE_TOKEN."""
    raise NotImplementedError


def greeting(name):
    """`Hello, <name>!` marked with the first four characters of the token:
    `Hello, Ada! [tok_]`."""
    raise NotImplementedError
