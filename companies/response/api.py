"""Public local interface for Guardian Response."""
from companies.platform.api import IncidentFleet, accounts, incident_session

from .sectors.incidents.service import Incidents

CONTRACT = 'sg.company.response.v1'


def incidents(directory, platform_state):
    return Incidents(directory, IncidentFleet(accounts(platform_state)))


def session(path):
    return incident_session(path)
