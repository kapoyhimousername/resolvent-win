"""A fake network for tests: scripted resolvers over every protocol Resolvent supports."""

from .behavior import ANSWER_V4, ANSWER_V6, BLOCKED_ZONE, MISSING_ZONE, OK_ZONE, Behavior
from .certs import CertSet, make_cert_set
from .servers import Endpoints, FakeResolver

__all__ = ["ANSWER_V4", "ANSWER_V6", "BLOCKED_ZONE", "MISSING_ZONE", "OK_ZONE", "Behavior", "CertSet",
           "Endpoints", "FakeResolver", "make_cert_set"]
