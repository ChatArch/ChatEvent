"""Public API for ChatEvent."""

from .catalog import (
    PlatformAction,
    PlatformSpec,
    action_kinds_for,
    get_platform_spec,
    list_platform_specs,
)
from .config import ChatEventConfig
from .model import ActionDescriptor, ActorDescriptor, CaptureMode, CarrierTarget, ChatEvent
from .query import FilterError, SavedView, validate_filter
from .monitor import EventMonitor
from .state import ChatEventPaths, default_database_path, load_admin_token, state_paths
from .store import EventStore, QueryPage, StoredEvent
from .stream import build_custom_event, iter_api_watch_events, iter_local_watch_events
from .subscription import Subscription, temporary_zulip_topic_watch, zulip_topic_target

__all__ = [
    "ActionDescriptor",
    "ActorDescriptor",
    "CaptureMode",
    "CarrierTarget",
    "ChatEvent",
    "ChatEventConfig",
    "ChatEventPaths",
    "EventMonitor",
    "EventStore",
    "FilterError",
    "PlatformAction",
    "PlatformSpec",
    "QueryPage",
    "SavedView",
    "StoredEvent",
    "Subscription",
    "action_kinds_for",
    "build_custom_event",
    "get_platform_spec",
    "iter_api_watch_events",
    "iter_local_watch_events",
    "list_platform_specs",
    "temporary_zulip_topic_watch",
    "validate_filter",
    "zulip_topic_target",
]
__version__ = "0.3.0"
