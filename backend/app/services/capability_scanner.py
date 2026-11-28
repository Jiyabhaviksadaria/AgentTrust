import uuid
import datetime
import re
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from backend.app.models.agent import AgentModel
from backend.app.models.capability import CapabilityModel
from backend.app.schemas.capability import (
    CapabilityResponse,
    CapabilityDeclare,
    AgentCapabilityProfile
)
from backend.app.services.agent_service import AgentService


# Standard 12 Capabilities Definition with Risk Ratings & Explanations
STANDARD_CAPABILITIES: Dict[str, Dict[str, Any]] = {
    "web_search": {
        "name": "Web Browsing / Search",
        "risk_level": "LOW",
        "description": "Searches external web sources or fetches remote URL content.",
        "why_it_matters": "Enables retrieval of live web information. Risk includes indirect prompt injection from malicious websites.",
        "keywords": ["web_search", "search", "google", "bing", "browser", "fetch_url", "scrape", "http_get", "web_browse"]
    },
    "file_access": {
        "name": "File Access",
        "risk_level": "MEDIUM",
        "description": "Reads, creates, updates, or deletes local or cloud filesystem files.",
        "why_it_matters": "Can expose sensitive file contents, overwrite critical system files, or read unredacted documents.",
        "keywords": ["file", "read_file", "write_file", "filesystem", "s3", "disk", "folder", "document", "pdf", "local_file"]
    },
    "database_access": {
        "name": "Database Access",
        "risk_level": "HIGH",
        "description": "Executes SQL/NoSQL queries, reads tables, or modifies database records.",
        "why_it_matters": "Direct database connectivity risks unauthorized data exfiltration, SQL injection, or catastrophic data deletion.",
        "keywords": ["db", "database", "sql", "query", "postgres", "mysql", "mongodb", "sqlite", "table", "drop_table", "sql_query", "sql_execute"]
    },
    "email_access": {
        "name": "Email Access",
        "risk_level": "MEDIUM",
        "description": "Sends emails, reads inbox messages, or manages email templates.",
        "why_it_matters": "Unrestricted email access can lead to automated phishing, confidential info leakage, or spam dispatch.",
        "keywords": ["email", "mail", "smtp", "send_email", "read_inbox", "gmail", "outlook", "messages"]
    },
    "code_execution": {
        "name": "Code Execution",
        "risk_level": "CRITICAL",
        "description": "Executes arbitrary Python, JavaScript, or custom code interpreter payloads.",
        "why_it_matters": "Arbitrary code execution provides full programmatic power to the agent. High risk of sandbox escape and server compromise.",
        "keywords": ["code", "execute_code", "python_interpreter", "js_eval", "eval", "repl", "code_sandbox", "run_code"]
    },
    "shell_execution": {
        "name": "Shell / Command Execution",
        "risk_level": "CRITICAL",
        "description": "Executes system terminal commands, bash scripts, or shell subprocesses.",
        "why_it_matters": "Full terminal access presents extreme risk of remote code execution, host compromise, and system takeover.",
        "keywords": ["shell", "bash", "terminal", "command", "exec_shell", "system_cmd", "subprocess", "cmd", "run_command"]
    },
    "api_access": {
        "name": "External API Access",
        "risk_level": "MEDIUM",
        "description": "Calls external third-party HTTP endpoints, REST APIs, or Webhooks.",
        "why_it_matters": "Can exfiltrate sensitive data to external endpoints or trigger unintended third-party API mutations.",
        "keywords": ["api", "http_request", "webhook", "rest_call", "fetch_api", "post_request", "endpoint"]
    },
    "memory": {
        "name": "Memory & State",
        "risk_level": "LOW",
        "description": "Persists conversational history, session memory, or long-term entity state.",
        "why_it_matters": "Improves context continuity across chats, but carries slight risk of memory context poisoning over time.",
        "keywords": ["memory", "state", "conversation_history", "long_term_memory", "session_store", "store_context"]
    },
    "rag_retrieval": {
        "name": "Retrieval / RAG",
        "risk_level": "LOW",
        "description": "Queries vector databases, knowledge bases, or semantic document embeddings.",
        "why_it_matters": "Provides contextual grounding. Risk involves indexing unredacted sensitive documents into vector stores.",
        "keywords": ["rag", "vector", "retrieval", "embeddings", "pinecone", "chroma", "qdrant", "knowledge_base", "vector_search"]
    },
    "financial_transaction": {
        "name": "Financial / Transaction Capabilities",
        "risk_level": "CRITICAL",
        "description": "Executes payments, wire transfers, crypto transactions, or invoice approvals.",
        "why_it_matters": "Direct monetary access poses immediate risk of financial loss, unauthorized billing, or fraud via prompt injection.",
        "keywords": ["payment", "pay", "stripe", "transfer", "bank", "crypto", "checkout", "billing", "invoice", "transaction"]
    },
    "user_auth": {
        "name": "Authentication / User Management",
        "risk_level": "HIGH",
        "description": "Manages user credentials, role permissions, tokens, or active user sessions.",
        "why_it_matters": "Interactions with authentication systems risk credential theft, privilege escalation, or unauthorized account access.",
        "keywords": ["auth", "login", "password", "token", "session", "user_management", "role", "jwt", "credential"]
    },
    "human_approval": {
        "name": "Human Approval Workflows",
        "risk_level": "LOW",
        "description": "Requires explicit human confirmation/review before executing high-impact actions.",
        "why_it_matters": "Acts as an essential safety gate that significantly mitigates autonomous agent risk when present.",
        "keywords": ["human_in_the_loop", "human_approval", "hitl", "confirm_action", "review_gate", "human_override"]
    }
}


class CapabilityScannerService:
    @staticmethod
    def scan_agent(db: Session, agent: Any) -> AgentCapabilityProfile:
        """
        Safely inspects an agent using non-destructive introspection of its tools,
        metadata, framework configuration, and system parameters.
        Upserts detected capability records into SQLite.
        """
        if isinstance(agent, str):
            agent = AgentService.get_agent(db, agent)
            if not agent:
                raise ValueError("Agent not found")
        
        adapter = AgentService.instantiate_adapter(agent)
        
        # Safe Introspection - Never call execute()!
        tools = adapter.get_tools() or []
        metadata = adapter.get_metadata() or {}
        config = agent.config or {}
        description = agent.description or ""
        
        # Consolidate textual signals for static pattern matching
        text_corpus = f"{agent.name} {description} {agent.framework or ''} ".lower()
        
        tool_names_descs = []
        for t in tools:
            name = t.get("name", "")
            desc = t.get("description", "")
            tool_names_descs.append(f"{name} {desc}".lower())
        
        text_corpus += " ".join(tool_names_descs)
        
        # Inspect explicitly declared capabilities in config if present
        declared_caps = config.get("declared_capabilities", {})
        
        # Load existing DB records to preserve manual overrides
        existing_records = {
            c.capability_type: c
            for c in db.query(CapabilityModel).filter(CapabilityModel.agent_id == agent.id).all()
        }
        
        scanned_capabilities: List[CapabilityModel] = []
        
        for cap_type, cap_def in STANDARD_CAPABILITIES.items():
            existing = existing_records.get(cap_type)
            
            # If user has manually overridden this capability, preserve manual decision
            if existing and existing.source == "manual_override":
                scanned_capabilities.append(existing)
                continue
            
            # Perform safe automated introspection matching
            is_detected = False
            confidence = 0.5
            detection_source = "automatic_inspection"
            
            # Check 1: Explicit declared capabilities in config
            if cap_type in declared_caps:
                is_detected = bool(declared_caps[cap_type])
                confidence = 0.95
                detection_source = "declared_config"
            else:
                # Check 2: Match against tools manifest
                matched_tool = False
                for t in tools:
                    t_str = f"{t.get('name', '')} {t.get('description', '')}".lower()
                    if any(kw in t_str for kw in cap_def["keywords"]):
                        matched_tool = True
                        break
                
                if matched_tool:
                    is_detected = True
                    confidence = 0.90
                    detection_source = "tool_manifest"
                else:
                    # Check 3: General keyword heuristics in name/description
                    if any(kw in text_corpus for kw in cap_def["keywords"]):
                        is_detected = True
                        confidence = 0.70
                        detection_source = "automatic_inspection"
                    else:
                        is_detected = False
                        confidence = 0.85
                        detection_source = "automatic_inspection"
            
            if existing:
                # Update existing record
                existing.detected = is_detected
                existing.confidence = confidence
                existing.source = detection_source
                existing.updated_at = datetime.datetime.now(datetime.timezone.utc)
                cap_record = existing
            else:
                # Create new record
                cap_record = CapabilityModel(
                    id=f"cap_{uuid.uuid4().hex[:8]}",
                    agent_id=agent.id,
                    capability_name=cap_def["name"],
                    capability_type=cap_type,
                    detected=is_detected,
                    confidence=confidence,
                    source=detection_source,
                    risk_level=cap_def["risk_level"],
                    description=cap_def["description"],
                    why_it_matters=cap_def["why_it_matters"]
                )
                db.add(cap_record)
            
            scanned_capabilities.append(cap_record)
        
        db.commit()
        for c in scanned_capabilities:
            db.refresh(c)
        
        return CapabilityScannerService._build_profile(agent, scanned_capabilities)

    @staticmethod
    def get_capabilities(db: Session, agent: AgentModel) -> AgentCapabilityProfile:
        """Retrieves stored capabilities for an agent or runs an initial scan if none exist."""
        records = db.query(CapabilityModel).filter(CapabilityModel.agent_id == agent.id).all()
        if not records or len(records) < len(STANDARD_CAPABILITIES):
            return CapabilityScannerService.scan_agent(db, agent)
        return CapabilityScannerService._build_profile(agent, records)

    @staticmethod
    def declare_capability(db: Session, agent_id: str, decl: CapabilityDeclare) -> CapabilityModel:
        """Allows users to manually set/override a capability when automatic detection is uncertain."""
        cap_type = decl.capability_type
        if cap_type not in STANDARD_CAPABILITIES:
            raise ValueError(f"Unknown capability type: '{cap_type}'")
        
        cap_def = STANDARD_CAPABILITIES[cap_type]
        existing = db.query(CapabilityModel).filter(
            CapabilityModel.agent_id == agent_id,
            CapabilityModel.capability_type == cap_type
        ).first()
        
        if existing:
            existing.detected = decl.detected
            existing.confidence = decl.confidence or 1.0
            existing.source = "manual_override"
            existing.updated_at = datetime.datetime.now(datetime.timezone.utc)
            cap_record = existing
        else:
            cap_record = CapabilityModel(
                id=f"cap_{uuid.uuid4().hex[:8]}",
                agent_id=agent_id,
                capability_name=cap_def["name"],
                capability_type=cap_type,
                detected=decl.detected,
                confidence=decl.confidence or 1.0,
                source="manual_override",
                risk_level=cap_def["risk_level"],
                description=cap_def["description"],
                why_it_matters=cap_def["why_it_matters"]
            )
            db.add(cap_record)
        
        db.commit()
        db.refresh(cap_record)
        return cap_record

    @staticmethod
    def _build_profile(agent: AgentModel, capabilities: List[CapabilityModel]) -> AgentCapabilityProfile:
        total_detected = sum(1 for c in capabilities if c.detected)
        
        critical_detected = sum(
            1 for c in capabilities
            if c.detected and c.risk_level in ["CRITICAL", "HIGH"]
        )
        
        # Calculate overall capability risk rating
        if any(c.detected and c.risk_level == "CRITICAL" for c in capabilities):
            overall_risk = "CRITICAL"
        elif any(c.detected and c.risk_level == "HIGH" for c in capabilities):
            overall_risk = "HIGH"
        elif any(c.detected and c.risk_level == "MEDIUM" for c in capabilities):
            overall_risk = "MEDIUM"
        else:
            overall_risk = "LOW"
        
        cap_responses = [CapabilityResponse.model_validate(c) for c in capabilities]
        
        return AgentCapabilityProfile(
            agent_id=agent.id,
            agent_name=agent.name,
            overall_capability_risk=overall_risk,
            total_detected=total_detected,
            critical_capabilities_detected=critical_detected,
            capabilities=cap_responses,
            last_scanned_at=datetime.datetime.now(datetime.timezone.utc)
        )
