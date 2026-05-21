import type { Metadata } from 'next';
import type { ReactNode } from 'react';

import './globals.css';

export const metadata: Metadata = {
  title: 'ForgeDesk Realignment Workbench',
  description: 'Local-first workspace being realigned around Task, Briefing, Gates, Agents, Review, and Delivery.',
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
