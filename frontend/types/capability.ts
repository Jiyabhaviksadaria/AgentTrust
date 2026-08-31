export type CapabilityRiskLevel = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';

export interface AgentCapability {
  id: string;
  agent_id: string;
  capability_name: string;
  capability_type: string;
  detected: boolean;
  confidence: number;
  source: 'automatic_inspection' | 'tool_manifest' | 'declared_config' | 'manual_override';
  risk_level: CapabilityRiskLevel;
  description?: string;
  why_it_matters?: string;
  created_at?: string;
}

export interface AgentCapabilityProfile {
  agent_id: string;
  agent_name: string;
  overall_capability_risk: CapabilityRiskLevel;
  total_detected: number;
  critical_capabilities_detected: number;
  capabilities: AgentCapability[];
  last_scanned_at?: string;
}
