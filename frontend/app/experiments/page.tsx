'use client';

import { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import axios from 'axios';
import Header from '../components/Header';
import Link from 'next/link';

const AUTH_STORAGE_KEY = 'mmmAuth';
const S3_FILES_CACHE_KEY = 'mmmS3FilesCache';
const API = process.env.NEXT_PUBLIC_API_URL;

type User = {
  username: string;
  name: string;
};

type Experiment = {
  id: string;
  model_name: string;
  user_id: string;
  run_status: string;
  createdDate: string;
  segments: number;
  // modelsTrained: number;
  statusTone: 'blue' | 'green' | 'gray' | 'slate';
};

export default function AllExperimentsPage() {
  const router = useRouter();
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const [experiments, setExperiments] = useState<Experiment[]>([]);
  const [refreshing, setRefreshing] = useState(false);
  const [showNewExperimentModal, setShowNewExperimentModal] = useState(false);
  const [newExperimentName, setNewExperimentName] = useState('');
  const [creatingExperiment, setCreatingExperiment] = useState(false);
  const [createError, setCreateError] = useState<string | null>(null);

  // Auth guard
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

  // Status tone
  const getStatusTone = (status: string): 'blue' | 'green' | 'gray' | 'slate' => {
    const s = (status || '').toLowerCase();
    if (s.includes('running')) return 'blue';
    if (s.includes('success')) return 'green';
    if (s.includes('pending') || s.includes('done')) return 'gray';
    return 'slate';
  };

  // Fetch experiments
  const fetchExperiments = async () => {
    if (!user) return;
    setRefreshing(true);
    try {
      const res = await axios.get(`${API}/jobs`);
      const data = res.data;
      const experimentList: Experiment[] = Array.isArray(data) ? data : (data.experiments || []);

      const formattedExperiments = experimentList.map((exp) => ({
        ...exp,
        model_status: exp.run_status || 'Unknown',
        statusTone: getStatusTone(exp.run_status || 'Unknown'),
      }));

      setExperiments(formattedExperiments);
    } catch (error) {
      console.error('Error fetching experiments:', error);
      setExperiments([]);
    } finally {
      setRefreshing(false);
    }
  };

  // Handle Model ID click - navigate to Brand & Context first
  const handleModelIdClick = async (experimentId: string, modelName: string) => {
    // Preload latest saved setup so model-setup can hydrate immediately
    try {
      const res = await axios.get(`${API}/jobs`, {
        params: { model_id: experimentId, experimentId },
      });
      const modelSetup = res?.data?.model_setup;
      if (modelSetup) {
        sessionStorage.setItem('mmmPayload', JSON.stringify(modelSetup));
      }
    } catch (err) {
      console.error('Failed to fetch model setup from /jobs:', err);
    }
    router.push(
      `/brand-context?experimentId=${encodeURIComponent(experimentId)}&modelName=${encodeURIComponent(modelName)}`,
    );
  };

  // New Experiment
  const handleCreateExperiment = async () => {
    if (!user || !newExperimentName.trim() || creatingExperiment) return;
    setCreatingExperiment(true);
    setCreateError(null);
    try {
      const modelName = newExperimentName.trim();
      const now = new Date().toISOString();

      const payload = {
        experiment: {
          id: null,
          model_name: modelName,
          user_id: user.username,
          createdDate: now,
          run_status: 'draft',
        },
        setupPayload: {
          user_id: user.username,
          run_id: null,
          input_file_name: null,
          selectedChannels: [],
          selectedDependents: [],
          selectedControls: [],
          selectedSegments: [],
          salesLag: 0,
          salesUnitPrice: 0,
          channelCostPerUnit: {},
          channelConfigs: {},
          segmentChannelConfigs: {},
          bulkTransformation: 'neg exp',
          bulkAdstockMonths: 3,
          bulkDecayMin: 0.2,
          bulkDecayMax: 0.5,
          bulkCurvatureMin: 0.4,
          bulkCurvatureMax: 0.7,
          configScope: 'default',
        },
        resultsContext: {
          view: 'results',
          hasReachedResults: false,
          hasReachedImpact: false,
          hasReachedDashboard: false,
          impactChannels: [],
          segments: [],
        },
      };

      const res = await axios.post(`${API}/create-experiment`, {
        user_id: user.username,
        model_name: modelName,
        payload,
      });

      setShowNewExperimentModal(false);
      setNewExperimentName('');
      router.push(
        `/brand-context?experimentId=${encodeURIComponent(
          res.data.id,
        )}&modelName=${encodeURIComponent(modelName)}`
      );
    } catch (error) {
      console.error('Error creating experiment:', error);
      setCreateError('Failed to create experiment. Please try again.');
    } finally {
      setCreatingExperiment(false);
    }
  };

  // Initial load
  useEffect(() => {
    if (!loading && user) {
      fetchExperiments();
    }
  }, [loading, user]);

  // Prefetch S3 files so brand-context dataset list can render instantly.
  useEffect(() => {
    if (!user || !API) return;
    axios
      .get(`${API}/s3-files`)
      .then((res) => {
        if (Array.isArray(res.data)) {
          sessionStorage.setItem(S3_FILES_CACHE_KEY, JSON.stringify(res.data));
        }
      })
      .catch(() => {
        // ignore prefetch failures; brand-context will fetch again
      });
  }, [user]);

  if (loading) {
    return (
      <main className="min-h-screen bg-slate-50 flex items-center justify-center">
        <p className="text-sm text-slate-500">Loading experiments…</p>
      </main>
    );
  }

  return (
    <main className="min-h-screen bg-slate-50 text-slate-900">
      <Header currentPage="Experiments" />

      <div className="flex min-h-[calc(100vh-4rem)]">
        {/* Left sidebar */}
        <aside className="hidden md:flex w-60 flex-col border-r border-slate-200 bg-white">
          <nav className="flex-1 px-3 py-4 text-sm">
            <div className="flex items-center gap-2 rounded-lg px-3 py-2 text-xs font-medium bg-sky-50 text-sky-700">
              <span>Models</span>
            </div>
            <Link href="/settings">
              <div className="flex items-center gap-2 rounded-lg px-3 py-2 text-xs font-medium text-slate-600 hover:bg-slate-50 hover:text-slate-900">
                <span>Settings</span>
              </div>
            </Link>
          </nav>
        </aside>

        {/* Main content */}
        <section className="flex-1 bg-slate-50">
          {/* Header */}
          <div className="border-b border-slate-200 bg-white px-1 pb-1 pt-2 lg:px-8">
            <div className="flex items-start justify-between gap-4">
              <div className="space-y-0.5">
                <h1 className="text-lg font-semibold text-slate-900">All Experiments</h1>
                <p className="text-[11px] text-slate-400">
                  View and manage all marketing mix modeling experiments.
                </p>
              </div>
              <div className="flex items-center gap-2">
                <Link
                  href="/home"
                  className="hidden md:inline-flex items-center rounded-full border border-slate-200 bg-white px-3 py-1.5 text-[11px] font-medium text-slate-600 hover:bg-slate-50"
                >
                  ← Back to Workspace
                </Link>
                <button
                  type="button"
                  onClick={() => {
                    setShowNewExperimentModal(true);
                    setCreateError(null);
                  }}
                  className="inline-flex items-center gap-2 rounded-full bg-sky-600 px-4 py-2 text-xs font-medium text-white shadow-sm hover:bg-sky-700"
                >
                  <span className="flex h-4 w-4 items-center justify-center rounded-full bg-white/15 text-xs">
                    +
                  </span>
                  New Model
                </button>
              </div>
            </div>
          </div>

          {/* Table content */}
          <div className="p-4 lg:p-8">
            <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
              <div className="mb-6 flex items-center justify-between">
                <h2 className="text-lg font-semibold text-slate-900">
                  Experiments ({experiments.length})
                </h2>
                <button
                  onClick={fetchExperiments}
                  disabled={refreshing}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-slate-100 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-200 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
                >
                  <svg
                    className={`h-3.5 w-3.5 ${refreshing ? 'animate-spin' : ''}`}
                    fill="none"
                    viewBox="0 0 24 24"
                  >
                    <path
                      stroke="currentColor"
                      strokeWidth={2.5}
                      strokeLinecap="round"
                      strokeLinejoin="round"
                      d="M20 7l-8-4-8 4m16 0l-8 4m8-4v6a2 2 0 01-2 2H6a2 2 0 01-2-2V7m16 0v6a2 2 0 01-2 2H6a2 2 0 01-2-2V7"
                    />
                  </svg>
                  {refreshing ? 'Refreshing...' : 'Refresh'}
                </button>
              </div>

              <div className="overflow-x-auto">
                <table className="min-w-full divide-y divide-slate-100">
                  <thead className="bg-slate-50">
                    <tr className="text-[12px] text-slate-500 uppercase tracking-wider">
                      <th className="px-6 py-3 text-left font-medium">Model ID</th>
                      <th className="px-6 py-3 text-left font-medium">Model Name</th>
                      <th className="px-6 py-3 text-left font-medium">Created By</th>
                      <th className="px-6 py-3 text-left font-medium">Created Date</th>
                      <th className="px-6 py-3 text-left font-medium">Status</th>
                      <th className="px-6 py-3 text-right font-medium">Segments</th>
                      {/* <th className="px-6 py-3 text-right font-medium">Models Trained</th> */}
                      <th className="px-6 py-3 text-right font-medium">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {experiments.map((exp) => (
                      <tr key={exp.id} className="hover:bg-slate-50 transition-colors">
                        <td className="px-6 py-4 text-sm font-medium text-sky-700">
                          <button
                            onClick={() => handleModelIdClick(exp.id, exp.model_name)}
                            className="hover:underline cursor-pointer text-sky-700 focus:outline-none focus:ring-2 focus:ring-sky-500 focus:ring-offset-2"
                          >
                            {exp.id}
                          </button>
                        </td>
                        <td className="px-6 py-4 text-sm text-slate-600">{exp.model_name}</td>
                        <td className="px-6 py-4 text-sm text-slate-600">{exp.user_id}</td>
                        <td className="px-6 py-4 text-sm text-slate-500">{exp.createdDate}</td>
                        <td className="px-6 py-4">
                          <StatusBadge status={exp.run_status} tone={exp.statusTone} />
                        </td>
                        <td className="px-6 py-4 text-right text-sm text-slate-600">
                          {exp.segments}
                        </td>
                        {/* <td className="px-6 py-4 text-right text-sm text-slate-600">
                          {exp.modelsTrained.toLocaleString()}
                        </td> */}
                        <td className="px-6 py-4 text-right">
                          <div className="flex items-center justify-end gap-1">
                            <button className="inline-flex h-8 w-8 items-center justify-center rounded-lg text-slate-400 hover:bg-slate-100 hover:text-slate-600 transition-colors">
                              <span className="sr-only">View</span>
                              <svg
                                className="h-4 w-4"
                                fill="none"
                                stroke="currentColor"
                                viewBox="0 0 24 24"
                              >
                                <path
                                  strokeLinecap="round"
                                  strokeLinejoin="round"
                                  strokeWidth={2}
                                  d="M15 12a3 3 0 11-6 0 3 3 0 016 0z"
                                />
                                <path
                                  strokeLinecap="round"
                                  strokeLinejoin="round"
                                  strokeWidth={2}
                                  d="M2.458 12C3.732 7.943 7.523 5 12 5c4.478 0 8.268 2.943 9.542 7-1.274 4.057-5.064 7-9.542 7-4.477 0-8.268-2.943-9.542-7z"
                                />
                              </svg>
                            </button>
                            <button className="inline-flex h-8 w-8 items-center justify-center rounded-lg text-slate-400 hover:bg-slate-100 hover:text-slate-600 transition-colors">
                              <span className="sr-only">More</span>
                              <div className="flex items-center gap-0.5">
                                <span className="h-1 w-1 rounded-full bg-slate-400" />
                                <span className="h-1 w-1 rounded-full bg-slate-400" />
                                <span className="h-1 w-1 rounded-full bg-slate-400" />
                              </div>
                            </button>
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              {experiments.length === 0 && !refreshing && (
                <div className="text-center py-12">
                  <div className="mx-auto h-16 w-16 rounded-2xl bg-slate-100 flex items-center justify-center mb-4">
                    <svg
                      className="h-8 w-8 text-slate-400"
                      fill="none"
                      stroke="currentColor"
                      viewBox="0 0 24 24"
                    >
                      <path
                        strokeLinecap="round"
                        strokeLinejoin="round"
                        strokeWidth={2}
                        d="M9 5H7a2 2 0 00-2 2v10a2 2 0 002 2h8a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2"
                      />
                    </svg>
                  </div>
                  <h3 className="text-lg font-medium text-slate-900 mb-1">No experiments yet</h3>
                  <p className="text-sm text-slate-500 mb-4">
                    Get started by creating your first experiment.
                  </p>
                  <button
                    type="button"
                    onClick={() => {
                      setShowNewExperimentModal(true);
                      setCreateError(null);
                    }}
                    className="inline-flex items-center gap-2 rounded-full bg-sky-600 px-4 py-2 text-sm font-medium text-white shadow-sm hover:bg-sky-700"
                  >
                    <span className="flex h-4 w-4 items-center justify-center rounded-full bg-white/15 text-xs">
                      +
                    </span>
                    Create First Experiment
                  </button>
                </div>
              )}
            </div>
          </div>

          {/* New Experiment Modal */}
          {showNewExperimentModal && (
            <div className="fixed inset-0 z-40 flex items-center justify-center bg-slate-900/40 backdrop-blur-sm">
              <div className="w-full max-w-sm rounded-2xl border border-slate-200 bg-white p-6 shadow-xl">
                <h2 className="text-sm font-semibold text-slate-900">Create new Model</h2>
                <p className="mt-1 text-xs text-slate-500">
                  Give your model a short, descriptive name.
                </p>
                <div className="mt-4 space-y-2">
                  <label className="block text-xs font-medium text-slate-700">
                    Model name
                  </label>
                  <input
                    type="text"
                    value={newExperimentName}
                    onChange={(e) => setNewExperimentName(e.target.value)}
                    placeholder="e.g. Q2 Always-on vs Burst"
                    className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-sky-500 focus:outline-none focus:ring-2 focus:ring-sky-500/40"
                  />
                  {createError && (
                    <p className="text-xs text-amber-600">{createError}</p>
                  )}
                </div>
                <div className="mt-6 flex items-center justify-end gap-2">
                  <button
                    type="button"
                    onClick={() => {
                      if (creatingExperiment) return;
                      setShowNewExperimentModal(false);
                      setNewExperimentName('');
                      setCreateError(null);
                    }}
                    className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                  >
                    Cancel
                  </button>
                  <button
                    type="button"
                    onClick={handleCreateExperiment}
                    disabled={!newExperimentName.trim() || creatingExperiment}
                    className="inline-flex items-center gap-2 rounded-lg bg-sky-600 px-4 py-1.5 text-xs font-semibold text-white shadow-sm hover:bg-sky-700 disabled:cursor-not-allowed disabled:bg-slate-300 disabled:text-slate-500"
                  >
                    {creatingExperiment && (
                      <span className="h-3 w-3 animate-spin rounded-full border-2 border-white border-t-transparent" />
                    )}
                    {creatingExperiment ? 'Creating…' : 'OK'}
                  </button>
                </div>
              </div>
            </div>
          )}
        </section>
      </div>
    </main>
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
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ${toneClasses}`}
    >
      {status}
    </span>
  );
}
