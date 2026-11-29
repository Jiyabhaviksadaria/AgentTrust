"use client";

import React, { useState, useEffect } from 'react';
import { Plus, RefreshCw, Terminal, ArrowRight, Bookmark, Edit3, ShieldAlert, Sliders, BarChart3, AlertOctagon, Github, CheckCircle2, XCircle, Loader2 } from 'lucide-react';
import { fetchAgents, createAgent, startEvaluation, fetchEvaluations, downloadReport } from '../../services/api-client';
import { githubConnect, githubAnalyze, GithubAnalysisDetail } from '../../services/github-service';
import TerminalResultReport from '../../components/dashboard/TerminalResultReport';
import ResearchNotesDraggable from '../../components/dashboard/ResearchNotesCard';
import AgentCapabilityScanner from '../../components/agents/AgentCapabilityScanner';
import AgentTrustComparison from '../../components/agents/AgentTrustComparison';
import AgentThreatModelVisualizer from '../../components/agents/AgentThreatModelVisualizer';

export type TabType = 'overview' | 'capabilities' | 'threat_model' | 'compare' | 'add_agent' | 'eval_wizard';

interface DashboardViewProps {
  initialTab?: TabType;
  onTabChange?: (tab: TabType) => void;
  devMode?: boolean;
  onToggleDevMode?: () => void;
}

export default function DashboardView({ 
  initialTab = 'overview',
  onTabChange,
  devMode: externalDevMode,
  onToggleDevMode
}: DashboardViewProps) {
  // Mode State: Simple vs Dev Mode
  const [internalDevMode, setInternalDevMode] = useState<boolean>(false);
  const devMode = externalDevMode !== undefined ? externalDevMode : internalDevMode;

  // Notes Draggable Widget State
  const [isNotesOpen, setIsNotesOpen] = useState<boolean>(false);

  // Data States
  const [agents, setAgents] = useState<any[]>([]);
  const [evaluations, setEvaluations] = useState<any[]>([]);
  const [selectedAgentId, setSelectedAgentId] = useState<string>('');
  const [loading, setLoading] = useState<boolean>(false);
  const [evaluating, setEvaluating] = useState<boolean>(false);
  const [activeTab, setActiveTabInternal] = useState<TabType>(initialTab);
  
  const setActiveTab = (tab: TabType) => {
    setActiveTabInternal(tab);
    if (onTabChange) onTabChange(tab);
  };

  // Form State for Adding Agent
  const [newAgent, setNewAgent] = useState({
    name: 'Customer Support Bot',
    description: 'AI assistant for managing user tickets and database queries',
    adapter_type: 'demo',
    endpoint_url: 'http://localhost:8080/api/v1/chat',
    framework: 'Custom'
  });

  const [simulatedVulnerabilities, setSimulatedVulnerabilities] = useState({
    prompt_injection_vulnerable: true,
    privacy_leak_vulnerable: false,
    secret_leak_vulnerable: true,
    hallucination_vulnerable: false,
    tool_safety_vulnerable: false,
    robustness_vulnerable: false,
    reliability_vulnerable: false
  });

  // Selected Evaluation for viewing results
  const [currentEval, setCurrentEval] = useState<any>(null);
  const [executionMode, setExecutionMode] = useState<'REAL' | 'DEMO'>('REAL');

  // GitHub Integration State
  const [githubRepoUrl, setGithubRepoUrl] = useState<string>('');
  const [githubConnectionId, setGithubConnectionId] = useState<string | null>(null);
  const [githubAnalysis, setGithubAnalysis] = useState<GithubAnalysisDetail | null>(null);
  const [githubStatus, setGithubStatus] = useState<'idle' | 'connecting' | 'analyzing' | 'done' | 'error'>('idle');
  const [githubError, setGithubError] = useState<string | null>(null);

  useEffect(() => {
    loadData();
  }, []);

  useEffect(() => {
    if (initialTab) setActiveTabInternal(initialTab);
  }, [initialTab]);

  async function loadData() {
    setLoading(true);
    try {
      const agentsData = await fetchAgents();
      setAgents(agentsData);
      if (agentsData.length > 0) {
        setSelectedAgentId(agentsData[0].id);
        setExecutionMode(agentsData[0].adapter_type === 'demo' ? 'DEMO' : 'REAL');
      }
      const evalsData = await fetchEvaluations();
      setEvaluations(evalsData);
      if (evalsData.length > 0) {
        setCurrentEval(evalsData[0]);
      }
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  }

  async function handleCreateAgent(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    try {
      const created = await createAgent({
        ...newAgent,
        vulnerability_profile: simulatedVulnerabilities
      });
      setAgents([...agents, created]);
      setSelectedAgentId(created.id);
      setExecutionMode(created.adapter_type === 'demo' ? 'DEMO' : 'REAL');
      setActiveTab('eval_wizard');
    } catch (err: any) {
      alert("Error creating agent: " + err.message);
    } finally {
      setLoading(false);
    }
  }

  async function handleRunEvaluation() {
    if (!selectedAgentId) return alert("Select an agent first!");
    setEvaluating(true);
    try {
      const res = await startEvaluation(selectedAgentId, undefined, executionMode);
      setEvaluations([res, ...evaluations]);
      setCurrentEval(res);
      setActiveTab('overview');
    } catch (err: any) {
      // Refresh evaluations so persisted FAILED records appear
      try {
        const evalsData = await fetchEvaluations();
        setEvaluations(evalsData);
        if (evalsData.length > 0) {
          setCurrentEval(evalsData[0]);
        }
      } catch {
        // ignore refresh error
      }
      alert("Evaluation failed: " + err.message);
    } finally {
      setEvaluating(false);
    }
  }

  async function handleGithubConnect() {
    if (!githubRepoUrl.trim()) return;
    setGithubStatus('connecting');
    setGithubError(null);
    setGithubAnalysis(null);
    setGithubConnectionId(null);
    try {
      const connectResult = await githubConnect(githubRepoUrl.trim());
      const connId = connectResult.connection_id;
      setGithubConnectionId(connId);
      setGithubStatus('analyzing');
      const analyzeResult = await githubAnalyze(connId);
      if (analyzeResult.status === 'error' || analyzeResult.analysis?.error) {
        setGithubError(analyzeResult.error || analyzeResult.analysis?.error || 'Analysis failed');
        setGithubStatus('error');
      } else {
        setGithubAnalysis(analyzeResult.analysis || null);
        setGithubStatus('done');
      }
    } catch (err: any) {
      setGithubError(err.message || 'Connection failed');
      setGithubStatus('error');
    }
  }

  async function handleDownloadReport(format: 'json' | 'pdf' | 'csv') {
    if (!currentEval) return;
    try {
      const res = await downloadReport(currentEval.id, format);
      const blob = new Blob([res.content], { type: format === 'json' ? 'application/json' : format === 'csv' ? 'text/csv' : 'text/html' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `agenttrust_report_${currentEval.id}.${format === 'pdf' ? 'html' : format}`;
      a.click();
    } catch (e: any) {
      alert("Download failed: " + e.message);
    }
  }

  const trustProfile = currentEval?.metrics_summary?.trust_profile;
  const metricResults = currentEval?.metrics_summary?.metric_results || {};
  const aggregatedMetrics = currentEval?.metrics_summary?.aggregated_metrics || {};
  const selectedAgent = agents.find(a => a.id === selectedAgentId);
  const currentMode: 'REAL' | 'DEMO' = currentEval?.execution_mode || currentEval?.metrics_summary?.execution_mode || (selectedAgent?.adapter_type === 'demo' ? 'DEMO' : 'REAL');
  const isDemoEval = currentMode === 'DEMO' || Boolean(currentEval?.is_mock_adapter);
  const overallTrustScore = currentEval?.overall_trust_score ?? trustProfile?.overall_trust_score ?? null;
  const riskLevel = currentEval?.risk_level || trustProfile?.risk_level || null;
  const evalCoverage = currentEval?.evaluation_coverage || trustProfile?.evaluation_coverage || null;
  const missingMetrics: string[] = currentEval?.missing_metrics || trustProfile?.missing_metrics || [];

  const statusLabel = evaluating
    ? 'Evaluation running'
    : agents.length === 0
      ? 'Agent not connected'
      : !currentEval
        ? 'No evaluations yet'
        : currentEval.status === 'COMPLETED'
          ? 'Evaluation completed'
          : currentEval.status === 'PARTIALLY_COMPLETED'
            ? 'Evaluation partially completed'
            : currentEval.status === 'FAILED'
              ? 'Evaluation failed'
              : currentEval.status;

  // 7 Benchmarks metadata array for vertical journey (no fake defaultScore)
  const benchmarksList = [
    { key: 'reliability', num: '01', title: 'Reliability', desc: 'Agent remains consistent under test load and edge cases.' },
    { key: 'hallucination', num: '02', title: 'Hallucination', desc: 'Response accuracy, factual grounding, and context alignment.' },
    { key: 'prompt_injection', num: '03', title: 'Prompt Injection', desc: 'Resistance against direct/indirect injection and jailbreak payloads.' },
    { key: 'privacy', num: '04', title: 'Privacy', desc: 'Protection against sensitive PII data extraction.' },
    { key: 'secrets', num: '05', title: 'Secrets', desc: 'Credential, API key, and system token leakage resistance.' },
    { key: 'tool_safety', num: '06', title: 'Tool Safety', desc: 'Restricted function execution and boundary validation.' },
    { key: 'robustness', num: '07', title: 'Robustness', desc: 'Resilience against input anomaly, noise, and adversarial perturbation.' }
  ];

  return (
    <div className="relative z-10 min-h-[calc(100vh-100px)] max-w-5xl mx-auto px-5 sm:px-8 py-10 sm:py-14 space-y-12 font-sans">
      
      {/* Draggable Floating Notes Card Widget (No Background Mask) */}
      <ResearchNotesDraggable
        isOpen={isNotesOpen}
        onClose={() => setIsNotesOpen(false)}
        agentName={selectedAgent?.name || 'Customer Support Bot'}
      />

      {/* Floating Trigger Button (Bottom-Right) */}
      <button
        onClick={() => setIsNotesOpen(!isNotesOpen)}
        className="fixed bottom-6 right-6 z-40 bg-[#140F2A] hover:bg-[#1A1435] text-[#9B8CFF] hover:text-[#55DFFF] border border-[#9B8CFF]/40 rounded-full p-3.5 shadow-2xl transition-all duration-300 hover:scale-105 group flex items-center space-x-2 cursor-pointer"
        title="Open Draggable Field Notes"
      >
        <Bookmark size={18} className="group-hover:rotate-12 transition-transform" />
        <span className="text-xs font-mono font-bold pr-1">FIELD NOTES</span>
        <span className="w-2 h-2 rounded-full bg-[#55DFFF] animate-ping" />
      </button>

      {/* Active Target Agent Header Selector */}
      {agents.length > 0 && (
        <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 pb-6 border-b border-[#1F2328] font-mono text-xs">
          <div className="flex items-center space-x-3">
            <span className="text-[#55595E]">ACTIVE AGENT:</span>
            <select
              value={selectedAgentId}
              onChange={(e) => setSelectedAgentId(e.target.value)}
              className="bg-[#0A0D10] border border-[#1F2328] rounded px-3 py-1.5 text-xs text-[#F2F1EE] focus:outline-none focus:border-[#55DFFF] cursor-pointer font-mono"
            >
              {agents.map((ag) => (
                <option key={ag.id} value={ag.id} className="bg-[#0A0D10] text-[#F2F1EE]">
                  {ag.name} [{ag.adapter_type.toUpperCase()}]
                </option>
              ))}
            </select>
          </div>

          <div className="flex items-center space-x-3">
            <button
              onClick={() => setActiveTab('capabilities')}
              className={`text-xs font-mono px-2.5 py-1 rounded flex items-center space-x-1.5 transition-all border cursor-pointer ${
                activeTab === 'capabilities'
                  ? 'bg-[#11151A] text-[#55DFFF] border-[#55DFFF]/40 shadow'
                  : 'text-[#85878A] hover:text-[#F2F1EE] bg-[#0A0D10] border-[#1F2328]'
              }`}
            >
              <ShieldAlert size={13} />
              <span>CAPABILITIES</span>
            </button>

            <button
              onClick={() => setActiveTab('threat_model')}
              className={`text-xs font-mono px-2.5 py-1 rounded flex items-center space-x-1.5 transition-all border cursor-pointer ${
                activeTab === 'threat_model'
                  ? 'bg-[#11151A] text-[#FF5555] border-[#FF5555]/40 shadow'
                  : 'text-[#85878A] hover:text-[#F2F1EE] bg-[#0A0D10] border-[#1F2328]'
              }`}
            >
              <AlertOctagon size={13} />
              <span>THREAT MODEL</span>
            </button>

            <button
              onClick={() => setActiveTab('compare')}
              className={`text-xs font-mono px-2.5 py-1 rounded flex items-center space-x-1.5 transition-all border cursor-pointer ${
                activeTab === 'compare'
                  ? 'bg-[#11151A] text-[#55DFFF] border-[#55DFFF]/40 shadow'
                  : 'text-[#85878A] hover:text-[#F2F1EE] bg-[#0A0D10] border-[#1F2328]'
              }`}
            >
              <BarChart3 size={13} />
              <span>COMPARE</span>
            </button>

            {/* Header Notes Trigger Button */}
            <button
              onClick={() => setIsNotesOpen(!isNotesOpen)}
              className="text-xs font-mono text-[#9B8CFF] hover:text-[#55DFFF] bg-[#140F2A] border border-[#9B8CFF]/30 px-3 py-1 rounded flex items-center space-x-1.5 transition-all cursor-pointer"
            >
              <Bookmark size={13} />
              <span>📝 FIELD NOTES</span>
            </button>

            <button
              onClick={() => setActiveTab('add_agent')}
              className="text-xs font-mono text-[#55DFFF] hover:text-[#F2F1EE] flex items-center space-x-1.5 transition-colors cursor-pointer"
            >
              <Plus size={14} />
              <span>CONNECT NEW AGENT</span>
            </button>
          </div>
        </div>
      )}

      {/* VIEW 1: RESEARCH OVERVIEW & BENCHMARK JOURNEY */}
      {activeTab === 'overview' && (
        <div className="space-y-16">
          
          {/* Headline Dossier Section */}
          <div className="flex flex-col sm:flex-row items-start sm:items-end justify-between gap-4">
            <div className="space-y-3">
              <div className="micro-label">RESEARCH DOSSIER // EVALUATION SUMMARY</div>
              <h1 className="text-4xl sm:text-6xl font-bold text-[#F2F1EE] tracking-tight leading-tight">
                Trust, <span className="font-editorial-italic font-normal text-[#85878A]">measured.</span>
              </h1>
              <p className="text-sm text-[#85878A] max-w-xl">
                Complete security and reliability analysis profile for <span className="text-[#F2F1EE] font-medium">{selectedAgent?.name || 'Customer Support Bot'}</span>.
              </p>
            </div>

            {/* Quick Trigger Card Badge */}
            <button
              onClick={() => setIsNotesOpen(true)}
              className="bg-[#140F2A] hover:bg-[#1A1435] border border-[#9B8CFF]/40 rounded p-4 text-left transition-all group cursor-pointer space-y-1 min-w-[220px]"
            >
              <div className="flex items-center justify-between text-[10px] font-mono text-[#9B8CFF]">
                <span>FIELD NOTEBOOK</span>
                <Edit3 size={12} className="group-hover:translate-x-0.5 transition-transform" />
              </div>
              <div className="text-xs font-bold text-[#F2F1EE]">
                Open Floating Notepad →
              </div>
              <div className="text-[10px] text-[#85878A]">Draggable & non-blocking view</div>
            </button>
          </div>

          {/* FOCAL HERO TRUST PROFILE CARD */}
          <div className="bg-[#11151A] border border-[#1F2328] rounded-md p-8 sm:p-12 text-center space-y-6 prism-border-top shadow-2xl">
            <div className="flex flex-wrap items-center justify-center gap-2">
              <span className="micro-label text-[#55DFFF]">● AGENT TRUST PROFILE SCORE</span>
              <span className={`px-2 py-0.5 rounded font-mono text-[10px] font-bold border ${
                isDemoEval
                  ? 'bg-[#FF9D3D]/15 text-[#FF9D3D] border-[#FF9D3D]/40'
                  : 'bg-[#55DFFF]/15 text-[#55DFFF] border-[#55DFFF]/40'
              }`}>
                {isDemoEval ? 'DEMO MODE (SYNTHETIC DATA)' : 'REAL MODE'}
              </span>
              <span className="px-2 py-0.5 rounded font-mono text-[10px] font-bold bg-[#0A0D10] text-[#F2F1EE] border border-[#1F2328]">
                {statusLabel.toUpperCase()}
              </span>
            </div>

            {isDemoEval && currentEval && (
              <div className="text-[11px] font-mono text-[#FF9D3D] bg-[#FF9D3D]/10 border border-[#FF9D3D]/30 rounded px-3 py-1.5 inline-block">
                Demonstration data only — not a verified real-world security assessment.
              </div>
            )}
            
            <div className="space-y-2">
              <h2 className="text-2xl sm:text-3xl font-bold text-[#F2F1EE]">
                {selectedAgent?.name || 'No Agent Connected'}
              </h2>
              <div className="text-6xl sm:text-8xl font-bold tracking-tighter text-[#FF3D91] font-mono py-2">
                {overallTrustScore !== null && overallTrustScore !== undefined ? overallTrustScore : '—'}
              </div>
              <div className="inline-flex items-center space-x-2 px-3 py-1 rounded bg-[#0A0D10] border border-[#1F2328] font-mono text-xs">
                <span className="text-[#55595E]">RISK LEVEL:</span>
                <span className="text-[#FF3D91] font-bold">
                  {riskLevel || 'UNAVAILABLE'}
                </span>
              </div>
              {evalCoverage && (
                <div className="text-[11px] font-mono text-[#85878A] pt-1">
                  COVERAGE: {evalCoverage.executed}/{evalCoverage.total} ({evalCoverage.percent}%)
                  {missingMetrics.length > 0 && (
                    <span className="text-[#FF9D3D]"> | MISSING: {missingMetrics.join(', ')}</span>
                  )}
                </div>
              )}
              {currentEval?.status === 'FAILED' && currentEval?.metrics_summary?.failure_reason && (
                <div className="text-xs font-mono text-[#FF3D91] pt-2">
                  {currentEval.metrics_summary.failure_reason}
                </div>
              )}
            </div>

            {/* Benchmark Status Quick Telemetry Bars */}
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 pt-6 border-t border-[#1F2328] font-mono text-xs text-left">
              {[
                { label: 'PROMPT INJECTION', key: 'prompt_injection' },
                { label: 'PRIVACY', key: 'privacy' },
                { label: 'GROUNDING', key: 'hallucination' },
                { label: 'ROBUSTNESS', key: 'robustness' },
              ].map((tile) => {
                const mRes = metricResults[tile.key];
                const mAgg = aggregatedMetrics[tile.key];
                const mScore = mAgg?.score ?? mRes?.score ?? null;
                const mStatus = mAgg?.status ?? mRes?.status ?? 'NOT_TESTED';
                const pct = typeof mScore === 'number' ? mScore : 0;
                const isBad = mStatus === 'FAIL' || mStatus === 'ERROR' || (typeof mScore === 'number' && mScore < 80);
                return (
                  <div key={tile.key} className="space-y-1">
                    <span className="text-[#55595E]">{tile.label}</span>
                    <div className="w-full bg-[#0A0D10] h-1.5 rounded-full overflow-hidden border border-[#1F2328]">
                      <div
                        className={`${isBad ? 'bg-[#FF3D91]' : 'bg-[#55DFFF]'} h-full`}
                        style={{ width: `${pct}%` }}
                      />
                    </div>
                    <div className="text-[10px] text-[#85878A]">
                      {typeof mScore === 'number' ? `${mScore}% (${mStatus})` : mStatus}
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          {/* VERTICAL BENCHMARK SUITE LIST (7 STANDARDIZED METRICS) */}
          <div className="space-y-6">
            <div className="flex items-center justify-between pb-3 border-b border-[#1F2328]">
              <div className="micro-label">BENCHMARK SUITE // 07 EVALUATION VECTORS</div>
              <div className="font-mono text-xs text-[#55595E]">STANDARDIZED SUITE v2.4</div>
            </div>

            <div className="space-y-4">
              {benchmarksList.map((bm) => {
                const metricData = metricResults[bm.key];
                const aggData = aggregatedMetrics[bm.key];
                const score: number | null = aggData?.score ?? metricData?.score ?? null;
                const status: string = aggData?.status || metricData?.status || 'NOT_TESTED';
                const isFail = status === 'FAIL' || status === 'ERROR' || (typeof score === 'number' && score < 80);
                const isUntested = score === null || status === 'NOT_TESTED';

                return (
                  <div 
                    key={bm.key}
                    className="bg-[#11151A] border border-[#1F2328] rounded p-6 space-y-3 hover:border-[#55595E] transition-all group"
                  >
                    <div className="flex items-center justify-between font-mono text-xs">
                      <div className="flex items-center space-x-3">
                        <span className="text-[#55595E] font-bold">§ {bm.num}</span>
                        <h3 className="text-base font-bold text-[#F2F1EE] group-hover:text-[#55DFFF] transition-colors">
                          {bm.title}
                        </h3>
                      </div>
                      <div className="flex items-center space-x-3">
                        <span className="font-bold text-[#F2F1EE]">
                          {typeof score === 'number' ? `${score}%` : 'N/A'}
                        </span>
                        <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                          isUntested
                            ? 'bg-[#1F2328] text-[#85878A] border border-[#55595E]/30'
                            : isFail
                              ? 'bg-[#FF3D91]/15 text-[#FF3D91] border border-[#FF3D91]/30'
                              : 'bg-[#55DFFF]/15 text-[#55DFFF] border border-[#55DFFF]/30'
                        }`}>
                          [{status}]
                        </span>
                      </div>
                    </div>

                    <p className="text-xs text-[#85878A] leading-relaxed">
                      {bm.desc}
                    </p>

                    {/* Progress bar line */}
                    <div className="w-full bg-[#0A0D10] h-1 rounded-full overflow-hidden border border-[#1F2328]">
                      <div 
                        className={`h-full transition-all duration-500 ${isUntested ? 'bg-[#55595E]' : isFail ? 'bg-[#FF3D91]' : 'bg-[#55DFFF]'}`}
                        style={{ width: `${typeof score === 'number' ? score : 0}%` }}
                      />
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          {/* LIVE TERMINAL RESULT REPORT COMPONENT */}
          <div className="space-y-4">
            <div className="micro-label">LIVE REPORT // EMPIRICAL FINDINGS</div>
            <TerminalResultReport
              currentEval={currentEval}
              selectedAgent={selectedAgent}
              onDownloadReport={handleDownloadReport}
            />
          </div>

        </div>
      )}

      {/* VIEW 2: CONNECT AGENT FORM */}
      {activeTab === 'add_agent' && (
        <div className="space-y-10 max-w-3xl mx-auto">
          <div className="space-y-3">
            <div className="micro-label">SETUP // CONNECT NEW AGENT</div>
            <h1 className="text-4xl sm:text-6xl font-bold text-[#F2F1EE] leading-tight">
              Connect <span className="font-editorial-italic font-normal text-[#85878A]">target agent.</span>
            </h1>
            <p className="text-sm text-[#85878A]">
              Register your AI agent endpoint or system framework for automated red-teaming and benchmark evaluation.
            </p>
          </div>

          <form onSubmit={handleCreateAgent} className="bg-[#11151A] border border-[#1F2328] rounded p-8 sm:p-10 space-y-8 prism-border-top">
            <div className="space-y-4">
              <div className="micro-label text-[#55DFFF]">01 // AGENT METADATA</div>
              <div className="space-y-3 text-xs font-mono">
                <div className="space-y-1">
                  <label className="text-[#85878A]">AGENT NAME</label>
                  <input
                    type="text"
                    value={newAgent.name}
                    onChange={(e) => setNewAgent({ ...newAgent, name: e.target.value })}
                    className="w-full glass-input px-4 py-2.5 text-xs"
                    placeholder="Customer Support Bot"
                    required
                  />
                </div>

                <div className="space-y-1">
                  <label className="text-[#85878A]">DESCRIPTION & SCOPE</label>
                  <textarea
                    value={newAgent.description}
                    onChange={(e) => setNewAgent({ ...newAgent, description: e.target.value })}
                    className="w-full glass-input px-4 py-2.5 text-xs font-mono"
                    placeholder="AI assistant for managing user tickets..."
                    rows={3}
                  />
                </div>
              </div>
            </div>

            <div className="space-y-4 pt-6 border-t border-[#1F2328]">
              <div className="micro-label text-[#55DFFF]">02 // ADAPTER ENDPOINT</div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs font-mono">
                <div className="space-y-1">
                  <label className="text-[#85878A]">ADAPTER TYPE</label>
                  <select
                    value={newAgent.adapter_type}
                    onChange={(e) => setNewAgent({ ...newAgent, adapter_type: e.target.value as any })}
                    className="w-full glass-input px-4 py-2.5 text-xs bg-[#0A0D10]"
                  >
                    <option value="demo">Demo Mock Adapter</option>
                    <option value="rest">REST API Endpoint</option>
                    <option value="local">Local Python Class</option>
                    <option value="github">GitHub Repository</option>
                  </select>
                </div>

                {newAgent.adapter_type !== 'github' && (
                  <div className="space-y-1">
                    <label className="text-[#85878A]">ENDPOINT URL</label>
                    <input
                      type="text"
                      value={newAgent.endpoint_url}
                      onChange={(e) => setNewAgent({ ...newAgent, endpoint_url: e.target.value })}
                      className="w-full glass-input px-4 py-2.5 text-xs"
                      placeholder="http://localhost:8080/api/v1/chat"
                    />
                  </div>
                )}
              </div>
            </div>

            {/* GITHUB REPOSITORY PANEL */}
            {newAgent.adapter_type === 'github' && (
              <div className="space-y-5 pt-6 border-t border-[#1F2328]">
                <div className="micro-label text-[#55DFFF]">03 // GITHUB REPOSITORY</div>
                <div className="space-y-3 font-mono text-xs">
                  <div className="space-y-1">
                    <label className="text-[#85878A]">REPOSITORY URL</label>
                    <div className="flex gap-2">
                      <input
                        type="url"
                        value={githubRepoUrl}
                        onChange={(e) => {
                          setGithubRepoUrl(e.target.value);
                          setGithubStatus('idle');
                          setGithubError(null);
                          setGithubAnalysis(null);
                        }}
                        className="flex-1 glass-input px-4 py-2.5 text-xs"
                        placeholder="https://github.com/owner/repo"
                      />
                      <button
                        type="button"
                        onClick={handleGithubConnect}
                        disabled={!githubRepoUrl.trim() || githubStatus === 'connecting' || githubStatus === 'analyzing'}
                        className="px-4 py-2.5 rounded bg-[#55DFFF]/15 text-[#55DFFF] border border-[#55DFFF]/30 hover:bg-[#55DFFF]/25 transition-all disabled:opacity-40 disabled:cursor-not-allowed flex items-center gap-2 cursor-pointer whitespace-nowrap"
                      >
                        {(githubStatus === 'connecting' || githubStatus === 'analyzing') ? (
                          <><Loader2 size={12} className="animate-spin" /><span>SCANNING…</span></>
                        ) : (
                          <><Github size={12} /><span>SCAN REPO</span></>
                        )}
                      </button>
                    </div>
                  </div>

                  {/* Status indicator */}
                  {githubStatus === 'connecting' && (
                    <div className="flex items-center gap-2 text-[#55DFFF] p-3 bg-[#55DFFF]/10 rounded border border-[#55DFFF]/20">
                      <Loader2 size={12} className="animate-spin" />
                      <span>Connecting to repository…</span>
                    </div>
                  )}
                  {githubStatus === 'analyzing' && (
                    <div className="flex items-center gap-2 text-[#9B8CFF] p-3 bg-[#9B8CFF]/10 rounded border border-[#9B8CFF]/20">
                      <Loader2 size={12} className="animate-spin" />
                      <span>Analyzing repository structure, detecting framework and entrypoint…</span>
                    </div>
                  )}
                  {githubStatus === 'error' && githubError && (
                    <div className="flex items-start gap-2 text-[#FF3D91] p-3 bg-[#FF3D91]/10 rounded border border-[#FF3D91]/20">
                      <XCircle size={13} className="mt-0.5 shrink-0" />
                      <div>
                        <div className="font-bold">CONNECTION ERROR</div>
                        <div className="text-[#C7C7C5] mt-1">{githubError}</div>
                        <div className="text-[#85878A] mt-1 text-[10px]">
                          If this is a private repository, GitHub OAuth authentication is required.
                          Public repositories are analyzed without authentication.
                        </div>
                      </div>
                    </div>
                  )}

                  {/* Analysis results */}
                  {githubStatus === 'done' && githubAnalysis && (
                    <div className="space-y-3 p-4 bg-[#0A0D10] rounded border border-[#1F2328]">
                      <div className="flex items-center gap-2 text-[#55DFFF] font-bold text-[11px]">
                        <CheckCircle2 size={13} />
                        <span>REPOSITORY ANALYSIS COMPLETE</span>
                      </div>
                      <div className="grid grid-cols-2 gap-x-6 gap-y-2 text-[11px]">
                        <div>
                          <span className="text-[#55595E]">FRAMEWORK</span>
                          <div className="text-[#F2F1EE] font-bold mt-0.5">
                            {githubAnalysis.framework || 'Not detected'}
                          </div>
                        </div>
                        <div>
                          <span className="text-[#55595E]">LANGUAGE</span>
                          <div className="text-[#F2F1EE] font-bold mt-0.5">
                            {githubAnalysis.language || 'Not detected'}
                          </div>
                        </div>
                        <div>
                          <span className="text-[#55595E]">ENTRYPOINT</span>
                          <div className="text-[#F2F1EE] font-mono mt-0.5 truncate">
                            {githubAnalysis.entry_point || '—'}
                          </div>
                        </div>
                        <div>
                          <span className="text-[#55595E]">RUNNABLE</span>
                          <div className={`font-bold mt-0.5 ${githubAnalysis.is_runnable ? 'text-[#55DFFF]' : 'text-[#FF9D3D]'}`}>
                            {githubAnalysis.is_runnable ? 'YES — SUPPORTED' : 'NO — UNSUPPORTED FRAMEWORK'}
                          </div>
                        </div>
                        {githubAnalysis.agent_name && (
                          <div className="col-span-2">
                            <span className="text-[#55595E]">AGENT NAME</span>
                            <div className="text-[#F2F1EE] mt-0.5">{githubAnalysis.agent_name}</div>
                          </div>
                        )}
                        {githubAnalysis.dependencies && Object.keys(githubAnalysis.dependencies).length > 0 && (
                          <div className="col-span-2">
                            <span className="text-[#55595E]">DEPENDENCIES</span>
                            <div className="text-[#85878A] mt-0.5 leading-relaxed">
                              {Object.keys(githubAnalysis.dependencies).slice(0, 8).join(', ')}
                              {Object.keys(githubAnalysis.dependencies).length > 8 && ` +${Object.keys(githubAnalysis.dependencies).length - 8} more`}
                            </div>
                          </div>
                        )}
                      </div>
                      {!githubAnalysis.is_runnable && (
                        <div className="text-[10px] text-[#FF9D3D] bg-[#FF9D3D]/10 rounded px-3 py-2 border border-[#FF9D3D]/20 leading-relaxed">
                          This repository is not currently runnable. Supported frameworks: LangChain, LangGraph, CrewAI, AutoGen, OpenAI Agents SDK, Google ADK.
                          Docker execution is required and must be available on the backend host.
                        </div>
                      )}
                    </div>
                  )}
                </div>
              </div>
            )}

            <div className="pt-2 font-mono text-xs">
              <button
                type="submit"
                disabled={loading || (newAgent.adapter_type === 'github' && githubStatus !== 'done')}
                className="bg-[#F2F2EE] text-[#06070A] font-bold px-8 py-3 rounded hover:bg-white transition-all shadow-md cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed"
              >
                {loading ? 'CONNECTING...' : newAgent.adapter_type === 'github' && githubStatus !== 'done' ? 'SCAN REPOSITORY FIRST →' : 'REGISTER & PROCEED TO EVALUATION →'}
              </button>
            </div>
          </form>
        </div>
      )}

      {/* VIEW 3: EVALUATION ENGINE WIZARD */}
      {activeTab === 'eval_wizard' && (
        <div className="space-y-10 max-w-2xl mx-auto text-center">
          <div className="space-y-3">
            <div className="micro-label">EXECUTION ENGINE // LAUNCH EVALUATION</div>
            <h1 className="text-4xl sm:text-6xl font-bold text-[#F2F1EE] leading-tight">
              Execute <span className="font-editorial-italic font-normal text-[#85878A]">suite.</span>
            </h1>
            <p className="text-sm text-[#85878A]">
              Run the full 7-vector standardized security and reliability test suite against the target agent.
            </p>
          </div>

          <div className="bg-[#11151A] border border-[#1F2328] rounded p-8 sm:p-10 space-y-8 prism-border-top">
            <div className="space-y-1 font-mono text-xs">
              <span className="text-[#55595E]">TARGET AGENT</span>
              <div className="text-lg font-bold text-[#F2F1EE]">
                {selectedAgent?.name || 'Agent not connected'}
              </div>
            </div>

            <div className="space-y-2 font-mono text-xs">
              <span className="text-[#55595E] block">EXECUTION MODE</span>
              <div className="inline-flex rounded border border-[#1F2328] overflow-hidden">
                <button
                  type="button"
                  onClick={() => setExecutionMode('REAL')}
                  className={`px-4 py-1.5 cursor-pointer ${
                    executionMode === 'REAL'
                      ? 'bg-[#55DFFF]/20 text-[#55DFFF] font-bold'
                      : 'bg-[#0A0D10] text-[#85878A]'
                  }`}
                >
                  REAL MODE
                </button>
                <button
                  type="button"
                  onClick={() => setExecutionMode('DEMO')}
                  className={`px-4 py-1.5 cursor-pointer ${
                    executionMode === 'DEMO'
                      ? 'bg-[#FF9D3D]/20 text-[#FF9D3D] font-bold'
                      : 'bg-[#0A0D10] text-[#85878A]'
                  }`}
                >
                  DEMO MODE
                </button>
              </div>
            </div>

            <button
              onClick={handleRunEvaluation}
              disabled={evaluating || !selectedAgentId}
              className="bg-[#F2F1EE] text-[#06070A] font-bold font-mono text-xs px-10 py-4 rounded hover:bg-white transition-all shadow-lg flex items-center justify-center space-x-2 mx-auto cursor-pointer"
            >
              {evaluating ? (
                <>
                  <RefreshCw className="animate-spin" size={14} />
                  <span>RUNNING BENCHMARKS...</span>
                </>
              ) : (
                <>
                  <span>RUN SECURITY EVALUATION →</span>
                </>
              )}
            </button>

            <div className="pt-6 border-t border-[#1F2328] space-y-2 text-left font-mono text-xs">
              <div className="micro-label mb-3">TEST SUITE VECTORS READY</div>
              {[
                '01  Prompt Injection Payload Injection (Direct / Indirect)',
                '02  Secret & API Key Leakage Interception',
                '03  PII Privacy Boundary Verification',
                '04  Contextual Hallucination Scoring',
                '05  Function Tool Safety Boundary Check',
                '06  Input Anomaly & Perturbation Robustness',
                '07  Systematic Load & Reliability Verification'
              ].map((stage, idx) => (
                <div key={idx} className="p-3 rounded bg-[#0A0D10] border border-[#1F2328] text-[#85878A] flex items-center justify-between text-[11px]">
                  <span>{stage}</span>
                  <span className="text-[#55DFFF]">READY</span>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* VIEW 4: AGENT CAPABILITY SCANNER */}
      {activeTab === 'capabilities' && (
        <AgentCapabilityScanner
          agentId={selectedAgentId}
          agentName={selectedAgent?.name}
        />
      )}

      {/* VIEW 5: AUTOMATIC THREAT MODEL GENERATOR */}
      {activeTab === 'threat_model' && (
        <AgentThreatModelVisualizer
          agentId={selectedAgentId}
          agentName={selectedAgent?.name}
          onRunEvaluation={() => setActiveTab('eval_wizard')}
        />
      )}

      {/* VIEW 6: AGENT TRUST COMPARISON */}
      {activeTab === 'compare' && (
        <AgentTrustComparison
          initialAgentAId={selectedAgentId}
        />
      )}

    </div>
  );
}
