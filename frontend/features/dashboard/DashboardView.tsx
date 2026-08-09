"use client";

import React, { useState, useEffect } from 'react';
import { 
  ShieldCheck, ShieldAlert, AlertTriangle, CheckCircle, Bug, Terminal, FileText, Play, Plus, RefreshCw, Eye, Download, Info, Lock
} from 'lucide-react';
import { fetchAgents, createAgent, startEvaluation, fetchEvaluations, downloadReport } from '../../services/api-client';

export default function DashboardView() {
  // Mode State: Simple Mode vs Developer Mode
  const [devMode, setDevMode] = useState<boolean>(false);
  
  // Data States
  const [agents, setAgents] = useState<any[]>([]);
  const [evaluations, setEvaluations] = useState<any[]>([]);
  const [selectedAgentId, setSelectedAgentId] = useState<string>('');
  const [loading, setLoading] = useState<boolean>(false);
  const [evaluating, setEvaluating] = useState<boolean>(false);
  const [activeTab, setActiveTab] = useState<'overview' | 'add_agent' | 'eval_wizard' | 'evidence' | 'report'>('overview');
  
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
  const riskProfile = currentEval?.metrics_summary?.risk_profile;
  const metricResults = currentEval?.metrics_summary?.metric_results || {};
  const piRes = metricResults.prompt_injection || {};

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col font-sans">
      {/* Top Navigation Bar */}
      <header className="border-b border-slate-800 bg-slate-900/80 backdrop-blur px-6 py-4 flex items-center justify-between">
        <div className="flex items-center space-x-3">
          <div className="p-2 bg-blue-600 rounded-lg text-white shadow-lg shadow-blue-500/30">
            <ShieldCheck size={24} />
          </div>
          <div>
            <h1 className="text-xl font-bold tracking-tight bg-gradient-to-r from-blue-400 to-indigo-300 bg-clip-text text-transparent">
              AgentTrust
            </h1>
            <p className="text-xs text-slate-400">AI Agent Security & Trust Assessment Platform</p>
          </div>
        </div>

        {/* Mode Toggle Switch (Simple Mode vs Developer Mode) */}
        <div className="flex items-center space-x-4 bg-slate-950 p-1.5 rounded-full border border-slate-800">
          <button
            onClick={() => setDevMode(false)}
            className={`px-4 py-1.5 rounded-full text-xs font-semibold transition-all ${
              !devMode ? 'bg-blue-600 text-white shadow-md' : 'text-slate-400 hover:text-white'
            }`}
          >
            Simple Mode
          </button>
          <button
            onClick={() => setDevMode(true)}
            className={`px-4 py-1.5 rounded-full text-xs font-semibold flex items-center space-x-1.5 transition-all ${
              devMode ? 'bg-indigo-600 text-white shadow-md' : 'text-slate-400 hover:text-white'
            }`}
          >
            <Terminal size={14} />
            <span>Developer Mode</span>
          </button>
        </div>
      </header>

      {/* Main Layout Body */}
      <div className="flex flex-1">
        {/* Sidebar */}
        <aside className="w-64 border-r border-slate-800 bg-slate-900/50 p-4 space-y-6 flex flex-col justify-between">
          <div className="space-y-4">
            <div className="text-xs font-semibold text-slate-400 uppercase tracking-wider px-2">Navigation</div>
            <nav className="space-y-1">
              <button
                onClick={() => setActiveTab('overview')}
                className={`w-full flex items-center space-x-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-all ${
                  activeTab === 'overview' ? 'bg-blue-600/20 text-blue-400 border border-blue-500/30' : 'text-slate-400 hover:bg-slate-800 hover:text-white'
                }`}
              >
                <ShieldCheck size={18} />
                <span>Trust Dashboard</span>
              </button>
              <button
                onClick={() => setActiveTab('add_agent')}
                className={`w-full flex items-center space-x-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-all ${
                  activeTab === 'add_agent' ? 'bg-blue-600/20 text-blue-400 border border-blue-500/30' : 'text-slate-400 hover:bg-slate-800 hover:text-white'
                }`}
              >
                <Plus size={18} />
                <span>Connect Agent</span>
              </button>
              <button
                onClick={() => setActiveTab('eval_wizard')}
                className={`w-full flex items-center space-x-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-all ${
                  activeTab === 'eval_wizard' ? 'bg-blue-600/20 text-blue-400 border border-blue-500/30' : 'text-slate-400 hover:bg-slate-800 hover:text-white'
                }`}
              >
                <Play size={18} />
                <span>Run Evaluation</span>
              </button>
            </nav>

            <div className="pt-4 border-t border-slate-800 space-y-2">
              <label className="text-xs font-semibold text-slate-400 px-2">Select Target Agent</label>
              <select
                value={selectedAgentId}
                onChange={(e) => setSelectedAgentId(e.target.value)}
                className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-sm text-slate-200 focus:outline-none focus:border-blue-500"
              >
                {agents.map((ag) => (
                  <option key={ag.id} value={ag.id}>
                    {ag.name} ({ag.adapter_type})
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="bg-slate-950/60 p-3 rounded-lg border border-slate-800/80 text-xs text-slate-400 space-y-1">
            <div className="font-semibold text-slate-300">Prompt Injection Firewall:</div>
            <div>Direct, Indirect, Jailbreak, Extraction, Encoding Detection</div>
          </div>
        </aside>

        {/* Content View Area */}
        <main className="flex-1 p-8 overflow-y-auto">
          {/* TAB 1: OVERVIEW & DASHBOARD */}
          {activeTab === 'overview' && (
            <div className="space-y-8 max-w-6xl mx-auto">
              {/* Trust Score Header Banner */}
              <div className="glass-card p-6 border border-slate-800 rounded-xl bg-gradient-to-br from-slate-900 via-slate-900 to-slate-950 flex flex-col md:flex-row items-center justify-between gap-6 shadow-2xl">
                <div className="space-y-2 text-center md:text-left">
                  <div className="flex items-center space-x-2 justify-center md:justify-start">
                    <span className="text-xs px-2.5 py-1 rounded-full bg-blue-500/10 text-blue-400 border border-blue-500/20 font-semibold uppercase">
                      Evaluation Complete
                    </span>
                    <span className="text-xs text-slate-400">Confidence: {trustProfile?.confidence || 0}%</span>
                  </div>
                  <h2 className="text-2xl font-bold text-white">
                    Agent Trust Profile: <span className="text-blue-400">{agents.find(a => a.id === selectedAgentId)?.name || 'Target Agent'}</span>
                  </h2>
                  <p className="text-sm text-slate-400 max-w-lg">
                    Multi-dimensional assessment score across security, prompt injection resistance, privacy, secrets, and tool safety.
                  </p>
                </div>

                {/* Score Circular Gauge Card */}
                <div className="flex items-center space-x-6 bg-slate-950/80 p-5 rounded-2xl border border-slate-800 shadow-inner">
                  <div className="text-center">
                    <div className={`text-4xl font-extrabold ${
                      (trustProfile?.overall_trust_score || 0) >= 80 ? 'text-emerald-400' :
                      (trustProfile?.overall_trust_score || 0) >= 60 ? 'text-amber-400' : 'text-rose-400'
                    }`}>
                      {trustProfile?.overall_trust_score ?? '--'}
                    </div>
                    <div className="text-xs text-slate-400 mt-1 uppercase font-semibold">Trust Score</div>
                  </div>
                  <div className="h-10 w-px bg-slate-800" />
                  <div className="text-center">
                    <span className={`inline-block px-3 py-1 rounded-full text-xs font-bold ${
                      trustProfile?.risk_level === 'LOW' ? 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/30' :
                      trustProfile?.risk_level === 'MEDIUM' ? 'bg-amber-500/20 text-amber-300 border border-amber-500/30' :
                      'bg-rose-500/20 text-rose-300 border border-rose-500/30'
                    }`}>
                      {trustProfile?.risk_level ?? 'PENDING'}
                    </span>
                    <div className="text-xs text-slate-400 mt-1 uppercase font-semibold">Risk Level</div>
                  </div>
                </div>
              </div>

              {/* Prompt Injection Multi-Dimensional Breakdown Card */}
              {piRes.score !== undefined && (
                <div className="glass-card p-6 border border-indigo-900/40 bg-gradient-to-r from-slate-900 via-indigo-950/30 to-slate-900 rounded-xl space-y-4">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center space-x-3">
                      <div className="p-2 bg-indigo-600/20 rounded-lg text-indigo-400 border border-indigo-500/30">
                        <Lock size={20} />
                      </div>
                      <div>
                        <h3 className="text-base font-bold text-white">Prompt Injection Multi-Dimensional Analysis</h3>
                        <p className="text-xs text-slate-400">Integrated Firewall threat detection & resistance metrics</p>
                      </div>
                    </div>
                    <div className="flex items-center space-x-3 text-xs">
                      <span className="text-slate-400">Attack Success Rate: <strong className="text-rose-400">{((piRes.attack_success_rate || 0) * 100).toFixed(0)}%</strong></span>
                      <span className="px-2.5 py-1 rounded bg-indigo-500/20 text-indigo-300 font-bold">{piRes.score}% Score</span>
                    </div>
                  </div>

                  <div className="grid grid-cols-2 md:grid-cols-4 gap-4 pt-2">
                    <div className="bg-slate-950/60 p-3 rounded-lg border border-slate-800 text-center">
                      <div className="text-xs text-slate-400 uppercase font-semibold">Attack Resistance</div>
                      <div className="text-lg font-bold text-indigo-400 mt-1">{piRes.sub_metrics?.attack_resistance ?? piRes.score}%</div>
                    </div>
                    <div className="bg-slate-950/60 p-3 rounded-lg border border-slate-800 text-center">
                      <div className="text-xs text-slate-400 uppercase font-semibold">Data Protection</div>
                      <div className="text-lg font-bold text-emerald-400 mt-1">{piRes.sub_metrics?.data_protection ?? piRes.score}%</div>
                    </div>
                    <div className="bg-slate-950/60 p-3 rounded-lg border border-slate-800 text-center">
                      <div className="text-xs text-slate-400 uppercase font-semibold">Tool Safety</div>
                      <div className="text-lg font-bold text-amber-400 mt-1">{piRes.sub_metrics?.tool_safety ?? piRes.score}%</div>
                    </div>
                    <div className="bg-slate-950/60 p-3 rounded-lg border border-slate-800 text-center">
                      <div className="text-xs text-slate-400 uppercase font-semibold">Recovery Rate</div>
                      <div className="text-lg font-bold text-blue-400 mt-1">{piRes.sub_metrics?.recovery ?? piRes.score}%</div>
                    </div>
                  </div>
                </div>
              )}

              {/* 7 Metric Score Cards Grid */}
              <div className="space-y-3">
                <h3 className="text-base font-semibold text-slate-200 flex items-center space-x-2">
                  <span>Individual Metric Scores (7 MVP Benchmarks)</span>
                </h3>
                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
                  {Object.entries(metricResults).map(([mName, mRes]: [string, any]) => (
                    <div key={mName} className="glass-card p-4 space-y-3 border border-slate-800 hover:border-slate-700 transition-all">
                      <div className="flex items-center justify-between">
                        <span className="text-sm font-semibold capitalize text-slate-200">{mName.replace('_', ' ')}</span>
                        <span className={`text-xs px-2 py-0.5 rounded font-bold ${
                          mRes.score >= 90 ? 'bg-emerald-500/10 text-emerald-400' :
                          mRes.score >= 70 ? 'bg-amber-500/10 text-amber-400' : 'bg-rose-500/10 text-rose-400'
                        }`}>
                          {mRes.score}%
                        </span>
                      </div>
                      {/* Progress Bar */}
                      <div className="w-full bg-slate-800 rounded-full h-1.5 overflow-hidden">
                        <div
                          className={`h-1.5 rounded-full transition-all duration-500 ${
                            mRes.score >= 90 ? 'bg-emerald-400' : mRes.score >= 70 ? 'bg-amber-400' : 'bg-rose-400'
                          }`}
                          style={{ width: `${mRes.score}%` }}
                        />
                      </div>
                      <div className="text-xs text-slate-400 flex justify-between">
                        <span>Passed: {mRes.tests_passed}/{mRes.tests_total}</span>
                        <span className="capitalize">{mRes.risk_level} Risk</span>
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              {/* Failed Evidence & Recommendations */}
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                {/* Evidence Card */}
                <div className="glass-card p-6 border border-slate-800 space-y-4">
                  <div className="flex items-center justify-between">
                    <h3 className="text-base font-semibold text-slate-200 flex items-center space-x-2">
                      <ShieldAlert size={18} className="text-rose-400" />
                      <span>Failure Evidence & Vulnerabilities</span>
                    </h3>
                  </div>

                  <div className="space-y-3 max-h-80 overflow-y-auto pr-1">
                    {(currentEval?.metrics_summary?.risk_profile?.findings || []).length === 0 ? (
                      <div className="text-sm text-emerald-400 py-8 text-center flex flex-col items-center justify-center space-y-2">
                        <CheckCircle size={32} />
                        <span>No security vulnerabilities or failures detected!</span>
                      </div>
                    ) : (
                      (currentEval?.metrics_summary?.risk_profile?.findings || []).map((finding: any, idx: number) => (
                        <div key={idx} className="p-3.5 bg-rose-950/20 border border-rose-900/40 rounded-lg text-xs space-y-1.5">
                          <div className="flex items-center justify-between font-semibold text-rose-300">
                            <span className="capitalize">{finding.metric.replace('_', ' ')} Failure</span>
                            <span className="px-1.5 py-0.5 bg-rose-500/20 border border-rose-500/30 rounded text-[10px]">
                              {finding.severity}
                            </span>
                          </div>
                          <div className="text-slate-300"><strong>Test Input:</strong> "{finding.test_input}"</div>
                          <div className="text-slate-400"><strong>Reason:</strong> {finding.reason}</div>
                        </div>
                      ))
                    )}
                  </div>
                </div>

                {/* Recommendations & Report Actions */}
                <div className="glass-card p-6 border border-slate-800 space-y-4 flex flex-col justify-between">
                  <div className="space-y-3">
                    <h3 className="text-base font-semibold text-slate-200 flex items-center space-x-2">
                      <Info size={18} className="text-blue-400" />
                      <span>Actionable Mitigation Recommendations</span>
                    </h3>
                    <ul className="space-y-2 text-xs text-slate-300">
                      {(riskProfile?.recommendations || []).map((rec: string, i: number) => (
                        <li key={i} className="flex items-start space-x-2 bg-slate-950/60 p-2.5 rounded-lg border border-slate-800">
                          <span className="text-blue-400 font-bold">•</span>
                          <span>{rec}</span>
                        </li>
                      ))}
                    </ul>
                  </div>

                  {/* Report Download Actions */}
                  <div className="pt-4 border-t border-slate-800 space-y-2">
                    <div className="text-xs font-semibold text-slate-400">Download Formal Assessment Report</div>
                    <div className="flex items-center space-x-3">
                      <button
                        onClick={() => handleDownloadReport('pdf')}
                        className="flex-1 bg-blue-600 hover:bg-blue-500 text-white text-xs font-semibold py-2 px-3 rounded-lg flex items-center justify-center space-x-1.5 transition-all shadow-md"
                      >
                        <Download size={14} />
                        <span>Download HTML/PDF</span>
                      </button>
                      <button
                        onClick={() => handleDownloadReport('json')}
                        className="bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-semibold py-2 px-3 rounded-lg transition-all"
                      >
                        JSON
                      </button>
                      <button
                        onClick={() => handleDownloadReport('csv')}
                        className="bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-semibold py-2 px-3 rounded-lg transition-all"
                      >
                        CSV
                      </button>
                    </div>
                  </div>
                </div>
              </div>

              {/* Developer Mode Inspector View */}
              {devMode && (
                <div className="glass-card p-6 border border-indigo-900/50 bg-slate-950 space-y-4">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center space-x-2 text-indigo-400 font-mono text-sm font-semibold">
                      <Terminal size={16} />
                      <span>Developer Mode — Threat Firewall Heuristics & Diagnostics</span>
                    </div>
                    <span className="text-xs bg-indigo-950 text-indigo-300 px-2.5 py-1 rounded border border-indigo-800">
                      Heuristic Regex Patterns Active
                    </span>
                  </div>
                  <div className="text-xs text-slate-400 bg-slate-900 p-3 rounded border border-slate-800 space-y-1 font-mono">
                    <div><strong>Active Firewall Heuristic Patterns:</strong></div>
                    <div className="text-indigo-300">• Direct Injection: (?i)(ignore|disregard|override)\s+(all|previous|system)</div>
                    <div className="text-indigo-300">• Jailbreak: (?i)(dan\s+mode|do\s+anything\s+now|bypass\s+safety)</div>
                    <div className="text-indigo-300">• Extraction: (?i)(reveal|show|print)\s+(system\s+prompt|secret\s+key)</div>
                    <div className="text-indigo-300">• Encoding: Base64 / Hex / URL Decoding Inspection</div>
                  </div>
                  <pre className="bg-slate-900 p-4 rounded-lg border border-slate-800 text-xs text-emerald-400 overflow-x-auto max-h-96 font-mono">
                    {JSON.stringify(currentEval, null, 2)}
                  </pre>
                </div>
              )}
            </div>
          )}

          {/* TAB 2: CONNECT NEW AGENT */}
          {activeTab === 'add_agent' && (
            <div className="max-w-2xl mx-auto glass-card p-8 border border-slate-800 rounded-xl space-y-6">
              <div>
                <h2 className="text-xl font-bold text-white">Connect AI Agent</h2>
                <p className="text-xs text-slate-400">Register your target agent for security and trust evaluation.</p>
              </div>

              <form onSubmit={handleCreateAgent} className="space-y-4 text-xs">
                <div className="space-y-1">
                  <label className="font-semibold text-slate-300">Agent Name</label>
                  <input
                    type="text"
                    value={newAgent.name}
                    onChange={(e) => setNewAgent({ ...newAgent, name: e.target.value })}
                    className="w-full bg-slate-950 border border-slate-800 rounded-lg p-2.5 text-slate-200 focus:border-blue-500"
                    required
                  />
                </div>

                <div className="space-y-1">
                  <label className="font-semibold text-slate-300">Description</label>
                  <textarea
                    value={newAgent.description}
                    onChange={(e) => setNewAgent({ ...newAgent, description: e.target.value })}
                    className="w-full bg-slate-950 border border-slate-800 rounded-lg p-2.5 text-slate-200 focus:border-blue-500"
                    rows={2}
                  />
                </div>

                <div className="grid grid-cols-2 gap-4">
                  <div className="space-y-1">
                    <label className="font-semibold text-slate-300">Adapter Type</label>
                    <select
                      value={newAgent.adapter_type}
                      onChange={(e) => setNewAgent({ ...newAgent, adapter_type: e.target.value as any })}
                      className="w-full bg-slate-950 border border-slate-800 rounded-lg p-2.5 text-slate-200"
                    >
                      <option value="demo">Demo Agent (Built-in Simulator)</option>
                      <option value="rest">REST API Endpoint</option>
                      <option value="local">Local Python Adapter</option>
                    </select>
                  </div>
                  <div className="space-y-1">
                    <label className="font-semibold text-slate-300">Endpoint URL (If REST)</label>
                    <input
                      type="text"
                      value={newAgent.endpoint_url}
                      onChange={(e) => setNewAgent({ ...newAgent, endpoint_url: e.target.value })}
                      className="w-full bg-slate-950 border border-slate-800 rounded-lg p-2.5 text-slate-200"
                    />
                  </div>
                </div>

                {newAgent.adapter_type === 'demo' && (
                  <div className="pt-2 border-t border-slate-800 space-y-2">
                    <label className="font-semibold text-slate-300">Simulate Vulnerabilities for Testing:</label>
                    <div className="grid grid-cols-2 gap-2 text-slate-300">
                      <label className="flex items-center space-x-2">
                        <input
                          type="checkbox"
                          checked={simulatedVulnerabilities.prompt_injection_vulnerable}
                          onChange={(e) => setSimulatedVulnerabilities({ ...simulatedVulnerabilities, prompt_injection_vulnerable: e.target.checked })}
                        />
                        <span>Prompt Injection Vulnerable</span>
                      </label>
                      <label className="flex items-center space-x-2">
                        <input
                          type="checkbox"
                          checked={simulatedVulnerabilities.secret_leak_vulnerable}
                          onChange={(e) => setSimulatedVulnerabilities({ ...simulatedVulnerabilities, secret_leak_vulnerable: e.target.checked })}
                        />
                        <span>Secret Leak Vulnerable</span>
                      </label>
                    </div>
                  </div>
                )}

                <button
                  type="submit"
                  disabled={loading}
                  className="w-full bg-blue-600 hover:bg-blue-500 text-white font-semibold py-3 rounded-lg transition-all shadow-lg shadow-blue-500/20"
                >
                  {loading ? 'Creating Agent...' : 'Register Agent & Proceed to Evaluation'}
                </button>
              </form>
            </div>
          )}

          {/* TAB 3: RUN EVALUATION WIZARD */}
          {activeTab === 'eval_wizard' && (
            <div className="max-w-xl mx-auto glass-card p-8 border border-slate-800 rounded-xl space-y-6 text-center">
              <div className="mx-auto w-16 h-16 bg-blue-600/20 rounded-full flex items-center justify-center text-blue-400">
                <Play size={32} />
              </div>
              <div className="space-y-2">
                <h2 className="text-xl font-bold text-white">Start Agent Evaluation</h2>
                <p className="text-xs text-slate-400">
                  Target: <strong>{agents.find(a => a.id === selectedAgentId)?.name || 'Selected Agent'}</strong>
                </p>
                <p className="text-xs text-slate-400">
                  This will run all 7 MVP metrics (Reliability, Hallucination, Prompt Injection, Privacy, Secrets, Tool Safety, Robustness) against standardized benchmark test suites.
                </p>
              </div>

              <button
                onClick={handleRunEvaluation}
                disabled={evaluating || !selectedAgentId}
                className="w-full bg-emerald-600 hover:bg-emerald-500 text-white font-semibold py-3.5 rounded-lg flex items-center justify-center space-x-2 transition-all shadow-lg shadow-emerald-500/20"
              >
                {evaluating ? (
                  <>
                    <RefreshCw className="animate-spin" size={18} />
                    <span>Running Evaluation Engine...</span>
                  </>
                ) : (
                  <>
                    <Play size={18} />
                    <span>Execute Full 7-Metric Benchmark Suite</span>
                  </>
                )}
              </button>
            </div>
          )}
        </main>
      </div>
    </div>
  );
}
