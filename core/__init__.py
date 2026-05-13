"""
Pegasus Framework Core Module

Provides central orchestration and management of the C2 framework.
This module ties together device management, exploit chains, command processing,
and operational security checks.
"""

from core.device_manager import DeviceManager
from core.command_processor import CommandProcessor
from core.exploit_chain import ExploitChain
from core.opsec import Opsec
from core.exploit_types import TargetPlatform, ExploitStage

__all__ = [
    'DeviceManager',
    'CommandProcessor',
    'ExploitChain',
    'Opsec',
    'TargetPlatform',
    'ExploitStage'
]
