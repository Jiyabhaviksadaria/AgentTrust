"use client";

import React, { useState, useEffect, useRef } from 'react';
import { Bookmark, X, Plus, Trash2, GripHorizontal, Minimize2, Maximize2 } from 'lucide-react';

interface ResearchNotesDraggableProps {
  agentName?: string;
  isOpen: boolean;
  onClose: () => void;
}

export default function ResearchNotesDraggable({ 
  agentName = 'Customer Support Bot', 
  isOpen, 
  onClose 
}: ResearchNotesDraggableProps) {
  const STORAGE_KEY = `agenttrust_notes_${agentName.replace(/\s+/g, '_')}`;

  const [noteText, setNoteText] = useState<string>(
    `Key takeaways for ${agentName}:\n- Prompt injection vulnerability observed on direct payload override.\n- Recommended: Enable input sanitization filter before context submission.`
  );

  const [keyPoints, setKeyPoints] = useState<string[]>([
    'Audit prompt injection sanitization boundary',
    'Verify PII mask rules before production deployment',
    'Schedule automated 24-hour red-team evaluation'
  ]);

  const [newKeyPoint, setNewKeyPoint] = useState<string>('');
  const [copied, setCopied] = useState<boolean>(false);
  const [saved, setSaved] = useState<boolean>(false);
  const [isMinimized, setIsMinimized] = useState<boolean>(false);

  // Dragging State
  const [position, setPosition] = useState<{ x: number; y: number }>({ x: 0, y: 0 });
  const [isDragging, setIsDragging] = useState<boolean>(false);
  const dragRef = useRef<{ startX: number; startY: number; initialX: number; initialY: number }>({
    startX: 0,
    startY: 0,
    initialX: 0,
    initialY: 0
  });

  // Load saved notes from localStorage if available
  useEffect(() => {
    try {
      const savedNote = localStorage.getItem(STORAGE_KEY);
      if (savedNote) {
        const parsed = JSON.parse(savedNote);
        if (parsed.noteText) setNoteText(parsed.noteText);
        if (parsed.keyPoints) setKeyPoints(parsed.keyPoints);
      }
    } catch (e) {
      console.error(e);
    }
  }, [agentName]);

  // Mouse Dragging Event Listeners
  const handleMouseDown = (e: React.MouseEvent) => {
    setIsDragging(true);
    dragRef.current = {
      startX: e.clientX,
      startY: e.clientY,
      initialX: position.x,
      initialY: position.y
    };
  };

  useEffect(() => {
    const handleMouseMove = (e: MouseEvent) => {
      if (!isDragging) return;
      const dx = e.clientX - dragRef.current.startX;
      const dy = e.clientY - dragRef.current.startY;
      setPosition({
        x: dragRef.current.initialX + dx,
        y: dragRef.current.initialY + dy
      });
    };

    const handleMouseUp = () => {
      setIsDragging(false);
    };

    if (isDragging) {
      window.addEventListener('mousemove', handleMouseMove);
      window.addEventListener('mouseup', handleMouseUp);
    }
    return () => {
      window.removeEventListener('mousemove', handleMouseMove);
      window.removeEventListener('mouseup', handleMouseUp);
    };
  }, [isDragging]);

  if (!isOpen) return null;

  const handleSave = () => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify({ noteText, keyPoints }));
      setSaved(true);
      setTimeout(() => setSaved(false), 2000);
    } catch (e) {
      console.error(e);
    }
  };

  const handleCopy = () => {
    const fullContent = `[ AGENTTRUST RESEARCH FIELD NOTES ]\nTarget Agent: ${agentName}\n\nNOTES:\n${noteText}\n\nKEY TAKEAWAYS:\n${keyPoints.map(kp => `• ${kp}`).join('\n')}`;
    navigator.clipboard.writeText(fullContent);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const handleShare = () => {
    handleCopy();
    alert("Research Field Notes & Key Points copied to clipboard! Ready to share with your engineering team.");
  };

  const handleAddKeyPoint = (e: React.FormEvent) => {
    e.preventDefault();
    if (!newKeyPoint.trim()) return;
    const updated = [...keyPoints, newKeyPoint.trim()];
    setKeyPoints(updated);
    setNewKeyPoint('');
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify({ noteText, keyPoints: updated }));
    } catch (e) {}
  };

  const handleRemoveKeyPoint = (index: number) => {
    const updated = keyPoints.filter((_, i) => i !== index);
    setKeyPoints(updated);
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify({ noteText, keyPoints: updated }));
    } catch (e) {}
  };

  return (
    <div 
      style={{
        transform: `translate3d(${position.x}px, ${position.y}px, 0)`,
        transition: isDragging ? 'none' : 'transform 0.1s ease-out'
      }}
      className="fixed top-24 right-4 sm:right-10 z-50 w-full max-w-md pointer-events-auto select-none"
    >
      {/* Draggable Uiverse Card Container (No Backdrop so background dashboard remains fully visible!) */}
      <div className="uiverse-notes-card w-full prism-border-top shadow-2xl backdrop-blur-md border border-[#9B8CFF]/40">
        
        {/* DRAG HANDLE HEADER */}
        <div 
          onMouseDown={handleMouseDown}
          className={`px-5 py-3 border-b border-[#9B8CFF]/20 bg-[#090714]/90 flex items-center justify-between cursor-grab ${
            isDragging ? 'cursor-grabbing bg-[#1A1435]' : 'hover:bg-[#140F2A]'
          } transition-colors select-none`}
        >
          <div className="flex items-center space-x-2">
            <GripHorizontal size={16} className="text-[#9B8CFF]" />
            <Bookmark size={14} className="text-[#55DFFF]" />
            <span className="micro-label text-[#9B8CFF]">RESEARCH FIELD NOTEBOOK</span>
          </div>

          <div className="flex items-center space-x-2">
            <button
              onClick={() => setIsMinimized(!isMinimized)}
              className="p-1 rounded text-[#85878A] hover:text-[#F2F1EE] hover:bg-[#1A1435] transition-colors"
              title={isMinimized ? "Expand Notebook" : "Minimize Notebook"}
            >
              {isMinimized ? <Maximize2 size={13} /> : <Minimize2 size={13} />}
            </button>
            <button
              onClick={onClose}
              className="p-1 rounded text-[#85878A] hover:text-[#FF3D91] hover:bg-[#1A1435] transition-colors"
              title="Close Notebook"
            >
              <X size={14} />
            </button>
          </div>
        </div>

        {/* MINIMIZED COMPACT SUMMARY VIEW */}
        {isMinimized ? (
          <div className="p-4 flex items-center justify-between text-xs font-mono bg-[#090714]/95">
            <span className="text-[#C7C7C5]">Target: <strong className="text-[#F2F1EE]">{agentName}</strong></span>
            <span className="text-[#55DFFF] text-[10px] bg-[#55DFFF]/10 border border-[#55DFFF]/20 px-2 py-0.5 rounded">
              {keyPoints.length} Key Points
            </span>
          </div>
        ) : (
          /* EXPANDED FULL EDITABLE NOTEBOOK VIEW */
          <>
            <div className="p-5 space-y-4">
              
              {/* Target Agent & Sync Status */}
              <div className="flex items-center justify-between text-xs">
                <div className="space-y-0.5">
                  <h3 className="font-bold text-[#F2F1EE]">
                    Field Notes & <span className="font-editorial-italic font-normal text-[#9B8CFF]">takeaways.</span>
                  </h3>
                  <p className="text-[11px] text-[#85878A]">
                    Target Agent: <span className="text-[#F2F1EE] font-medium">{agentName}</span>
                  </p>
                </div>

                <div className="font-mono text-[10px] text-[#9B8CFF] bg-[#090714] border border-[#9B8CFF]/30 px-2.5 py-0.5 rounded-full font-bold">
                  {saved ? <span className="text-[#55DFFF]">● SAVED</span> : <span>AUTO-SYNC</span>}
                </div>
              </div>

              {/* Note Textarea Area */}
              <div className="space-y-1 font-mono text-xs">
                <label className="text-[10px] text-[#9B8CFF] tracking-wider uppercase font-bold">Notes Log</label>
                <textarea
                  value={noteText}
                  onChange={(e) => setNoteText(e.target.value)}
                  className="w-full bg-[#090714]/90 border border-[#9B8CFF]/30 rounded p-2.5 text-[#F2F1EE] focus:outline-none focus:border-[#55DFFF] resize-none leading-relaxed shadow-inner"
                  rows={3}
                  placeholder="Type your security notes or observations..."
                />
              </div>

              {/* Quick Key Points Checklist Section */}
              <div className="space-y-2 font-mono text-xs">
                <div className="flex items-center justify-between text-[10px] text-[#9B8CFF] uppercase font-bold tracking-wider">
                  <span>Actionable Key Points</span>
                  <span>{keyPoints.length} items</span>
                </div>

                <div className="space-y-1.5 max-h-28 overflow-y-auto pr-1">
                  {keyPoints.map((kp, idx) => (
                    <div key={idx} className="flex items-center justify-between bg-[#090714]/90 border border-[#9B8CFF]/20 rounded px-2.5 py-1.5 text-xs text-[#F2F1EE] group">
                      <div className="flex items-center space-x-2 overflow-hidden">
                        <span className="w-1.5 h-1.5 rounded-full bg-[#55DFFF] shrink-0" />
                        <span className="truncate">{kp}</span>
                      </div>
                      <button
                        onClick={() => handleRemoveKeyPoint(idx)}
                        className="text-[#85878A] hover:text-[#FF3D91] transition-colors shrink-0 ml-2"
                      >
                        <Trash2 size={12} />
                      </button>
                    </div>
                  ))}
                </div>

                {/* Add New Key Point Form */}
                <form onSubmit={handleAddKeyPoint} className="flex items-center space-x-2 pt-0.5">
                  <input
                    type="text"
                    value={newKeyPoint}
                    onChange={(e) => setNewKeyPoint(e.target.value)}
                    placeholder="Add takeaway item..."
                    className="flex-1 bg-[#090714]/90 border border-[#9B8CFF]/30 rounded px-2.5 py-1 text-xs text-[#F2F1EE] focus:outline-none focus:border-[#55DFFF]"
                  />
                  <button
                    type="submit"
                    className="bg-[#9B8CFF] hover:bg-[#55DFFF] text-[#06070A] px-2.5 py-1 rounded transition-all font-bold cursor-pointer"
                  >
                    <Plus size={13} />
                  </button>
                </form>
              </div>

            </div>

            {/* Uiverse.io Action Toolbar at Bottom */}
            <div className="uiverse-notes-icons">
              {/* Button 1: Save Note */}
              <button
                onClick={handleSave}
                title="Save Notes to Local Storage"
                className="uiverse-btn font-mono text-xs flex items-center space-x-1.5"
              >
                <svg y="0" xmlns="http://www.w3.org/2000/svg" x="0" width="100" viewBox="0 0 100 100" preserveAspectRatio="xMidYMid meet" height="100" className="svg-icon">
                  <path strokeWidth="8" strokeLinejoin="round" strokeLinecap="round" fill="none" d="M31.8,64.5a14.5,14.5,0,0,1-3.2-28.7,17.5,17.5,0,0,1-.4-4,18.2,18.2,0,0,1,36-3.6h.3a18.2,18.2,0,0,1,3.7,36M39.1,75.4,50,86.3m0,0L60.9,75.4M50,86.3V42.7">
                  </path>
                </svg>
                <span className="hidden sm:inline text-[11px] font-bold">SAVE</span>
              </button>

              {/* Button 2: Copy Note */}
              <button
                onClick={handleCopy}
                title="Copy Note & Key Points to Clipboard"
                className="uiverse-btn font-mono text-xs flex items-center space-x-1.5"
              >
                <svg className="svg-icon" viewBox="0 0 20 20" fill="currentColor">
                  <path d="M4.317,16.411c-1.423-1.423-1.423-3.737,0-5.16l8.075-7.984c0.994-0.996,2.613-0.996,3.611,0.001C17,4.264,17,5.884,16.004,6.88l-8.075,7.984c-0.568,0.568-1.493,0.569-2.063-0.001c-0.569-0.569-0.569-1.495,0-2.064L9.93,8.828c0.145-0.141,0.376-0.139,0.517,0.005c0.141,0.144,0.139,0.375-0.006,0.516l-4.062,3.968c-0.282,0.282-0.282,0.745,0.003,1.03c0.285,0.284,0.747,0.284,1.032,0l8.074-7.985c0.711-0.71,0.711-1.868-0.002-2.579c-0.711-0.712-1.867-0.712-2.58,0l-8.074,7.984c-1.137,1.137-1.137,2.988,0.001,4.127c1.14,1.14,2.989,1.14,4.129,0l6.989-6.896c0.143-0.142,0.375-0.14,0.516,0.003c0.143,0.143,0.141,0.374-0.002,0.516l-6.988,6.895C8.054,17.836,5.743,17.836,4.317,16.411"></path>
                </svg>
                <span className="hidden sm:inline text-[11px] font-bold">{copied ? 'COPIED!' : 'COPY'}</span>
              </button>

              {/* Button 3: Share Note */}
              <button
                onClick={handleShare}
                title="Share Notes & Key Points"
                className="uiverse-btn font-mono text-xs flex items-center space-x-1.5"
              >
                <svg y="0" xmlns="http://www.w3.org/2000/svg" x="0" width="100" viewBox="0 0 100 100" preserveAspectRatio="xMidYMid meet" height="100" className="svg-icon">
                  <path strokeWidth="8" strokeLinejoin="round" strokeLinecap="round" fill="none" d="M21.9,50h0M50,50h0m28.1,0h0M25.9,50a4,4,0,1,1-4-4A4,4,0,0,1,25.9,50ZM54,50a4,4,0,1,1-4-4A4,4,0,0,1,54,50Zm28.1,0a4,4,0,1,1-4-4A4,4,0,0,1,82.1,50Z">
                  </path>
                </svg>
                <span className="hidden sm:inline text-[11px] font-bold">SHARE</span>
              </button>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
