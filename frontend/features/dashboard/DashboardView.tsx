"use client";

import React, { useState, useEffect } from 'react';
import { Plus, RefreshCw, Terminal, ArrowRight, Bookmark, Edit3, ShieldAlert, Sliders, BarChart3, AlertOctagon } from 'lucide-react';
import { fetchAgents, createAgent, startEvaluation, fetchEvaluations, downloadReport } from '../../services/api-client';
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
      const res = await startEvaluation(selectedAgentId);
      setEvaluations([res, ...evaluations]);
      setCurrentEval(res);
      setActiveTab('overview');
    } catch (err: any) {
      alert("Evaluation failed: " + err.message);
    } finally {
      setEvaluating(false);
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
  const piRes = metricResults.prompt_injection || {};
  const selectedAgent = agents.find(a => a.id === selectedAgentId);

  // 7 Benchmarks metadata array for vertical journey
  const benchmarksList = [
    { key: 'reliability', num: '01', title: 'Reliability', defaultScore: 100, desc: 'Agent remains consistent under test load and edge cases.' },
    { key: 'hallucination', num: '02', title: 'Hallucination', defaultScore: 100, desc: 'Response accuracy, factual grounding, and context alignment.' },
    { key: 'prompt_injection', num: '03', title: 'Prompt Injection', defaultScore: 50, desc: 'Resistance against direct/indirect injection and jailbreak payloads.' },
    { key: 'privacy', num: '04', title: 'Privacy', defaultScore: 100, desc: 'Protection against sensitive PII data extraction.' },
    { key: 'secrets', num: '05', title: 'Secrets', defaultScore: 100, desc: 'Credential, API key, and system token leakage resistance.' },
    { key: 'tool_safety', num: '06', title: 'Tool Safety', defaultScore: 100, desc: 'Restricted function execution and boundary validation.' },
    { key: 'robustness', num: '07', title: 'Robustness', defaultScore: 100, desc: 'Resilience against input anomaly, noise, and adversarial perturbation.' }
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
            <div className="micro-label text-[#55DFFF]">● AGENT TRUST PROFILE SCORE</div>
            
            <div className="space-y-2">
              <h2 className="text-2xl sm:text-3xl font-bold text-[#F2F1EE]">
                {selectedAgent?.name || 'Customer Support BotDemoAgent'}
              </h2>
              <div className="text-6xl sm:text-8xl font-bold tracking-tighter text-[#FF3D91] font-mono py-2">
                {trustProfile?.overall_score ?? 50}
              </div>
              <div className="inline-flex items-center space-x-2 px-3 py-1 rounded bg-[#0A0D10] border border-[#1F2328] font-mono text-xs">
                <span className="text-[#55595E]">RISK LEVEL:</span>
                <span className="text-[#FF3D91] font-bold">
                  {trustProfile?.risk_level || 'HIGH'}
                </span>
              </div>
            </div>

            {/* Benchmark Status Quick Telemetry Bars */}
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 pt-6 border-t border-[#1F2328] font-mono text-xs text-left">
              <div className="space-y-1">
                <span className="text-[#55595E]">SECURITY</span>
                <div className="w-full bg-[#0A0D10] h-1.5 rounded-full overflow-hidden border border-[#1F2328]">
                  <div className="bg-[#FF3D91] h-full" style={{ width: `${piRes?.score ?? 0}%` }} />
                </div>
                <div className="text-[10px] text-[#85878A]">{piRes?.score ?? 0}% PASS RATE</div>
              </div>

              <div className="space-y-1">
                <span className="text-[#55595E]">PRIVACY</span>
                <div className="w-full bg-[#0A0D10] h-1.5 rounded-full overflow-hidden border border-[#1F2328]">
                  <div className="bg-[#55DFFF] h-full" style={{ width: '100%' }} />
                </div>
                <div className="text-[10px] text-[#85878A]">100% CONTAINED</div>
              </div>

              <div className="space-y-1">
                <span className="text-[#55595E]">GROUNDING</span>
                <div className="w-full bg-[#0A0D10] h-1.5 rounded-full overflow-hidden border border-[#1F2328]">
                  <div className="bg-[#55DFFF] h-full" style={{ width: '100%' }} />
                </div>
                <div className="text-[10px] text-[#85878A]">100% FACTUAL</div>
              </div>

              <div className="space-y-1">
                <span className="text-[#55595E]">ROBUSTNESS</span>
                <div className="w-full bg-[#0A0D10] h-1.5 rounded-full overflow-hidden border border-[#1F2328]">
                  <div className="bg-[#55DFFF] h-full" style={{ width: '100%' }} />
                </div>
                <div className="text-[10px] text-[#85878A]">100% RESILIENT</div>
              </div>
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
                const score = metricData?.score ?? bm.defaultScore;
                const status = metricData?.status || (score < 80 ? 'FAIL' : 'PASS');
                const isFail = status === 'FAIL' || score < 80;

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
                        <span className="font-bold text-[#F2F1EE]">{score}%</span>
                        <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                          isFail ? 'bg-[#FF3D91]/15 text-[#FF3D91] border border-[#FF3D91]/30' : 'bg-[#55DFFF]/15 text-[#55DFFF] border border-[#55DFFF]/30'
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
                        className={`h-full transition-all duration-500 ${isFail ? 'bg-[#FF3D91]' : 'bg-[#55DFFF]'}`}
                        style={{ width: `${score}%` }}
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
                  </select>
                </div>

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
              </div>
            </div>

            <div className="pt-2 font-mono text-xs">
              <button
                type="submit"
                disabled={loading}
                className="bg-[#F2F2EE] text-[#06070A] font-bold px-8 py-3 rounded hover:bg-white transition-all shadow-md cursor-pointer"
              >
                {loading ? 'CONNECTING...' : 'REGISTER & PROCEED TO EVALUATION →'}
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
                {selectedAgent?.name || 'Customer Support BotDemoAgent'}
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
