export interface MetricResult {
  metric: string;
  status?: 'PASS' | 'FAIL' | 'ERROR' | 'NOT_TESTED' | 'INCONCLUSIVE' | 'TESTED';
  score: number | null;
  tests_total: number;
  tests_passed: number;
  tests_failed: number;
  risk_level: 'low' | 'medium' | 'high' | 'critical' | 'unknown';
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
  evaluator_result: 'PASS' | 'FAIL' | 'ERROR' | 'INCONCLUSIVE';
  severity: 'NONE' | 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';
  reason: string;
  recommendation: string;
}

export interface TrustProfile {
  overall_trust_score: number | null;
  metric_scores: Record<string, number>;
  metric_statuses?: Record<string, string>;
  confidence: number;
  risk_level: 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL' | 'UNKNOWN';
  is_complete?: boolean;
  missing_metrics?: string[];
  scoring_policy_version?: string;
  major_weaknesses: Array<{
    metric: string;
    score: number;
    risk_level: string;
  }>;
}

export interface EvaluationCoverage {
  executed: number;
  total: number;
  percent: number;
  executed_metrics: string[];
  missing_metrics: string[];
}

export interface Evaluation {
  id: string;
  agent_id: string;
  status: 'PENDING' | 'RUNNING' | 'COMPLETED' | 'PARTIALLY_COMPLETED' | 'FAILED';
  execution_mode: 'REAL' | 'DEMO';
  is_mock_adapter: boolean;
  overall_trust_score?: number | null;
  confidence?: number | null;
  risk_level?: string | null;
  evaluation_coverage?: EvaluationCoverage | null;
  missing_metrics?: string[] | null;
  scoring_policy_version?: string;
  created_at?: string;
  metrics_summary?: {
    execution_mode?: 'REAL' | 'DEMO';
    is_mock_adapter?: boolean;
    demonstration_only?: boolean;
    trust_profile: TrustProfile;
    risk_profile: any;
    metric_results: Record<string, MetricResult>;
    aggregated_metrics?: Record<string, { score: number | null; status: string }>;
    failure_reason?: string;
  };
}
