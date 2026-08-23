import React, { useState } from 'react';
import { ChevronDown, Infinity, Menu, X, ShieldCheck } from 'lucide-react';
import './index.css';

const BG_VIDEO = 'https://d8j0ntlcm91z4.cloudfront.net/user_38xzZboKViGWJOttwIXH07lWA1P/hf_20260511_230229_7c9bc431-46cf-489a-948d-e8144d8eb5d4.mp4';

export default function App() {
  const [menuOpen, setMenuOpen] = useState(false);

  const navLinks = [
    { label: 'Home', active: true },
    { label: 'Security & Risk', dropdown: true },
    { label: 'Evaluations' },
    { label: 'Our Team' }
  ];

  return (
    <div className="relative w-full h-screen overflow-hidden font-sans select-none">
      <video
        className="absolute top-0 left-0 w-full h-full object-cover"
        autoPlay
        muted
        loop
        playsInline
        src={BG_VIDEO}
      />

      <div className="absolute inset-0 bg-gradient-to-t from-black/90 via-black/40 to-black/50 pointer-events-none" />

      <nav className="absolute top-0 left-0 right-0 z-20 flex items-center justify-between px-5 sm:px-8 py-5">
        <div className="flex items-center gap-2 text-white font-medium text-base">
          <Infinity size={22} strokeWidth={1.5} className="text-blue-400" />
          <span className="font-bold text-lg text-white">AgentTrust</span>
        </div>

        <div className="liquid-glass hidden md:flex items-center gap-1 rounded-xl px-2 py-2 border border-white/10">
          {navLinks.map((link) => (
            <button
              key={link.label}
              className={`flex items-center gap-0.5 px-3 py-1.5 rounded-md text-sm transition-colors ${
                link.active ? 'bg-white/15 text-white font-medium' : 'text-white/70 hover:text-white'
              }`}
            >
              <span>{link.label}</span>
              {link.dropdown && <ChevronDown size={13} className="mt-px" />}
            </button>
          ))}
        </div>

        <div className="hidden md:flex items-center gap-3">
          <button className="liquid-glass text-white text-sm font-medium px-4 py-2.5 rounded-full hover:bg-white/10 transition-colors">
            Log in
          </button>
          <button className="bg-white text-black text-sm font-semibold px-4 py-2.5 rounded-full hover:bg-white/90 transition-colors">
            Begin Now
          </button>
        </div>

        <button
          onClick={() => setMenuOpen(!menuOpen)}
          className="md:hidden liquid-glass text-white p-2 rounded-lg"
        >
          {menuOpen ? <X size={18} /> : <Menu size={18} />}
        </button>
      </nav>

      {menuOpen && (
        <div className="absolute top-[72px] left-4 right-4 z-30 md:hidden liquid-glass rounded-2xl p-4 flex flex-col gap-1">
          {navLinks.map((link) => (
            <button
              key={link.label}
              className="flex items-center justify-between w-full px-4 py-3 rounded-lg text-sm text-white/70 hover:text-white"
            >
              <span>{link.label}</span>
              {link.dropdown && <ChevronDown size={13} />}
            </button>
          ))}
          <div className="flex gap-2 mt-2 pt-3 border-t border-white/10">
            <button className="flex-1 liquid-glass text-white text-sm font-medium px-4 py-2.5 rounded-full hover:bg-white/5 transition-colors">
              Log in
            </button>
            <button className="flex-1 bg-white text-black text-sm font-medium px-4 py-2.5 rounded-full hover:bg-white/90 transition-colors">
              Begin Now
            </button>
          </div>
        </div>
      )}

      <div className="absolute bottom-0 left-0 z-20 px-6 sm:px-12 pb-10 sm:pb-16 max-w-2xl">
        <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full liquid-glass text-white/90 text-xs sm:text-sm font-medium mb-5 border border-white/15 shadow-lg">
          <ShieldCheck size={16} className="text-blue-400" />
          <span className="font-semibold text-blue-200">AgentTrust</span>
          <span className="text-white/30">•</span>
          <span className="text-white/80">AI Security & Risk Engine</span>
        </div>

        <h1 className="text-white text-4xl sm:text-5xl lg:text-6xl font-semibold leading-tight tracking-tight mb-4">
          Secure Every Agent. <br className="hidden sm:inline" />
          Trust Every Decision.
        </h1>
        <p className="text-white/70 text-sm sm:text-base leading-relaxed mb-8 max-w-xl">
          Protect your AI agents from prompt injection, security threats, and unreliable behavior. AgentTrust evaluates agent security, measures reliability, and delivers actionable risk insights to build safer, more trustworthy AI systems.
        </p>
        <div className="flex flex-wrap items-center gap-3">
          <button className="bg-white text-black text-sm sm:text-base font-semibold px-7 py-3 rounded-full hover:bg-white/90 transition-colors">
            Start Today
          </button>
          <button className="liquid-glass text-white text-sm sm:text-base font-medium px-7 py-3 rounded-full hover:bg-white/10 transition-colors">
            Discover How
          </button>
        </div>
      </div>
    </div>
  );
}
