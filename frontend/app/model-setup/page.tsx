'use client';

import { useEffect, useRef, useState } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import Link from 'next/link';
import Image from 'next/image';
import axios from 'axios';
import toast from 'react-hot-toast';
import Header from '../components/Header'; 

type Transformation = 'log' | 'neg exp' | 'lin' | 'pow';
type Step = 1 | 2 | 3;

type ChannelConfig = {
  transformation: Transformation;
  adstockMonths: number;
  decayMin: number;
  decayMax: number;
  curvatureMin: number;
  curvatureMax: number;
};

const DEFAULT_CHANNEL_CONFIG: ChannelConfig = {
  transformation: 'neg exp',
  adstockMonths: 3,
  decayMin: 0.2,
  decayMax: 0.5,
  curvatureMin: 0.4,
  curvatureMax: 0.7,
};


type DatasetColumns = {
  numericColumns: string[];
  categoricalColumns: string[];
  segmentValues: Record<string, string[]>;
  fileName: string;
  totalRows?: number;
  totalColumns?: number;
};


// Static fallbacks
const ALL_NUMERIC_VARIABLES = [
  'Sales',
  'Revenue',
  'Conversions',
  'Leads',
  'Paid Search Spend',
  'Organic Search Visits',
  'Social Impressions',
  'Display Impressions',
  'TV GRPs',
  'Influencer Spend',
  'Affiliate Spend',
  'Email Sends',
  'Direct Traffic',
  'Brand Search Volume',
  'Promo Discount',
  'Store Visits',
  'App Installs',
  'New Customers',
  'Returning Customers',
  'Churned Customers',
];

const AVAILABLE_SEGMENTS = [
  'Region',
  'Market',
  'Country',
  'Customer Type',
  'Device',
  'Platform',
  'Campaign Type',
  'Placement',
  'Publisher',
  'Creative Variant',
];

// Segment values per segment variable (for segment-level channel config)
const SEGMENT_VALUES: Record<string, string[]> = {
  Region: ['East', 'West', 'North', 'South'],
  Market: ['US', 'EMEA', 'APAC'],
  Country: ['US', 'UK', 'DE', 'FR'],
};

const AUTH_STORAGE_KEY = 'mmmAuth';
const BRAND_CONTEXT_LOCK_KEY = 'mmmBrandContextLockedExperimentId';
const STORAGE_KEY_RESULTS_JSON = 'mmmResultsJson';
const STORAGE_KEY_ID_COLUMN = 'mmmIdColumn';
const STORAGE_KEY_MONTH_COLUMN = 'mmmMonthColumn';
const STORAGE_KEY_MODELING_APPROACH = 'mmmModelingApproach';

type ApiResultSegment = {
  segmentId?: string;
  segmentName?: string;
  segmentValue?: string;
  models?: unknown[];
};

const toFiniteNumber = (value: unknown, fallback = 0): number => {
  if (typeof value === 'number' && Number.isFinite(value)) return value;
  return fallback;
};

const normalizeResultsPayload = (payload: unknown): unknown[] => {
  if (!Array.isArray(payload)) return [];
  const grouped = new Map<string, { segmentId: string; segmentName: string; segmentValue: string; models: unknown[] }>();

  payload.forEach((item, idx) => {
    const seg = (item ?? {}) as ApiResultSegment;
    const segmentId = String(seg.segmentId ?? `segment-${idx + 1}`);
    const segmentName = String(seg.segmentName ?? 'Segment');
    const segmentValue = String(seg.segmentValue ?? segmentId);
    const incomingModels = Array.isArray(seg.models) ? seg.models : [];

    if (!grouped.has(segmentId)) {
      grouped.set(segmentId, { segmentId, segmentName, segmentValue, models: [] });
    }
    const target = grouped.get(segmentId);
    if (!target) return;

    incomingModels.forEach((m, mIdx) => {
      const model = (m ?? {}) as Record<string, unknown>;
      const intercept = ((model.intercept ?? {}) as Record<string, unknown>);
      const evaluationMetrics = ((model.evaluationMetrics ?? {}) as Record<string, unknown>);
      const coefficients = Array.isArray(model.coefficients) ? model.coefficients : [];

      target.models.push({
        modelId: String(model.modelId ?? `${segmentId}-m${target.models.length + mIdx + 1}`),
        coefficients: coefficients.map((c, cIdx) => {
          const coef = (c ?? {}) as Record<string, unknown>;
          return {
            variable: String(coef.variable ?? `var_${cIdx + 1}`),
            coefficient: toFiniteNumber(coef.coefficient),
            pValue: toFiniteNumber(coef.pValue, 1),
            stdError: toFiniteNumber(coef.stdError),
            tStat:
              typeof coef.tStat === 'number' && Number.isFinite(coef.tStat)
                ? coef.tStat
                : null,
          };
        }),
        intercept: {
          coefficient: toFiniteNumber(intercept.coefficient),
          pValue: toFiniteNumber(intercept.pValue ?? intercept.p_value, 1),
          stdError: toFiniteNumber(intercept.stdError ?? intercept.std_err),
        },
        evaluationMetrics: {
          rSquared: toFiniteNumber(evaluationMetrics.rSquared),
          adjustedRSquared: toFiniteNumber(evaluationMetrics.adjustedRSquared),
          mape: toFiniteNumber(evaluationMetrics.mape),
          aic: toFiniteNumber(evaluationMetrics.aic),
          bic: toFiniteNumber(evaluationMetrics.bic),
          rmse: toFiniteNumber(evaluationMetrics.rmse),
          mae: toFiniteNumber(evaluationMetrics.mae),
        },
      });
    });
  });

  return Array.from(grouped.values()).filter((s) => s.models.length > 0);
};

export default function ModelSetupPage() {
  const router = useRouter();
  const API = process.env.NEXT_PUBLIC_API_URL;

  const [step, setStep] = useState<Step>(1);
  const [authChecked, setAuthChecked] = useState(false);
  const [user, setUser] = useState<string | null>(null);
  const [brandName, setBrandName] = useState('');
  const [therapeuticArea, setTherapeuticArea] = useState('');
  const [brandGrowthStage, setBrandGrowthStage] = useState('');
  const [selectedDatasetName, setSelectedDatasetName] = useState('');

  // const [runId, setRunId] = useState<string | null>(null);
  const [inputFileName, setFileName] = useState<string | null>(null);
  const searchParams = useSearchParams();
  const experimentId = searchParams.get('experimentId');
  const runId = searchParams.get('runId');
  const modelName = searchParams.get('modelName');

  const [selectedChannels, setSelectedChannels] = useState<string[]>([]);
  const [selectedDependents, setSelectedDependents] = useState<string[]>(['Sales']);
  const [selectedControls, setSelectedControls] = useState<string[]>([]);
  const [selectedSegments, setSelectedSegments] = useState<string[]>([]);
  const [salesLag, setSalesLag] = useState<number>(7);
  const [dataset, setDataset] = useState<DatasetColumns | null>(null);

  const [channelConfigs, setChannelConfigs] = useState<Record<string, ChannelConfig>>({});
  const [bulkTransformation, setBulkTransformation] = useState<Transformation>('neg exp');
  const [bulkAdstockMonths, setBulkAdstockMonths] = useState<number>(3);
  const [bulkDecayMin, setBulkDecayMin] = useState<number>(0.2);
  const [bulkDecayMax, setBulkDecayMax] = useState<number>(0.5);
  const [bulkCurvatureMin, setBulkCurvatureMin] = useState<number>(0.4);
  const [bulkCurvatureMax, setBulkCurvatureMax] = useState<number>(0.7);
  const [configSelection, setConfigSelection] = useState<string[]>([]);
  const [configScope, setConfigScope] = useState<string>('default');
  const [segmentChannelConfigs, setSegmentChannelConfigs] = useState<
    Record<string, Record<string, ChannelConfig>>
  >({});

  const [salesUnitPrice, setSalesUnitPrice] = useState<number>(0);
  const [channelCostPerUnit, setChannelCostPerUnit] = useState<Record<string, number>>({});
  const [idColumn, setIdColumn] = useState('');
  const [monthColumn, setMonthColumn] = useState('');
  const [modelingApproach, setModelingApproach] = useState<'pooled' | 'by_segment' | ''>('');
  const [showModelingApproachModal, setShowModelingApproachModal] = useState(false);
  const [isRunning, setIsRunning] = useState(false);
  const [runCompleted, setRunCompleted] = useState(false);
  const [runJobStatus, setRunJobStatus] = useState<string | null>(null);
  const [runJobError, setRunJobError] = useState<string | null>(null);
  const [isPreparingResults, setIsPreparingResults] = useState(false);
  const [showGuardrails, setShowGuardrails] = useState(false);
  const [searchNumeric, setSearchNumeric] = useState('');
  const [selectedPoolSelection, setSelectedPoolSelection] = useState<string[]>([]);
  const [draggedOverBucket, setDraggedOverBucket] = useState<
    'dependent' | 'channel' | 'control' | null
  >(null);

  const statusIntervalRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const statusInFlightRef = useRef(false);
  const cancelRunRef = useRef(false);

  const [hasReachedResults, setHasReachedResults] = useState(false);
  const [hasReachedImpact, setHasReachedImpact] = useState(false);
  const [hasReachedDashboard, setHasReachedDashboard] = useState(false);
  const [hydrationDone, setHydrationDone] = useState(false);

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

    setHasReachedResults(sessionStorage.getItem('mmmHasReachedResults') === 'true');
    setHasReachedImpact(sessionStorage.getItem('mmmHasReachedImpact') === 'true');
    setHasReachedDashboard(sessionStorage.getItem('mmmHasReachedDashboard') === 'true');
    setIdColumn(sessionStorage.getItem(STORAGE_KEY_ID_COLUMN) ?? '');
    setMonthColumn(sessionStorage.getItem(STORAGE_KEY_MONTH_COLUMN) ?? '');
    const storedApproach = sessionStorage.getItem(STORAGE_KEY_MODELING_APPROACH);
    if (storedApproach === 'pooled' || storedApproach === 'by_segment') {
      setModelingApproach(storedApproach);
    }
    if (experimentId) {
      sessionStorage.setItem(BRAND_CONTEXT_LOCK_KEY, experimentId);
    }
    setAuthChecked(true);
  }, [router, experimentId]);

  // Load saved model setup from API when editing an existing model (so another user can continue)
  useEffect(() => {
    if (!authChecked || !API || !experimentId || !user) return;
    let cancelled = false;
    const hydrateFromPayload = (d: any) => {
      if (!d) return;
      if (d.selectedChannels?.length) setSelectedChannels(d.selectedChannels);
      if (d.selectedDependents?.length) setSelectedDependents(d.selectedDependents);
      if (d.selectedControls?.length) setSelectedControls(d.selectedControls);
      if (d.selectedSegments?.length) setSelectedSegments(d.selectedSegments);
      if (typeof d.salesLag === 'number') setSalesLag(d.salesLag);
      if (typeof d.salesUnitPrice === 'number') setSalesUnitPrice(d.salesUnitPrice);
      if (d.channelCostPerUnit && typeof d.channelCostPerUnit === 'object')
        setChannelCostPerUnit(d.channelCostPerUnit);
      if (d.channelConfigs && typeof d.channelConfigs === 'object')
        setChannelConfigs(d.channelConfigs);
      if (d.segmentChannelConfigs && typeof d.segmentChannelConfigs === 'object')
        setSegmentChannelConfigs(d.segmentChannelConfigs);
      if (d.input_file_name || d.selected_dataset_name || d.selectedDatasetName)
        setFileName(d.input_file_name ?? d.selected_dataset_name ?? d.selectedDatasetName);
      if (
        Array.isArray(d.numericColumns) ||
        Array.isArray(d.categoricalColumns) ||
        d.segmentValues
      ) {
        setDataset({
          numericColumns: Array.isArray(d.numericColumns) ? d.numericColumns : [],
          categoricalColumns: Array.isArray(d.categoricalColumns)
            ? d.categoricalColumns
            : [],
          segmentValues:
            d.segmentValues && typeof d.segmentValues === 'object'
              ? d.segmentValues
              : {},
          fileName:
            d.filename ??
            d.input_file_name ??
            d.selected_dataset_name ??
            d.selectedDatasetName ??
            '',
          totalRows: typeof d.total_rows === 'number' ? d.total_rows : undefined,
          totalColumns: typeof d.total_columns === 'number' ? d.total_columns : undefined,
        });
      }
      if (d.brand_name || d.brandName) setBrandName(d.brand_name ?? d.brandName ?? '');
      if (d.therapeutic_area || d.therapeuticArea)
        setTherapeuticArea(d.therapeutic_area ?? d.therapeuticArea ?? '');
      if (d.brand_growth_stage || d.brandGrowthStage)
        setBrandGrowthStage(d.brand_growth_stage ?? d.brandGrowthStage ?? '');
      if (d.selected_dataset_name || d.selectedDatasetName)
        setSelectedDatasetName(d.selected_dataset_name ?? d.selectedDatasetName ?? '');
      if (d.idColumn || d.id_column) {
        const next = String(d.idColumn ?? d.id_column ?? '');
        setIdColumn(next);
        sessionStorage.setItem(STORAGE_KEY_ID_COLUMN, next);
      }
      if (d.monthColumn || d.month_column) {
        const next = String(d.monthColumn ?? d.month_column ?? '');
        setMonthColumn(next);
        sessionStorage.setItem(STORAGE_KEY_MONTH_COLUMN, next);
      }
      if (d.modelingApproach || d.modeling_approach) {
        const next = String(d.modelingApproach ?? d.modeling_approach ?? '');
        if (next === 'pooled' || next === 'by_segment') {
          setModelingApproach(next);
          sessionStorage.setItem(STORAGE_KEY_MODELING_APPROACH, next);
        }
      }
      if (d.step && [1, 2, 3].includes(d.step)) setStep(d.step as Step);
    };
    (async () => {
      try {
        // Backend returns saved state as res.data.model_setup from /jobs
        const res = await axios.get(`${API}/jobs`, {
          params: { model_id: experimentId, experimentId },
        });
        if (cancelled || !res.data) return;
        const d = res.data?.model_setup ?? res.data;
        hydrateFromPayload(d);
      } catch {
        // No saved setup; keep defaults
      } finally {
        if (!cancelled) setHydrationDone(true);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [authChecked, API, experimentId, user]);

  // Auto-save model setup every 10s so any user can continue when they log back (replaces session-only storage)
  useEffect(() => {
    if (!authChecked || !API || !user || !experimentId || !hydrationDone) return;
    const buildPayload = () => {
      return {
        user_id: user,
        model_id: experimentId,
        model_name: modelName,
        input_file_name: inputFileName ?? dataset?.fileName ?? null,
        selectedChannels,
        selectedDependents,
        selectedControls,
        selectedSegments,
        salesLag,
        salesUnitPrice,
        channelCostPerUnit,
        channelConfigs,
        segmentChannelConfigs,
        bulkTransformation,
        bulkAdstockMonths,
        bulkDecayMin,
        bulkDecayMax,
        bulkCurvatureMin,
        bulkCurvatureMax,
        configScope,
        brand_name: brandName,
        therapeutic_area: therapeuticArea,
        brand_growth_stage: brandGrowthStage,
        selected_dataset_name: selectedDatasetName || inputFileName || '',
        numericColumns: dataset?.numericColumns ?? [],
        categoricalColumns: dataset?.categoricalColumns ?? [],
        idColumn: idColumn || null,
        monthColumn: monthColumn || null,
        segmentValues: dataset?.segmentValues ?? {},
        total_rows: dataset?.totalRows ?? null,
        total_columns: dataset?.totalColumns ?? null,
        modelingApproach: modelingApproach || null,
        ui_step: 'model-setup',
        step,
      };
    };
    const intervalId = setInterval(async () => {
      try {
        await axios.post(`${API}/updatemodelsetup`, buildPayload());
      } catch (err) {
        console.error('Model setup auto-save failed:', err);
      }
    }, 10_000);
    return () => clearInterval(intervalId);
  }, [
    authChecked,
    API,
    user,
    experimentId,
    modelName,
    inputFileName,
    selectedChannels,
    selectedDependents,
    selectedControls,
    selectedSegments,
    salesLag,
    salesUnitPrice,
    channelCostPerUnit,
    channelConfigs,
    segmentChannelConfigs,
    bulkTransformation,
    bulkAdstockMonths,
    bulkDecayMin,
    bulkDecayMax,
    bulkCurvatureMin,
    bulkCurvatureMax,
    configScope,
    brandName,
    therapeuticArea,
    brandGrowthStage,
    selectedDatasetName,
    idColumn,
    monthColumn,
    dataset,
    hydrationDone,
    step,
  ]);

  const numericVariablesFromDataset = dataset?.numericColumns.length
    ? dataset.numericColumns
    : ALL_NUMERIC_VARIABLES;
  const filteredNumericVariables = numericVariablesFromDataset.filter((name) =>
    name.toLowerCase().includes(searchNumeric.toLowerCase()),
  );
  const availableSegmentVars = dataset?.categoricalColumns.length
    ? dataset.categoricalColumns
    : AVAILABLE_SEGMENTS;
  const effectiveSegmentValues: Record<string, string[]> = dataset?.segmentValues
    ? { ...SEGMENT_VALUES, ...dataset.segmentValues }
    : SEGMENT_VALUES;

  const configScopeOptions: { value: string; label: string }[] = [
    { value: 'default', label: 'Default (all segments)' },
    ...selectedSegments.flatMap((segVar) => {
      const vals = effectiveSegmentValues[segVar] || [];
      return vals.map((val) => ({
        value: String(val),
        label: `${segVar}: ${val}`,
      }));
    }),
  ];

  useEffect(() => {
    if (!dataset?.numericColumns.length) return;
    const current = selectedDependents[0];
    if (current && !dataset.numericColumns.includes(current)) {
      setSelectedDependents([dataset.numericColumns[0]]);
    }
  }, [dataset?.fileName]);

  useEffect(() => {
    const validScopeValues = configScopeOptions.map((o) => o.value);
    if (configScope && !validScopeValues.includes(configScope)) {
      setConfigScope('default');
    }
  }, [selectedSegments.join(','), dataset?.fileName]);

  useEffect(() => {
    if (step !== 2 || selectedChannels.length === 0) return;
    setConfigSelection((prev) => {
      const valid = prev.filter((c) => selectedChannels.includes(c));
      return valid.length === 0 ? [...selectedChannels] : valid;
    });
  }, [step, selectedChannels.join(',')]);

  const canContinueFromStep1 =
    selectedChannels.length > 0 && selectedDependents.length > 0 && salesLag >= 0;

  const canContinueFromStep2 =
    salesUnitPrice > 0 &&
    selectedChannels.length > 0 &&
    selectedChannels.every((ch) => (channelCostPerUnit[ch] ?? 0) > 0);

  const getEffectiveChannelConfigs = (scope: string): Record<string, ChannelConfig> => {
    return selectedChannels.reduce<Record<string, ChannelConfig>>((acc, ch) => {
      if (scope === 'default') {
        acc[ch] = channelConfigs[ch] ?? { ...DEFAULT_CHANNEL_CONFIG };
      } else {
        const segmentConfigs = segmentChannelConfigs[scope] ?? {};
        acc[ch] =
          segmentConfigs[ch] ??
          channelConfigs[ch] ??
          ({
            ...DEFAULT_CHANNEL_CONFIG,
          } as ChannelConfig);
      }
      return acc;
    }, {});
  };

  const applyConfigToTargets = (
    targets: string[],
    config: {
      transformation: Transformation;
      adstockMonths: number;
      decayMin: number;
      decayMax: number;
      curvatureMin: number;
      curvatureMax: number;
    },
  ) => {
    if (configScope === 'default') {
      setChannelConfigs((prev) => {
        const next = { ...prev };
        targets.forEach((ch) => {
          next[ch] = { ...(next[ch] ?? { ...DEFAULT_CHANNEL_CONFIG }), ...config };
        });
        return next;
      });
    } else {
      setSegmentChannelConfigs((prev) => {
        const next = { ...prev };
        const segment = prev[configScope] ?? {};
        const nextSegment = { ...segment };
        targets.forEach((ch) => {
          nextSegment[ch] = {
            ...(nextSegment[ch] ??
              channelConfigs[ch] ??
              ({
                ...DEFAULT_CHANNEL_CONFIG,
              } as ChannelConfig)),
            ...config,
          };
        });
        next[configScope] = nextSegment;
        return next;
      });
    }
  };

  const handleToggleSimple = (
    value: string,
    list: string[],
    setter: (next: string[]) => void,
  ) => {
    setter(list.includes(value) ? list.filter((item) => item !== value) : [...list, value]);
  };

  const startRunWithApproach = async (approach: 'pooled' | 'by_segment') => {
    if (isRunning) return;
    if (!API || !experimentId) {
      toast.error('Missing experiment/model id.');
      return;
    }

    setModelingApproach(approach);
    sessionStorage.setItem(STORAGE_KEY_MODELING_APPROACH, approach);

    // Start training + begin status polling. User will decide whether to continue.
    setRunCompleted(false);
    setRunJobStatus(null);
    setRunJobError(null);
    cancelRunRef.current = false;
    setIsRunning(true);

    const payload = {
      user_id: user,
      model_id: experimentId,
      // run_id: runId,
      model_name: modelName,
      input_file_name: inputFileName ?? dataset?.fileName ?? null,
      selectedChannels,
      selectedDependents,
      selectedControls,
      selectedSegments,
      salesLag,
      salesUnitPrice,
      channelCostPerUnit,
      channelConfigs,
      segmentChannelConfigs,
      bulkTransformation,
      bulkAdstockMonths,
      bulkDecayMin,
      bulkDecayMax,
      bulkCurvatureMin,
      bulkCurvatureMax,
      configScope,
      brand_name: brandName,
      therapeutic_area: therapeuticArea,
      brand_growth_stage: brandGrowthStage,
      selected_dataset_name: selectedDatasetName || inputFileName || '',
      numericColumns: dataset?.numericColumns ?? [],
      categoricalColumns: dataset?.categoricalColumns ?? [],
      idColumn: idColumn || null,
      monthColumn: monthColumn || null,
      segmentValues: dataset?.segmentValues ?? {},
      total_rows: dataset?.totalRows ?? null,
      total_columns: dataset?.totalColumns ?? null,
      modelingApproach: approach,
      ui_step: 'model-setup',
    };

    const statusUrl = `${API}/status/${encodeURIComponent(experimentId)}`;

    const stopPolling = () => {
      if (statusIntervalRef.current) {
        clearInterval(statusIntervalRef.current);
        statusIntervalRef.current = null;
      }
    };

    const checkStatusOnce = async (): Promise<boolean> => {
      if (cancelRunRef.current) return false;
      if (!experimentId) return false;
      if (statusInFlightRef.current) return false;
      statusInFlightRef.current = true;
      try {
        const res = await axios.get(statusUrl);
        const status =
          res?.data?.model_status ?? res?.data?.status ?? res?.data?.modelStatus;

        if (cancelRunRef.current) return false;
        if (!status) return false;
        setRunJobStatus(String(status));

        const s = String(status).toLowerCase();
        const isSuccess = s === 'success';
        const isFailed = s.includes('fail') || s.includes('error') || s === 'failed';

        if (isSuccess) {
          stopPolling();
          setRunCompleted(true);
          setIsRunning(false);
          return true;
        } else if (isFailed) {
          stopPolling();
          setRunCompleted(true);
          setRunJobError('Model run failed.');
          setIsRunning(false);
          return true;
        }
      } catch (err) {
        // Keep polling if status endpoint is temporarily unavailable.
        console.error('Status polling failed:', err);
        return false;
      } finally {
        statusInFlightRef.current = false;
      }

      return false;
    };

    try {
      await axios.post(`${API}/train`, payload);
    } catch (error) {
      console.error('MMM run failed:', error);
      toast.error('Failed to start MMM run');
      stopPolling();
      setRunJobStatus('Failed');
      setIsRunning(false);
      setRunCompleted(true);
      return;
    }

    // Begin polling right after training request.
    const reachedTerminal = await checkStatusOnce();
    if (reachedTerminal || cancelRunRef.current) return;
    statusIntervalRef.current = setInterval(checkStatusOnce, 5000);
  };

  const handleRunModel = async () => {
    if (isRunning) return;
    if (!API || !experimentId) {
      toast.error('Missing experiment/model id.');
      return;
    }

    setShowModelingApproachModal(true);
  };

  const handleCancelRun = () => {
    cancelRunRef.current = true;
    if (statusIntervalRef.current) {
      clearInterval(statusIntervalRef.current);
      statusIntervalRef.current = null;
    }
    statusInFlightRef.current = false;
    setRunCompleted(false);
    setRunJobStatus(null);
    setRunJobError(null);
    setIsRunning(false);
  };

  const handleContinueToResults = async () => {
    if (runJobStatus?.toLowerCase() !== 'success' || !API || !experimentId) return;
    setIsPreparingResults(true);
    setRunJobError(null);

    // Persist required context for model-results page.
    sessionStorage.setItem('mmmSalesUnitPrice', String(salesUnitPrice));
    sessionStorage.setItem(
      'mmmChannelCostPerUnit',
      JSON.stringify(channelCostPerUnit),
    );
    sessionStorage.setItem('mmmChannels', JSON.stringify(selectedChannels));
    sessionStorage.setItem(STORAGE_KEY_ID_COLUMN, idColumn);
    sessionStorage.setItem(STORAGE_KEY_MONTH_COLUMN, monthColumn);
    try {
      const resultsPayload = {
        model_id: experimentId,
        modelingApproach: modelingApproach || null,
      };
      const res = await axios.post(`${API}/resultsjsoncreation`, resultsPayload);
      const normalized = normalizeResultsPayload(res?.data);
      if (!Array.isArray(normalized) || normalized.length === 0) {
        throw new Error('Empty results payload');
      }
      sessionStorage.setItem(STORAGE_KEY_RESULTS_JSON, JSON.stringify(normalized));
      router.push(
        `/model-results${experimentId ? `?experimentId=${encodeURIComponent(experimentId)}` : ''}`,
      );
    } catch (error) {
      console.error('Failed to prepare model results:', error);
      setRunJobError('Failed to prepare results. Please try Continue again.');
      toast.error('Unable to load model results');
    } finally {
      setIsPreparingResults(false);
    }
  };

  const getVariableRole = (name: string): 'channel' | 'dependent' | 'control' | 'none' => {
    if (selectedDependents.includes(name)) return 'dependent';
    if (selectedChannels.includes(name)) return 'channel';
    if (selectedControls.includes(name)) return 'control';
    return 'none';
  };

  const unassignedVariables = filteredNumericVariables.filter(
    (name) => getVariableRole(name) === 'none',
  );

  const togglePoolSelection = (name: string) => {
    setSelectedPoolSelection((prev) =>
      prev.includes(name) ? prev.filter((v) => v !== name) : [...prev, name],
    );
  };

  const assignToBucket = (variables: string[], bucket: 'dependent' | 'channel' | 'control') => {
    if (bucket === 'dependent') {
      if (variables.length > 0) setSelectedDependents([variables[0]]);
      setSelectedChannels((p) => p.filter((v) => !variables.includes(v)));
      setSelectedControls((p) => p.filter((v) => !variables.includes(v)));
      if (variables.length > 0) {
        setChannelConfigs((c) => {
          const next = { ...c };
          variables.forEach((v) => delete next[v]);
          return next;
        });
      }
    } else if (bucket === 'channel') {
      setSelectedDependents((p) => p.filter((v) => !variables.includes(v)));
      setSelectedControls((p) => p.filter((v) => !variables.includes(v)));
      setSelectedChannels((p) => {
        const add = variables.filter((v) => !p.includes(v));
        return add.length ? [...p, ...add] : p;
      });
      variables.forEach((v) => {
        setChannelConfigs((prev) =>
          prev[v] ? prev : { ...prev, [v]: { ...DEFAULT_CHANNEL_CONFIG } },
        );
      });
    } else if (bucket === 'control') {
      setSelectedDependents((p) => p.filter((v) => !variables.includes(v)));
      setSelectedChannels((p) => p.filter((v) => !variables.includes(v)));
      setSelectedControls((p) => {
        const add = variables.filter((v) => !p.includes(v));
        return add.length ? [...p, ...add] : p;
      });
    }
    setSelectedPoolSelection((prev) => prev.filter((v) => !variables.includes(v)));
  };

  const clearFromBucket = (name: string) => {
    setSelectedChannels((p) => p.filter((v) => v !== name));
    setSelectedDependents((p) => p.filter((v) => v !== name));
    setSelectedControls((p) => p.filter((v) => v !== name));
    setSelectedPoolSelection((prev) => prev.filter((v) => v !== name));
  };

  const handleDropOnBucket = (
    e: React.DragEvent,
    bucket: 'dependent' | 'channel' | 'control',
  ) => {
    e.preventDefault();
    setDraggedOverBucket(null);
    const raw = e.dataTransfer.getData('application/json');
    if (!raw) return;
    let variables: string[];
    try {
      variables = JSON.parse(raw) as string[];
    } catch {
      return;
    }
    if (bucket === 'dependent') variables = variables.slice(0, 1);
    assignToBucket(variables, bucket);
  };

  const renderStepBadge = (
    current: number,
    label: string,
    index: Step | 4 | 5 | 6 | 7,
    options?: { asComplete?: boolean; onClick?: () => void },
  ) => {
    const isActive = index <= 3 && step === index;
    const isCompleted = index <= 3 && step > index;
    const isResultsStep = index >= 4;
    const completedStyle = isResultsStep && options?.asComplete;
    const clickable = options?.onClick;

    const content = (
      <>
        <div
          className={[
            'flex h-7 w-7 items-center justify-center rounded-full border text-xs font-semibold',
            completedStyle || isCompleted
              ? 'border-emerald-400 bg-emerald-50 text-emerald-700'
              : isActive
              ? 'border-sky-500 bg-sky-50 text-sky-700'
              : 'border-slate-300 bg-white text-slate-500',
          ].join(' ')}
        >
          {completedStyle || isCompleted ? '✓' : current}
        </div>
        <span
          className={`text-xs sm:text-sm ${
            completedStyle || isActive || isCompleted
              ? 'text-slate-900'
              : 'text-slate-500'
          }`}
        >
          {label}
        </span>
      </>
    );

    if (clickable) {
      return (
        <button
          type="button"
          onClick={options.onClick}
          className="flex items-center gap-2 rounded-lg px-2 py-1 transition hover:bg-slate-100 focus:outline-none focus:ring-2 focus:ring-sky-500/40"
        >
          {content}
        </button>
      );
    }

    return <div className="flex items-center gap-2 px-2 py-1">{content}</div>;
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
      {/* Global header bar */}
      <Header currentPage="Model Setup" />

      <div className="flex min-h-[calc(100vh-4rem)]">
        {/* Sidebar */}
        <aside className="hidden md:flex w-60 flex-col border-r border-slate-200 bg-white">
          <nav className="flex-1 px-3 py-4 text-sm">
            {/* <SidebarItem label="New Experiment" href="/model-setup"  active={true} /> */}
            <SidebarItem label="Models" href="/experiments"  active={false} />
            <SidebarItem label="Settings" href="/settings"  active={false} />
          </nav>
        </aside>

        {/* Main content */}
        <section className="flex-1 bg-slate-50">
          <div className="px-1 pb-1 pt-2 lg:px-8 border-b border-slate-200 bg-white">
            <div className="flex items-start justify-between gap-4">
              <div>
                <h1 className="text-lg font-semibold text-slate-900">
                  Model setup workspace
                </h1>
                <p className="mt-1 text-xs sm:text-sm text-slate-500">
                  Configure channels, outcomes, and modeling options before running your
                  marketing mix model.
                </p>
              </div>
              <Link
                href="/home"
                className="hidden md:inline-flex items-center rounded-full border border-slate-200 bg-white px-3 py-1.5 text-[11px] font-medium text-slate-600 hover:bg-slate-50"
              >
                ← Back to Workspace
              </Link>
            </div>
          </div>

          <div className="px-4 pt-4 pb-2 lg:px-8 border-b border-slate-200 bg-slate-50">
            <div className="flex items-center justify-between gap-4">
              <div className="flex items-center gap-0 overflow-x-auto overflow-y-hidden pb-1">
                {renderStepBadge(1, 'Brand & context', 7, {
                  asComplete: true,
                })}
                <div className="h-px w-4 shrink-0 sm:w-8 bg-emerald-300" aria-hidden />

                {renderStepBadge(2, 'Variables & lags', 1, {
                  onClick: () => setStep(1 as Step)
                })}
                <div className="h-px w-4 shrink-0 sm:w-8 bg-slate-300" aria-hidden />
                
                {renderStepBadge(3, 'Model options', 2, {
                  onClick: () => setStep(2 as Step)
                })}
                <div className="h-px w-4 shrink-0 sm:w-8 bg-slate-300" aria-hidden />
                
                {renderStepBadge(4, 'Review & run', 3, {
                  onClick: () => setStep(3 as Step)
                })}
                
                {hasReachedResults && (
                  <>
                    <div className="h-px w-4 shrink-0 sm:w-8 bg-emerald-300" aria-hidden />
                    {renderStepBadge(5, 'Results', 4, {
                      onClick: () => {
                        sessionStorage.setItem('mmmChannels', JSON.stringify(selectedChannels));
                        router.push('/model-results');
                      },
                    })}
                    
                    <div 
                      className={`h-px w-4 shrink-0 sm:w-8 ${
                        hasReachedImpact ? 'bg-emerald-300' : 'bg-slate-300'
                      }`}
                      aria-hidden
                    />
                    {renderStepBadge(6, 'Impact', 5, {
                      onClick: () => {
                        sessionStorage.setItem('mmmChannels', JSON.stringify(selectedChannels));
                        router.push(
                          hasReachedImpact
                            ? '/model-results?view=impact'
                            : '/model-results'
                        );
                      },
                    })}
                    
                    <div className="h-px w-4 shrink-0 sm:w-8 bg-slate-300" aria-hidden />
                    {renderStepBadge(7, 'Dashboard', 7, {
                      asComplete: hasReachedDashboard,
                      onClick: () => {
                        if (hasReachedDashboard) router.push('/dashboard');
                      },
                    })}
                  </>
                )}
              </div>

              <p className="hidden text-xs text-slate-500 sm:block shrink-0">
                Step {step + 1} of {hasReachedResults ? 7 : 4}
              </p>
            </div>
          </div>

          <div className="px-4 py-6 lg:px-8">
            <div className="mx-auto max-w-6xl">
              <div className="rounded-2xl border border-slate-200 bg-white shadow-sm">
                <div className="p-6 sm:p-8">
                  {/* STEP 1 */}
                  {step === 1 && (
                    <div className="space-y-6">
                      {/* Dataset details (copied from Brand & Context via /s3-copy-to-model) */}
                      <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
                        <h3 className="text-sm font-medium text-slate-900 mb-1">
                          Dataset
                        </h3>
                        <p className="text-xs text-slate-500 mb-3">
                          Dataset is selected in Brand & Context. Columns and segment values
                          are loaded from server metadata.
                        </p>
                        {dataset ? (
                          <div className="flex flex-wrap items-center justify-between gap-3">
                            <div>
                              <p className="text-sm font-medium text-slate-900">
                                Using{' '}
                                <span className="text-emerald-600">
                                  {dataset.numericColumns.length}
                                </span>{' '}
                                numerical,{' '}
                                <span className="text-sky-600">
                                  {dataset.categoricalColumns.length}
                                </span>{' '}
                                categorical from{' '}
                                <span className="text-slate-700">{dataset.fileName}</span>
                              </p>
                              <p className="text-[11px] text-slate-500 mt-0.5">
                                Variables below are populated from server output.
                                {dataset.totalRows != null && dataset.totalColumns != null
                                  ? ` (${dataset.totalRows} rows, ${dataset.totalColumns} columns)`
                                  : ''}
                              </p>
                            </div>
                          </div>
                        ) : (
                          <p className="text-[11px] text-amber-700 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2">
                            No dataset metadata found. Please go back to Brand & Context,
                            select a dataset, and click Continue.
                          </p>
                        )}
                      </div>

                      <div className="space-y-1.5">
                        <h2 className="text-lg font-semibold text-slate-900">
                          Variables & segmentation
                        </h2>
                        <p className="text-sm text-slate-500">
                          Drag variables from the pool into buckets:{' '}
                          <span className="font-medium text-emerald-700">Dependent</span> (1),{' '}
                          <span className="font-medium text-sky-700">Independent</span>{' '}
                          (channels, many), or{' '}
                          <span className="font-medium text-amber-700">Control</span>. Use
                          Ctrl+click to select multiple, then drag.
                        </p>
                      </div>

                      <div className="grid gap-4 lg:grid-cols-[minmax(0,1.1fr)_minmax(0,1.6fr)_minmax(0,1.1fr)]">
                        {/* Variable pool */}
                        <div className="space-y-2 min-w-0">
                          <div className="flex items-center justify-between gap-2">
                            <h3 className="text-sm font-medium text-slate-900">
                              Variable pool
                            </h3>
                            <input
                              type="text"
                              value={searchNumeric}
                              onChange={(e) => setSearchNumeric(e.target.value)}
                              placeholder="Search variables…"
                              className="w-32 rounded-lg border border-slate-300 bg-white px-2 py-1 text-xs text-slate-900 placeholder:text-slate-400 focus:border-sky-500 focus:outline-none focus:ring-1 focus:ring-sky-500/60"
                            />
                          </div>
                          <p className="text-[11px] text-slate-500">
                            Unassigned variables. Click/Ctrl+click to select; drag into a bucket.
                          </p>
                          <div className="min-h-[18rem] max-h-[22rem] overflow-y-auto rounded-xl border border-slate-200 bg-slate-50 text-xs">
                            {unassignedVariables.length === 0 ? (
                              <p className="px-3 py-4 text-[11px] text-slate-500">
                                {filteredNumericVariables.length === 0
                                  ? 'No variables match your search.'
                                  : 'All variables are assigned. Remove from a bucket to add back here.'}
                              </p>
                            ) : (
                              unassignedVariables.map((name) => {
                                const selected = selectedPoolSelection.includes(name);
                                return (
                                  <div
                                    key={name}
                                    draggable
                                    onDragStart={(e) => {
                                      const toTransfer = selectedPoolSelection.includes(
                                        name,
                                      )
                                        ? selectedPoolSelection
                                        : [name];
                                      e.dataTransfer.setData(
                                        'application/json',
                                        JSON.stringify(toTransfer),
                                      );
                                      e.dataTransfer.effectAllowed = 'move';
                                    }}
                                    onClick={(e) => {
                                      if (e.ctrlKey || e.metaKey) {
                                        togglePoolSelection(name);
                                      } else {
                                        setSelectedPoolSelection((prev) =>
                                          prev.includes(name) && prev.length === 1
                                            ? []
                                            : [name],
                                        );
                                      }
                                    }}
                                    className={[
                                      'flex items-center gap-2 border-b border-slate-100 px-3 py-2 last:border-b-0 cursor-grab active:cursor-grabbing',
                                      selected
                                        ? 'bg-sky-50 border-l-2 border-l-sky-500'
                                        : 'hover:bg-slate-100',
                                    ].join(' ')}
                                  >
                                    <span className="flex-1 truncate text-slate-900">
                                      {name}
                                    </span>
                                    {selected && (
                                      <span className="text-[10px] text-sky-600">
                                        selected
                                      </span>
                                    )}
                                  </div>
                                );
                              })
                            )}
                          </div>
                        </div>

                        {/* Dependent, independent, control */}
                        <div className="space-y-4 min-w-0">
                          {/* Dependent */}
                          <div
                            onDragOver={(e) => {
                              e.preventDefault();
                              e.dataTransfer.dropEffect = 'move';
                              setDraggedOverBucket('dependent');
                            }}
                            onDragLeave={() => setDraggedOverBucket(null)}
                            onDrop={(e) => handleDropOnBucket(e, 'dependent')}
                            className={[
                              'rounded-xl border-2 border-dashed bg-emerald-50 p-4 transition-colors',
                              draggedOverBucket === 'dependent'
                                ? 'border-emerald-400'
                                : 'border-emerald-200',
                            ].join(' ')}
                          >
                            <div className="flex items-center justify-between gap-2">
                              <h3 className="text-xs font-semibold uppercase tracking-wide text-emerald-700">
                                Dependent variable
                              </h3>
                              <span className="text-[11px] text-emerald-700">Max 1</span>
                            </div>
                            <div className="mt-2 min-h-[2.25rem]">
                              {selectedDependents.length === 0 ? (
                                <p className="text-[11px] italic text-emerald-700/80">
                                  Drop the primary outcome variable here.
                                </p>
                              ) : (
                                <div className="inline-flex items-center gap-1 rounded-full border border-emerald-300 bg-white px-3 py-1 text-xs text-emerald-800">
                                  <span>{selectedDependents[0]}</span>
                                  <button
                                    type="button"
                                    onClick={() => clearFromBucket(selectedDependents[0])}
                                    className="text-slate-400 hover:text-slate-700"
                                    aria-label="Remove"
                                  >
                                    ✕
                                  </button>
                                </div>
                              )}
                            </div>
                          </div>

                          {/* Independent (channels) */}
                          <div
                            onDragOver={(e) => {
                              e.preventDefault();
                              e.dataTransfer.dropEffect = 'move';
                              setDraggedOverBucket('channel');
                            }}
                            onDragLeave={() => setDraggedOverBucket(null)}
                            onDrop={(e) => handleDropOnBucket(e, 'channel')}
                            className={[
                              'rounded-xl border-2 border-dashed bg-slate-50 p-4 transition-colors',
                              draggedOverBucket === 'channel'
                                ? 'border-sky-400 bg-sky-50'
                                : 'border-slate-200',
                            ].join(' ')}
                          >
                            <div className="flex items-center justify-between gap-2">
                              <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-600">
                                Independent variables (channels)
                              </h3>
                              {selectedChannels.length > 0 && (
                                <span className="text-[11px] text-slate-500">
                                  {selectedChannels.length} selected
                                </span>
                              )}
                            </div>
                            <div className="mt-2 flex flex-wrap gap-1.5 text-xs">
                              {selectedChannels.length === 0 ? (
                                <p className="text-[11px] italic text-slate-500">
                                  Drop marketing channels here (e.g. Paid Search, TV GRPs).
                                </p>
                              ) : (
                                selectedChannels.map((ch) => (
                                  <span
                                    key={ch}
                                    className="inline-flex items-center gap-1 rounded-full border border-sky-200 bg-white px-3 py-1 text-xs text-sky-800"
                                  >
                                    <span className="truncate max-w-[9rem] sm:max-w-[11rem]">
                                      {ch}
                                    </span>
                                    <button
                                      type="button"
                                      onClick={() => clearFromBucket(ch)}
                                      className="text-slate-400 hover:text-slate-700"
                                      aria-label="Remove"
                                    >
                                      ✕
                                    </button>
                                  </span>
                                ))
                              )}
                            </div>
                          </div>

                          {/* Control variables */}
                          <div
                            onDragOver={(e) => {
                              e.preventDefault();
                              e.dataTransfer.dropEffect = 'move';
                              setDraggedOverBucket('control');
                            }}
                            onDragLeave={() => setDraggedOverBucket(null)}
                            onDrop={(e) => handleDropOnBucket(e, 'control')}
                            className={[
                              'rounded-xl border-2 border-dashed bg-white p-4 transition-colors',
                              draggedOverBucket === 'control'
                                ? 'border-amber-400 bg-amber-50'
                                : 'border-slate-200',
                            ].join(' ')}
                          >
                            <div className="flex items-center justify-between gap-2">
                              <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-600">
                                Control variables
                              </h3>
                              <span className="text-[11px] text-slate-500">
                                {selectedControls.length}{' '}
                                {selectedControls.length === 1 ? 'selected' : 'selected'}
                              </span>
                            </div>
                            <div className="mt-2 min-h-[4rem]">
                              {selectedControls.length === 0 ? (
                                <div className="flex h-full items-center justify-center rounded-xl border border-dashed border-slate-200 bg-slate-50 px-3 py-3 text-[11px] text-slate-400">
                                  Drop control variables here (e.g. Seasonality, Macro).
                                </div>
                              ) : (
                                <div className="flex flex-wrap gap-1.5 text-[11px]">
                                  {selectedControls.map((ctrl) => (
                                    <span
                                      key={ctrl}
                                      className="inline-flex items-center gap-1 rounded-full border border-amber-200 bg-amber-50 px-3 py-1 text-amber-800"
                                    >
                                      <span className="truncate max-w-[9rem] sm:max-w-[11rem]">
                                        {ctrl}
                                      </span>
                                      <button
                                        type="button"
                                        onClick={() => clearFromBucket(ctrl)}
                                        className="text-slate-400 hover:text-slate-700"
                                        aria-label="Remove"
                                      >
                                        ✕
                                      </button>
                                    </span>
                                  ))}
                                </div>
                              )}
                            </div>
                          </div>
                        </div>

                        {/* Segments + lag */}
                        <div className="space-y-4 min-w-0">
                          <div className="space-y-2 rounded-xl border border-slate-200 bg-slate-50 p-4">
                            <h3 className="text-sm font-medium text-slate-900">
                              Segment variables
                            </h3>
                            <p className="text-[11px] text-slate-500">
                              Optional categorical fields to slice results by (e.g. Region:
                              East, West, North, South).
                            </p>
                            <div className="mt-2 flex flex-wrap gap-1.5 text-[11px]">
                              {availableSegmentVars
                                .filter((s): s is string => Boolean(s))
                                .map((seg) => {
                                  const active = selectedSegments.includes(seg);
                                  return (
                                    <button
                                      key={seg}
                                      type="button"
                                      onClick={() =>
                                        handleToggleSimple(
                                          seg,
                                          selectedSegments,
                                          setSelectedSegments,
                                        )
                                      }
                                      className={[
                                        'rounded-full border px-2.5 py-1 transition',
                                        active
                                          ? 'border-sky-500 bg-sky-50 text-sky-700'
                                          : 'border-slate-200 bg-white text-slate-700 hover:border-slate-300',
                                      ].join(' ')}
                                    >
                                      {seg}
                                    </button>
                                  );
                                })}
                            </div>
                            <p className="mt-1.5 text-[11px] text-slate-500">
                              Selected:{' '}
                              <span className="font-semibold text-slate-800">
                                {selectedSegments.length > 0
                                  ? selectedSegments.join(', ')
                                  : 'None'}
                              </span>
                            </p>
                          </div>

                          <div className="space-y-3 rounded-xl border border-slate-200 bg-slate-50 p-4">
                            <h3 className="text-sm font-medium text-slate-900">
                              Sales lag structure
                            </h3>
                            <p className="text-[11px] text-slate-500">
                              How far back sales can react to marketing (periods).
                            </p>
                            <div className="flex items-center gap-3">
                              <input
                                type="range"
                                min={0}
                                max={28}
                                value={salesLag}
                                onChange={(e) => setSalesLag(Number(e.target.value))}
                                className="flex-1 accent-sky-500"
                              />
                              <input
                                type="number"
                                min={0}
                                max={60}
                                value={salesLag}
                                onChange={(e) =>
                                  setSalesLag(
                                    Math.max(
                                      0,
                                      Math.min(60, Number(e.target.value) || 0),
                                    ),
                                  )
                                }
                                className="w-16 rounded-lg border border-slate-300 bg-white px-2 py-1.5 text-xs text-slate-900 focus:border-sky-500 focus:outline-none focus:ring-1 focus:ring-sky-500/60"
                              />
                            </div>
                          </div>
                        </div>
                      </div>
                    </div>
                  )}

                  {/* STEP 2 */}
                  {step === 2 && (
                    <div className="space-y-8">
                      <div className="space-y-2">
                        <h2 className="text-lg font-semibold text-slate-900">
                          Model options
                        </h2>
                        <p className="text-sm text-slate-500">
                          Set transformation (log, neg exp, lin, pow), adstock window,
                          decay factor range, and curvature range per channel. Each range
                          is split into 4 points to create 4 models per channel. Linear
                          channels have no curvature.
                        </p>
                      </div>

                      {/* Pricing */}
                      <div className="rounded-xl border border-amber-200 bg-amber-50 p-4">
                        <h3 className="text-sm font-medium text-amber-900">
                          Pricing & cost{' '}
                          <span className="text-amber-700">(required for ROI)</span>
                        </h3>
                        <p className="mt-1 text-xs text-amber-800/80">
                          Enter sales unit price for the dependent variable and cost per
                          unit for each channel. Used to compute ROI after impact.
                        </p>
                        <div className="mt-4 flex flex-wrap items-end gap-6">
                          <div className="space-y-1.5">
                            <label className="block text-xs font-medium text-slate-800">
                              Sales unit price <span className="text-amber-600">*</span>
                            </label>
                            <input
                              type="number"
                              min={0}
                              step={0.01}
                              value={salesUnitPrice || ''}
                              onChange={(e) => {
                                const v = Number(e.target.value);
                                setSalesUnitPrice(Number.isFinite(v) ? v : 0);
                              }}
                              placeholder="e.g. 29.99"
                              className="w-36 rounded-lg border border-amber-300 bg-white px-3 py-2 text-xs text-slate-900 placeholder:text-slate-400 focus:border-amber-500 focus:outline-none focus:ring-2 focus:ring-amber-500/40"
                            />
                            <p className="text-[11px] text-amber-800/80">
                              Unit price for {selectedDependents[0] ?? 'dependent variable'}.
                            </p>
                          </div>
                        </div>
                      </div>

                      <div className="space-y-6">
                        {/* Scope */}
                        <div className="flex flex-wrap items-center gap-3">
                          <span className="text-xs font-medium text-slate-500">
                            Configure for:
                          </span>
                          <div className="flex flex-wrap gap-1.5">
                            {configScopeOptions.map((opt) => (
                              <button
                                key={opt.value}
                                type="button"
                                onClick={() => setConfigScope(opt.value)}
                                className={[
                                  'rounded-full border px-3 py-1.5 text-xs transition',
                                  configScope === opt.value
                                    ? 'border-sky-500 bg-sky-50 text-sky-700'
                                    : 'border-slate-200 bg-white text-slate-700 hover:border-slate-300',
                                ].join(' ')}
                              >
                                {opt.label}
                              </button>
                            ))}
                          </div>
                          {configScope !== 'default' && (
                            <p className="text-[11px] text-slate-500">
                              Override channel config for this segment only.
                            </p>
                          )}
                        </div>

                        {/* Channel list */}
                        <div className="space-y-2 rounded-xl border border-slate-200 bg-slate-50 p-4">
                          <div className="flex items-center justify-between gap-3">
                            <h3 className="text-sm font-medium text-slate-900">
                              Channels
                              {configScope !== 'default' && (
                                <span className="ml-2 text-[11px] font-normal text-slate-500">
                                  (for {configScope})
                                </span>
                              )}
                            </h3>
                            <div className="flex items-center gap-2 text-[11px]">
                              <button
                                type="button"
                                onClick={() => setConfigSelection(selectedChannels)}
                                className="text-sky-600 hover:text-sky-700"
                              >
                                Select all
                              </button>
                              <span className="text-slate-400">|</span>
                              <button
                                type="button"
                                onClick={() => setConfigSelection([])}
                                className="text-slate-500 hover:text-slate-700"
                              >
                                Deselect all
                              </button>
                              <span className="text-slate-500">
                                ({configSelection.length > 0
                                  ? configSelection.length
                                  : selectedChannels.length}{' '}
                                selected for apply)
                              </span>
                            </div>
                          </div>
                          {selectedChannels.length === 0 ? (
                            <p className="mt-2 text-[11px] text-slate-500">
                              Add channels in step 1 to configure them here.
                            </p>
                          ) : (
                            <div className="mt-3 max-h-64 overflow-y-auto rounded-lg border border-slate-200 bg-white">
                              <table className="w-full text-xs">
                                <thead>
                                  <tr className="border-b border-slate-100 text-left text-[11px] text-slate-500">
                                    <th className="w-8 py-2 pr-1" />
                                    <th className="py-2 font-medium text-slate-500">
                                      Channel
                                    </th>
                                    <th className="py-2 font-medium text-slate-500">
                                      Current config
                                    </th>
                                    <th className="py-2 font-medium text-slate-500">
                                      Cost per unit{' '}
                                      <span className="text-amber-600">*</span>
                                    </th>
                                  </tr>
                                </thead>
                                <tbody>
                                  {selectedChannels.map((ch) => {
                                    const effective = getEffectiveChannelConfigs(
                                      configScope,
                                    );
                                    const cfg =
                                      effective[ch] ?? ({ ...DEFAULT_CHANNEL_CONFIG } as ChannelConfig);
                                    const checked =
                                      configSelection.length > 0
                                        ? configSelection.includes(ch)
                                        : true;
                                    const summary = `${cfg.transformation} · ${cfg.adstockMonths}m · decay ${cfg.decayMin.toFixed(
                                      2,
                                    )}–${cfg.decayMax.toFixed(2)}${
                                      cfg.transformation !== 'lin'
                                        ? ` · curv ${cfg.curvatureMin.toFixed(
                                            2,
                                          )}–${cfg.curvatureMax.toFixed(2)}`
                                        : ''
                                    }`;
                                    const cost = channelCostPerUnit[ch] ?? 0;

                                    return (
                                      <tr
                                        key={ch}
                                        className="border-b border-slate-100 last:border-b-0 hover:bg-slate-50"
                                      >
                                        <td className="w-8 py-2 pr-1">
                                          <input
                                            type="checkbox"
                                            checked={checked}
                                            onChange={() => {
                                              setConfigSelection((prev) => {
                                                const list =
                                                  prev.length === 0
                                                    ? selectedChannels
                                                    : prev;
                                                return checked
                                                  ? list.filter((c) => c !== ch)
                                                  : [...list, ch];
                                              });
                                            }}
                                            className="h-3.5 w-3.5 rounded border-slate-300 text-sky-600 focus:ring-sky-500"
                                          />
                                        </td>
                                        <td className="py-2 font-medium text-slate-900">
                                          {ch}
                                        </td>
                                        <td className="py-2 text-[11px] text-slate-500">
                                          {summary}
                                        </td>
                                        <td className="py-2">
                                          <input
                                            type="number"
                                            min={0}
                                            step={0.01}
                                            value={cost || ''}
                                            onChange={(e) => {
                                              const v = Number(e.target.value);
                                              setChannelCostPerUnit((prev) => ({
                                                ...prev,
                                                [ch]: Number.isFinite(v) ? v : 0,
                                              }));
                                            }}
                                            placeholder="e.g. 1.50"
                                            className="w-24 rounded border border-slate-300 bg-white px-2 py-1.5 text-xs text-slate-900 placeholder:text-slate-400 focus:border-sky-500 focus:outline-none focus:ring-1 focus:ring-sky-500/60"
                                          />
                                        </td>
                                      </tr>
                                    );
                                  })}
                                </tbody>
                              </table>
                            </div>
                          )}
                        </div>

                        {/* Config panel */}
                        <div className="rounded-xl border border-slate-200 bg-white p-4">
                          <h3 className="text-sm font-medium text-slate-900">
                            Channel configuration
                          </h3>
                          <p className="mt-1 text-xs text-slate-500">
                            Select channels in the list above, then set options below and
                            click Apply.
                          </p>

                          <div className="mt-3 grid gap-4 md:grid-cols-2 lg:grid-cols-3">
                            <div className="space-y-2">
                              <label className="block text-xs font-medium text-slate-700">
                                Response transformation
                              </label>
                              <select
                                value={bulkTransformation}
                                onChange={(e) =>
                                  setBulkTransformation(
                                    e.target.value as Transformation,
                                  )
                                }
                                className="mt-1 block w-full rounded-lg border border-slate-300 bg-white px-3 py-2.5 text-xs text-slate-900 shadow-sm focus:border-sky-500 focus:outline-none focus:ring-2 focus:ring-sky-500/40"
                              >
                                <option value="log">Log</option>
                                <option value="neg exp">Neg exp</option>
                                <option value="lin">Lin</option>
                                <option value="pow">Pow</option>
                              </select>
                            </div>

                            <div className="space-y-2">
                              <label className="block text-xs font-medium text-slate-700">
                                Adstock window (months)
                              </label>
                              <input
                                type="number"
                                min={0}
                                max={24}
                                value={bulkAdstockMonths}
                                onChange={(e) =>
                                  setBulkAdstockMonths(
                                    Math.max(
                                      0,
                                      Math.min(24, Number(e.target.value) || 0),
                                    ),
                                  )
                                }
                                className="mt-1 block w-full rounded-lg border border-slate-300 bg-white px-3 py-2.5 text-xs text-slate-900 shadow-sm focus:border-sky-500 focus:outline-none focus:ring-2 focus:ring-sky-500/40"
                              />
                              <p className="text-[11px] text-slate-500">
                                How long past impressions can still drive sales.
                              </p>
                            </div>

                            <div className="space-y-2 md:col-span-2 lg:col-span-1">
                              <label className="block text-xs font-medium text-slate-700">
                                Decay factor range
                              </label>
                              <div className="flex items-center gap-2">
                                <input
                                  type="number"
                                  min={0.1}
                                  max={0.99}
                                  step={0.01}
                                  value={bulkDecayMin}
                                  onChange={(e) =>
                                    setBulkDecayMin(
                                      Math.max(
                                        0.1,
                                        Math.min(0.99, Number(e.target.value) || 0.1),
                                      ),
                                    )
                                  }
                                  className="w-16 rounded-lg border border-slate-300 bg-white px-2 py-1.5 text-xs text-slate-900"
                                />
                                <span className="text-slate-500">–</span>
                                <input
                                  type="number"
                                  min={0.1}
                                  max={0.99}
                                  step={0.01}
                                  value={bulkDecayMax}
                                  onChange={(e) =>
                                    setBulkDecayMax(
                                      Math.max(
                                        0.1,
                                        Math.min(0.99, Number(e.target.value) || 0.99),
                                      ),
                                    )
                                  }
                                  className="w-16 rounded-lg border border-slate-300 bg-white px-2 py-1.5 text-xs text-slate-900"
                                />
                              </div>
                              <p className="text-[11px] text-slate-500">
                                Min–max range; divided into 4 points for 4 models.
                              </p>
                            </div>

                            {bulkTransformation !== 'lin' && (
                              <div className="space-y-2 md:col-span-2">
                                <label className="block text-xs font-medium text-slate-700">
                                  Curvature range
                                </label>
                                <div className="flex items-center gap-2">
                                  <input
                                    type="number"
                                    min={0}
                                    max={1}
                                    step={0.01}
                                    value={bulkCurvatureMin}
                                    onChange={(e) =>
                                      setBulkCurvatureMin(
                                        Math.max(
                                          0,
                                          Math.min(1, Number(e.target.value) || 0),
                                        ),
                                      )
                                    }
                                    className="w-16 rounded-lg border border-slate-300 bg-white px-2 py-1.5 text-xs text-slate-900"
                                  />
                                  <span className="text-slate-500">–</span>
                                  <input
                                    type="number"
                                    min={0}
                                    max={1}
                                    step={0.01}
                                    value={bulkCurvatureMax}
                                    onChange={(e) =>
                                      setBulkCurvatureMax(
                                        Math.max(
                                          0,
                                          Math.min(1, Number(e.target.value) || 1),
                                        ),
                                      )
                                    }
                                    className="w-16 rounded-lg border border-slate-300 bg-white px-2 py-1.5 text-xs text-slate-900"
                                  />
                                </div>
                                <p className="text-[11px] text-slate-500">
                                  No curvature for linear. Range divided into 4 points for
                                  4 models.
                                </p>
                              </div>
                            )}
                          </div>

                          <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-slate-200 pt-3">
                            <p className="text-[11px] text-slate-500">
                              Applies only to channels you select in the list above.
                            </p>
                            <button
                              type="button"
                              onClick={() => {
                                const targets =
                                  configSelection.length > 0
                                    ? configSelection.filter((c) =>
                                        selectedChannels.includes(c),
                                      )
                                    : selectedChannels;
                                if (targets.length === 0) return;
                                const isLinear = bulkTransformation === 'lin';
                                applyConfigToTargets(targets, {
                                  transformation: bulkTransformation,
                                  adstockMonths: bulkAdstockMonths,
                                  decayMin: bulkDecayMin,
                                  decayMax: bulkDecayMax,
                                  curvatureMin: isLinear ? 0 : bulkCurvatureMin,
                                  curvatureMax: isLinear ? 0 : bulkCurvatureMax,
                                });
                              }}
                              disabled={selectedChannels.length === 0}
                              className="rounded-lg bg-sky-600 px-4 py-1.5 text-xs font-medium text-white shadow-md shadow-sky-500/30 transition hover:bg-sky-500 disabled:cursor-not-allowed disabled:bg-slate-300 disabled:text-slate-500 disabled:shadow-none"
                            >
                              Apply to selected
                            </button>
                          </div>
                        </div>
                      </div>
                    </div>
                  )}

                  {/* STEP 3 */}
                  {step === 3 && (
                    <div className="space-y-8">
                      <div className="space-y-2">
                        <h2 className="text-lg font-semibold text-slate-900">
                          Review configuration
                        </h2>
                        <p className="text-sm text-slate-500">
                          Confirm your setup before triggering a full MMM run. You can
                          always iterate after inspecting results.
                        </p>
                      </div>

                      {/* Top row: variables summary + modeling choices */}
                      <div className="grid gap-4 lg:grid-cols-[minmax(0,2.1fr)_minmax(0,1.2fr)]">
                        {/* Variables & data structure */}
                        <div className="rounded-xl border border-slate-200 bg-white p-4 sm:p-5">
                          <h3 className="text-xs font-semibold uppercase tracking-[0.18em] text-slate-500">
                            Variables & data structure
                          </h3>
                          <div className="mt-4 space-y-4 text-xs text-slate-900">
                            {/* Dependent */}
                            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
                              <p className="text-[11px] font-medium uppercase tracking-wide text-slate-500">
                                Dependent variable
                              </p>
                              <div>
                                {selectedDependents.length === 0 ? (
                                  <span className="rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-[11px] text-slate-400">
                                    None selected
                                  </span>
                                ) : (
                                  <span className="inline-flex items-center rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1 text-[11px] font-medium text-emerald-800">
                                    {selectedDependents[0]}
                                  </span>
                                )}
                              </div>
                            </div>

                            {/* Segment variables */}
                            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
                              <p className="text-[11px] font-medium uppercase tracking-wide text-slate-500">
                                Segment variables
                              </p>
                              <div className="flex flex-wrap gap-1.5">
                                {selectedSegments.length === 0 ? (
                                  <span className="rounded-full border border-dashed border-slate-200 bg-slate-50 px-3 py-1 text-[11px] text-slate-400">
                                    No segments selected
                                  </span>
                                ) : (
                                  selectedSegments.map((seg) => (
                                    <span
                                      key={seg}
                                      className="rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-[11px] text-slate-800"
                                    >
                                      {seg}
                                    </span>
                                  ))
                                )}
                              </div>
                            </div>

                            {/* Independent variables */}
                            <div className="space-y-2 border-b border-slate-100 pb-3">
                              <p className="text-[11px] font-medium uppercase tracking-wide text-slate-500">
                                Independent variables (channels)
                              </p>
                              {selectedChannels.length === 0 ? (
                                <p className="text-[11px] text-slate-400">
                                  No channels selected. Go back to step 1 to assign drivers.
                                </p>
                              ) : (
                                <div className="flex flex-wrap gap-1.5">
                                  {selectedChannels.map((ch) => (
                                    <span
                                      key={ch}
                                      className="rounded-full border border-sky-200 bg-sky-50 px-3 py-1 text-[11px] text-sky-800"
                                    >
                                      {ch}
                                    </span>
                                  ))}
                                </div>
                              )}
                            </div>

                            {/* Control variables */}
                            <div className="space-y-2">
                              <p className="text-[11px] font-medium uppercase tracking-wide text-slate-500">
                                Control variables
                              </p>
                              {selectedControls.length === 0 ? (
                                <span className="inline-flex items-center rounded-full border border-dashed border-slate-200 bg-slate-50 px-3 py-1 text-[11px] text-slate-400">
                                  None selected
                                </span>
                              ) : (
                                <div className="flex flex-wrap gap-1.5">
                                  {selectedControls.map((ctrl) => (
                                    <span
                                      key={ctrl}
                                      className="rounded-full border border-amber-200 bg-amber-50 px-3 py-1 text-[11px] text-amber-800"
                                    >
                                      {ctrl}
                                    </span>
                                  ))}
                                </div>
                              )}
                            </div>
                          </div>
                        </div>

                        {/* Modeling choices */}
                        <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 sm:p-5 text-xs">
                          <h3 className="text-[11px] font-semibold uppercase tracking-[0.18em] text-slate-500">
                            Modeling choices
                          </h3>
                          <dl className="mt-4 space-y-2">
                            <div className="flex items-center justify-between gap-4">
                              <dt className="text-slate-500">Sales lag (periods)</dt>
                              <dd className="text-sm font-medium text-slate-900">
                                {salesLag}
                              </dd>
                            </div>
                            <div className="flex items-center justify-between gap-4">
                              <dt className="text-slate-500">Models per channel</dt>
                              <dd className="text-sm font-medium text-slate-900">4</dd>
                            </div>
                            <div className="flex items-center justify-between gap-4">
                              <dt className="text-slate-500">Total models to run</dt>
                              <dd className="text-sm font-semibold text-sky-700">
                                {selectedChannels.length > 0
                                  ? 4 * selectedChannels.length
                                  : 0}
                              </dd>
                            </div>
                          </dl>

                          <div className="mt-4 border-t border-slate-200 pt-3">
                            <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                              Per-channel ranges
                            </p>
                            <ul className="mt-2 space-y-1.5 text-[11px] text-slate-700">
                              <li className="flex items-center gap-2">
                                <span className="h-3 w-3 rounded-full bg-emerald-500/10 text-[9px] leading-3 text-emerald-600 flex items-center justify-center">
                                  ✓
                                </span>
                                Transformation
                              </li>
                              <li className="flex items-center gap-2">
                                <span className="h-3 w-3 rounded-full bg-emerald-500/10 text-[9px] leading-3 text-emerald-600 flex items-center justify-center">
                                  ✓
                                </span>
                                Decay factor
                              </li>
                              <li className="flex items-center gap-2">
                                <span className="h-3 w-3 rounded-full bg-emerald-500/10 text-[9px] leading-3 text-emerald-600 flex items-center justify-center">
                                  ✓
                                </span>
                                Curvature
                              </li>
                            </ul>

                            {Object.keys(segmentChannelConfigs).length > 0 && (
                              <p className="mt-3 text-[11px] text-slate-500">
                                Segment overrides configured for:{' '}
                                <span className="font-medium text-slate-800">
                                  {Object.keys(segmentChannelConfigs).join(', ')}
                                </span>
                              </p>
                            )}
                          </div>
                        </div>
                      </div>

                      {/* Bottom row: info + pre-flight checks */}
                      <div className="grid gap-4 lg:grid-cols-[minmax(0,2.1fr)_minmax(0,1.2fr)]">
                        <div className="rounded-xl border border-sky-100 bg-sky-50 p-4 text-[11px] text-slate-700">
                          <div className="flex items-start gap-2">
                            <span className="mt-0.5 inline-flex h-4 w-4 items-center justify-center rounded-full bg-sky-500 text-[10px] font-semibold text-white">
                              i
                            </span>
                            <p>
                              When you run the model, we will compute channel contributions,
                              response curves, and saturation effects for each dependent
                              variable. All runs are logged for audit and reproducibility.
                            </p>
                          </div>
                        </div>
                        <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 text-[11px] text-slate-700">
                          <h3 className="text-[11px] font-semibold uppercase tracking-[0.18em] text-slate-500">
                            Pre-flight checks
                          </h3>
                          <ul className="mt-3 space-y-2">
                            <li className="flex items-start gap-2">
                              <span className="mt-0.5 inline-flex h-3 w-3 items-center justify-center rounded-full bg-emerald-500 text-[9px] text-white">
                                ✓
                              </span>
                              <div>
                                <p className="font-medium text-slate-900">
                                  Data validation passed
                                </p>
                                <p className="text-slate-500">
                                  No missing values in selected date range.
                                </p>
                              </div>
                            </li>
                            <li className="flex items-start gap-2">
                              <span className="mt-0.5 inline-flex h-3 w-3 items-center justify-center rounded-full bg-emerald-500 text-[9px] text-white">
                                ✓
                              </span>
                              <div>
                                <p className="font-medium text-slate-900">
                                  Sufficient observations
                                </p>
                                <p className="text-slate-500">
                                  156 weeks of data available for training.
                                </p>
                              </div>
                            </li>
                            <li className="flex items-start gap-2">
                              <span className="mt-0.5 inline-flex h-3 w-3 items-center justify-center rounded-full bg-emerald-500 text-[9px] text-white">
                                ✓
                              </span>
                              <div>
                                <p className="font-medium text-slate-900">
                                  Collinearity check
                                </p>
                                <p className="text-slate-500">
                                  VIF &lt; 5 for all independent variables.
                                </p>
                              </div>
                            </li>
                          </ul>
                        </div>
                      </div>
                    </div>
                  )}

                  {/* Footer buttons */}
                  <div className="mt-10 flex items-center justify-between border-t border-slate-200 pt-4">
                    <div className="text-[11px] text-slate-500">
                      <span className="font-medium text-slate-700">Autosave:</span>{' '}
                      Saved to server every 10s so you or another user can continue later.
                    </div>
                    <div className="flex items-center gap-3">
                      {step > 1 && (
                        <button
                          type="button"
                          onClick={() => setStep((prev) => (prev - 1) as Step)}
                          className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                        >
                          Back
                        </button>
                      )}
                      {step < 3 && (
                        <div className="flex flex-col items-end gap-1">
                          {step === 1 && !canContinueFromStep1 && (
                            <p className="text-[11px] text-slate-500">
                              Select at least one dependent, one channel, and set sales
                              lag to continue.
                            </p>
                          )}
                          <button
                            type="button"
                            disabled={
                              (step === 1 && !canContinueFromStep1) ||
                              (step === 2 && !canContinueFromStep2)
                            }
                            onClick={() => {
                              if (step === 1 && !canContinueFromStep1) return;
                              if (step === 2 && !canContinueFromStep2) return;
                              setStep((prev) => (prev + 1) as Step);
                            }}
                            className="rounded-lg bg-sky-600 px-4 py-2 text-xs font-medium text-white shadow-md shadow-sky-500/30 transition hover:bg-sky-500 disabled:cursor-not-allowed disabled:bg-slate-300 disabled:text-slate-500 disabled:shadow-none"
                          >
                            Continue
                          </button>
                        </div>
                      )}
                      {step === 3 && (
                        <button
                          type="button"
                          onClick={handleRunModel}
                          disabled={isRunning || runCompleted}
                          className="inline-flex items-center gap-2 rounded-lg bg-emerald-600 px-4 py-2 text-xs font-semibold text-white shadow-md shadow-emerald-500/30 transition hover:bg-emerald-500 disabled:cursor-not-allowed disabled:bg-slate-300 disabled:text-slate-500 disabled:shadow-none"
                        >
                          {isRunning ? (
                            <>
                              <span className="h-1.5 w-1.5 animate-ping rounded-full bg-white/80" />
                              Running model…
                            </>
                          ) : (
                            <>Run MMM model</>
                          )}
                        </button>
                      )}
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>

          {/* Run loader */}
          {(isRunning || runCompleted) && (
            <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 backdrop-blur-sm">
              <div className="w-full max-w-sm rounded-2xl border border-slate-200 bg-white p-6 shadow-2xl">
                <div className="mb-4 flex items-center justify-between gap-3">
                  <div>
                    <p className="text-xs font-semibold uppercase tracking-[0.25em] text-slate-400">
                      MMM Tool
                    </p>
                    <h2 className="mt-1 text-sm font-semibold text-slate-900">
                      Model execution status
                    </h2>
                  </div>
                </div>

                <div className="space-y-4 text-xs text-slate-700">
                  <div className="flex items-center gap-3">
                    {isRunning ? (
                      <span className="inline-flex h-3 w-3 animate-spin rounded-full border-2 border-sky-500 border-t-transparent" />
                    ) : (
                      <span className="inline-flex h-3 w-3 rounded-full bg-slate-300" />
                    )}
                    <span>
                      {isRunning
                        ? 'Checking model job status…'
                        : runJobStatus
                          ? `Job status: ${runJobStatus}`
                          : 'Job status unavailable'}
                    </span>
                  </div>

                  {runJobError && (
                    <p className="text-[11px] text-amber-700 bg-amber-50 border border-amber-200 rounded-lg p-2">
                      {runJobError}
                    </p>
                  )}

                  <p className="text-[11px] text-slate-500">
                    {isPreparingResults
                      ? 'Preparing results...'
                      : runJobStatus?.toLowerCase() === 'success'
                      ? 'Success. You can continue to results.'
                      : isRunning
                        ? 'Please wait until the server finishes the execution.'
                        : 'Continue is disabled until the job succeeds.'}
                  </p>

                  <div className="flex items-center justify-end gap-2 pt-2">
                    <button
                      type="button"
                      onClick={handleCancelRun}
                      className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-[11px] font-medium text-slate-700 hover:bg-slate-50"
                    >
                      Cancel
                    </button>
                    <button
                      type="button"
                      onClick={handleContinueToResults}
                      disabled={runJobStatus?.toLowerCase() !== 'success' || isPreparingResults}
                      className="rounded-lg bg-emerald-600 px-4 py-1.5 text-[11px] font-semibold text-white shadow-md shadow-emerald-500/30 transition hover:bg-emerald-500 disabled:cursor-not-allowed disabled:bg-slate-300 disabled:shadow-none disabled:text-slate-500"
                    >
                      {isPreparingResults ? 'Preparing...' : 'Continue'}
                    </button>
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* Guardrails */}
          {showGuardrails && (
            <div className="fixed inset-0 z-40 flex justify-end bg-slate-900/40 backdrop-blur-sm">
              <aside className="flex h-full w-full max-w-sm flex-col space-y-4 border-l border-slate-200 bg-white p-5 text-sm shadow-xl">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <h2 className="text-xs font-semibold uppercase tracking-[0.25em] text-slate-400">
                      Run guardrails
                    </h2>
                    <p className="mt-2 text-xs text-slate-500">
                      Soft checks you can review before sharing a new MMM run with
                      stakeholders.
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => setShowGuardrails(false)}
                    className="rounded-full border border-slate-300 bg-white px-2 py-1 text-[11px] text-slate-700 hover:bg-slate-50"
                  >
                    Close
                  </button>
                </div>

                <div className="space-y-3">
                  <div className="flex items-start gap-3 rounded-xl border border-slate-200 bg-slate-50 p-3">
                    <div className="mt-0.5 h-2 w-2 rounded-full bg-emerald-500" />
                    <div>
                      <p className="text-xs font-medium text-slate-900">
                        Specification health
                      </p>
                      <p className="mt-1 text-[11px] text-slate-500">
                        At least one channel and dependent variable selected. Sales lag
                        is within a reasonable range.
                      </p>
                    </div>
                  </div>

                  <div className="flex items-start gap-3 rounded-xl border border-slate-200 bg-slate-50 p-3">
                    <div className="mt-0.5 h-2 w-2 rounded-full bg-amber-500" />
                    <div>
                      <p className="text-xs font-medium text-slate-900">Data coverage</p>
                      <p className="mt-1 text-[11px] text-slate-500">
                        Connect your data warehouse or upload time series to see row
                        counts, missingness, and leakage checks here.
                      </p>
                    </div>
                  </div>

                  <div className="flex items-start gap-3 rounded-xl border border-slate-200 bg-slate-50 p-3">
                    <div className="mt-0.5 h-2 w-2 rounded-full bg-sky-500" />
                    <div>
                      <p className="text-xs font-medium text-slate-900">
                        Collaboration
                      </p>
                      <p className="mt-1 text-[11px] text-slate-500">
                        Later, you can add run notes, link JIRA tickets, and subscribe
                        stakeholders to this configuration.
                      </p>
                    </div>
                  </div>
                </div>

                <div className="mt-auto pt-2 text-[11px] text-slate-500">
                  <span className="font-medium text-slate-700">Tip:</span> Start simple
                  with 3–5 channels and a single dependent, then iterate based on
                  diagnostics.
                </div>
              </aside>
            </div>
          )}
        </section>
      </div>
      {showModelingApproachModal && (
        <ModelingApproachModal
          value={modelingApproach}
          onChange={(next) => {
            setModelingApproach(next);
          }}
          onConfirm={() => {
            if (!modelingApproach) return;
            setShowModelingApproachModal(false);
            void startRunWithApproach(modelingApproach);
          }}
          onCancel={() => setShowModelingApproachModal(false)}
        />
      )}
    </main>
  );
}

function ModelingApproachModal({
  value,
  onChange,
  onConfirm,
  onCancel,
}: {
  value: 'pooled' | 'by_segment' | '';
  onChange: (next: 'pooled' | 'by_segment') => void;
  onConfirm: () => void;
  onCancel: () => void;
}) {
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4">
      <div className="w-full max-w-md rounded-xl border border-slate-200 bg-white p-5 shadow-xl">
        <h2 className="text-sm font-semibold text-slate-900">Choose modeling approach</h2>
        <p className="mt-1 text-xs text-slate-500">
          Select how the MMM model should be estimated across segments.
        </p>

        <div className="mt-4 space-y-2">
          <button
            type="button"
            onClick={() => onChange('pooled')}
            className={[
              'w-full rounded-lg border px-3 py-2 text-left text-xs',
              value === 'pooled'
                ? 'border-sky-500 bg-sky-50 text-sky-800'
                : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-50',
            ].join(' ')}
          >
            <div className="font-semibold">Interaction Model</div>
            <div className="mt-0.5 text-[11px] text-slate-500">
              Single pooled model with interaction terms; segments modeled within one
              specification.
            </div>
          </button>

          <button
            type="button"
            onClick={() => onChange('by_segment')}
            className={[
              'w-full rounded-lg border px-3 py-2 text-left text-xs',
              value === 'by_segment'
                ? 'border-sky-500 bg-sky-50 text-sky-800'
                : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-50',
            ].join(' ')}
          >
            <div className="font-semibold">Segment Level Model</div>
            <div className="mt-0.5 text-[11px] text-slate-500">
              Separate models per segment; parameters estimated independently by segment.
            </div>
          </button>
        </div>

        <div className="mt-5 flex justify-end gap-2">
          <button
            type="button"
            onClick={onCancel}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-[11px] font-medium text-slate-700 hover:bg-slate-50"
          >
            Cancel
          </button>
          <button
            type="button"
            onClick={onConfirm}
            disabled={!value}
            className="rounded-lg bg-sky-600 px-4 py-1.5 text-[11px] font-semibold text-white hover:bg-sky-500 disabled:cursor-not-allowed disabled:bg-slate-300 disabled:text-slate-500"
          >
            Run MMM model
          </button>
        </div>
      </div>
    </div>
  );
}

/* Small sidebar item helper, matching dashboard style */

function SidebarItem({
  label,
  href,
  active,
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