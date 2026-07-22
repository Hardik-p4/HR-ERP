from typing import Dict, List, Callable, Type
import logging
from app.services.events.events import DomainEvent

logger = logging.getLogger(__name__)

EventHandler = Callable[[DomainEvent], None]

class EventDispatcher:
    """Synchronous Domain Event Dispatcher that maintains registered listeners.
    Can be replaced with an asynchronous message broker (like RabbitMQ or Celery) later.
    """
    def __init__(self):
        self._handlers: Dict[Type[DomainEvent], List[EventHandler]] = {}

    def register(self, event_type: Type[DomainEvent], handler: EventHandler) -> None:
        """Registers a listener function for a specific Domain Event type."""
        if event_type not in self._handlers:
            self._handlers[event_type] = []
        self._handlers[event_type].append(handler)

    def dispatch(self, event: DomainEvent) -> None:
        """Publishes the Domain Event to all registered handlers."""
        logger.info(f"Publishing Domain Event: {event.__class__.__name__} ({event.event_id})")
        event_type = type(event)
        handlers = self._handlers.get(event_type, [])
        for handler in handlers:
            try:
                handler(event)
            except Exception as e:
                logger.error(f"Error running event handler {handler.__name__} for {event_type.__name__}: {e}")

dispatcher = EventDispatcher()
