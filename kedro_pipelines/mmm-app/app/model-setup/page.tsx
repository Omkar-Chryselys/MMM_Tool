'use client';

import { useState, useEffect } from 'react';
import { useRouter } from 'next/navigation';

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

function pointsFromRange(min: number, max: number, n: number): number[] {
  if (n <= 1) return [min];
  const step = (max - min) / (n - 1);
  return Array.from({ length: n }, (_, i) => min + step * i);
}

// In a real app these would come from the dataset schema (e.g. uploaded table)
// For now they are static placeholders, but the UX is designed to scale to
// dozens of numeric variables.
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

// Demo: segment values shown in results when this segment is selected
const SEGMENT_DEMO_VALUES: Record<string, string> = {
  Region: 'East, West, North, South',
};

// Segment values per segment variable (for segment-level channel config)
const SEGMENT_VALUES: Record<string, string[]> = {
  Region: ['East', 'West', 'North', 'South'],
  Market: ['US', 'EMEA', 'APAC'],
  Country: ['US', 'UK', 'DE', 'FR'],
};

export default function ModelSetupPage() {
  const router = useRouter();
  const [step, setStep] = useState<Step>(1);

  const [selectedChannels, setSelectedChannels] = useState<string[]>([]);
  const [selectedDependents, setSelectedDependents] = useState<string[]>([
    'Sales',
  ]);
  const [selectedControls, setSelectedControls] = useState<string[]>([]);
  const [selectedSegments, setSelectedSegments] = useState<string[]>([]);
  const [salesLag, setSalesLag] = useState<number>(7);

  // Per-channel configuration (transformation + adstocking)
  const [channelConfigs, setChannelConfigs] = useState<
    Record<string, ChannelConfig>
  >({});

  // Bulk edit controls for step 2
  const [bulkTransformation, setBulkTransformation] =
    useState<Transformation>('neg exp');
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
  // Mandatory for ROI: sales unit price (dependent variable) and cost per unit per channel
  const [salesUnitPrice, setSalesUnitPrice] = useState<number>(0);
  const [channelCostPerUnit, setChannelCostPerUnit] = useState<
    Record<string, number>
  >({});
  const [isRunning, setIsRunning] = useState(false);
  const [runCompleted, setRunCompleted] = useState(false);
  const [showGuardrails, setShowGuardrails] = useState(false);
  const [searchNumeric, setSearchNumeric] = useState('');
  const [selectedPoolSelection, setSelectedPoolSelection] = useState<string[]>([]);
  const [draggedOverBucket, setDraggedOverBucket] = useState<'dependent' | 'channel' | 'control' | null>(null);

  const [hasReachedResults, setHasReachedResults] = useState(false);
  const [hasReachedImpact, setHasReachedImpact] = useState(false);
  useEffect(() => {
    setHasReachedResults(sessionStorage.getItem('mmmHasReachedResults') === 'true');
    setHasReachedImpact(sessionStorage.getItem('mmmHasReachedImpact') === 'true');
  }, []);

  const canContinueFromStep1 =
    selectedChannels.length > 0 &&
    selectedDependents.length > 0 &&
    salesLag >= 0;

  const canContinueFromStep2 =
    salesUnitPrice > 0 &&
    selectedChannels.length > 0 &&
    selectedChannels.every((ch) => (channelCostPerUnit[ch] ?? 0) > 0);

  useEffect(() => {
    if (step !== 2 || selectedChannels.length === 0) return;
    setConfigSelection((prev) => {
      const valid = prev.filter((c) => selectedChannels.includes(c));
      return valid.length === 0 ? [...selectedChannels] : valid;
    });
  }, [step, selectedChannels.join(',')]);

  const configScopeOptions: { value: string; label: string }[] = [
    { value: 'default', label: 'Default (all segments)' },
    ...selectedSegments.flatMap((segVar) =>
      (SEGMENT_VALUES[segVar] ?? []).map((val) => ({
        value: val,
        label: `${segVar}: ${val}`,
      }))
    ),
  ];

  const getEffectiveChannelConfigs = (
    scope: string
  ): Record<string, ChannelConfig> => {
    return selectedChannels.reduce<Record<string, ChannelConfig>>(
      (acc, ch) => {
        if (scope === 'default') {
          acc[ch] = channelConfigs[ch] ?? { ...DEFAULT_CHANNEL_CONFIG };
        } else {
          const segmentConfigs = segmentChannelConfigs[scope] ?? {};
          acc[ch] =
            segmentConfigs[ch] ??
            channelConfigs[ch] ??
            { ...DEFAULT_CHANNEL_CONFIG };
        }
        return acc;
      },
      {}
    );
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
    }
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
            ...(nextSegment[ch] ?? channelConfigs[ch] ?? { ...DEFAULT_CHANNEL_CONFIG }),
            ...config,
          };
        });
        next[configScope] = nextSegment;
        return next;
      });
    }
  };

  const handleToggle = (
    value: string,
    list: string[],
    setter: (next: string[]) => void
  ) => {
    if (list.includes(value)) {
      setter(list.filter((item) => item !== value));
    } else {
      setter([...list, value]);
    }
  };

  const handleRunModel = () => {
    if (isRunning) return;
    setRunCompleted(false);
    setIsRunning(true);

    // TODO: Replace this with real model run logic / API call.
    setTimeout(() => {
      console.log('Running MMM model with:', {
        channels: selectedChannels,
        dependents: selectedDependents,
        controls: selectedControls,
        segments: selectedSegments,
        salesLag,
        channelConfigs,
        segmentChannelConfigs,
        salesUnitPrice,
        channelCostPerUnit: selectedChannels.reduce<Record<string, number>>(
          (acc, ch) => {
            const v = channelCostPerUnit[ch];
            if (v != null && v > 0) acc[ch] = v;
            return acc;
          },
          {}
        ),
      });
      setIsRunning(false);
      setRunCompleted(true);
    }, 1500);
  };

  const filteredNumericVariables = ALL_NUMERIC_VARIABLES.filter((name) =>
    name.toLowerCase().includes(searchNumeric.toLowerCase())
  );

  const setVariableRole = (
    variable: string,
    role: 'channel' | 'dependent' | 'control' | 'none'
  ) => {
    const clearFromOthers = () => {
      setSelectedChannels((p) => p.filter((v) => v !== variable));
      setSelectedDependents((p) => p.filter((v) => v !== variable));
      setSelectedControls((p) => p.filter((v) => v !== variable));
    };

    if (role === 'none') {
      clearFromOthers();
      return;
    }

    clearFromOthers();

    if (role === 'channel') {
      setSelectedChannels((prev) => [...prev, variable]);
      setChannelConfigs((prev) =>
        prev[variable]
          ? prev
          : { ...prev, [variable]: { ...DEFAULT_CHANNEL_CONFIG } }
      );
      return;
    }

    if (role === 'dependent') {
      setSelectedDependents([variable]);
      return;
    }

    if (role === 'control') {
      setSelectedControls((prev) =>
        prev.includes(variable)
          ? prev.filter((v) => v !== variable)
          : [...prev, variable]
      );
    }
  };

  const getVariableRole = (
    name: string
  ): 'channel' | 'dependent' | 'control' | 'none' => {
    if (selectedDependents.includes(name)) return 'dependent';
    if (selectedChannels.includes(name)) return 'channel';
    if (selectedControls.includes(name)) return 'control';
    return 'none';
  };

  const unassignedVariables = filteredNumericVariables.filter(
    (name) => getVariableRole(name) === 'none'
  );

  const togglePoolSelection = (name: string) => {
    setSelectedPoolSelection((prev) =>
      prev.includes(name) ? prev.filter((v) => v !== name) : [...prev, name]
    );
  };

  const assignToBucket = (
    variables: string[],
    bucket: 'dependent' | 'channel' | 'control'
  ) => {
    if (bucket === 'dependent') {
      if (variables.length > 0) setSelectedDependents([variables[0]]);
      setSelectedChannels((p) => p.filter((v) => !variables.includes(v)));
      setSelectedControls((p) => p.filter((v) => !variables.includes(v)));
      if (variables.length > 0) setChannelConfigs((c) => {
        const next = { ...c };
        variables.forEach((v) => delete next[v]);
        return next;
      });
    } else if (bucket === 'channel') {
      setSelectedDependents((p) => p.filter((v) => !variables.includes(v)));
      setSelectedControls((p) => p.filter((v) => !variables.includes(v)));
      setSelectedChannels((p) => {
        const add = variables.filter((v) => !p.includes(v));
        return add.length ? [...p, ...add] : p;
      });
      variables.forEach((v) => {
        setChannelConfigs((prev) =>
          prev[v] ? prev : { ...prev, [v]: { ...DEFAULT_CHANNEL_CONFIG } }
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
    setVariableRole(name, 'none');
    setSelectedPoolSelection((prev) => prev.filter((v) => v !== name));
  };

  const handleDropOnBucket = (
    e: React.DragEvent,
    bucket: 'dependent' | 'channel' | 'control'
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
    index: Step,
    options?: { asComplete?: boolean; onClick?: () => void }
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
              ? 'border-emerald-400 bg-emerald-500/20 text-emerald-200'
              : isActive
                ? 'border-indigo-400 bg-indigo-500/20 text-indigo-100'
                : 'border-slate-600 bg-slate-900 text-slate-400',
          ].join(' ')}
        >
          {completedStyle || isCompleted ? '✓' : current}
        </div>
        <span
          className={`text-xs sm:text-sm ${
            completedStyle || isActive || isCompleted
              ? 'text-slate-100'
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
          className="flex items-center gap-2 rounded-lg transition hover:bg-slate-800/50 focus:outline-none focus:ring-2 focus:ring-indigo-500/60"
        >
          {content}
        </button>
      );
    }
    return <div className="flex items-center gap-2">{content}</div>;
  };

  return (
    <main className="min-h-screen bg-slate-950 px-4 py-8 text-slate-50">
      <div className="mx-auto flex w-full max-w-6xl flex-col gap-6 lg:flex-row">
        {/* Left: Content */}
        <section className="flex-1 rounded-2xl border border-slate-800 bg-slate-900/80 shadow-2xl shadow-slate-950/60 backdrop-blur-sm">
          <div className="border-b border-slate-800 px-6 py-4 sm:px-8 sm:py-5 flex items-center justify-between gap-4">
            <div>
              <p className="text-xs font-semibold uppercase tracking-[0.2em] text-indigo-300">
                MMM Tool
              </p>
              <h1 className="mt-1 text-xl sm:text-2xl font-semibold tracking-tight">
                Model setup workspace
              </h1>
              <p className="mt-1 text-xs sm:text-sm text-slate-400">
                Configure channels, outcomes, and modeling options before
                running your marketing mix model.
              </p>
            </div>

            <div className="hidden md:flex items-center gap-4 text-xs text-slate-400">
              <div className="flex flex-col text-right">
                <span className="font-medium text-slate-200">
                  Environment: <span className="text-emerald-300">Prod</span>
                </span>
                <span>Last run: not yet executed</span>
              </div>
              <div className="h-8 w-px bg-slate-800" />
              <button
                type="button"
                onClick={() => setShowGuardrails(true)}
                className="inline-flex items-center gap-1.5 rounded-full border border-slate-700 bg-slate-900/70 px-3 py-1.5 text-[11px] font-medium text-slate-100 shadow-sm hover:border-slate-500 hover:bg-slate-800/80"
              >
                <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
                View guardrails
              </button>
            </div>
          </div>

          <div className="border-b border-slate-800 px-6 py-3 sm:px-8 flex items-center justify-between gap-4">
            <div className="flex items-center gap-0 overflow-x-auto overflow-y-hidden pb-1">
              {renderStepBadge(1, 'Variables & lags', 1)}
              <div className="h-px w-4 shrink-0 sm:w-8 bg-slate-700" aria-hidden />
              {renderStepBadge(2, 'Model options', 2)}
              <div className="h-px w-4 shrink-0 sm:w-8 bg-slate-700" aria-hidden />
              {renderStepBadge(3, 'Review & run', 3)}
              {hasReachedResults && (
                <>
                  <div className="h-px w-4 shrink-0 sm:w-8 bg-emerald-500/40" aria-hidden />
                  {renderStepBadge(4, 'Results', 3, {
                    asComplete: true,
                    onClick: () => {
                      sessionStorage.setItem('mmmChannels', JSON.stringify(selectedChannels));
                      router.push('/model-results');
                    },
                  })}
                  <div
                    className={`h-px w-4 shrink-0 sm:w-8 ${hasReachedImpact ? 'bg-emerald-500/40' : 'bg-slate-700'}`}
                    aria-hidden
                  />
                  {renderStepBadge(5, 'Impact', 3, {
                    asComplete: hasReachedImpact,
                    onClick: () => {
                      sessionStorage.setItem('mmmChannels', JSON.stringify(selectedChannels));
                      router.push(hasReachedImpact ? '/model-results?view=impact' : '/model-results');
                    },
                  })}
                </>
              )}
            </div>

            <p className="hidden text-xs text-slate-500 sm:block shrink-0">
              Step {step} of {hasReachedResults ? 5 : 3}
            </p>
          </div>

          <div className="p-6 sm:p-8">
            {step === 1 && (
              <div className="space-y-6">
                <div className="space-y-1.5">
                  <h2 className="text-lg font-semibold">
                    Variables & segmentation
                  </h2>
                  <p className="text-sm text-slate-400">
                    Drag variables from the pool into buckets: <span className="font-medium text-emerald-200">Dependent</span> (1),{' '}
                    <span className="font-medium text-indigo-200">Independent</span> (channels, many), or{' '}
                    <span className="font-medium text-amber-200">Control</span>. Use Ctrl+click to select multiple, then drag.
                  </p>
                </div>

                <div className="grid gap-4 lg:grid-cols-[1fr_1fr_minmax(0,14rem)_minmax(0,16rem)]">
                  {/* Column 1: All numeric variables pool (draggable, multi-select) */}
                  <div className="space-y-2 min-w-0">
                    <div className="flex items-center justify-between gap-2">
                      <h3 className="text-sm font-medium text-slate-200">
                        All numeric variables
                      </h3>
                      <input
                        type="text"
                        value={searchNumeric}
                        onChange={(e) => setSearchNumeric(e.target.value)}
                        placeholder="Search…"
                        className="w-24 rounded-lg border border-slate-700 bg-slate-900/70 px-2 py-1 text-xs text-slate-100 focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500/60"
                      />
                    </div>
                    <p className="text-[11px] text-slate-500">
                      Unassigned. Click/Ctrl+click to select; drag into a bucket.
                    </p>
                    <div className="min-h-[18rem] max-h-[22rem] overflow-y-auto rounded-xl border border-slate-800 bg-slate-950/60 text-xs">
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
                                const toTransfer = selectedPoolSelection.includes(name)
                                  ? selectedPoolSelection
                                  : [name];
                                e.dataTransfer.setData('application/json', JSON.stringify(toTransfer));
                                e.dataTransfer.effectAllowed = 'move';
                              }}
                              onClick={(e) => {
                                if (e.ctrlKey || e.metaKey) {
                                  togglePoolSelection(name);
                                } else {
                                  setSelectedPoolSelection((prev) =>
                                    prev.includes(name) && prev.length === 1 ? [] : [name]
                                  );
                                }
                              }}
                              className={[
                                'flex items-center gap-2 border-b border-slate-900/70 px-3 py-2 last:border-b-0 cursor-grab active:cursor-grabbing',
                                selected ? 'bg-indigo-500/20 border-l-2 border-l-indigo-500' : 'hover:bg-slate-900/60',
                              ].join(' ')}
                            >
                              <span className="flex-1 truncate text-slate-100">{name}</span>
                              {selected && (
                                <span className="text-[10px] text-indigo-300">selected</span>
                              )}
                            </div>
                          );
                        })
                      )}
                    </div>
                  </div>

                  {/* Column 2: Independent variables (channels) - aligned with pool */}
                  <div className="space-y-2 min-w-0">
                    <h3 className="text-sm font-medium text-slate-200">
                      Independent variables
                    </h3>
                    <p className="text-[11px] text-slate-500">
                      Channels (marketing drivers). Drop from pool.
                    </p>
                    <div
                      onDragOver={(e) => { e.preventDefault(); e.dataTransfer.dropEffect = 'move'; setDraggedOverBucket('channel'); }}
                      onDragLeave={() => setDraggedOverBucket(null)}
                      onDrop={(e) => handleDropOnBucket(e, 'channel')}
                      className={[
                        'min-h-[18rem] max-h-[22rem] overflow-y-auto rounded-xl border-2 text-xs transition-colors',
                        draggedOverBucket === 'channel'
                          ? 'border-indigo-400 border-dashed bg-indigo-500/10'
                          : 'border-slate-800 border-dashed bg-slate-950/60',
                      ].join(' ')}
                    >
                      {selectedChannels.length === 0 ? (
                        <p className="px-3 py-4 text-[11px] italic text-slate-500">
                          Drop channels here
                        </p>
                      ) : (
                        selectedChannels.map((ch) => (
                          <div
                            key={ch}
                            className="flex items-center justify-between gap-1 border-b border-slate-900/70 px-2 py-1.5 last:border-b-0 hover:bg-slate-900/60"
                          >
                            <span className="flex-1 truncate text-indigo-100">{ch}</span>
                            <button
                              type="button"
                              onClick={() => clearFromBucket(ch)}
                              className="flex-shrink-0 text-slate-400 hover:text-slate-200"
                              aria-label="Remove"
                            >
                              ✕
                            </button>
                          </div>
                        ))
                      )}
                    </div>
                  </div>

                  {/* Column 3: Dependent + Control buckets (drop targets) */}
                  <div className="flex flex-col gap-3 min-w-0">
                    <h3 className="text-sm font-medium text-slate-200">Assign to bucket</h3>
                    <div className="grid grid-cols-1 gap-3 flex-1 min-h-0">
                      {/* Dependent (1) */}
                      <div
                        onDragOver={(e) => { e.preventDefault(); e.dataTransfer.dropEffect = 'move'; setDraggedOverBucket('dependent'); }}
                        onDragLeave={() => setDraggedOverBucket(null)}
                        onDrop={(e) => handleDropOnBucket(e, 'dependent')}
                        className={[
                          'rounded-xl border-2 border-dashed p-4 min-h-[5.5rem] flex flex-col transition-colors',
                          draggedOverBucket === 'dependent'
                            ? 'border-emerald-400 bg-emerald-500/10'
                            : 'border-slate-700 bg-slate-950/70',
                        ].join(' ')}
                      >
                        <h4 className="text-xs font-semibold uppercase tracking-wide text-slate-400">
                          Dependent <span className="text-slate-500">(1)</span>
                        </h4>
                        <div className="mt-1 flex-1 min-h-[2rem]">
                          {selectedDependents.length === 0 ? (
                            <p className="text-[11px] italic text-slate-500">Drop here</p>
                          ) : (
                            <div className="flex items-center justify-between gap-1">
                              <span className="rounded-md border border-emerald-500/50 bg-emerald-500/15 px-2 py-1 text-xs text-emerald-100 truncate">
                                {selectedDependents[0]}
                              </span>
                              <button
                                type="button"
                                onClick={() => clearFromBucket(selectedDependents[0])}
                                className="flex-shrink-0 text-slate-400 hover:text-slate-200"
                                aria-label="Remove"
                              >
                                ✕
                              </button>
                            </div>
                          )}
                        </div>
                      </div>

                      {/* Control */}
                      <div
                        onDragOver={(e) => { e.preventDefault(); e.dataTransfer.dropEffect = 'move'; setDraggedOverBucket('control'); }}
                        onDragLeave={() => setDraggedOverBucket(null)}
                        onDrop={(e) => handleDropOnBucket(e, 'control')}
                        className={[
                          'rounded-xl border-2 border-dashed p-4 min-h-[5.5rem] flex flex-col transition-colors',
                          draggedOverBucket === 'control'
                            ? 'border-amber-400 bg-amber-500/10'
                            : 'border-slate-700 bg-slate-950/70',
                        ].join(' ')}
                      >
                        <h4 className="text-xs font-semibold uppercase tracking-wide text-slate-400">
                          Control
                        </h4>
                        <div className="mt-1 flex-1 space-y-1">
                          {selectedControls.length === 0 ? (
                            <p className="text-[11px] italic text-slate-500">Drop here</p>
                          ) : (
                            selectedControls.map((ctrl) => (
                              <div
                                key={ctrl}
                                className="flex items-center justify-between gap-1 rounded border border-amber-500/40 bg-amber-500/10 px-2 py-0.5 text-[11px] text-amber-100"
                              >
                                <span className="truncate">{ctrl}</span>
                                <button
                                  type="button"
                                  onClick={() => clearFromBucket(ctrl)}
                                  className="flex-shrink-0 text-slate-400 hover:text-slate-200"
                                  aria-label="Remove"
                                >
                                  ✕
                                </button>
                              </div>
                            ))
                          )}
                        </div>
                      </div>
                    </div>
                  </div>

                  {/* Column 4: segments + sales lag */}
                  <div className="space-y-4 min-w-0">
                    <div className="space-y-2 rounded-xl border border-slate-800 bg-slate-950/70 p-4">
                      <h3 className="text-sm font-medium text-slate-200">Segment variables</h3>
                      <p className="text-[11px] text-slate-500">
                        Optional categorical fields to slice results by (e.g. Region: East, West, North, South).
                      </p>
                      <div className="mt-2 flex flex-wrap gap-1.5 text-[11px]">
                        {AVAILABLE_SEGMENTS.map((seg) => {
                          const active = selectedSegments.includes(seg);
                          return (
                            <button
                              key={seg}
                              type="button"
                              onClick={() => handleToggle(seg, selectedSegments, setSelectedSegments)}
                              className={[
                                'rounded-full border px-2.5 py-1 transition',
                                active ? 'border-sky-400 bg-sky-500/20 text-sky-50' : 'border-slate-700 bg-slate-900/60 text-slate-200 hover:border-slate-500',
                              ].join(' ')}
                            >
                              {seg}
                            </button>
                          );
                        })}
                      </div>
                      <p className="mt-1.5 text-[11px] text-slate-500">
                        Selected: <span className="font-semibold text-slate-100">{selectedSegments.length > 0 ? selectedSegments.join(', ') : 'None'}</span>
                      </p>
                    </div>

                    <div className="space-y-3 rounded-xl border border-slate-800 bg-slate-950/70 p-4">
                      <h3 className="text-sm font-medium text-slate-200">Sales lag structure</h3>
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
                          className="flex-1 accent-indigo-500"
                        />
                        <input
                          type="number"
                          min={0}
                          max={60}
                          value={salesLag}
                          onChange={(e) => setSalesLag(Math.max(0, Math.min(60, Number(e.target.value) || 0)))}
                          className="w-16 rounded-lg border border-slate-700 bg-slate-900/70 px-2 py-1.5 text-xs text-slate-100 focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500/60"
                        />
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            )}

            {step === 2 && (
              <div className="space-y-8">
                <div className="space-y-2">
                  <h2 className="text-lg font-semibold">
                    Model options
                  </h2>
                  <p className="text-sm text-slate-400">
                    Set transformation (log, neg exp, lin, pow), adstock window, decay factor range, and curvature range per channel.
                    Each range is split into 4 points to create 4 models per channel. Linear channels have no curvature.
                  </p>
                </div>

                {/* Mandatory pricing inputs for ROI */}
                <div className="rounded-xl border border-amber-900/50 bg-amber-950/30 p-4">
                  <h3 className="text-sm font-medium text-amber-200/90">
                    Pricing & cost <span className="text-amber-400/80">(required for ROI)</span>
                  </h3>
                  <p className="mt-1 text-xs text-slate-400">
                    Enter sales unit price for the dependent variable and cost per unit for each channel. Used to compute ROI after impact.
                  </p>
                  <div className="mt-4 flex flex-wrap items-end gap-6">
                    <div className="space-y-1.5">
                      <label className="block text-xs font-medium text-slate-300">
                        Sales unit price <span className="text-amber-400">*</span>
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
                        className="w-36 rounded-lg border border-slate-700 bg-slate-900/70 px-3 py-2 text-xs text-slate-100 placeholder:text-slate-500 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/60"
                      />
                      <p className="text-[11px] text-slate-500">
                        Unit price for {selectedDependents[0] ?? 'dependent variable'} (e.g. $/unit).
                      </p>
                    </div>
                  </div>
                </div>

                <div className="space-y-6">
                  {/* Scope: Default or per-segment */}
                  <div className="flex flex-wrap items-center gap-3">
                    <span className="text-xs font-medium text-slate-400">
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
                              ? 'border-indigo-400 bg-indigo-500/20 text-indigo-100'
                              : 'border-slate-700 bg-slate-900/60 text-slate-300 hover:border-slate-500',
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

                  {/* Channel list on top: checkbox to select for apply + read-only config summary */}
                  <div className="space-y-2 rounded-xl border border-slate-800 bg-slate-950/70 p-4">
                    <div className="flex items-center justify-between gap-3">
                      <h3 className="text-sm font-medium text-slate-200">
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
                          className="text-indigo-300 hover:text-indigo-200"
                        >
                          Select all
                        </button>
                        <span className="text-slate-500">|</span>
                        <button
                          type="button"
                          onClick={() => setConfigSelection([])}
                          className="text-slate-400 hover:text-slate-300"
                        >
                          Deselect all
                        </button>
                        <span className="text-slate-500">
                          ({configSelection.length > 0 ? configSelection.length : selectedChannels.length} selected for apply)
                        </span>
                      </div>
                    </div>
                    {selectedChannels.length === 0 ? (
                      <p className="mt-2 text-[11px] text-slate-500">
                        Add channels in step 1 to configure them here.
                      </p>
                    ) : (
                      <div className="mt-3 max-h-64 overflow-y-auto">
                        <table className="w-full text-xs">
                          <thead>
                            <tr className="border-b border-slate-800 text-left text-[11px] text-slate-500">
                              <th className="w-8 py-2 pr-1"></th>
                              <th className="py-2 font-medium text-slate-400">Channel</th>
                              <th className="py-2 font-medium text-slate-400">Current config</th>
                              <th className="py-2 font-medium text-slate-400">Cost per unit <span className="text-amber-400">*</span></th>
                            </tr>
                          </thead>
                          <tbody>
                            {selectedChannels.map((ch) => {
                              const effectiveConfigs = getEffectiveChannelConfigs(configScope);
                              const cfg = effectiveConfigs[ch] ?? { ...DEFAULT_CHANNEL_CONFIG };
                              const checked = configSelection.length > 0 ? configSelection.includes(ch) : true;
                              const summary = `${cfg.transformation} · ${cfg.adstockMonths}m · decay ${cfg.decayMin.toFixed(2)}–${cfg.decayMax.toFixed(2)}${cfg.transformation !== 'lin' ? ` · curv ${cfg.curvatureMin.toFixed(2)}–${cfg.curvatureMax.toFixed(2)}` : ''}`;
                              const cost = channelCostPerUnit[ch] ?? 0;
                              return (
                                <tr
                                  key={ch}
                                  className="border-b border-slate-800/80 last:border-b-0 hover:bg-slate-800/30"
                                >
                                  <td className="w-8 py-2 pr-1">
                                    <input
                                      type="checkbox"
                                      checked={checked}
                                      onChange={() => {
                                        setConfigSelection((prev) => {
                                          const list = prev.length === 0 ? selectedChannels : prev;
                                          return checked ? list.filter((c) => c !== ch) : [...list, ch];
                                        });
                                      }}
                                      className="h-3.5 w-3.5 border-slate-600 bg-slate-900 text-indigo-500"
                                    />
                                  </td>
                                  <td className="py-2 font-medium text-slate-100">{ch}</td>
                                  <td className="py-2 text-[11px] text-slate-500">{summary}</td>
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
                                      className="w-24 rounded border border-slate-700 bg-slate-900/70 px-2 py-1.5 text-xs text-slate-100 placeholder:text-slate-500 focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500/60"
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

                  {/* Configuration panel below */}
                  <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
                    <h3 className="text-sm font-medium text-slate-200">
                      Channel configuration
                    </h3>
                    <p className="mt-1 text-xs text-slate-500">
                      Select channels in the list above, then set options below and click Apply.
                    </p>

                      <div className="mt-3 grid gap-4 md:grid-cols-2 lg:grid-cols-3">
                        <div className="space-y-2">
                          <label className="block text-xs font-medium text-slate-300">
                            Response transformation
                          </label>
                          <select
                            value={bulkTransformation}
                            onChange={(e) =>
                              setBulkTransformation(
                                e.target.value as Transformation
                              )
                            }
                            className="mt-1 block w-full rounded-lg border border-slate-700 bg-slate-900/70 px-3 py-2.5 text-xs text-slate-100 shadow-sm focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/60"
                          >
                            <option value="log">Log</option>
                            <option value="neg exp">Neg exp</option>
                            <option value="lin">Lin</option>
                            <option value="pow">Pow</option>
                          </select>
                        </div>

                        <div className="space-y-2">
                          <label className="block text-xs font-medium text-slate-300">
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
                                  Math.min(24, Number(e.target.value) || 0)
                                )
                              )
                            }
                            className="mt-1 block w-full rounded-lg border border-slate-700 bg-slate-900/70 px-3 py-2.5 text-xs text-slate-100 shadow-sm focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/60"
                          />
                          <p className="text-[11px] text-slate-500">
                            How long past impressions can still drive sales.
                          </p>
                        </div>

                        <div className="space-y-2 md:col-span-2 lg:col-span-1">
                          <label className="block text-xs font-medium text-slate-300">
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
                                setBulkDecayMin(Math.max(0.1, Math.min(0.99, Number(e.target.value) || 0.1)))
                              }
                              className="w-16 rounded-lg border border-slate-700 bg-slate-900/70 px-2 py-1.5 text-xs text-slate-100"
                            />
                            <span className="text-slate-500">–</span>
                            <input
                              type="number"
                              min={0.1}
                              max={0.99}
                              step={0.01}
                              value={bulkDecayMax}
                              onChange={(e) =>
                                setBulkDecayMax(Math.max(0.1, Math.min(0.99, Number(e.target.value) || 0.99)))
                              }
                              className="w-16 rounded-lg border border-slate-700 bg-slate-900/70 px-2 py-1.5 text-xs text-slate-100"
                            />
                          </div>
                          <p className="text-[11px] text-slate-500">
                            Min–max range; divided into 4 points for 4 models.
                          </p>
                        </div>

                        {bulkTransformation !== 'lin' && (
                          <div className="space-y-2 md:col-span-2">
                            <label className="block text-xs font-medium text-slate-300">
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
                                  setBulkCurvatureMin(Math.max(0, Math.min(1, Number(e.target.value) || 0)))
                                }
                                className="w-16 rounded-lg border border-slate-700 bg-slate-900/70 px-2 py-1.5 text-xs text-slate-100"
                              />
                              <span className="text-slate-500">–</span>
                              <input
                                type="number"
                                min={0}
                                max={1}
                                step={0.01}
                                value={bulkCurvatureMax}
                                onChange={(e) =>
                                  setBulkCurvatureMax(Math.max(0, Math.min(1, Number(e.target.value) || 1)))
                                }
                                className="w-16 rounded-lg border border-slate-700 bg-slate-900/70 px-2 py-1.5 text-xs text-slate-100"
                              />
                            </div>
                            <p className="text-[11px] text-slate-500">
                              No curvature for linear. Range divided into 4 points for 4 models.
                            </p>
                          </div>
                        )}
                      </div>

                      <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-slate-800 pt-3">
                        <p className="text-[11px] text-slate-500">
                          Applies only to channels you select in the list above.
                        </p>
                        <button
                          type="button"
                          onClick={() => {
                            const targets = configSelection.length > 0
                              ? configSelection.filter((c) => selectedChannels.includes(c))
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
                          className="rounded-lg bg-indigo-500 px-4 py-1.5 text-xs font-medium text-white shadow-md shadow-indigo-500/40 transition hover:bg-indigo-400 disabled:cursor-not-allowed disabled:bg-slate-700 disabled:shadow-none"
                          disabled={selectedChannels.length === 0}
                        >
                          Apply to selected
                        </button>
                      </div>
                  </div>
                </div>
              </div>
            )}

                {step === 3 && (
              <div className="space-y-8">
                <div className="space-y-2">
                  <h2 className="text-lg font-semibold">
                    Review configuration
                  </h2>
                  <p className="text-sm text-slate-400">
                    Confirm your setup before triggering a full MMM run.
                    You can always iterate after inspecting results.
                  </p>
                </div>

                <div className="grid gap-4 grid-cols-2 md:grid-cols-3 lg:grid-cols-5 text-sm">
                  <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-4">
                    <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-400">
                      Channels
                    </h3>
                    <ul className="mt-2 space-y-1 text-xs text-slate-100">
                      {selectedChannels.map((ch) => (
                        <li key={ch}>• {ch}</li>
                      ))}
                    </ul>
                  </div>
                  <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-4">
                    <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-400">
                      Dependent
                    </h3>
                    <ul className="mt-2 space-y-1 text-xs text-slate-100">
                      {selectedDependents.map((dep) => (
                        <li key={dep}>• {dep}</li>
                      ))}
                    </ul>
                  </div>
                  <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-4">
                    <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-400">
                      Control
                    </h3>
                    {selectedControls.length === 0 ? (
                      <p className="mt-2 text-xs text-slate-500">None</p>
                    ) : (
                      <ul className="mt-2 space-y-1 text-xs text-slate-100">
                        {selectedControls.map((c) => (
                          <li key={c}>• {c}</li>
                        ))}
                      </ul>
                    )}
                  </div>
                  <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-4">
                    <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-400">
                      Segment variables
                    </h3>
                    {selectedSegments.length === 0 ? (
                      <p className="mt-2 text-xs text-slate-500">
                        No segments selected.
                      </p>
                    ) : (
                      <ul className="mt-2 space-y-1 text-xs text-slate-100">
                        {selectedSegments.map((seg) => (
                          <li key={seg}>• {seg}</li>
                        ))}
                      </ul>
                    )}
                  </div>
                  <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-4">
                    <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-400">
                      Modeling choices
                    </h3>
                    <dl className="mt-2 space-y-1 text-xs text-slate-100">
                      <div className="flex justify-between">
                        <dt className="text-slate-400">Sales lag (periods)</dt>
                        <dd>{salesLag}</dd>
                      </div>
                      <div className="flex justify-between">
                        <dt className="text-slate-400">Models to run</dt>
                        <dd>
                          {selectedChannels.length > 0
                            ? `${4 * selectedChannels.length} (4 per channel)`
                            : '—'}
                        </dd>
                      </div>
                      <div className="flex justify-between">
                        <dt className="text-slate-400">Per-channel</dt>
                        <dd>
                          {selectedChannels.length > 0
                            ? 'Transformation, decay & curvature ranges'
                            : '—'}
                        </dd>
                      </div>
                      {Object.keys(segmentChannelConfigs).length > 0 && (
                        <div className="flex justify-between">
                          <dt className="text-slate-400">Segment overrides</dt>
                          <dd>
                            {Object.keys(segmentChannelConfigs).join(', ')}
                          </dd>
                        </div>
                      )}
                    </dl>
                  </div>
                </div>

                <p className="text-xs text-slate-500">
                  When you run the model, we will compute channel
                  contributions, response curves, and saturation effects for
                  each dependent variable. All runs are logged for audit and
                  reproducibility.
                </p>
              </div>
            )}

            <div className="mt-10 flex items-center justify-between border-t border-slate-800 pt-4">
              <div className="text-[11px] text-slate-500">
                <span className="font-medium text-slate-300">
                  Autosave:
                </span>{' '}
                In-memory only. Connect a workspace to persist templates.
              </div>
              <div className="flex items-center gap-3">
                {step > 1 && (
                  <button
                    type="button"
                    onClick={() => setStep((prev) => (prev - 1) as Step)}
                    className="rounded-lg border border-slate-700 bg-slate-900/70 px-3 py-1.5 text-xs font-medium text-slate-100 hover:border-slate-500"
                  >
                    Back
                  </button>
                )}
                {step < 3 && (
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
                    className="rounded-lg bg-indigo-500 px-4 py-2 text-xs font-medium text-white shadow-md shadow-indigo-500/40 transition hover:bg-indigo-400 disabled:cursor-not-allowed disabled:bg-slate-700 disabled:shadow-none"
                  >
                    Continue
                  </button>
                )}
                {step === 3 && (
                  <button
                    type="button"
                    onClick={handleRunModel}
                    disabled={isRunning}
                    className="inline-flex items-center gap-2 rounded-lg bg-emerald-500 px-4 py-2 text-xs font-semibold text-emerald-950 shadow-md shadow-emerald-500/40 transition hover:bg-emerald-400 disabled:cursor-not-allowed disabled:bg-slate-700 disabled:shadow-none"
                  >
                    {isRunning ? (
                      <>
                        <span className="h-1.5 w-1.5 animate-ping rounded-full bg-emerald-950" />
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
        </section>
      </div>

      {/* Run loader / transition to results */}
      {(isRunning || runCompleted) && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/80 backdrop-blur-sm">
          <div className="w-full max-w-sm rounded-2xl border border-slate-800 bg-slate-900/90 p-6 shadow-2xl shadow-slate-950/80">
            <div className="mb-4 flex items-center justify-between gap-3">
              <div>
                <p className="text-xs font-semibold uppercase tracking-[0.25em] text-indigo-300">
                  MMM Tool
                </p>
                <h2 className="mt-1 text-sm font-semibold text-slate-50">
                  {isRunning ? 'Running model' : 'Model run complete'}
                </h2>
              </div>
            </div>

            {isRunning ? (
              <div className="space-y-4">
                <div className="flex items-center gap-3 text-xs text-slate-300">
                  <span className="inline-flex h-3 w-3 animate-spin rounded-full border-2 border-indigo-400 border-t-transparent" />
                  <span>
                    Estimating coefficients and evaluation metrics for all
                    configured segments…
                  </span>
                </div>
                <p className="text-[11px] text-slate-500">
                  This may take a few seconds depending on the number of
                  channels, segments, and model variants.
                </p>
              </div>
            ) : (
              <div className="space-y-4 text-xs text-slate-300">
                <p>
                  Model run finished successfully. You can now review
                  coefficients, significance, and fit metrics for each segment
                  and model variant.
                </p>
                <div className="flex items-center justify-end gap-2 pt-2">
                  <button
                    type="button"
                    onClick={() => {
                      setRunCompleted(false);
                    }}
                    className="rounded-lg border border-slate-700 bg-slate-900/70 px-3 py-1.5 text-[11px] font-medium text-slate-100 hover:border-slate-500"
                  >
                    Stay on setup
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setRunCompleted(false);
                      sessionStorage.setItem('mmmSalesUnitPrice', String(salesUnitPrice));
                      sessionStorage.setItem('mmmChannelCostPerUnit', JSON.stringify(channelCostPerUnit));
                      sessionStorage.setItem('mmmChannels', JSON.stringify(selectedChannels));
                      router.push('/model-results');
                    }}
                    className="rounded-lg bg-emerald-500 px-4 py-1.5 text-[11px] font-semibold text-emerald-950 shadow-md shadow-emerald-500/40 transition hover:bg-emerald-400"
                  >
                    Continue to results
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Guardrails slide-over, only shown when requested */}
      {showGuardrails && (
        <div className="fixed inset-0 z-40 flex justify-end bg-slate-950/70 backdrop-blur-sm">
          <aside className="flex h-full w-full max-w-sm flex-col space-y-4 border-l border-slate-800 bg-gradient-to-b from-slate-950/95 via-slate-950/85 to-slate-950/80 p-5 text-sm shadow-xl shadow-slate-950/80">
            <div className="flex items-start justify-between gap-3">
              <div>
                <h2 className="text-xs font-semibold uppercase tracking-[0.25em] text-slate-400">
                  Run guardrails
                </h2>
                <p className="mt-2 text-xs text-slate-400">
                  Soft checks you can review before sharing a new MMM run with
                  stakeholders.
                </p>
              </div>
              <button
                type="button"
                onClick={() => setShowGuardrails(false)}
                className="rounded-full border border-slate-700 bg-slate-900/80 px-2 py-1 text-[11px] text-slate-300 hover:border-slate-500 hover:bg-slate-800/80"
              >
                Close
              </button>
            </div>

            <div className="space-y-3">
              <div className="flex items-start gap-3 rounded-xl border border-slate-800 bg-slate-900/70 p-3">
                <div className="mt-0.5 h-2 w-2 rounded-full bg-emerald-400" />
                <div>
                  <p className="text-xs font-medium text-slate-100">
                    Specification health
                  </p>
                  <p className="mt-1 text-[11px] text-slate-400">
                    At least one channel and dependent variable selected. Sales
                    lag is within a reasonable range.
                  </p>
                </div>
              </div>

              <div className="flex items-start gap-3 rounded-xl border border-slate-800 bg-slate-900/70 p-3">
                <div className="mt-0.5 h-2 w-2 rounded-full bg-amber-400" />
                <div>
                  <p className="text-xs font-medium text-slate-100">
                    Data coverage
                  </p>
                  <p className="mt-1 text-[11px] text-slate-400">
                    Connect your data warehouse or upload time series to see
                    row counts, missingness, and leakage checks here.
                  </p>
                </div>
              </div>

              <div className="flex items-start gap-3 rounded-xl border border-slate-800 bg-slate-900/70 p-3">
                <div className="mt-0.5 h-2 w-2 rounded-full bg-sky-400" />
                <div>
                  <p className="text-xs font-medium text-slate-100">
                    Collaboration
                  </p>
                  <p className="mt-1 text-[11px] text-slate-400">
                    Later, you can add run notes, link JIRA tickets, and
                    subscribe stakeholders to this configuration.
                  </p>
                </div>
              </div>
            </div>

            <div className="mt-auto pt-2 text-[11px] text-slate-500">
              <span className="font-medium text-slate-300">Tip:</span> Start
              simple with 3–5 channels and a single dependent, then iterate
              based on diagnostics.
            </div>
          </aside>
        </div>
      )}
    </main>
  );
}
