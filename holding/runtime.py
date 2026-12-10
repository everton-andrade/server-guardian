"""Existing protocol/tool SDK search paths, without starting services."""
import sys
from .layout import ROOT


def prepare():
    for path in (ROOT/'tools',ROOT/'sg-module00-controller-agent-v0.1'):
        value=str(path)
        if value not in sys.path:sys.path.insert(0,value)
