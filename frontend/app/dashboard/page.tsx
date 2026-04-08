'use client';

import Image from 'next/image';
import Link from 'next/link';
import { useEffect, useState, useRef } from 'react';
import { useRouter } from 'next/navigation';
import Header from '../components/Header'; 

const AUTH_STORAGE_KEY = 'mmmAuth';

type User = {
  username: string;
  name: string;
};

export default function DashboardPage() {
  const router = useRouter();
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const [userMenuOpen, setUserMenuOpen] = useState(false);
  const userMenuRef = useRef<HTMLDivElement | null>(null);

  // Simple auth guard to keep dashboard protected
  useEffect(() => {
    if (typeof window === 'undefined') return;
    const raw = sessionStorage.getItem(AUTH_STORAGE_KEY);
    if (!raw) {
      router.replace('/login');
      return;
    }
    try {
      const parsed = JSON.parse(raw) as User;
      setUser(parsed);
    } catch {
      sessionStorage.removeItem(AUTH_STORAGE_KEY);
      router.replace('/login');
      return;
    }
    setLoading(false);
  }, [router]);

  // 2) New click‑outside effect for user menu
  useEffect(() => {
    if (!userMenuOpen) return;

    const handleClickOutside = (e: MouseEvent) => {
      if (
        userMenuRef.current &&
        !userMenuRef.current.contains(e.target as Node)
      ) {
        setUserMenuOpen(false);
      }
    };

    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, [userMenuOpen]);

  const handleLogout = () => {
    if (typeof window !== 'undefined') {
      sessionStorage.removeItem(AUTH_STORAGE_KEY);
    }
    router.replace('/login');
  };

  if (loading) {
    return (
      <main className="min-h-screen bg-slate-50 flex items-center justify-center">
        <p className="text-sm text-slate-500">Loading dashboard…</p>
      </main>
    );
  }

  // Mock data to match Figma numbers / structure
  const kpis = [
    {
      label: 'Total Experiments',
      value: '124',
      helper: '+12% from last month',
      iconType: 'doc' as const,
    },
    {
      label: 'Active Runs',
      value: '3',
      helper: 'Currently processing',
      iconType: 'pulse' as const,
    },
    {
      label: 'Finalized Models',
      value: '42',
      helper: 'Ready for optimization',
      iconType: 'check' as const,
    },
    {
      label: 'Average R² (Finalized)',
      value: '0.86',
      helper: '+0.02 from last month',
      iconType: 'clock' as const,
    },
  ];

  const modelsTrained = [
    { month: 'Jan', value: 12 },
    { month: 'Feb', value: 22 },
    { month: 'Mar', value: 18 },
    { month: 'Apr', value: 24 },
    { month: 'May', value: 32 },
    { month: 'Jun', value: 30 },
  ];

  const r2Trend = [
    { month: 'Jan', value: 0.78 },
    { month: 'Feb', value: 0.81 },
    { month: 'Mar', value: 0.79 },
    { month: 'Apr', value: 0.84 },
    { month: 'May', value: 0.87 },
    { month: 'Jun', value: 0.88 },
  ];

  const recentExperiments = [
    {
      id: 'MOD-2024-089',
      createdBy: 'Jane Doe',
      createdDate: '2024-06-12',
      status: 'Running',
      statusTone: 'blue' as const,
      segments: 4,
      modelsTrained: 120,
    },
    {
      id: 'MOD-2024-088',
      createdBy: 'Alex Smith',
      createdDate: '2024-06-10',
      status: 'Finalized',
      statusTone: 'green' as const,
      segments: 2,
      modelsTrained: 60,
    },
    {
      id: 'MOD-2024-087',
      createdBy: 'Jane Doe',
      createdDate: '2024-06-05',
      status: 'Completed',
      statusTone: 'gray' as const,
      segments: 8,
      modelsTrained: 240,
    },
    {
      id: 'MOD-2024-086',
      createdBy: 'Sam Wilson',
      createdDate: '2024-06-01',
      status: 'Draft',
      statusTone: 'slate' as const,
      segments: 1,
      modelsTrained: 0,
    },
  ];

  const maxModels = Math.max(...modelsTrained.map((m) => m.value));
  const userInitial = (user?.name || user?.username || '?').charAt(0).toUpperCase();

  return (
    <main className="min-h-screen bg-slate-50 text-slate-900">
      {/* Global header bar with logo + Dashboard + user icon & menu */}
      <Header currentPage="Dashboard" />

      <div className="flex min-h-[calc(100vh-4rem)]">
        {/* Left sidebar */}
        <aside className="hidden md:flex w-60 flex-col border-r border-slate-200 bg-white">
          <nav className="flex-1 px-3 py-4 text-sm">
            <SidebarItem label="Dashboard" active />
            <SidebarItem label="Experiments" href="/experiments"  active={false} />
            <SidebarItem label="Settings" href="/settings"  active={false} />
          </nav>
        </aside>

        {/* Main content area */}
        <section className="flex-1 bg-slate-50">
          {/* Title + New Experiment at top of body */}
          <div className="border-b border-slate-200 bg-white px-1 pb-1 pt-2 lg:px-8">
            <div className="flex items-start justify-between gap-4">
              <div className="space-y-0.5">
                <h1 className="text-lg font-semibold text-slate-900">
                  Model Jobs Dashboard
                </h1>
                <p className="text-[11px] text-slate-400">
                  Manage and track marketing mix modeling experiments.
                </p>
              </div>
              <button
                type="button"
                onClick={() => router.push('/model-setup')}
                className="inline-flex items-center gap-2 rounded-full bg-sky-600 px-4 py-2 text-xs font-medium text-white shadow-sm hover:bg-sky-700"
              >
                <span className="flex h-4 w-4 items-center justify-center rounded-full bg-white/15 text-xs">
                  +
                </span>
                New Experiment
              </button>
            </div>
          </div>

          {/* Body content */}
          <div className="space-y-6 px-4 py-6 lg:px-8 lg:py-8">
            {/* KPI cards */}
            <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
              {kpis.map((kpi) => (
                <KpiCard key={kpi.label} {...kpi} />
              ))}
            </div>

            {/* Charts row */}
            <div className="grid gap-4 lg:grid-cols-2">
              {/* Models trained over time (bar chart style) */}
              <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
                <div className="mb-4 flex items-center justify-between">
                  <h2 className="text-sm font-semibold text-slate-900">
                    Models Trained Over Time
                  </h2>
                </div>
                <div className="mt-2 flex h-52 items-end gap-4 border-t border-slate-100 pt-4">
                  {modelsTrained.map((m) => (
                    <div
                      key={m.month}
                      className="flex flex-1 flex-col items-center justify-end gap-2 text-[11px]"
                    >
                      <div className="flex h-full w-full items-end justify-center">
                        <div
                          className="w-7 rounded-md bg-sky-900"
                          style={{
                            height: `${(m.value / maxModels) * 100}%`,
                          }}
                        />
                      </div>
                      <span className="text-slate-400">{m.month}</span>
                    </div>
                  ))}
                </div>
              </div>

              {/* Average R² trend (simple line style) */}
              <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
                <div className="mb-4 flex items-center justify-between">
                  <h2 className="text-sm font-semibold text-slate-900">
                    Average R² Trend
                  </h2>
                </div>
                <div className="mt-2 h-52 border-t border-slate-100 pt-4">
                  <R2TrendChart data={r2Trend} />
                </div>
              </div>
            </div>

            {/* Recent experiments table */}
            <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
              <div className="mb-3 flex items-center justify-between">
                <h2 className="text-sm font-semibold text-slate-900">
                  Recent Experiments
                </h2>
              </div>
              <div className="overflow-x-auto">
                <table className="min-w-full border-collapse text-xs">
                  <thead>
                    <tr className="border-b border-slate-100 text-[11px] text-slate-400">
                      <th className="py-2 text-left font-medium">Model ID</th>
                      <th className="py-2 text-left font-medium">Created By</th>
                      <th className="py-2 text-left font-medium">Created Date</th>
                      <th className="py-2 text-left font-medium">Status</th>
                      <th className="py-2 text-right font-medium">Segments</th>
                      <th className="py-2 text-right font-medium">
                        Models Trained
                      </th>
                      <th className="py-2 text-right font-medium">Actions</th>
                    </tr>
                  </thead>
                  <tbody>
                    {recentExperiments.map((exp, index) => (
                      <tr
                        key={exp.id}
                        className={`border-b border-slate-100 ${
                          index === recentExperiments.length - 1 ? 'last:border-0' : ''
                        }`}
                      >
                        <td className="py-2 pr-2 text-[11px] font-medium text-sky-700">
                          {exp.id}
                        </td>
                        <td className="py-2 pr-2 text-[11px] text-slate-600">
                          {exp.createdBy}
                        </td>
                        <td className="py-2 pr-2 text-[11px] text-slate-500">
                          {exp.createdDate}
                        </td>
                        <td className="py-2 pr-2">
                          <StatusBadge status={exp.status} tone={exp.statusTone} />
                        </td>
                        <td className="py-2 pr-2 text-right text-[11px] text-slate-600">
                          {exp.segments}
                        </td>
                        <td className="py-2 pr-2 text-right text-[11px] text-slate-600">
                          {exp.modelsTrained}
                        </td>
                        <td className="py-2 pl-2 text-right">
                          <button className="inline-flex h-7 w-7 items-center justify-center rounded-full text-slate-400 hover:bg-slate-50">
                            <span className="h-1 w-1 rounded-full bg-slate-400" />
                            <span className="ml-0.5 h-1 w-1 rounded-full bg-slate-400" />
                            <span className="ml-0.5 h-1 w-1 rounded-full bg-slate-400" />
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        </section>
      </div>
    </main>
  );
}

function SidebarItem({
  label,
  href,
  active = false,
}: {
  label: string;
  href?: string;
  active?: boolean;
}) {
  const content = (
    <div
      className={`flex items-center gap-2 rounded-lg px-3 py-2 text-xs font-medium ${
        active
          ? 'bg-sky-50 text-sky-700'
          : 'text-slate-600 hover:bg-slate-50 hover:text-slate-900'
      }`}
    >
      <span>{label}</span>
    </div>
  );

  if (href && !active) {
    return (
      <Link href={href} className="block">
        {content}
      </Link>
    );
  }

  return content;
}

function KpiCard({
  label,
  value,
  helper,
  iconType,
}: {
  label: string;
  value: string;
  helper: string;
  iconType: 'doc' | 'pulse' | 'check' | 'clock';
}) {
  const iconBg =
    iconType === 'doc'
      ? 'bg-sky-50 text-sky-600'
      : iconType === 'pulse'
      ? 'bg-amber-50 text-amber-600'
      : iconType === 'check'
      ? 'bg-emerald-50 text-emerald-600'
      : 'bg-slate-50 text-slate-600';

  return (
    <div className="flex flex-col justify-between rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
      <div className="mb-4 flex items-start justify-between gap-2">
        <p className="text-[11px] font-medium text-slate-500">{label}</p>
        <div
          className={`flex h-8 w-8 items-center justify-center rounded-full ${iconBg} text-xs`}
        >
          {/* very simple icon shapes */}
          {iconType === 'doc' && (
            <span className="h-3 w-2.5 rounded-sm border border-current" />
          )}
          {iconType === 'pulse' && (
            <span className="h-3 w-4 border-b border-current" />
          )}
          {iconType === 'check' && (
            <span className="h-3 w-3 border-b-2 border-r-2 border-current rotate-45" />
          )}
          {iconType === 'clock' && (
            <span className="relative h-3 w-3 rounded-full border border-current">
              <span className="absolute left-1/2 top-1/2 h-1 w-0.5 -translate-x-1/2 -translate-y-full bg-current" />
            </span>
          )}
        </div>
      </div>
      <div>
        <p className="text-xl font-semibold text-slate-900">{value}</p>
        <p className="mt-1 text-[11px] text-slate-400">{helper}</p>
      </div>
    </div>
  );
}

function R2TrendChart({ data }: { data: { month: string; value: number }[] }) {
  const max = Math.max(...data.map((d) => d.value));
  const min = Math.min(...data.map((d) => d.value));
  const range = max - min || 0.01;

  return (
    <div className="flex h-full flex-col justify-between">
      <div className="relative h-40">
        <div className="absolute inset-x-0 top-1/4 border-t border-dashed border-slate-100" />
        <div className="absolute inset-x-0 top-1/2 border-t border-dashed border-slate-100" />
        <div className="absolute inset-x-0 top-3/4 border-t border-dashed border-slate-100" />
        <div className="absolute inset-0 flex items-end justify-between px-1">
          {data.map((point, index) => {
            if (index === 0) return null;
            const prev = data[index - 1];
            const x1 = ((index - 1) / (data.length - 1)) * 100;
            const x2 = (index / (data.length - 1)) * 100;
            const y1 = ((max - prev.value) / range) * 100;
            const y2 = ((max - point.value) / range) * 100;
            return (
              <svg
                key={`${prev.month}-${point.month}`}
                className="absolute inset-0"
                preserveAspectRatio="none"
              >
                <line
                  x1={`${x1}%`}
                  y1={`${y1}%`}
                  x2={`${x2}%`}
                  y2={`${y2}%`}
                  stroke="#0284c7"
                  strokeWidth="2"
                  strokeLinecap="round"
                />
              </svg>
            );
          })}
          {data.map((point, index) => {
            const x = (index / (data.length - 1)) * 100;
            const y = ((max - point.value) / range) * 100;
            return (
              <div
                key={point.month}
                className="absolute"
                style={{
                  left: `calc(${x}% - 6px)`,
                  top: `calc(${y}% - 6px)`,
                }}
              >
                <div className="h-2.5 w-2.5 rounded-full border border-white bg-sky-500 shadow-sm" />
              </div>
            );
          })}
        </div>
      </div>
      <div className="mt-3 flex justify-between text-[11px] text-slate-400">
        {data.map((d) => (
          <span key={d.month}>{d.month}</span>
        ))}
      </div>
    </div>
  );
}

function StatusBadge({
  status,
  tone,
}: {
  status: string;
  tone: 'blue' | 'green' | 'gray' | 'slate';
}) {
  const toneClasses =
    tone === 'blue'
      ? 'bg-sky-50 text-sky-700'
      : tone === 'green'
      ? 'bg-emerald-50 text-emerald-700'
      : tone === 'gray'
      ? 'bg-slate-100 text-slate-700'
      : 'bg-slate-50 text-slate-600';

  return (
    <span
      className={`inline-flex items-center rounded-full px-2 py-0.5 text-[11px] font-medium ${toneClasses}`}
    >
      {status}
    </span>
  );
}