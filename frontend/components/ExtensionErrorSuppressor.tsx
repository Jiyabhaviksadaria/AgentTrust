'use client';

import { useEffect } from 'react';

export default function ExtensionErrorSuppressor() {
  useEffect(() => {
    const handleUnhandledRejection = (event: PromiseRejectionEvent) => {
      const reason = event.reason;
      const message = typeof reason === 'string' ? reason : reason?.message || String(reason || '');
      const stack = reason?.stack || '';

      if (
        message.includes('MetaMask') ||
        message.includes('Failed to connect to MetaMask') ||
        stack.includes('chrome-extension://') ||
        stack.includes('inpage.js')
      ) {
        event.preventDefault();
        event.stopImmediatePropagation();
      }
    };

    const handleError = (event: ErrorEvent) => {
      const message = event.message || '';
      const filename = event.filename || '';

      if (
        message.includes('MetaMask') ||
        message.includes('Failed to connect to MetaMask') ||
        filename.includes('chrome-extension://') ||
        filename.includes('inpage.js')
      ) {
        event.preventDefault();
        event.stopImmediatePropagation();
      }
    };

    window.addEventListener('unhandledrejection', handleUnhandledRejection);
    window.addEventListener('error', handleError, true);

    return () => {
      window.removeEventListener('unhandledrejection', handleUnhandledRejection);
      window.removeEventListener('error', handleError, true);
    };
  }, []);

  return null;
}
