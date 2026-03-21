"""
Custom authentication for node-to-node communication (US 8.8, 8.9).

Remote nodes authenticate using HTTP Basic Auth with credentials stored
in the Node model (our_username / our_password). Local users continue
to use session or standard Django Basic Auth against User accounts.
"""

import base64

from django.contrib.auth.models import AnonymousUser
from rest_framework.authentication import BaseAuthentication

from .models import Node


class _NodeUser:
    """
    Lightweight stand-in attached to request.user when a remote node
    authenticates. Not a real Django User — just enough for DRF checks.
    """

    is_authenticated = True
    is_active = True
    is_staff = False
    is_superuser = False
    pk = None

    def __init__(self, node):
        self.node = node
        self.username = f"node:{node.host}"

    def __str__(self):
        return self.username


class NodeBasicAuthentication(BaseAuthentication):
    """
    Authenticate incoming requests from remote nodes using HTTP Basic Auth
    matched against Node.our_username / Node.our_password.

    Returns (_NodeUser, node) on success so views can access
    request.auth (the Node instance) and request.user.node.

    Returns None if no Basic Auth header is present (lets other
    authenticators in the chain try).
    """

    def authenticate(self, request):
        auth_header = request.META.get("HTTP_AUTHORIZATION", "")
        if not auth_header.startswith("Basic "):
            return None

        try:
            decoded = base64.b64decode(auth_header[6:]).decode("utf-8")
            username, password = decoded.split(":", 1)
        except (ValueError, UnicodeDecodeError):
            return None

        try:
            node = Node.objects.get(
                our_username=username,
                our_password=password,
                is_active=True,
            )
        except Node.DoesNotExist:
            return None

        return (_NodeUser(node), node)

    def authenticate_header(self, request):
        return 'Basic realm="node"'
