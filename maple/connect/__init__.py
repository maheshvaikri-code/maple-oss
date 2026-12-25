# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""MAPLE Connect. Install trusted operations behind an actor-scoped gateway."""

from .chat import discord, googlechat, slack, teams, webex
from .contract import ConnectError, Operation
from .devops import developer, developer_inventory
from .email import gmail, outlook, postmark, resend, sendgrid
from .gateway import Gateway
from .host import EnvironmentSecrets, SQLiteAudit
from .local import local_operations
from .mcp import LoopbackClient, discover
from .messaging import telegram, whatsapp
from .notify import expo, line, ntfy, pushbullet, pushover

__all__ = [
    "ConnectError",
    "Operation",
    "Gateway",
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
