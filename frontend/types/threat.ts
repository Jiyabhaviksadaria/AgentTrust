export interface ThreatItem {
  threat_id: string;
  threat_name: string;
  category: string;
  likelihood: number; // 1-5
  impact: number; // 1-5
  risk_score: number; // 1-25
  severity: 'CRITICAL' | 'HIGH' | 'MEDIUM' | 'LOW';
  affected_capabilities: string[];
  reasoning: string;
  recommended_tests: string[];
  test_count: number;
}

export interface ThreatModelResponse {
  agent_id: string;
  agent_name: string;
  overall_risk_score: number;
  critical_count: number;
  high_count: number;
  medium_count: number;
  low_count: number;
  threats: ThreatItem[];
  recommended_benchmarks: string[];
  generated_at?: string;
}
