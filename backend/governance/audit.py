"""
GDPR-compliant audit logging system.
Tracks all data access and modifications for compliance.
"""

import hashlib
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional
import structlog
import json

from config import settings


logger = structlog.get_logger(__name__)


class AuditEvent:
    """Represents an audit event."""

    def __init__(
        self,
        action: str,
        entity_type: str,
        entity_id: Optional[str] = None,
        actor_type: str = "system",
        actor_id: Optional[str] = None,
        actor_ip: Optional[str] = None,
        workflow_id: Optional[str] = None,
        description: Optional[str] = None,
        old_value: Optional[Dict] = None,
        new_value: Optional[Dict] = None,
        metadata: Optional[Dict] = None,
        success: bool = True,
        error_message: Optional[str] = None,
    ):
        self.action = action
        self.entity_type = entity_type
        self.entity_id = entity_id
        self.actor_type = actor_type
        self.actor_id = actor_id
        self.actor_ip = self._anonymize_ip(actor_ip) if actor_ip else None
        self.workflow_id = workflow_id
        self.description = description
        self.old_value = old_value
        self.new_value = new_value
        self.metadata = metadata or {}
        self.success = success
        self.error_message = error_message
        self.timestamp = datetime.utcnow()

    def _anonymize_ip(self, ip: str) -> str:
        """Anonymize IP address for GDPR compliance."""
        if not settings.anonymize_logs:
            return ip

        # For IPv4, zero out last octet
        if '.' in ip:
            parts = ip.split('.')
            if len(parts) == 4:
                parts[3] = '0'
                return '.'.join(parts)

        # For IPv6, zero out last 64 bits
        if ':' in ip:
            parts = ip.split(':')
            if len(parts) >= 4:
                return ':'.join(parts[:4] + ['0'] * (len(parts) - 4))

        return ip

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for storage."""
        return {
            "action": self.action,
            "entity_type": self.entity_type,
            "entity_id": self.entity_id,
            "actor_type": self.actor_type,
            "actor_id": self.actor_id,
            "actor_ip": self.actor_ip,
            "workflow_id": self.workflow_id,
            "description": self.description,
            "old_value": self.old_value,
            "new_value": self.new_value,
            "metadata": self.metadata,
            "success": self.success,
            "error_message": self.error_message,
            "timestamp": self.timestamp.isoformat(),
        }


class AuditLogger:
    """
    GDPR-compliant audit logger.
    Logs all data access, modifications, and workflow events.
    """

    # Audit action types
    ACTION_CREATE = "create"
    ACTION_READ = "read"
    ACTION_UPDATE = "update"
    ACTION_DELETE = "delete"
    ACTION_EXPORT = "export"
    ACTION_ACCESS = "access"

    # Entity types
    ENTITY_WORKFLOW = "workflow"
    ENTITY_REPORT = "report"
    ENTITY_RESEARCH = "research"
    ENTITY_SOURCE = "source"
    ENTITY_PDF = "pdf"
    ENTITY_USER = "user"

    def __init__(self):
        self.enabled = settings.audit_logging
        self._events: List[AuditEvent] = []
        self._max_memory_events = 1000

    def log(
        self,
        action: str,
        entity_type: str,
        entity_id: Optional[str] = None,
        **kwargs,
    ) -> Optional[AuditEvent]:
        """
        Log an audit event.

        Args:
            action: The action performed
            entity_type: Type of entity affected
            entity_id: ID of the entity
            **kwargs: Additional event properties

        Returns:
            The created AuditEvent or None if logging disabled
        """
        if not self.enabled:
            return None

        event = AuditEvent(
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            **kwargs,
        )

        # Store in memory
        self._events.append(event)

        # Trim if too many events in memory
        if len(self._events) > self._max_memory_events:
            self._events = self._events[-self._max_memory_events:]

        # Log to structured logger
        logger.info(
            "audit_event",
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            workflow_id=kwargs.get("workflow_id"),
            success=kwargs.get("success", True),
        )

        return event

    def log_workflow_start(
        self,
        workflow_id: str,
        topic: str,
        actor_id: Optional[str] = None,
        actor_ip: Optional[str] = None,
    ) -> AuditEvent:
        """Log workflow start event."""
        return self.log(
            action=self.ACTION_CREATE,
            entity_type=self.ENTITY_WORKFLOW,
            entity_id=workflow_id,
            actor_type="user" if actor_id else "system",
            actor_id=actor_id,
            actor_ip=actor_ip,
            description=f"Workflow gestartet für Thema: {topic}",
            metadata={"topic": topic},
        )

    def log_workflow_complete(
        self,
        workflow_id: str,
        success: bool,
        error_message: Optional[str] = None,
    ) -> AuditEvent:
        """Log workflow completion event."""
        return self.log(
            action=self.ACTION_UPDATE,
            entity_type=self.ENTITY_WORKFLOW,
            entity_id=workflow_id,
            description="Workflow abgeschlossen" if success else "Workflow fehlgeschlagen",
            success=success,
            error_message=error_message,
            workflow_id=workflow_id,
        )

    def log_data_access(
        self,
        entity_type: str,
        entity_id: str,
        workflow_id: str,
        actor_type: str = "agent",
        actor_id: Optional[str] = None,
    ) -> AuditEvent:
        """Log data access event for GDPR compliance."""
        return self.log(
            action=self.ACTION_ACCESS,
            entity_type=entity_type,
            entity_id=entity_id,
            actor_type=actor_type,
            actor_id=actor_id,
            workflow_id=workflow_id,
            description=f"Datenzugriff auf {entity_type}",
        )

    def log_pdf_generation(
        self,
        workflow_id: str,
        pdf_path: str,
        actor_id: Optional[str] = None,
    ) -> AuditEvent:
        """Log PDF generation event."""
        return self.log(
            action=self.ACTION_CREATE,
            entity_type=self.ENTITY_PDF,
            entity_id=pdf_path,
            workflow_id=workflow_id,
            actor_type="user" if actor_id else "system",
            actor_id=actor_id,
            description="PDF-Bericht erstellt",
        )

    def log_pdf_download(
        self,
        workflow_id: str,
        pdf_path: str,
        actor_id: Optional[str] = None,
        actor_ip: Optional[str] = None,
    ) -> AuditEvent:
        """Log PDF download event."""
        return self.log(
            action=self.ACTION_EXPORT,
            entity_type=self.ENTITY_PDF,
            entity_id=pdf_path,
            workflow_id=workflow_id,
            actor_type="user",
            actor_id=actor_id,
            actor_ip=actor_ip,
            description="PDF-Bericht heruntergeladen",
        )

    def log_data_deletion(
        self,
        entity_type: str,
        entity_id: str,
        reason: str,
        actor_id: Optional[str] = None,
    ) -> AuditEvent:
        """Log data deletion event for GDPR compliance."""
        return self.log(
            action=self.ACTION_DELETE,
            entity_type=entity_type,
            entity_id=entity_id,
            actor_type="user" if actor_id else "system",
            actor_id=actor_id,
            description=f"Daten gelöscht: {reason}",
            metadata={"deletion_reason": reason},
        )

    def log_external_api_call(
        self,
        api_name: str,
        endpoint: str,
        workflow_id: str,
        data_sent_hash: Optional[str] = None,
    ) -> AuditEvent:
        """Log external API calls for data flow tracking."""
        return self.log(
            action=self.ACTION_ACCESS,
            entity_type="external_api",
            entity_id=api_name,
            workflow_id=workflow_id,
            description=f"API-Aufruf an {api_name}: {endpoint}",
            metadata={
                "endpoint": endpoint,
                "data_hash": data_sent_hash,
            },
        )

    def get_workflow_audit_trail(
        self,
        workflow_id: str,
    ) -> List[Dict[str, Any]]:
        """Get all audit events for a workflow."""
        events = [
            e.to_dict()
            for e in self._events
            if e.workflow_id == workflow_id
        ]
        return sorted(events, key=lambda x: x["timestamp"])

    def get_events_for_entity(
        self,
        entity_type: str,
        entity_id: str,
    ) -> List[Dict[str, Any]]:
        """Get all audit events for a specific entity."""
        events = [
            e.to_dict()
            for e in self._events
            if e.entity_type == entity_type and e.entity_id == entity_id
        ]
        return sorted(events, key=lambda x: x["timestamp"])

    def get_recent_events(
        self,
        hours: int = 24,
        action: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Get recent audit events."""
        cutoff = datetime.utcnow() - timedelta(hours=hours)
        events = [
            e.to_dict()
            for e in self._events
            if e.timestamp > cutoff
            and (action is None or e.action == action)
        ]
        return sorted(events, key=lambda x: x["timestamp"], reverse=True)

    def export_audit_log(
        self,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> List[Dict[str, Any]]:
        """Export audit log for compliance reporting."""
        events = self._events

        if start_date:
            events = [e for e in events if e.timestamp >= start_date]
        if end_date:
            events = [e for e in events if e.timestamp <= end_date]

        return [e.to_dict() for e in events]

    def generate_compliance_report(
        self,
        start_date: datetime,
        end_date: datetime,
    ) -> Dict[str, Any]:
        """Generate a GDPR compliance report."""
        events = self.export_audit_log(start_date, end_date)

        # Aggregate statistics
        actions_count = {}
        entities_accessed = set()
        external_api_calls = []
        data_deletions = []

        for event in events:
            # Count actions
            action = event["action"]
            actions_count[action] = actions_count.get(action, 0) + 1

            # Track accessed entities
            if event["action"] == self.ACTION_ACCESS:
                entities_accessed.add((event["entity_type"], event["entity_id"]))

            # Track external API calls
            if event["entity_type"] == "external_api":
                external_api_calls.append(event)

            # Track deletions
            if event["action"] == self.ACTION_DELETE:
                data_deletions.append(event)

        return {
            "report_period": {
                "start": start_date.isoformat(),
                "end": end_date.isoformat(),
            },
            "total_events": len(events),
            "actions_summary": actions_count,
            "unique_entities_accessed": len(entities_accessed),
            "external_api_calls": len(external_api_calls),
            "data_deletions": len(data_deletions),
            "gdpr_relevant_events": [
                e for e in events
                if e["action"] in [self.ACTION_ACCESS, self.ACTION_DELETE, self.ACTION_EXPORT]
            ],
        }
