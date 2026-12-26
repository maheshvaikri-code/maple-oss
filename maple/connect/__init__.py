# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""MAPLE Connect. Install trusted operations behind an actor-scoped gateway."""

from .admin_dashboard import render_dashboard
from .business import business_inventory, business_reader
from .catalog import ConnectorCatalog, ConnectorRelease
from .chat import discord, googlechat, slack, teams, webex
from .console import OperationsConsole
from .contract import ConnectError, Operation
from .control_store import PostgresControlStore, SQLiteControlStore
from .credentials import CredentialStore, OAuthToken
from .data import data_inventory, data_reader
from .devops import developer, developer_inventory
from .distributed import DistributedConnectorManager
from .email import gmail, outlook, postmark, resend, sendgrid
from .federation import Federation
from .gateway import Gateway
from .host import EnvironmentSecrets, SQLiteAudit
from .journal import OperationsJournal
from .local import local_operations
from .manager import ConnectorManager
from .mcp import LoopbackClient, discover
from .messaging import telegram, whatsapp
from .notify import expo, line, ntfy, pushbullet, pushover
from .regions import FailoverCoordinator, RegionalRouter
from .reporting import ObserveSink, compatibility, connector_inventory
from .resilience import Limits
from .vault import VaultResolver
from .workplace import workplace_inventory, workplace_reader

__all__ = [
    "FailoverCoordinator",
    "RegionalRouter",
    "OperationsJournal",
    "Federation",
    "OperationsConsole",
    "ConnectorRelease",
    "ConnectorCatalog",
    "VaultResolver",
    "render_dashboard",
    "SQLiteControlStore",
    "PostgresControlStore",
    "DistributedConnectorManager",
    "ConnectorManager",
    "CredentialStore",
    "OAuthToken",
    "ObserveSink",
    "Limits",
    "compatibility",
    "connector_inventory",
    "workplace_inventory",
    "workplace_reader",
    "ConnectError",
    "Operation",
    "Gateway",
    "business_reader",
    "business_inventory",
    "data_reader",
    "data_inventory",
    "developer",
    "developer_inventory",
    "EnvironmentSecrets",
    "SQLiteAudit",
    "local_operations",
    "LoopbackClient",
    "discover",
    "discord",
    "googlechat",
    "slack",
    "teams",
    "webex",
    "gmail",
    "outlook",
    "postmark",
    "resend",
    "sendgrid",
    "expo",
    "line",
    "ntfy",
    "pushbullet",
    "pushover",
    "telegram",
    "whatsapp",
]
