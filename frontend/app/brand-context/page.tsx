'use client';

import { useEffect, useState } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import Link from 'next/link';
import axios from 'axios';
import Header from '../components/Header';

const AUTH_STORAGE_KEY = 'mmmAuth';
const S3_FILES_CACHE_KEY = 'mmmS3FilesCache';
const BRAND_CONTEXT_LOCK_KEY = 'mmmBrandContextLockedExperimentId';
const STORAGE_KEY_ID_COLUMN = 'mmmIdColumn';
const STORAGE_KEY_MONTH_COLUMN = 'mmmMonthColumn';

type S3Dataset = {
  filename: string;
  filename_with_ext: string;
  no_of_numeric_columns: number;
  no_of_categorical_columns: number;
  list_of_columns?: string[];
};

export default function BrandContextPage() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const API = process.env.NEXT_PUBLIC_API_URL;

  const experimentId = searchParams.get('experimentId');
  const modelName = searchParams.get('modelName');

  const [authChecked, setAuthChecked] = useState(false);
  const [user, setUser] = useState<string | null>(null);

  const [brandName, setBrandName] = useState('');
  const [therapeuticArea, setTherapeuticArea] = useState('');
  const [brandGrowthStage, setBrandGrowthStage] = useState('Matured');
  const [selectedDatasetName, setSelectedDatasetName] = useState('');
  const [search, setSearch] = useState('');

  const [datasets, setDatasets] = useState<S3Dataset[]>([]);
  const [loadingDatasets, setLoadingDatasets] = useState(false);
  const [continueLoading, setContinueLoading] = useState(false);
  const [continueError, setContinueError] = useState<string | null>(null);
  const [hydrationDone, setHydrationDone] = useState(false);
  const [savedModelSetup, setSavedModelSetup] = useState<any>(null);
  const [idColumn, setIdColumn] = useState('');
  const [monthColumn, setMonthColumn] = useState('');
  const [showColumnModal, setShowColumnModal] = useState(false);
  const [draftIdColumn, setDraftIdColumn] = useState('');
  const [draftMonthColumn, setDraftMonthColumn] = useState('');

  function buildModelSetupPayload(copied?: any) {
    const base = savedModelSetup ?? {};
    return {
      ...base,
      user_id: user,
      model_id: experimentId,
      model_name: modelName,
      input_file_name:
        copied?.filename ?? base.input_file_name ?? base.inputFileName ?? selectedDatasetName ?? null,
      selectedChannels: base.selectedChannels ?? [],
      selectedDependents: base.selectedDependents ?? [],
      selectedControls: base.selectedControls ?? [],
      selectedSegments: base.selectedSegments ?? [],
      salesLag: base.salesLag ?? null,
      salesUnitPrice: base.salesUnitPrice ?? null,
      channelCostPerUnit: base.channelCostPerUnit ?? {},
      channelConfigs: base.channelConfigs ?? {},
      segmentChannelConfigs: base.segmentChannelConfigs ?? {},
      bulkTransformation: base.bulkTransformation ?? null,
      bulkAdstockMonths: base.bulkAdstockMonths ?? null,
      bulkDecayMin: base.bulkDecayMin ?? null,
      bulkDecayMax: base.bulkDecayMax ?? null,
      bulkCurvatureMin: base.bulkCurvatureMin ?? null,
      bulkCurvatureMax: base.bulkCurvatureMax ?? null,
      configScope: base.configScope ?? null,
      brand_name: brandName,
      therapeutic_area: therapeuticArea,
      brand_growth_stage: brandGrowthStage,
      selected_dataset_name:
        selectedDatasetName || copied?.filename || base.selected_dataset_name || base.selectedDatasetName || '',
      columns: copied?.columns ?? base.columns ?? [],
      numericColumns: copied?.numericColumns ?? base.numericColumns ?? [],
      categoricalColumns: copied?.categoricalColumns ?? base.categoricalColumns ?? [],
      idColumn: idColumn || base.idColumn || base.id_column || null,
      monthColumn: monthColumn || base.monthColumn || base.month_column || null,
      segmentValues: copied?.segmentValues ?? base.segmentValues ?? {},
      total_rows: copied?.total_rows ?? base.total_rows ?? base.totalRows ?? null,
      total_columns: copied?.total_columns ?? base.total_columns ?? base.totalColumns ?? null,
      ui_step: 'brand-context',
      step: base.step ?? null,
    };
  }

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
      const lockedExperimentId = sessionStorage.getItem(BRAND_CONTEXT_LOCK_KEY);
      if (experimentId && lockedExperimentId === experimentId) {
        router.replace(
          `/model-setup?experimentId=${encodeURIComponent(
            experimentId,
          )}&modelName=${encodeURIComponent(modelName ?? '')}`,
        );
        return;
      }
      setIdColumn(sessionStorage.getItem(STORAGE_KEY_ID_COLUMN) ?? '');
      setMonthColumn(sessionStorage.getItem(STORAGE_KEY_MONTH_COLUMN) ?? '');
      setAuthChecked(true);
    } catch {
      router.replace('/login');
    }
  }, [router, experimentId, modelName]);

  useEffect(() => {
    if (!authChecked || !API || !experimentId) return;
    let cancelled = false;
    let hasCachedDatasets = false;
    try {
      const cached = sessionStorage.getItem(S3_FILES_CACHE_KEY);
      if (cached) {
        const parsed = JSON.parse(cached);
        if (Array.isArray(parsed) && parsed.length > 0) {
          setDatasets(parsed);
          hasCachedDatasets = true;
        }
      }
    } catch {
      // ignore cache parse issues and continue with API fetch
    }
    const hydrateFromPayload = (d: any) => {
      if (!d) return;
      if (d.brand_name || d.brandName) setBrandName(d.brand_name ?? d.brandName ?? '');
      if (d.therapeutic_area || d.therapeuticArea)
        setTherapeuticArea(d.therapeutic_area ?? d.therapeuticArea ?? '');
      if (d.brand_growth_stage || d.brandGrowthStage)
        setBrandGrowthStage(d.brand_growth_stage ?? d.brandGrowthStage ?? 'Matured');
      if (d.selected_dataset_name || d.selectedDatasetName || d.input_file_name) {
        setSelectedDatasetName(
          d.selected_dataset_name ?? d.selectedDatasetName ?? d.input_file_name ?? '',
        );
      }
      if (d.idColumn || d.id_column) {
        const next = String(d.idColumn ?? d.id_column ?? '');
        setIdColumn(next);
        setDraftIdColumn(next);
      }
      if (d.monthColumn || d.month_column) {
        const next = String(d.monthColumn ?? d.month_column ?? '');
        setMonthColumn(next);
        setDraftMonthColumn(next);
      }
    };
    (async () => {
      try {
        if (!hasCachedDatasets) {
          setLoadingDatasets(true);
        }
        const requests: Promise<any>[] = [
          axios.get(`${API}/jobs`, { params: { model_id: experimentId, experimentId } }),
        ];
        if (!hasCachedDatasets) {
          requests.push(axios.get(`${API}/s3-files`));
        }
        const [jobsRes, filesRes] = await Promise.allSettled(requests);
        if (cancelled) return;

        if (jobsRes.status === 'fulfilled') {
          const d = jobsRes.value.data?.model_setup ?? jobsRes.value.data ?? {};
          setSavedModelSetup(d);
          hydrateFromPayload(d);
        }

        if (filesRes && filesRes.status === 'fulfilled' && Array.isArray(filesRes.value.data)) {
          setDatasets(filesRes.value.data);
          sessionStorage.setItem(S3_FILES_CACHE_KEY, JSON.stringify(filesRes.value.data));
        }
      } catch {
        // keep defaults if API load fails
      } finally {
        if (!cancelled) {
          setLoadingDatasets(false);
          setHydrationDone(true);
        }
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [authChecked, API, experimentId]);

  useEffect(() => {
    if (!authChecked || !API || !user || !experimentId || !hydrationDone) return;
    const intervalId = setInterval(async () => {
      try {
        const payload = buildModelSetupPayload();
        await axios.post(`${API}/updatemodelsetup`, payload);
      } catch {
        // ignore auto-save errors
      }
    }, 10_000);
    return () => clearInterval(intervalId);
  }, [
    authChecked,
    API,
    user,
    experimentId,
    modelName,
    brandName,
    therapeuticArea,
    brandGrowthStage,
    selectedDatasetName,
    idColumn,
    monthColumn,
    hydrationDone,
    savedModelSetup,
  ]);

  const filtered = datasets.filter((d) => {
    const q = search.trim().toLowerCase();
    if (!q) return true;
    return (
      d.filename?.toLowerCase().includes(q) ||
      d.filename_with_ext?.toLowerCase().includes(q)
    );
  });

  const canContinue =
    Boolean(brandName.trim()) &&
    Boolean(therapeuticArea.trim()) &&
    Boolean(selectedDatasetName.trim()) &&
    Boolean(idColumn.trim()) &&
    Boolean(monthColumn.trim());

  const selectedDataset =
    datasets.find(
      (d) =>
        d.filename_with_ext === selectedDatasetName || d.filename === selectedDatasetName,
    ) ?? null;
  const suggestedColumns = Array.from(
    new Set(
      (Array.isArray(selectedDataset?.list_of_columns)
        ? selectedDataset?.list_of_columns
        : []
      )
        .map((col) => String(col))
        .filter(Boolean),
    ),
  );

  const handleDatasetSelect = (datasetName: string) => {
    setSelectedDatasetName(datasetName);
    const dataset =
      datasets.find(
        (d) => d.filename_with_ext === datasetName || d.filename === datasetName,
      ) ?? null;
    const columns = Array.isArray(dataset?.list_of_columns)
      ? dataset.list_of_columns.map((col) => String(col)).filter(Boolean)
      : [];
    setDraftIdColumn(columns.includes(idColumn) ? idColumn : '');
    setDraftMonthColumn(columns.includes(monthColumn) ? monthColumn : '');
    setShowColumnModal(true);
  };

  const confirmColumns = () => {
    if (!draftIdColumn.trim() || !draftMonthColumn.trim()) return;
    const nextId = draftIdColumn.trim();
    const nextMonth = draftMonthColumn.trim();
    setIdColumn(nextId);
    setMonthColumn(nextMonth);
    sessionStorage.setItem(STORAGE_KEY_ID_COLUMN, nextId);
    sessionStorage.setItem(STORAGE_KEY_MONTH_COLUMN, nextMonth);
    setShowColumnModal(false);
  };

  const handleContinue = async () => {
    if (!API || !experimentId || !canContinue) return;
    setContinueLoading(true);
    setContinueError(null);
    try {
      const copyRes = await axios.post(`${API}/s3-copy-to-model`, {
        experimentId,
        finalname: selectedDatasetName,
        model_id: experimentId,
      });
      const copied = copyRes.data ?? {};
      const payload = buildModelSetupPayload(copied);
      await axios.post(`${API}/updatemodelsetup`, payload);

      router.push(
        `/model-setup?experimentId=${encodeURIComponent(
          experimentId,
        )}&modelName=${encodeURIComponent(modelName ?? '')}&finalname=${encodeURIComponent(
          selectedDatasetName,
        )}`,
      );
    } catch (error) {
      console.error('Failed to copy dataset to model:', error);
      setContinueError('Failed to prepare selected dataset. Please try again.');
    } finally {
      setContinueLoading(false);
    }
  };

  if (!authChecked) {
    return (
      <main className="min-h-screen bg-slate-50 flex items-center justify-center">
        <span className="text-slate-500 text-sm">Loading…</span>
      </main>
    );
  }

  return (
    <main className="min-h-screen bg-slate-50 text-slate-900">
      <Header currentPage="Brand & Context" />
      <div className="flex min-h-[calc(100vh-4rem)]">
        <aside className="hidden md:flex w-60 flex-col border-r border-slate-200 bg-white">
          <nav className="flex-1 px-3 py-4 text-sm">
            <SidebarItem label="Models" href="/experiments" />
            <SidebarItem label="Settings" href="/settings" />
          </nav>
        </aside>
        <section className="flex-1 bg-slate-50">
          <div className="px-4 pt-4 pb-2 lg:px-8 border-b border-slate-200 bg-slate-50">
            <div className="flex items-center justify-between gap-4">
              <div className="flex items-center gap-0 overflow-x-auto overflow-y-hidden pb-1">
                <StepBadge n={1} label="Brand & context" active />
                <StepDivider />
                <StepBadge n={2} label="Variables & lags" />
                <StepDivider />
                <StepBadge n={3} label="Model options" />
                <StepDivider />
                <StepBadge n={4} label="Review & run" />
                <StepDivider />
                <StepBadge n={5} label="Results" />
                <StepDivider />
                <StepBadge n={6} label="Impact" />
                <StepDivider />
                <StepBadge n={7} label="Dashboard" />
              </div>
              <p className="hidden text-xs text-slate-500 sm:block shrink-0">Step 1 of 7</p>
            </div>
          </div>

          <div className="px-4 py-6 lg:px-8">
            <div className="mx-auto max-w-6xl rounded-2xl border border-slate-200 bg-white shadow-sm p-6 sm:p-8 space-y-6">
              <div>
                <h1 className="text-lg font-semibold text-slate-900">Define brand & context</h1>
                <p className="mt-1 text-sm text-slate-500">
                  Enter the brand, therapeutic context, and select a dataset from uploaded datasets.
                </p>
              </div>

              <div className="max-w-xl rounded-xl border border-slate-200 bg-slate-50 p-4 space-y-3">
                <div>
                  <label className="block text-xs font-medium text-slate-800">Brand *</label>
                  <input
                    value={brandName}
                    onChange={(e) => setBrandName(e.target.value)}
                    placeholder="e.g. Spark Cola"
                    className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-800">Therapeutic area *</label>
                  <input
                    value={therapeuticArea}
                    onChange={(e) => setTherapeuticArea(e.target.value)}
                    placeholder="e.g. Consumer Beverages"
                    className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-800">Brand growth stage</label>
                  <select
                    value={brandGrowthStage}
                    onChange={(e) => setBrandGrowthStage(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                  >
                    <option>Matured</option>
                    <option>Growth</option>
                    <option>Launch</option>
                  </select>
                </div>
              </div>

              <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
                <label className="block text-xs font-medium text-slate-800">Dataset *</label>
                <p className="mt-1 text-xs text-slate-500">Choose from already uploaded datasets.</p>
                <input
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Search by name or file..."
                  className="mt-3 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                />
                <div className="mt-3 max-h-64 overflow-y-auto rounded-lg border border-slate-200 bg-white">
                  {loadingDatasets ? (
                    <p className="p-4 text-sm text-slate-500">Loading datasets...</p>
                  ) : filtered.length === 0 ? (
                    <p className="p-4 text-sm text-slate-500">No datasets found.</p>
                  ) : (
                    filtered.map((d) => {
                      const selected =
                        selectedDatasetName === d.filename_with_ext || selectedDatasetName === d.filename;
                      return (
                        <button
                          key={d.filename_with_ext}
                          type="button"
                          onClick={() => handleDatasetSelect(d.filename_with_ext)}
                          className={`w-full border-b border-slate-100 px-3 py-2 text-left last:border-b-0 ${
                            selected ? 'bg-sky-50' : 'hover:bg-slate-50'
                          }`}
                        >
                          <p className="text-sm font-semibold text-slate-900">{d.filename}</p>
                          <p className="text-xs text-slate-500">{d.filename_with_ext}</p>
                          <p className="mt-0.5 text-[11px] text-slate-500">
                            {d.no_of_numeric_columns} numeric, {d.no_of_categorical_columns} categorical
                          </p>
                        </button>
                      );
                    })
                  )}
                </div>
              </div>

              <div className="flex justify-end">
                <button
                  type="button"
                  disabled={!canContinue || continueLoading}
                  onClick={handleContinue}
                  className="rounded-lg bg-sky-600 px-4 py-2 text-xs font-medium text-white hover:bg-sky-500 disabled:cursor-not-allowed disabled:bg-slate-300"
                >
                  {continueLoading ? 'Preparing dataset…' : 'Continue'}
                </button>
              </div>
              {continueError && (
                <p className="text-xs text-amber-600 text-right">{continueError}</p>
              )}
            </div>
          </div>
        </section>
      </div>
      {showColumnModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4">
          <div className="w-full max-w-md rounded-xl border border-slate-200 bg-white p-5 shadow-xl">
            <h2 className="text-sm font-semibold text-slate-900">Select required columns</h2>
            <p className="mt-1 text-xs text-slate-500">
              Choose ID and month columns for the selected dataset.
            </p>

            <div className="mt-4 space-y-3">
              <div>
                <label className="block text-xs font-medium text-slate-800">ID Column *</label>
                <select
                  value={draftIdColumn}
                  onChange={(e) => setDraftIdColumn(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                >
                  <option value="">Select ID column</option>
                  {suggestedColumns.map((col) => (
                    <option key={`id-${col}`} value={col}>
                      {col}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-800">Month Column *</label>
                <select
                  value={draftMonthColumn}
                  onChange={(e) => setDraftMonthColumn(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                >
                  <option value="">Select month column</option>
                  {suggestedColumns.map((col) => (
                    <option key={`month-${col}`} value={col}>
                      {col}
                    </option>
                  ))}
                </select>
              </div>
              {suggestedColumns.length === 0 && (
                <p className="text-[11px] text-amber-600">
                  No `list_of_columns` found for this dataset in `/s3-files` response.
                </p>
              )}
            </div>

            <div className="mt-5 flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setShowColumnModal(false)}
                className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={confirmColumns}
                disabled={
                  suggestedColumns.length === 0 ||
                  !draftIdColumn.trim() ||
                  !draftMonthColumn.trim()
                }
                className="rounded-lg bg-sky-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-sky-500 disabled:cursor-not-allowed disabled:bg-slate-300"
              >
                Save columns
              </button>
            </div>
          </div>
        </div>
      )}
    </main>
  );
}

function StepBadge({ n, label, active = false }: { n: number; label: string; active?: boolean }) {
  return (
    <div className="flex items-center gap-2 px-2 py-1">
      <div
        className={`flex h-7 w-7 items-center justify-center rounded-full border text-xs font-semibold ${
          active
            ? 'border-sky-500 bg-sky-50 text-sky-700'
            : 'border-slate-300 bg-white text-slate-500'
        }`}
      >
        {n}
      </div>
      <span className={`text-xs sm:text-sm ${active ? 'text-slate-900' : 'text-slate-500'}`}>{label}</span>
    </div>
  );
}

function StepDivider() {
  return <div className="h-px w-4 shrink-0 sm:w-8 bg-slate-300" aria-hidden />;
}

function SidebarItem({ label, href }: { label: string; href: string }) {
  return (
    <Link href={href} className="block">
      <div className="flex items-center gap-2 rounded-lg px-3 py-2 text-xs font-medium text-slate-600 hover:bg-slate-50 hover:text-slate-900">
        <span>{label}</span>
      </div>
    </Link>
  );
}
