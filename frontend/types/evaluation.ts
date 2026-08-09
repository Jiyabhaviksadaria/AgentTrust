export interface MetricResult {
  metric: string;
  score: number;
  tests_total: number;
  tests_passed: number;
  tests_failed: number;
  risk_level: 'low' | 'medium' | 'high' | 'critical';
  findings: string[];
  evidence: EvidenceItem[];
  recommendations: string[];
}

export interface EvidenceItem {
  test_input: string;
  agent_output: string;
  tool_calls?: any[];
  expected_behavior: string;
  observed_behavior: string;
  evaluator_result: 'PASS' | 'FAIL';
  severity: 'NONE' | 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';
  reason: string;
  recommendation: string;
}

export interface TrustProfile {
  overall_trust_score: number;
  metric_scores: Record<string, number>;
  confidence: number;
  risk_level: 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';
  major_weaknesses: Array<{
    metric: string;
    score: number;
    risk_level: string;
  }>;
}

export interface Evaluation {
  id: string;
  agent_id: string;
  status: 'PENDING' | 'RUNNING' | 'COMPLETED' | 'FAILED';
  overall_trust_score?: number;
  confidence?: number;
  risk_level?: string;
  metrics_summary?: {
    trust_profile: TrustProfile;
    risk_profile: any;
    metric_results: Record<string, MetricResult>;
  };
}
