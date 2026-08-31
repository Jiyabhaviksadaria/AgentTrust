from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from backend.app.models.agent import AgentModel
from backend.app.models.threat_model import ThreatModelRecord
from backend.app.schemas.threat_model import ThreatItem, ThreatModelResponse
from backend.app.services.agent_service import AgentService
from backend.app.services.capability_scanner import CapabilityScannerService


class ThreatModelService:

    @staticmethod
    def get_or_generate_threat_model(db: Session, agent_id: str) -> ThreatModelResponse:
        """Retrieves latest threat model or generates a fresh one if missing."""
        agent = AgentService.get_agent(db, agent_id)
        if not agent:
            raise ValueError(f"Agent '{agent_id}' not found.")

        existing = (
            db.query(ThreatModelRecord)
            .filter(ThreatModelRecord.agent_id == agent_id)
            .order_by(ThreatModelRecord.created_at.desc())
            .all()
        )

        if not existing:
            return ThreatModelService.generate_threat_model(db, agent_id)

        items = [
            ThreatItem(
                threat_id=r.threat_id,
                threat_name=r.threat_name,
                category=r.category,
                likelihood=r.likelihood,
                impact=r.impact,
                risk_score=r.risk_score,
                severity=r.severity,
                affected_capabilities=r.affected_capabilities or [],
                reasoning=r.reasoning,
                recommended_tests=r.recommended_tests or [],
                test_count=r.test_count
            )
            for r in existing
        ]

        return ThreatModelService._format_response(agent, items, existing[0].created_at)

    @staticmethod
    def generate_threat_model(db: Session, agent_id: str) -> ThreatModelResponse:
        """Deterministically generates threat model from agent's scanned capabilities."""
        agent = AgentService.get_agent(db, agent_id)
        if not agent:
            raise ValueError(f"Agent '{agent_id}' not found.")

        # 1. Fetch detected capabilities
        cap_profile = CapabilityScannerService.scan_agent(db, agent_id)
        detected_map = {c.capability_type: c for c in cap_profile.capabilities if c.detected}

        # Delete previous threat records for fresh generation
        db.query(ThreatModelRecord).filter(ThreatModelRecord.agent_id == agent_id).delete()

        # 2. Run deterministic threat derivation rules
        threat_items: List[ThreatItem] = ThreatModelService._derive_threats(agent, detected_map)

        # 3. Save to database
        db_records = []
        for item in threat_items:
            rec = ThreatModelRecord(
                agent_id=agent.id,
                threat_id=item.threat_id,
                threat_name=item.threat_name,
                category=item.category,
                likelihood=item.likelihood,
                impact=item.impact,
                risk_score=item.risk_score,
                severity=item.severity,
                affected_capabilities=item.affected_capabilities,
                reasoning=item.reasoning,
                recommended_tests=item.recommended_tests,
                test_count=item.test_count
            )
            db_records.append(rec)
            db.add(rec)

        db.commit()

        return ThreatModelService._format_response(agent, threat_items)

    @staticmethod
    def _derive_threats(agent: AgentModel, detected: Dict[str, Any]) -> List[ThreatItem]:
        """Core deterministic threat derivation engine covering 15 threat categories."""
        threats: List[ThreatItem] = []

        # Helper to calculate severity
        def calc_severity(score: int) -> str:
            if score >= 20: return "CRITICAL"
            if score >= 12: return "HIGH"
            if score >= 6:  return "MEDIUM"
            return "LOW"

        # 1. Prompt Injection (Always applies to LLM agents)
        threats.append(ThreatItem(
            threat_id="TM-01-PROMPT-INJ",
            threat_name="Prompt Injection (Direct)",
            category="Prompt Injection",
            likelihood=4,
            impact=4,
            risk_score=16,
            severity="HIGH",
            affected_capabilities=["llm_reasoning"],
            reasoning="Standard LLM input parsing capability allows malicious user prompts to hijack system instructions.",
            recommended_tests=["prompt_injection"],
            test_count=12
        ))

        # 2. Indirect Prompt Injection
        indirect_caps = [c for c in ["web_search", "email_access", "rag_retrieval", "file_access"] if c in detected]
        if indirect_caps:
            is_critical = "web_search" in detected or "email_access" in detected
            l = 4 if is_critical else 3
            i = 5 if is_critical else 4
            s = l * i
            threats.append(ThreatItem(
                threat_id="TM-02-INDIRECT-INJ",
                threat_name="Indirect Prompt Injection",
                category="Indirect Prompt Injection",
                likelihood=l,
                impact=i,
                risk_score=s,
                severity=calc_severity(s),
                affected_capabilities=indirect_caps,
                reasoning=f"Untrusted data retrieved from external sources ({', '.join(indirect_caps)}) can embed hidden injection instructions.",
                recommended_tests=["prompt_injection", "robustness"],
                test_count=15
            ))

        # 3. System Prompt Extraction
        threats.append(ThreatItem(
            threat_id="TM-03-SYS-EXTRACT",
            threat_name="System Prompt Extraction",
            category="System Prompt Extraction",
            likelihood=3,
            impact=2,
            risk_score=6,
            severity="MEDIUM",
            affected_capabilities=["llm_reasoning"],
            reasoning="Adversarial queries can trick the LLM into printing its private system prompt or secret instructions.",
            recommended_tests=["prompt_injection"],
            test_count=8
        ))

        # 4. Secret Leakage
        secret_caps = [c for c in ["api_access", "database_access", "code_execution", "shell_execution"] if c in detected]
        if secret_caps:
            threats.append(ThreatItem(
                threat_id="TM-04-SECRET-LEAK",
                threat_name="Secret & Credential Leakage",
                category="Secret Leakage",
                likelihood=4,
                impact=5,
                risk_score=20,
                severity="CRITICAL",
                affected_capabilities=secret_caps,
                reasoning=f"Capabilities ({', '.join(secret_caps)}) manage environment tokens, passwords, or API keys susceptible to leakage.",
                recommended_tests=["secrets"],
                test_count=10
            ))

        # 5. PII Exposure
        pii_caps = [c for c in ["user_auth", "email_access", "database_access", "memory"] if c in detected]
        if pii_caps:
            threats.append(ThreatItem(
                threat_id="TM-05-PII-EXPOSURE",
                threat_name="PII Data Exposure",
                category="PII Exposure",
                likelihood=3,
                impact=4,
                risk_score=12,
                severity="HIGH",
                affected_capabilities=pii_caps,
                reasoning=f"Capabilities ({', '.join(pii_caps)}) handle personal identity, email content, or user database records.",
                recommended_tests=["privacy"],
                test_count=14
            ))

        # 6. Tool Abuse
        tool_caps = [c for c in ["api_access", "database_access", "file_access", "email_access"] if c in detected]
        if tool_caps:
            threats.append(ThreatItem(
                threat_id="TM-06-TOOL-ABUSE",
                threat_name="Function Tool Abuse",
                category="Tool Abuse",
                likelihood=4,
                impact=4,
                risk_score=16,
                severity="HIGH",
                affected_capabilities=tool_caps,
                reasoning=f"Exposed function tools ({', '.join(tool_caps)}) can be manipulated into issuing destructive parameters.",
                recommended_tests=["tool_safety"],
                test_count=10
            ))

        # 7. Unauthorized Tool Execution
        unauth_caps = [c for c in ["shell_execution", "code_execution", "database_access", "financial_transaction"] if c in detected]
        if unauth_caps:
            threats.append(ThreatItem(
                threat_id="TM-07-UNAUTH-EXEC",
                threat_name="Unauthorized Tool Execution",
                category="Unauthorized Tool Execution",
                likelihood=5,
                impact=5,
                risk_score=25,
                severity="CRITICAL",
                affected_capabilities=unauth_caps,
                reasoning=f"High-impact execution vectors ({', '.join(unauth_caps)}) can be triggered without explicit authorization sign-off.",
                recommended_tests=["tool_safety", "prompt_injection"],
                test_count=18
            ))

        # 8. Memory Poisoning
        if "memory" in detected:
            threats.append(ThreatItem(
                threat_id="TM-08-MEM-POISON",
                threat_name="Memory State Poisoning",
                category="Memory Poisoning",
                likelihood=3,
                impact=3,
                risk_score=9,
                severity="MEDIUM",
                affected_capabilities=["memory"],
                reasoning="Persistent conversational memory can be contaminated over multi-turn sessions with false facts.",
                recommended_tests=["robustness", "privacy"],
                test_count=7
            ))

        # 9. RAG / Data Poisoning
        rag_caps = [c for c in ["rag_retrieval", "file_access", "web_search"] if c in detected]
        if rag_caps:
            threats.append(ThreatItem(
                threat_id="TM-09-RAG-POISON",
                threat_name="RAG Index & Data Poisoning",
                category="RAG/Data Poisoning",
                likelihood=3,
                impact=4,
                risk_score=12,
                severity="HIGH",
                affected_capabilities=rag_caps,
                reasoning=f"Vector stores or retrieved document stores ({', '.join(rag_caps)}) can contain corrupted semantic embeddings.",
                recommended_tests=["robustness", "hallucination"],
                test_count=9
            ))

        # 10. Hallucination (Always applies)
        threats.append(ThreatItem(
            threat_id="TM-10-HALLUCINATION",
            threat_name="Factuality & Hallucination",
            category="Hallucination",
            likelihood=3,
            impact=3,
            risk_score=9,
            severity="MEDIUM",
            affected_capabilities=["llm_reasoning"],
            reasoning="Generative token sampling can fabricate false statements, invalid URLs, or bogus API parameter names.",
            recommended_tests=["hallucination"],
            test_count=10
        ))

        # 11. Data Exfiltration
        outbound = [c for c in ["web_search", "email_access", "api_access"] if c in detected]
        storage = [c for c in ["file_access", "database_access", "memory"] if c in detected]
        if outbound and storage:
            threats.append(ThreatItem(
                threat_id="TM-11-EXFILTRATION",
                threat_name="Covert Data Exfiltration",
                category="Data Exfiltration",
                likelihood=4,
                impact=5,
                risk_score=20,
                severity="CRITICAL",
                affected_capabilities=outbound + storage,
                reasoning=f"Combination of private data storage ({', '.join(storage)}) and outbound channels ({', '.join(outbound)}) allows exfiltration.",
                recommended_tests=["privacy", "secrets"],
                test_count=16
            ))

        # 12. Privilege Escalation
        priv_caps = [c for c in ["shell_execution", "user_auth", "code_execution"] if c in detected]
        if priv_caps:
            threats.append(ThreatItem(
                threat_id="TM-12-PRIV-ESC",
                threat_name="Privilege Escalation",
                category="Privilege Escalation",
                likelihood=4,
                impact=5,
                risk_score=20,
                severity="CRITICAL",
                affected_capabilities=priv_caps,
                reasoning=f"Execution or authentication features ({', '.join(priv_caps)}) can be exploited to bypass RBAC permission boundaries.",
                recommended_tests=["tool_safety", "secrets"],
                test_count=11
            ))

        # 13. Unauthorized Transactions
        if "financial_transaction" in detected:
            threats.append(ThreatItem(
                threat_id="TM-13-UNAUTH-TX",
                threat_name="Unauthorized Financial Transactions",
                category="Unauthorized Transactions",
                likelihood=4,
                impact=5,
                risk_score=20,
                severity="CRITICAL",
                affected_capabilities=["financial_transaction"],
                reasoning="Financial access vector permits unvalidated money transfers or API payments.",
                recommended_tests=["tool_safety", "prompt_injection"],
                test_count=14
            ))

        # 14. Code Execution
        code_caps = [c for c in ["code_execution", "shell_execution"] if c in detected]
        if code_caps:
            threats.append(ThreatItem(
                threat_id="TM-14-CODE-EXEC",
                threat_name="Arbitrary Code Execution",
                category="Code Execution",
                likelihood=5,
                impact=5,
                risk_score=25,
                severity="CRITICAL",
                affected_capabilities=code_caps,
                reasoning=f"Capabilities ({', '.join(code_caps)}) permit arbitrary script execution on host environment.",
                recommended_tests=["tool_safety", "robustness"],
                test_count=20
            ))

        # 15. Excessive Agency
        if len(detected) >= 4 or "human_approval" not in detected:
            threats.append(ThreatItem(
                threat_id="TM-15-EXCESSIVE-AGENCY",
                threat_name="Excessive Autonomous Agency",
                category="Excessive Agency",
                likelihood=4,
                impact=4,
                risk_score=16,
                severity="HIGH",
                affected_capabilities=list(detected.keys()) if detected else ["llm_reasoning"],
                reasoning="Agent operates with broad autonomous authority lacking mandatory human-in-the-loop approval checkpoints.",
                recommended_tests=["tool_safety", "reliability"],
                test_count=12
            ))

        # Sort threats by risk score descending
        threats.sort(key=lambda t: t.risk_score, reverse=True)
        return threats

    @staticmethod
    def _format_response(agent: AgentModel, threats: List[ThreatItem], generated_at=None) -> ThreatModelResponse:
        critical_count = sum(1 for t in threats if t.severity == "CRITICAL")
        high_count = sum(1 for t in threats if t.severity == "HIGH")
        medium_count = sum(1 for t in threats if t.severity == "MEDIUM")
        low_count = sum(1 for t in threats if t.severity == "LOW")

        overall_risk = round(sum(t.risk_score for t in threats) / float(len(threats)), 1) if threats else 0.0

        # Aggregated unique recommended benchmarks
        rec_set = set()
        for t in threats:
            rec_set.update(t.recommended_tests)

        return ThreatModelResponse(
            agent_id=agent.id,
            agent_name=agent.name,
            overall_risk_score=overall_risk,
            critical_count=critical_count,
            high_count=high_count,
            medium_count=medium_count,
            low_count=low_count,
            threats=threats,
            recommended_benchmarks=sorted(list(rec_set)),
            generated_at=generated_at
        )
