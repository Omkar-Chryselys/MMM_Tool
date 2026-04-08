'use client';

import { useEffect, useRef, useState } from 'react';
import { useRouter } from 'next/navigation';
import Link from 'next/link';
import Image from 'next/image';
import Header from '../components/Header'; 
import axios from 'axios';

const AUTH_STORAGE_KEY = 'mmmAuth';
const STORAGE_KEY_SAVED_MODELS = 'mmmSavedModels';
const PROJECT_ID = 'default';
const API = process.env.NEXT_PUBLIC_API_URL;

export default function HomePage() {
  const router = useRouter();
  const [savedCount, setSavedCount] = useState(0);
  const [authChecked, setAuthChecked] = useState(false);
  const [user, setUser] = useState<string | null>(null);
  const [showNewModelModal, setShowNewModelModal] = useState(false);
  const [newModelName, setNewModelName] = useState('');
  const [creatingModel, setCreatingModel] = useState(false);
  const [createError, setCreateError] = useState<string | null>(null);
  const [modelId, setModelId] = useState<string | null>(null);
  const [uploadingCsv, setUploadingCsv] = useState(false);
  const [uploadStatus, setUploadStatus] = useState<string | null>(null);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [totalS3Files, setTotalS3Files] = useState<number>(0);
  const [showDatasetsModal, setShowDatasetsModal] = useState(false);
  const [datasetsLoading, setDatasetsLoading] = useState(false);
  const [datasetsError, setDatasetsError] = useState<string | null>(null);
  const [datasetSearch, setDatasetSearch] = useState('');
  const [datasets, setDatasets] = useState<
    {
      filename: string;
      filename_with_ext: string;
      no_of_numeric_columns: number;
      no_of_categorical_columns: number;
      no_of_string_columns: number;
      file_updated_date: string;
      file_size_mb: number;
      total_rows: number;
      total_columns: number;
    }[]
  >([]);
  const csvInputRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    if (typeof window === 'undefined') return;

    const storedAuth = sessionStorage.getItem(AUTH_STORAGE_KEY);
    if (!storedAuth) {
      router.replace('/login');
      return;
    }

    try {
      const parsed = JSON.parse(storedAuth);
      setUser(parsed.username);
    } catch {
      router.replace('/login');
      return;
    }

    try {
      const raw = localStorage.getItem(STORAGE_KEY_SAVED_MODELS);
      const list = raw ? JSON.parse(raw) : [];
      const forProject = list.filter((m: { projectId: string }) => m.projectId === PROJECT_ID);
      setSavedCount(forProject.length);
    } catch {
      setSavedCount(0);
    }

    setAuthChecked(true);
  }, [router]);

  useEffect(() => {
    if (!authChecked || !API) return;
    const fetchS3FilesSummary = async () => {
      try {
        const res = await axios.get(`${API}/s3-files-summary`);
        const total = res?.data?.total_files;
        setTotalS3Files(typeof total === 'number' ? total : 0);
      } catch (error) {
        console.error('Failed to fetch s3 files summary:', error);
        setTotalS3Files(0);
      }
    };
    fetchS3FilesSummary();
  }, [authChecked]);

  const fetchS3Files = async (opts?: { silent?: boolean }) => {
    if (!API) return;
    const silent = Boolean(opts?.silent);
    if (!silent) {
      setDatasetsLoading(true);
      setDatasetsError(null);
    }
    try {
      const res = await axios.get(`${API}/s3-files`);
      const list = Array.isArray(res.data) ? res.data : [];
      setDatasets(list);
    } catch (error) {
      console.error('Failed to fetch s3 files:', error);
      if (!silent) setDatasetsError('Failed to load datasets.');
    } finally {
      if (!silent) setDatasetsLoading(false);
    }
  };

  // Prefetch datasets so modal opens instantly.
  useEffect(() => {
    if (!authChecked || !API) return;
    fetchS3Files({ silent: true });
  }, [authChecked]);

  const handleOpenDatasetsModal = async () => {
    setShowDatasetsModal(true);
    // If not prefetched yet, fetch with loader; otherwise just refresh quietly.
    if (datasets.length === 0) {
      await fetchS3Files();
      return;
    }
    fetchS3Files({ silent: true });
  };

  const handleLogout = () => {
    sessionStorage.removeItem(AUTH_STORAGE_KEY);
    router.push('/login');
  };

  const handleCreateModel = async () => {
    if (!user || !newModelName.trim() || creatingModel) return;
    setCreatingModel(true);
    setCreateError(null);
    try {
      const modelName = newModelName.trim();
      const now = new Date().toISOString();

      const payload = {
        experiment: {
          id: null,
          model_name: modelName,
          user_id: user,
          createdDate: now,
          status: 'draft',
        },
        setupPayload: {
          user_id: user,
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
        user_id: user,
        model_name: modelName,
        payload,
      });
      setShowNewModelModal(false);
      setNewModelName('');
      setModelId(res.data.id);
      router.push(
        `/brand-context?experimentId=${encodeURIComponent(res.data.id)}&modelName=${encodeURIComponent(modelName)}`,
      );
    } catch (error) {
      console.error('Error creating model:', error);
      setCreateError('Failed to start new model. Please try again.');
    } finally {
      setCreatingModel(false);
    }
  };

  const handleCsvUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    setUploadError(null);
    setUploadStatus(null);

    if (!/\.csv$/i.test(file.name)) {
      setUploadError('Please select a CSV file.');
      e.target.value = '';
      return;
    }

    setUploadingCsv(true);
    try {
      const formData = new FormData();
      formData.append('file', file);
      if (user) formData.append('user_id', user);

      await axios.post(`${API}/upload-s3`, formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
      });

      setUploadStatus(`${file.name} uploaded successfully.`);
    } catch (error) {
      console.error('CSV upload failed:', error);
      setUploadError('Failed to upload CSV to S3. Please try again.');
    } finally {
      setUploadingCsv(false);
      e.target.value = '';
    }
  };

  if (!authChecked) {
    return (
      <main className="min-h-screen bg-slate-50 flex items-center justify-center">
        <span className="text-slate-500 text-sm">Loading…</span>
      </main>
    );
  }

  const userInitial = (user || '?').charAt(0).toUpperCase();

  return (
    <main className="min-h-screen bg-slate-50 text-slate-900">
      <Header currentPage="Home Page" />

      <div className="min-h-[calc(100vh-4rem)] bg-slate-50">
        {/* Main content */}
        <section>
          {/* <div className="px-4 pb-4 pt-5 lg:px-8 border-b border-slate-200 bg-white">
            <div className="flex items-start justify-between gap-4">
              <div>
                <h1 className="text-lg font-semibold text-slate-900">Workspace</h1>
                <p className="mt-1 text-xs sm:text-sm text-slate-500">
                  Choose a workspace tile to start a new experiment, inspect runs, or review models.
                </p>
              </div>
            </div>
          </div> */}

          <div className="px-4 py-8 lg:px-8 bg-white">
            <div className="mx-auto max-w-4xl">
              {/* Dataset upload section (light theme to match home page) */}
              <div className="mb-6 rounded-2xl border border-slate-200 bg-gradient-to-br from-white to-slate-50 p-5 shadow-sm">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <h2 className="text-xl font-semibold text-slate-900">
                      One model. Multiple scenarios. Better budget decisions.
                    </h2>
                    <p className="mt-1 text-sm text-slate-600">
                      MMM estimates how your channels drive outcomes, then helps optimize spend and scenarios.
                    </p>
                  </div>
                </div>

                <div className="mt-5 rounded-xl border border-slate-200 bg-white p-4">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div>
                      <p className="text-lg font-semibold text-slate-900">Upload datasets</p>
                      <p className="text-sm text-slate-600">
                        Add datasets from S3 or from your computer. They will be available when you create a new model.
                      </p>
                    </div>
                    <button
                      type="button"
                      onClick={handleOpenDatasetsModal}
                      className="rounded-lg border border-slate-300 bg-slate-50 px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-100"
                    >
                      View all datasets ({totalS3Files})
                    </button>
                  </div>

                  <div className="mt-4 border-t border-slate-200 pt-4">
                    <input
                      ref={csvInputRef}
                      type="file"
                      accept=".csv,text/csv"
                      onChange={handleCsvUpload}
                      className="hidden"
                    />
                    <button
                      type="button"
                      onClick={() => csvInputRef.current?.click()}
                      disabled={uploadingCsv}
                      className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white shadow-sm hover:bg-indigo-500"
                    >
                      {uploadingCsv ? 'Uploading…' : 'Choose CSV file'}
                    </button>
                    <p className="mt-2 text-xs text-slate-500">
                      CSV only. First row = headers. Columns are inferred as numeric or categorical.
                    </p>
                    {uploadStatus && (
                      <p className="mt-1 text-xs text-emerald-600">{uploadStatus}</p>
                    )}
                    {uploadError && (
                      <p className="mt-1 text-xs text-amber-600">{uploadError}</p>
                    )}
                  </div>
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-5">
                {/* Start new model */}
                <button
                  type="button"
                  onClick={() => {
                    setShowNewModelModal(true);
                    setCreateError(null);
                  }}
                  className="group h-40 w-full text-left rounded-2xl border border-slate-200 bg-gradient-to-br from-slate-50 to-slate-100 p-5 shadow-sm transition hover:border-sky-400 hover:shadow-md flex flex-col justify-between"
                >
                  <div>
                    <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-sky-500">
                      Model setup
                    </p>
                    <h2 className="mt-2 text-lg font-semibold text-slate-900">
                      Start new model
                    </h2>
                    <p className="mt-2 text-sm text-slate-600">
                      Upload a dataset, configure variables, and run a new MMM experiment.
                    </p>
                  </div>
                  {/* <div className="flex items-center justify-between text-xs text-slate-500 mt-3">
                    <span>Guided 3-step flow</span>
                    <span className="text-2xl text-slate-400 group-hover:text-sky-500">
                      →
                    </span>
                  </div> */}
                </button>

                {/* Jobs */}
                <Link
                  href="/experiments"
                  className="group h-40 rounded-2xl border border-slate-200 bg-gradient-to-br from-slate-50 to-slate-100 p-5 shadow-sm transition hover:border-slate-400 hover:shadow-md flex flex-col justify-between"
                >
                  <div>
                    <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-slate-500">
                      Models
                    </p>
                    <h2 className="mt-2 text-lg font-semibold text-slate-900">
                      Jobs
                    </h2>
                    <p className="mt-2 text-sm text-slate-600">
                      View and manage runs that are in progress or not yet saved.
                    </p>
                  </div>
                  {/* <div className="flex items-center justify-between text-xs text-slate-500 mt-3">
                    <span>Monitor run status</span>
                    <span className="text-2xl text-slate-400 group-hover:text-slate-600">
                      →
                    </span>
                  </div> */}
                </Link>

                {/* Saved models */}
                <Link
                  href="/models"
                  className="group h-40 rounded-2xl border border-slate-200 bg-gradient-to-br from-slate-50 to-slate-100 p-5 shadow-sm transition hover:border-slate-400 hover:shadow-md flex flex-col justify-between"
                >
                  <div>
                    <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-slate-500">
                      Library
                    </p>
                    <h2 className="mt-2 text-lg font-semibold text-slate-900">
                      Saved models
                    </h2>
                    <p className="mt-2 text-sm text-slate-600">
                      {savedCount === 0
                        ? 'No saved models yet. Runs you save will appear here.'
                        : `${savedCount} saved model${savedCount !== 1 ? 's' : ''} available (read-only).`}
                    </p>
                  </div>
                  {/* <div className="flex items-center justify-between text-xs text-slate-500 mt-3">
                    <span>Browse historical runs</span>
                    <span className="text-2xl text-slate-400 group-hover:text-slate-600">
                      →
                    </span>
                  </div> */}
                </Link>

                {/* Latest results */}
                <Link
                  href="/model-results"
                  className="group h-40 rounded-2xl border border-slate-200 bg-gradient-to-br from-slate-50 to-slate-100 p-5 shadow-sm transition hover:border-emerald-400 hover:shadow-md flex flex-col justify-between"
                >
                  <div>
                    <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-slate-500">
                      Insights
                    </p>
                    <h2 className="mt-2 text-lg font-semibold text-slate-900">
                      Latest results & impact
                    </h2>
                    <p className="mt-2 text-sm text-slate-600">
                      Jump directly into coefficients, impact, and ROI views for your most recent run.
                    </p>
                  </div>
                  {/* <div className="flex items-center justify-between text-xs text-slate-500 mt-3">
                    <span>Results & dashboards</span>
                    <span className="text-2xl text-slate-400 group-hover:text-emerald-500">
                      →
                    </span>
                  </div> */}
                </Link>
              </div>
            </div>
          </div>
          {showNewModelModal && (
            <div className="fixed inset-0 z-40 flex items-center justify-center bg-slate-900/40 backdrop-blur-sm">
              <div className="w-full max-w-sm rounded-2xl border border-slate-200 bg-white p-6 shadow-xl">
                <h2 className="text-sm font-semibold text-slate-900">
                  Start new model
                </h2>
                <p className="mt-1 text-xs text-slate-500">
                  Give your new model a short, descriptive name.
                </p>
                <div className="mt-4 space-y-2">
                  <label className="block text-xs font-medium text-slate-700">
                    Model name
                  </label>
                  <input
                    type="text"
                    value={newModelName}
                    onChange={(e) => setNewModelName(e.target.value)}
                    placeholder="e.g. FY26 Global Baseline"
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
                      if (creatingModel) return;
                      setShowNewModelModal(false);
                      setNewModelName('');
                      setCreateError(null);
                    }}
                    className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                  >
                    Cancel
                  </button>
                  <button
                    type="button"
                    onClick={handleCreateModel}
                    disabled={!newModelName.trim() || creatingModel}
                    className="inline-flex items-center gap-2 rounded-lg bg-sky-600 px-4 py-1.5 text-xs font-semibold text-white shadow-sm hover:bg-sky-700 disabled:cursor-not-allowed disabled:bg-slate-300 disabled:text-slate-500"
                  >
                    {creatingModel && (
                      <span className="h-3 w-3 animate-spin rounded-full border-2 border-white border-t-transparent" />
                    )}
                    {creatingModel ? 'Creating…' : 'OK'}
                  </button>
                </div>
              </div>
            </div>
          )}

          {showDatasetsModal && (
            <div className="fixed inset-0 z-40 flex items-center justify-center bg-slate-900/40 backdrop-blur-sm p-4">
              <div className="w-full max-w-4xl rounded-2xl border border-slate-200 bg-white shadow-xl">
                <div className="flex items-start justify-between gap-4 border-b border-slate-200 p-5">
                  <div>
                    <h2 className="text-2xl font-semibold text-slate-900">Datasets</h2>
                    <p className="mt-1 text-sm text-slate-600">
                      All datasets available for modeling. Select one when creating a new model.
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => setShowDatasetsModal(false)}
                    className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                  >
                    Close
                  </button>
                </div>

                <div className="p-5">
                  <input
                    type="text"
                    value={datasetSearch}
                    onChange={(e) => setDatasetSearch(e.target.value)}
                    placeholder="Search by name or file..."
                    className="w-full rounded-xl border border-slate-300 bg-white px-4 py-3 text-sm text-slate-900 placeholder:text-slate-400 focus:border-sky-500 focus:outline-none focus:ring-2 focus:ring-sky-500/30"
                  />

                  <div className="mt-4 rounded-xl border border-slate-200">
                    <div className="border-b border-slate-200 bg-slate-50 px-4 py-3">
                      <p className="text-xs font-semibold uppercase tracking-[0.18em] text-slate-500">
                        {datasets.length} datasets
                      </p>
                    </div>

                    {datasetsLoading ? (
                      <div className="px-4 py-8 text-sm text-slate-500">Loading datasets...</div>
                    ) : datasetsError ? (
                      <div className="px-4 py-8 text-sm text-amber-600">{datasetsError}</div>
                    ) : (
                      <div className="max-h-[50vh] overflow-y-auto">
                        {datasets
                          .filter((d) => {
                            const q = datasetSearch.trim().toLowerCase();
                            if (!q) return true;
                            return (
                              d.filename?.toLowerCase().includes(q) ||
                              d.filename_with_ext?.toLowerCase().includes(q)
                            );
                          })
                          .map((d) => (
                            <div
                              key={d.filename_with_ext}
                              className="border-b border-slate-100 px-4 py-4 last:border-b-0"
                            >
                              <p className="text-lg font-semibold text-slate-900">{d.filename}</p>
                              <p className="mt-1 text-sm text-slate-500">{d.filename_with_ext}</p>
                              <div className="mt-3 flex flex-wrap items-center gap-2 text-sm">
                                <span className="rounded-full bg-emerald-50 px-3 py-1 text-emerald-700">
                                  {d.no_of_numeric_columns} numeric
                                </span>
                                <span className="rounded-full bg-sky-50 px-3 py-1 text-sky-700">
                                  {d.no_of_categorical_columns} categorical
                                </span>
                                <span className="rounded-full bg-violet-50 px-3 py-1 text-violet-700">
                                  {d.no_of_string_columns} string
                                </span>
                                <span className="text-slate-500">Uploaded {d.file_updated_date}</span>
                                <span className="text-slate-400">|</span>
                                <span className="text-slate-500">{d.file_size_mb} MB</span>
                                <span className="text-slate-400">|</span>
                                <span className="text-slate-500">
                                  {d.total_rows} rows, {d.total_columns} columns
                                </span>
                              </div>
                            </div>
                          ))}
                      </div>
                    )}
                  </div>
                </div>
              </div>
            </div>
          )}
        </section>
      </div>
    </main>
  );
}
