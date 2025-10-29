"""
BRAINSAIT: Base agent class + enhanced event bus with Redis + webhook dispatch.
"""
import json
import logging
import asyncio
from abc import ABC, abstractmethod
from typing import Any, Callable, Dict, List, Optional
from datetime import datetime
from enum import Enum

logger = logging.getLogger(__name__)


# ==================== EVENT SCHEMAS ====================

class EventType(str, Enum):
    """BRAINSAIT: Domain events emitted by agents."""
    PATIENT_CREATED = "patient.created"
    PATIENT_UPDATED = "patient.updated"
    PRESCRIPTION_CREATED = "prescription.created"
    PRESCRIPTION_APPROVED = "prescription.approved"
    OBSERVATION_RECORDED = "observation.recorded"
    LAB_ORDER_PLACED = "lab_order.placed"
    LAB_RESULT_RECEIVED = "lab_result.received"
    RADIO_ORDER_PLACED = "radio_order.placed"
    APPOINTMENT_SCHEDULED = "appointment.scheduled"
    VITALS_RECORDED = "vitals.recorded"


class DomainEvent:
    """BRAINSAIT: Immutable domain event with audit trail."""
    
    def __init__(
        self,
        event_type: EventType,
        aggregate_id: str,
        aggregate_type: str,
        payload: Dict[str, Any],
        user_id: str,
        module: str,
    ):
        self.event_type = event_type
        self.aggregate_id = aggregate_id
        self.aggregate_type = aggregate_type
        self.payload = payload
        self.user_id = user_id
        self.module = module
        self.timestamp = datetime.utcnow().isoformat()
        self.event_id = f"{event_type.value}#{aggregate_id}#{self.timestamp}"
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "event_id": self.event_id,
            "event_type": self.event_type.value,
            "aggregate_id": self.aggregate_id,
            "aggregate_type": self.aggregate_type,
            "payload": self.payload,
            "user_id": self.user_id,
            "module": self.module,
            "timestamp": self.timestamp,
        }


# ==================== EVENT BUS ====================

class EventBus:
    """
    BRAINSAIT: In-memory + Redis-backed pub/sub event bus.
    - Local listeners for sync handlers
    - Redis for distributed agents
    - Webhook dispatch to n8n/external systems
    """
    
    def __init__(self, redis_client=None):
        self.local_listeners: Dict[str, List[Callable]] = {}
        self.redis = redis_client
        self.webhook_dispatchers: List[Callable] = []
    
    def subscribe(self, event_type: EventType, handler: Callable):
        """Register local event handler."""
        key = event_type.value
        if key not in self.local_listeners:
            self.local_listeners[key] = []
        self.local_listeners[key].append(handler)
        logger.info(f"[EventBus] Subscribed to {key}")
    
    def register_webhook_dispatcher(self, dispatcher: Callable):
        """Register function to dispatch webhooks (e.g., to n8n)."""
        self.webhook_dispatchers.append(dispatcher)
    
    async def emit(self, event: DomainEvent):
        """
        Emit event to local listeners + Redis + webhooks.
        
        BRAINSAIT: Async-safe for concurrent agent processing.
        """
        event_dict = event.to_dict()
        event_key = event.event_type.value
        
        logger.info(f"[EventBus] Emitting {event_key}: {event.aggregate_id}")
        
        # Local listeners (synchronous)
        if event_key in self.local_listeners:
            for handler in self.local_listeners[event_key]:
                try:
                    if asyncio.iscoroutinefunction(handler):
                        await handler(event)
                    else:
                        handler(event)
                except Exception as e:
                    logger.error(f"Event handler error: {e}")
        
        # Redis pub/sub (for distributed agents)
        if self.redis:
            try:
                await self.redis.publish(event_key, json.dumps(event_dict))
            except Exception as e:
                logger.error(f"Redis publish failed: {e}")
        
        # Webhook dispatch (n8n, Coolify, etc.)
        for dispatcher in self.webhook_dispatchers:
            try:
                if asyncio.iscoroutinefunction(dispatcher):
                    await dispatcher(event)
                else:
                    dispatcher(event)
            except Exception as e:
                logger.error(f"Webhook dispatch failed: {e}")


# ==================== BASE AGENT ====================

class BaseAgent(ABC):
    """
    BRAINSAIT: Abstract agent for clinic modules.
    Each module (DoctorLinc, NurseLinc, etc.) extends this.
    """
    
    def __init__(
        self,
        agent_id: str,
        module_name: str,
        event_bus: EventBus,
        audit_logger=None,
    ):
        self.agent_id = agent_id
        self.module_name = module_name
        self.event_bus = event_bus
        self.audit_logger = audit_logger
        self.state: Dict[str, Any] = {}
    
    @abstractmethod
    def initialize(self):
        """BRAINSAIT: Setup agent (register event handlers, DB connections)."""
        pass
    
    @abstractmethod
    async def handle_event(self, event: DomainEvent):
        """BRAINSAIT: Process domain event."""
        pass
    
    def emit_event(
        self,
        event_type: EventType,
        aggregate_id: str,
        aggregate_type: str,
        payload: Dict[str, Any],
        user_id: str,
    ):
        """Helper to emit domain events."""
        event = DomainEvent(
            event_type=event_type,
            aggregate_id=aggregate_id,
            aggregate_type=aggregate_type,
            payload=payload,
            user_id=user_id,
            module=self.module_name,
        )
        
        # Log audit event
        if self.audit_logger:
            self.audit_logger.log_event(
                event_type=event_type.value,
                user_id=user_id,
                user_role=self.module_name,
                resource_type=aggregate_type,
                resource_id=aggregate_id,
                action="event_emitted",
                details=payload,
            )
        
        # Emit async (delegate to caller to await)
        return event
    
    def get_state(self, key: str, default=None):
        """Get agent state value."""
        return self.state.get(key, default)
    
    def set_state(self, key: str, value: Any):
        """Update agent state (for multi-request context)."""
        self.state[key] = value
        logger.info(f"[{self.agent_id}] State updated: {key}")


# ==================== AGENT REGISTRY ====================

class AgentRegistry:
    """
    BRAINSAIT: Central registry of clinic agents.
    Manages agent lifecycle, routing, and inter-agent communication.
    """
    
    def __init__(self, event_bus: EventBus):
        self.agents: Dict[str, BaseAgent] = {}
        self.event_bus = event_bus
    
    def register(self, agent: BaseAgent):
        """Register and initialize agent."""
        self.agents[agent.agent_id] = agent
        agent.initialize()
        logger.info(f"[AgentRegistry] Registered {agent.agent_id}")
    
    def get_agent(self, agent_id: str) -> Optional[BaseAgent]:
        """Retrieve agent by ID."""
        return self.agents.get(agent_id)
    
    def list_agents(self) -> Dict[str, Dict[str, Any]]:
        """List all registered agents with metadata."""
        return {
            agent_id: {
                "module": agent.module_name,
                "state": agent.state,
            }
            for agent_id, agent in self.agents.items()
        }
    
    async def dispatch_event(self, event: DomainEvent):
        """
        Dispatch event to all interested agents.
        BRAINSAIT: Agents auto-subscribe in initialize().
        """
        await self.event_bus.emit(event)
    
    async def send_to_agent(
        self,
        agent_id: str,
        event: DomainEvent
    ):
        """Send event to specific agent."""
        agent = self.get_agent(agent_id)
        if agent:
            try:
                await agent.handle_event(event)
            except Exception as e:
                logger.error(f"Agent {agent_id} failed: {e}")
        else:
            logger.warning(f"Agent {agent_id} not found")