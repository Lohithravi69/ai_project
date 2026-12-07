import type { Metadata } from 'next';

import './globals.css';
import { AuthGate } from '../components/auth-gate';
import { AppShell } from '../components/app-shell';
import { WorkspaceProvider } from '../lib/workspace-context';

export const metadata: Metadata = {
  title: 'AI Dev OS — Personal Repository Intelligence',
  description: 'Local repository intelligence for cloning, scanning, chat, and code understanding.',
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body suppressHydrationWarning>
        <AuthGate>
          <WorkspaceProvider>
            <AppShell>{children}</AppShell>
          </WorkspaceProvider>
        </AuthGate>
      </body>
    </html>
  );
}
