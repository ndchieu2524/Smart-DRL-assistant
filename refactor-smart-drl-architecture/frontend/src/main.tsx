import React from 'react';
import { createRoot } from 'react-dom/client';
import SmartDRL from '@/components/SmartDRL';
import initial from '@/data/initial.json';
import type { DashboardData } from '@/lib/types';
import '@/app/globals.css';

createRoot(document.getElementById('root')!).render(<React.StrictMode><SmartDRL initialData={initial as unknown as DashboardData}/></React.StrictMode>);
