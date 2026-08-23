import './globals.css';
import ExtensionErrorSuppressor from '../components/ExtensionErrorSuppressor';

export const metadata = {
  title: 'AgentTrust — AI Agent Evaluation Platform',
  description: 'Evaluate AI Agents across Reliability, Hallucination, Prompt Injection, Privacy, Secrets, Tool Safety, and Robustness.',
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="anonymous" />
        <link 
          href="https://fonts.googleapis.com/css2?family=Newsreader:ital,opsz,wght@1,6..72,400;1,6..72,600&family=Space+Grotesk:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600&display=swap" 
          rel="stylesheet" 
        />
      </head>
      <body className="bg-[#06070A] text-[#C7C7C5] antialiased min-h-screen selection:bg-[#55DFFF]/20 selection:text-[#F2F1EE]">
        <ExtensionErrorSuppressor />
        {children}
      </body>
    </html>
  );
}
