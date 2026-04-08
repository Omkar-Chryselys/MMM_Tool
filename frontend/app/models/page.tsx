'use client';

import { useState, useEffect } from 'react';
import { useRouter } from 'next/navigation';
import Link from 'next/link';

const STORAGE_KEY_SAVED_MODELS = 'mmmSavedModels';
const PROJECT_ID = 'default';
const AUTH_STORAGE_KEY = 'mmmAuth';
const PAGE_SIZE = 20;

type SegmentInfo = { segmentId: string; segmentName: string; segmentValue: string };

type SavedModel = {
  id: string;
  name: string;
  savedAt: string;
  savedBy: string;
  projectId: string;
  channels: string[];
  segments: SegmentInfo[];
};

const MOCK_OTHER_MODELS: SavedModel[] = [
  {
    id: 'model-mock-1',
    name: 'Q4 Brand campaign mix',
    savedAt: new Date(Date.now() - 7 * 24 * 60 * 60 * 1000).toISOString(),
    savedBy: 'Alex',
    projectId: PROJECT_ID,
    channels: ['Paid Search Spend', 'Social Impressions', 'TV GRPs', 'Display Impressions'],
    segments: [
      { segmentId: 'region-east', segmentName: 'Region', segmentValue: 'East' },
      { segmentId: 'region-west', segmentName: 'Region', segmentValue: 'West' },
      { segmentId: 'region-north', segmentName: 'Region', segmentValue: 'North' },
      { segmentId: 'region-south', segmentName: 'Region', segmentValue: 'South' },
    ],
  },
  {
    id: 'model-mock-2',
    name: 'Holiday 2024 baseline',
    savedAt: new Date(Date.now() - 14 * 24 * 60 * 60 * 1000).toISOString(),
    savedBy: 'Sam',
    projectId: PROJECT_ID,
    channels: ['Paid Search Spend', 'Organic Search Visits', 'Email Sends', 'TV GRPs'],
    segments: [
      { segmentId: 'region-east', segmentName: 'Region', segmentValue: 'East' },
      { segmentId: 'region-west', segmentName: 'Region', segmentValue: 'West' },
    ],
  },
  {
    id: 'model-mock-3',
    name: 'Multi-touch attribution test',
    savedAt: new Date(Date.now() - 3 * 24 * 60 * 60 * 1000).toISOString(),
    savedBy: 'Jordan',
    projectId: PROJECT_ID,
    channels: ['Paid Search Spend', 'Social Impressions', 'Influencer Spend'],
    segments: [
      { segmentId: 'region-east', segmentName: 'Region', segmentValue: 'East' },
      { segmentId: 'region-west', segmentName: 'Region', segmentValue: 'West' },
      { segmentId: 'region-north', segmentName: 'Region', segmentValue: 'North' },
      { segmentId: 'region-south', segmentName: 'Region', segmentValue: 'South' },
    ],
  },
];

function formatDate(iso: string): string {
  const d = new Date(iso);
  const now = new Date();
  const diffMs = now.getTime() - d.getTime();
  const diffDays = Math.floor(diffMs / (24 * 60 * 60 * 1000));
  if (diffDays === 0) return 'Today';
  if (diffDays === 1) return 'Yesterday';
  if (diffDays < 7) return `${diffDays} days ago`;
  return d.toLocaleDateString();
}

export default function ModelsPage() {
  const router = useRouter();
  const [models, setModels] = useState<SavedModel[]>([]);
  const [mounted, setMounted] = useState(false);
  const [page, setPage] = useState(1);

  useEffect(() => {
    setMounted(true);
    const auth = typeof window !== 'undefined' ? sessionStorage.getItem(AUTH_STORAGE_KEY) : null;
    if (!auth) {
      router.replace('/login');
      return;
    }
    try {
      const raw = localStorage.getItem(STORAGE_KEY_SAVED_MODELS);
      let list: SavedModel[] = raw ? JSON.parse(raw) : [];
      const forProject = list.filter((m) => m.projectId === PROJECT_ID);
      if (forProject.length === 0) {
        list = MOCK_OTHER_MODELS;
        localStorage.setItem(STORAGE_KEY_SAVED_MODELS, JSON.stringify(list));
      } else {
        list = forProject;
      }
      setModels(list.sort((a, b) => new Date(b.savedAt).getTime() - new Date(a.savedAt).getTime()));
    } catch {
      setModels(MOCK_OTHER_MODELS);
    }
  }, []);

  const totalPages = Math.max(1, Math.ceil(models.length / PAGE_SIZE));
  const start = (page - 1) * PAGE_SIZE;
  const pageModels = models.slice(start, start + PAGE_SIZE);

  if (!mounted) {
    return (
      <main className="min-h-screen bg-slate-950 flex items-center justify-center">
        <span className="text-slate-400">Loading…</span>
      </main>
    );
  }

  return (
    <main className="min-h-screen bg-slate-950 text-slate-50">
      <div className="mx-auto w-full max-w-4xl px-4 py-8">
        <div className="mb-8 flex flex-wrap items-center justify-between gap-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.2em] text-indigo-300/90">MMM Tool</p>
            <h1 className="mt-1 text-2xl font-bold tracking-tight text-slate-50">Saved models</h1>
            <p className="mt-1 text-sm text-slate-400">
              Models saved for this project (read-only). {models.length} total.
            </p>
          </div>
          <div className="flex gap-2">
            <Link
              href="/home"
              className="rounded-lg border border-slate-700 bg-slate-800/80 px-4 py-2 text-sm font-medium text-slate-200 hover:bg-slate-700"
            >
              ← Workspace
            </Link>
            <Link
              href="/dashboard"
              className="rounded-lg border border-slate-700 bg-slate-800/80 px-4 py-2 text-sm font-medium text-slate-200 hover:bg-slate-700"
            >
              Dashboard
            </Link>
          </div>
        </div>

        <ul className="space-y-4">
          {pageModels.map((model) => (
            <li
              key={model.id}
              className="rounded-2xl border border-slate-800 bg-gradient-to-br from-slate-900/80 to-slate-900/40 p-5 shadow-xl hover:border-slate-700 transition"
            >
              <div className="flex flex-wrap items-start justify-between gap-4">
                <div>
                  <h2 className="text-lg font-semibold text-slate-100">{model.name}</h2>
                  <p className="mt-1 text-sm text-slate-400">
                    Saved by <span className="text-slate-300 font-medium">{model.savedBy}</span>
                    <span className="mx-2 text-slate-600">·</span>
                    <span className="text-slate-500">{formatDate(model.savedAt)}</span>
                  </p>
                  <div className="mt-3 flex flex-wrap gap-2">
                    <span className="inline-flex items-center rounded-full bg-slate-800 px-2.5 py-0.5 text-xs font-medium text-slate-300">
                      {model.channels.length} channel{model.channels.length !== 1 ? 's' : ''}
                    </span>
                    <span className="inline-flex items-center rounded-full bg-slate-800 px-2.5 py-0.5 text-xs font-medium text-slate-300">
                      {model.segments.length} segment{model.segments.length !== 1 ? 's' : ''}
                    </span>
                  </div>
                  {model.channels.length > 0 && (
                    <p className="mt-2 text-xs text-slate-500 truncate max-w-xl" title={model.channels.join(', ')}>
                      {model.channels.join(', ')}
                    </p>
                  )}
                </div>
                <div className="flex items-center gap-2 shrink-0">
                  <button
                    type="button"
                    onClick={() => router.push('/model-setup')}
                    className="rounded-lg bg-indigo-500 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-400 focus:outline-none focus:ring-2 focus:ring-indigo-400 focus:ring-offset-2 focus:ring-offset-slate-950"
                  >
                    Open
                  </button>
                </div>
              </div>
            </li>
          ))}
        </ul>

        {models.length > PAGE_SIZE && (
          <div className="mt-6 flex items-center justify-between gap-4 border-t border-slate-800 pt-4">
            <p className="text-xs text-slate-500">
              Showing {start + 1}–{Math.min(start + PAGE_SIZE, models.length)} of {models.length} saved models
            </p>
            <div className="flex items-center gap-1">
              <button
                type="button"
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                disabled={page <= 1}
                className="rounded-lg border border-slate-700 bg-slate-800 px-3 py-1.5 text-xs font-medium text-slate-300 hover:bg-slate-700 disabled:opacity-50 disabled:cursor-not-allowed"
              >
                Previous
              </button>
              <span className="px-3 py-1.5 text-xs text-slate-400">
                Page {page} of {totalPages}
              </span>
              <button
                type="button"
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                disabled={page >= totalPages}
                className="rounded-lg border border-slate-700 bg-slate-800 px-3 py-1.5 text-xs font-medium text-slate-300 hover:bg-slate-700 disabled:opacity-50 disabled:cursor-not-allowed"
              >
                Next
              </button>
            </div>
          </div>
        )}

        {models.length === 0 && (
          <div className="rounded-2xl border border-dashed border-slate-700 bg-slate-900/30 p-12 text-center">
            <p className="text-slate-400">No saved models for this project yet.</p>
            <p className="mt-1 text-sm text-slate-500">Save a model from the dashboard to see it here.</p>
            <Link
              href="/dashboard"
              className="mt-4 inline-block rounded-lg bg-indigo-500 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-400"
            >
              Go to dashboard
            </Link>
          </div>
        )}
      </div>
    </main>
  );
}
