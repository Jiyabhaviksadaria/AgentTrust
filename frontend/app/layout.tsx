import './globals.css';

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
      <body className="bg-slate-950 text-slate-100 antialiased min-h-screen">
        {children}
      </body>
    </html>
  );
}
