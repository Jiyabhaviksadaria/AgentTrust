"use client";

import React, { useState } from 'react';
import { Menu, X, ArrowRight, ShieldCheck } from 'lucide-react';

interface NavbarProps {
  activeTab?: string;
  onNavigate?: (tab: string) => void;
  devMode?: boolean;
  onToggleDevMode?: () => void;
}

export default function Navbar({ 
  activeTab = 'home', 
  onNavigate,
  devMode = false,
  onToggleDevMode
}: NavbarProps) {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const navLinks = [
    { id: 'home', label: 'OVERVIEW' },
    { id: 'overview', label: 'RESEARCH / DASHBOARD' },
    { id: 'capabilities', label: 'CAPABILITIES' },
    { id: 'threat_model', label: 'THREAT MODEL' },
    { id: 'compare', label: 'COMPARE' },
    { id: 'add_agent', label: 'CONNECT AGENT' },
    { id: 'eval_wizard', label: 'EVAL ENGINE' }
  ];

  const handleNav = (id: string) => {
    if (onNavigate) onNavigate(id);
    setMobileMenuOpen(false);
  };

  return (
    <header className="sticky top-4 z-50 w-full max-w-6xl mx-auto px-4 sm:px-6 transition-all duration-300">
      <div className="bg-[#0A0D10]/90 backdrop-blur-md border border-[#1F2328] rounded-full px-6 sm:px-8 h-14 flex items-center justify-between shadow-2xl">
        
        {/* Brand Identification Logo (Left) */}
        <div 
          onClick={() => handleNav('home')}
          className="flex items-center space-x-3 cursor-pointer group select-none"
        >
          <div className="w-2 h-2 rounded-full bg-[#55DFFF] animate-pulse" />
          <div className="flex items-center space-x-2 font-mono">
            <span className="font-extrabold text-[#F2F1EE] group-hover:text-[#55DFFF] transition-colors text-sm sm:text-base tracking-wider">
              AGENTTRUST
            </span>
            <span className="text-[#55595E] text-xs">//</span>
            <span className="text-[#85878A] text-xs">SYSTEM 01</span>
          </div>
        </div>

        {/* Center Editorial Navigation Links (Desktop) */}
        <nav className="hidden md:flex items-center space-x-1 text-xs font-mono">
          {navLinks.map((link) => {
            const isActive = activeTab === link.id;
            return (
              <button
                key={link.id}
                onClick={() => handleNav(link.id)}
                className={`px-4 py-1.5 rounded-full transition-all duration-200 flex items-center space-x-2 cursor-pointer ${
                  isActive
                    ? 'bg-[#11151A] text-[#55DFFF] font-bold border border-[#1F2328] shadow-sm'
                    : 'text-[#85878A] hover:text-[#F2F1EE] hover:bg-[#11151A]'
                }`}
              >
                <span>{link.label}</span>
              </button>
            );
          })}
        </nav>

        {/* Right Action Button */}
        <div className="hidden md:flex items-center space-x-4 font-mono">
          <button
            onClick={() => handleNav('overview')}
            className="px-5 py-2 rounded-full text-xs font-bold bg-[#F2F1EE] text-[#06070A] hover:bg-white transition-all shadow-sm flex items-center space-x-1.5 cursor-pointer"
          >
            <span>RESEARCH DASHBOARD</span>
            <ArrowRight size={13} />
          </button>
        </div>

        {/* Mobile Toggle */}
        <button
          onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
          className="md:hidden p-1.5 text-[#85878A] hover:text-[#F2F1EE]"
        >
          {mobileMenuOpen ? <X size={20} /> : <Menu size={20} />}
        </button>
      </div>

      {/* Mobile Drawer */}
      {mobileMenuOpen && (
        <div className="md:hidden mt-2 p-4 rounded-2xl border border-[#1F2328] bg-[#0A0D10] space-y-3 text-xs font-mono">
          <div className="flex flex-col space-y-1">
            {navLinks.map((link) => (
              <button
                key={link.id}
                onClick={() => handleNav(link.id)}
                className={`px-4 py-2.5 rounded-xl text-left transition-all ${
                  activeTab === link.id
                    ? 'bg-[#11151A] text-[#55DFFF] font-bold border border-[#1F2328]'
                    : 'text-[#85878A] hover:bg-[#11151A]'
                }`}
              >
                {link.label}
              </button>
            ))}
          </div>

          <button
            onClick={() => handleNav('overview')}
            className="w-full py-3 rounded-full text-xs font-bold bg-[#F2F1EE] text-[#06070A] text-center flex items-center justify-center space-x-2 mt-2"
          >
            <span>LAUNCH RESEARCH DASHBOARD</span>
            <ArrowRight size={14} />
          </button>
        </div>
      )}
    </header>
  );
}
