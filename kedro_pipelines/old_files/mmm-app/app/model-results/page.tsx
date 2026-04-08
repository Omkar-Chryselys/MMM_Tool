'use client';

import { useState, useEffect } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';

const STORAGE_KEY_RESULTS = 'mmmHasReachedResults';
const STORAGE_KEY_IMPACT = 'mmmHasReachedImpact';
const STORAGE_KEY_SALES_UNIT_PRICE = 'mmmSalesUnitPrice';
const STORAGE_KEY_CHANNEL_COST = 'mmmChannelCostPerUnit';
const STORAGE_KEY_CHANNELS = 'mmmChannels';

type Step = 1 | 2 | 3 | 4 | 5;

type ModelResult = {
  modelId: string;
  modelName?: string; // optional; display as number only (1, 2, 3, 4)
  coefficients: {
    variable: string;
    coefficient: number;
    pValue: number;
    stdError: number;
    tStat: number;
  }[];
  intercept: {
    coefficient: number;
    pValue: number;
    stdError: number;
  };
  salesLag: {
    coefficient: number;
    pValue: number;
    stdError: number;
  };
  evaluationMetrics: {
    rSquared: number;
    adjustedRSquared: number;
    mape: number;
    aic: number;
    bic: number;
    rmse: number;
    mae: number;
  };
};

type SegmentResults = {
  segmentId: string;
  segmentName: string;
  segmentValue: string;
  models: ModelResult[];
};

type SegmentImpact = {
  segmentId: string;
  segmentValue: string;
  impactFromBase: { pct: number; abs: number };
  impactFromCarryover: { pct: number; abs: number };
  channelImpacts: Record<string, { pct: number; abs: number }>;
};

// Mock data - in production this would come from API
// Demo segment: Region with values East, West, North, South
const MOCK_RESULTS: SegmentResults[] = [
  {
    segmentId: 'region-east',
    segmentName: 'Region',
    segmentValue: 'East',
    models: [
      {
        modelId: 'm1',
        coefficients: [
          {
            variable: 'Paid Search Spend',
            coefficient: 0.245,
            pValue: 0.001,
            stdError: 0.032,
            tStat: 7.66,
          },
          {
            variable: 'Social Impressions',
            coefficient: 0.189,
            pValue: 0.003,
            stdError: 0.041,
            tStat: 4.61,
          },
          {
            variable: 'TV GRPs',
            coefficient: 0.312,
            pValue: 0.0001,
            stdError: 0.028,
            tStat: 11.14,
          },
        ],
        intercept: {
          coefficient: 1250.5,
          pValue: 0.0001,
          stdError: 45.2,
        },
        salesLag: {
          coefficient: 0.156,
          pValue: 0.012,
          stdError: 0.048,
        },
        evaluationMetrics: {
          rSquared: 0.847,
          adjustedRSquared: 0.832,
          mape: 8.3,
          aic: 1245.6,
          bic: 1289.3,
          rmse: 145.2,
          mae: 112.8,
        },
      },
      {
        modelId: 'm2',
        coefficients: [
          {
            variable: 'Paid Search Spend',
            coefficient: 0.198,
            pValue: 0.002,
            stdError: 0.035,
            tStat: 5.66,
          },
          {
            variable: 'Social Impressions',
            coefficient: 0.167,
            pValue: 0.005,
            stdError: 0.044,
            tStat: 3.80,
          },
          {
            variable: 'TV GRPs',
            coefficient: 0.289,
            pValue: 0.0002,
            stdError: 0.031,
            tStat: 9.32,
          },
        ],
        intercept: {
          coefficient: 1180.3,
          pValue: 0.0001,
          stdError: 48.7,
        },
        salesLag: {
          coefficient: 0.142,
          pValue: 0.018,
          stdError: 0.051,
        },
        evaluationMetrics: {
          rSquared: 0.851,
          adjustedRSquared: 0.837,
          mape: 7.9,
          aic: 1238.2,
          bic: 1282.1,
          rmse: 142.1,
          mae: 108.5,
        },
      },
      {
        modelId: 'm3',
        coefficients: [
          {
            variable: 'Paid Search Spend',
            coefficient: 0.223,
            pValue: 0.001,
            stdError: 0.033,
            tStat: 6.76,
          },
          {
            variable: 'Social Impressions',
            coefficient: 0.174,
            pValue: 0.004,
            stdError: 0.042,
            tStat: 4.14,
          },
          {
            variable: 'TV GRPs',
            coefficient: 0.301,
            pValue: 0.0001,
            stdError: 0.029,
            tStat: 10.38,
          },
        ],
        intercept: {
          coefficient: 1215.8,
          pValue: 0.0001,
          stdError: 46.5,
        },
        salesLag: {
          coefficient: 0.149,
          pValue: 0.014,
          stdError: 0.049,
        },
        evaluationMetrics: {
          rSquared: 0.849,
          adjustedRSquared: 0.834,
          mape: 8.1,
          aic: 1242.8,
          bic: 1286.5,
          rmse: 143.8,
          mae: 110.2,
        },
      },
      {
        modelId: 'm4',
        coefficients: [
          {
            variable: 'Paid Search Spend',
            coefficient: 0.231,
            pValue: 0.001,
            stdError: 0.034,
            tStat: 6.79,
          },
          {
            variable: 'Social Impressions',
            coefficient: 0.181,
            pValue: 0.003,
            stdError: 0.043,
            tStat: 4.21,
          },
          {
            variable: 'TV GRPs',
            coefficient: 0.308,
            pValue: 0.0001,
            stdError: 0.030,
            tStat: 10.27,
          },
        ],
        intercept: {
          coefficient: 1238.2,
          pValue: 0.0001,
          stdError: 47.1,
        },
        salesLag: {
          coefficient: 0.153,
          pValue: 0.013,
          stdError: 0.050,
        },
        evaluationMetrics: {
          rSquared: 0.848,
          adjustedRSquared: 0.833,
          mape: 8.2,
          aic: 1244.1,
          bic: 1287.8,
          rmse: 144.5,
          mae: 111.3,
        },
      },
    ],
  },
  {
    segmentId: 'region-west',
    segmentName: 'Region',
    segmentValue: 'West',
    models: [
      {
        modelId: 'm5',
        coefficients: [
          {
            variable: 'Paid Search Spend',
            coefficient: 0.267,
            pValue: 0.0008,
            stdError: 0.035,
            tStat: 7.63,
          },
          {
            variable: 'Social Impressions',
            coefficient: 0.203,
            pValue: 0.002,
            stdError: 0.044,
            tStat: 4.61,
          },
          {
            variable: 'TV GRPs',
            coefficient: 0.298,
            pValue: 0.0001,
            stdError: 0.031,
            tStat: 9.61,
          },
        ],
        intercept: {
          coefficient: 1180.2,
          pValue: 0.0001,
          stdError: 46.8,
        },
        salesLag: {
          coefficient: 0.161,
          pValue: 0.011,
          stdError: 0.052,
        },
        evaluationMetrics: {
          rSquared: 0.862,
          adjustedRSquared: 0.848,
          mape: 7.6,
          aic: 1198.4,
          bic: 1242.1,
          rmse: 138.7,
          mae: 105.2,
        },
      },
      {
        modelId: 'm6',
        coefficients: [
          {
            variable: 'Paid Search Spend',
            coefficient: 0.221,
            pValue: 0.001,
            stdError: 0.037,
            tStat: 5.97,
          },
          {
            variable: 'Social Impressions',
            coefficient: 0.188,
            pValue: 0.003,
            stdError: 0.045,
            tStat: 4.18,
          },
          {
            variable: 'TV GRPs',
            coefficient: 0.285,
            pValue: 0.0002,
            stdError: 0.032,
            tStat: 8.91,
          },
        ],
        intercept: {
          coefficient: 1115.6,
          pValue: 0.0001,
          stdError: 49.2,
        },
        salesLag: {
          coefficient: 0.148,
          pValue: 0.016,
          stdError: 0.053,
        },
        evaluationMetrics: {
          rSquared: 0.865,
          adjustedRSquared: 0.851,
          mape: 7.3,
          aic: 1192.7,
          bic: 1236.4,
          rmse: 136.4,
          mae: 102.8,
        },
      },
      {
        modelId: 'm7',
        coefficients: [
          {
            variable: 'Paid Search Spend',
            coefficient: 0.245,
            pValue: 0.0009,
            stdError: 0.036,
            tStat: 6.81,
          },
          {
            variable: 'Social Impressions',
            coefficient: 0.195,
            pValue: 0.002,
            stdError: 0.044,
            tStat: 4.43,
          },
          {
            variable: 'TV GRPs',
            coefficient: 0.292,
            pValue: 0.0001,
            stdError: 0.031,
            tStat: 9.42,
          },
        ],
        intercept: {
          coefficient: 1150.9,
          pValue: 0.0001,
          stdError: 47.5,
        },
        salesLag: {
          coefficient: 0.155,
          pValue: 0.012,
          stdError: 0.051,
        },
        evaluationMetrics: {
          rSquared: 0.863,
          adjustedRSquared: 0.849,
          mape: 7.5,
          aic: 1196.2,
          bic: 1239.9,
          rmse: 137.8,
          mae: 104.1,
        },
      },
      {
        modelId: 'm8',
        coefficients: [
          {
            variable: 'Paid Search Spend',
            coefficient: 0.254,
            pValue: 0.0008,
            stdError: 0.035,
            tStat: 7.26,
          },
          {
            variable: 'Social Impressions',
            coefficient: 0.199,
            pValue: 0.002,
            stdError: 0.044,
            tStat: 4.52,
          },
          {
            variable: 'TV GRPs',
            coefficient: 0.295,
            pValue: 0.0001,
            stdError: 0.031,
            tStat: 9.52,
          },
        ],
        intercept: {
          coefficient: 1172.4,
          pValue: 0.0001,
          stdError: 48.1,
        },
        salesLag: {
          coefficient: 0.158,
          pValue: 0.011,
          stdError: 0.052,
        },
        evaluationMetrics: {
          rSquared: 0.861,
          adjustedRSquared: 0.847,
          mape: 7.7,
          aic: 1199.8,
          bic: 1243.5,
          rmse: 139.2,
          mae: 106.5,
        },
      },
    ],
  },
  {
    segmentId: 'region-north',
    segmentName: 'Region',
    segmentValue: 'North',
    models: [
      {
        modelId: 'm9',
        coefficients: [
          { variable: 'Paid Search Spend', coefficient: 0.251, pValue: 0.001, stdError: 0.033, tStat: 7.61 },
          { variable: 'Social Impressions', coefficient: 0.195, pValue: 0.003, stdError: 0.042, tStat: 4.64 },
          { variable: 'TV GRPs', coefficient: 0.305, pValue: 0.0001, stdError: 0.029, tStat: 10.52 },
        ],
        intercept: { coefficient: 1220.8, pValue: 0.0001, stdError: 46.1 },
        salesLag: { coefficient: 0.152, pValue: 0.013, stdError: 0.049 },
        evaluationMetrics: { rSquared: 0.844, adjustedRSquared: 0.829, mape: 8.5, aic: 1252.1, bic: 1295.8, rmse: 147.1, mae: 114.2 },
      },
      {
        modelId: 'm10',
        coefficients: [
          { variable: 'Paid Search Spend', coefficient: 0.205, pValue: 0.002, stdError: 0.036, tStat: 5.69 },
          { variable: 'Social Impressions', coefficient: 0.172, pValue: 0.004, stdError: 0.044, tStat: 3.91 },
          { variable: 'TV GRPs', coefficient: 0.294, pValue: 0.0002, stdError: 0.031, tStat: 9.48 },
        ],
        intercept: { coefficient: 1165.2, pValue: 0.0001, stdError: 49.0 },
        salesLag: { coefficient: 0.145, pValue: 0.017, stdError: 0.052 },
        evaluationMetrics: { rSquared: 0.848, adjustedRSquared: 0.834, mape: 8.1, aic: 1245.3, bic: 1289.0, rmse: 143.4, mae: 109.8 },
      },
      {
        modelId: 'm11',
        coefficients: [
          { variable: 'Paid Search Spend', coefficient: 0.228, pValue: 0.001, stdError: 0.034, tStat: 6.71 },
          { variable: 'Social Impressions', coefficient: 0.178, pValue: 0.004, stdError: 0.043, tStat: 4.14 },
          { variable: 'TV GRPs', coefficient: 0.298, pValue: 0.0001, stdError: 0.030, tStat: 9.93 },
        ],
        intercept: { coefficient: 1202.4, pValue: 0.0001, stdError: 47.2 },
        salesLag: { coefficient: 0.148, pValue: 0.015, stdError: 0.050 },
        evaluationMetrics: { rSquared: 0.846, adjustedRSquared: 0.831, mape: 8.3, aic: 1248.6, bic: 1292.3, rmse: 145.0, mae: 111.5 },
      },
      {
        modelId: 'm12',
        coefficients: [
          { variable: 'Paid Search Spend', coefficient: 0.236, pValue: 0.001, stdError: 0.035, tStat: 6.74 },
          { variable: 'Social Impressions', coefficient: 0.184, pValue: 0.003, stdError: 0.044, tStat: 4.18 },
          { variable: 'TV GRPs', coefficient: 0.302, pValue: 0.0001, stdError: 0.031, tStat: 9.74 },
        ],
        intercept: { coefficient: 1225.0, pValue: 0.0001, stdError: 47.8 },
        salesLag: { coefficient: 0.151, pValue: 0.014, stdError: 0.051 },
        evaluationMetrics: { rSquared: 0.845, adjustedRSquared: 0.830, mape: 8.4, aic: 1250.2, bic: 1293.9, rmse: 146.2, mae: 112.1 },
      },
    ],
  },
  {
    segmentId: 'region-south',
    segmentName: 'Region',
    segmentValue: 'South',
    models: [
      {
        modelId: 'm13',
        coefficients: [
          { variable: 'Paid Search Spend', coefficient: 0.239, pValue: 0.001, stdError: 0.034, tStat: 7.03 },
          { variable: 'Social Impressions', coefficient: 0.183, pValue: 0.004, stdError: 0.043, tStat: 4.26 },
          { variable: 'TV GRPs', coefficient: 0.318, pValue: 0.0001, stdError: 0.029, tStat: 10.97 },
        ],
        intercept: { coefficient: 1280.2, pValue: 0.0001, stdError: 44.8 },
        salesLag: { coefficient: 0.159, pValue: 0.011, stdError: 0.047 },
        evaluationMetrics: { rSquared: 0.851, adjustedRSquared: 0.836, mape: 8.0, aic: 1238.4, bic: 1282.1, rmse: 142.3, mae: 110.5 },
      },
      {
        modelId: 'm14',
        coefficients: [
          { variable: 'Paid Search Spend', coefficient: 0.192, pValue: 0.002, stdError: 0.036, tStat: 5.33 },
          { variable: 'Social Impressions', coefficient: 0.162, pValue: 0.005, stdError: 0.045, tStat: 3.60 },
          { variable: 'TV GRPs', coefficient: 0.296, pValue: 0.0002, stdError: 0.032, tStat: 9.25 },
        ],
        intercept: { coefficient: 1195.6, pValue: 0.0001, stdError: 49.5 },
        salesLag: { coefficient: 0.141, pValue: 0.019, stdError: 0.052 },
        evaluationMetrics: { rSquared: 0.854, adjustedRSquared: 0.840, mape: 7.7, aic: 1232.8, bic: 1276.5, rmse: 140.2, mae: 107.9 },
      },
      {
        modelId: 'm15',
        coefficients: [
          { variable: 'Paid Search Spend', coefficient: 0.218, pValue: 0.001, stdError: 0.034, tStat: 6.41 },
          { variable: 'Social Impressions', coefficient: 0.170, pValue: 0.004, stdError: 0.043, tStat: 3.95 },
          { variable: 'TV GRPs', coefficient: 0.308, pValue: 0.0001, stdError: 0.030, tStat: 10.27 },
        ],
        intercept: { coefficient: 1228.4, pValue: 0.0001, stdError: 47.0 },
        salesLag: { coefficient: 0.150, pValue: 0.014, stdError: 0.050 },
        evaluationMetrics: { rSquared: 0.852, adjustedRSquared: 0.837, mape: 7.9, aic: 1235.9, bic: 1279.6, rmse: 141.5, mae: 109.2 },
      },
      {
        modelId: 'm16',
        coefficients: [
          { variable: 'Paid Search Spend', coefficient: 0.226, pValue: 0.001, stdError: 0.035, tStat: 6.46 },
          { variable: 'Social Impressions', coefficient: 0.176, pValue: 0.003, stdError: 0.044, tStat: 4.00 },
          { variable: 'TV GRPs', coefficient: 0.314, pValue: 0.0001, stdError: 0.030, tStat: 10.47 },
        ],
        intercept: { coefficient: 1252.6, pValue: 0.0001, stdError: 47.5 },
        salesLag: { coefficient: 0.154, pValue: 0.013, stdError: 0.050 },
        evaluationMetrics: { rSquared: 0.850, adjustedRSquared: 0.835, mape: 8.1, aic: 1239.7, bic: 1283.4, rmse: 142.8, mae: 110.8 },
      },
    ],
  },
];

// Mock impact per segment (based on selected model); in production from API
function getImpactForSegment(segmentId: string, _selectedModelId: string): SegmentImpact {
  const segment = MOCK_RESULTS.find((s) => s.segmentId === segmentId);
  const channelNames = segment?.models[0]?.coefficients.map((c) => c.variable) ?? [];
  const mockBySegment: Record<string, {
    base: { pct: number; abs: number };
    carryover: { pct: number; abs: number };
    channels: Record<string, { pct: number; abs: number }>;
  }> = {
    'region-east': {
      base: { pct: 38, abs: 1250 },
      carryover: { pct: 22, abs: 720 },
      channels: { 'Paid Search Spend': { pct: 14, abs: 460 }, 'Social Impressions': { pct: 11, abs: 362 }, 'TV GRPs': { pct: 15, abs: 493 } },
    },
    'region-west': {
      base: { pct: 35, abs: 1180 },
      carryover: { pct: 20, abs: 675 },
      channels: { 'Paid Search Spend': { pct: 16, abs: 540 }, 'Social Impressions': { pct: 12, abs: 405 }, 'TV GRPs': { pct: 17, abs: 574 } },
    },
    'region-north': {
      base: { pct: 40, abs: 1320 },
      carryover: { pct: 18, abs: 594 },
      channels: { 'Paid Search Spend': { pct: 13, abs: 429 }, 'Social Impressions': { pct: 12, abs: 396 }, 'TV GRPs': { pct: 17, abs: 561 } },
    },
    'region-south': {
      base: { pct: 36, abs: 1195 },
      carryover: { pct: 21, abs: 697 },
      channels: { 'Paid Search Spend': { pct: 15, abs: 498 }, 'Social Impressions': { pct: 10, abs: 332 }, 'TV GRPs': { pct: 18, abs: 597 } },
    },
  };
  const mock = mockBySegment[segmentId] ?? {
    base: { pct: 37, abs: 1200 },
    carryover: { pct: 20, abs: 650 },
    channels: Object.fromEntries(channelNames.map((ch) => [ch, { pct: 10, abs: 330 }])),
  };
  return {
    segmentId,
    segmentValue: segment?.segmentValue ?? '',
    impactFromBase: mock.base,
    impactFromCarryover: mock.carryover,
    channelImpacts: mock.channels,
  };
}

// Mock actual vs predicted series per segment (e.g. by period)
type CurvePoint = { period: number; actual: number; predicted: number };
const MOCK_CURVE_BY_SEGMENT: Record<string, CurvePoint[]> = {
  'region-east': [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12].map((p) => ({ period: p, actual: 800 + p * 120 + (p % 3) * 80, predicted: 820 + p * 115 + (p % 2) * 60 })),
  'region-west': [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12].map((p) => ({ period: p, actual: 750 + p * 130 - (p % 2) * 40, predicted: 760 + p * 128 - (p % 2) * 35 })),
  'region-north': [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12].map((p) => ({ period: p, actual: 900 + p * 100 + (p % 4) * 50, predicted: 890 + p * 105 + (p % 4) * 45 })),
  'region-south': [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12].map((p) => ({ period: p, actual: 850 + p * 110 + (p % 3) * 70, predicted: 840 + p * 112 + (p % 3) * 65 })),
};
function getCurveForSegment(segmentId: string): CurvePoint[] {
  return MOCK_CURVE_BY_SEGMENT[segmentId] ?? MOCK_CURVE_BY_SEGMENT['region-east'];
}

function ActualVsPredictedCurve({ segmentId }: { segmentId: string }) {
  const data = getCurveForSegment(segmentId);
  const width = 640;
  const height = 280;
  const padding = { top: 20, right: 20, bottom: 36, left: 48 };
  const chartWidth = width - padding.left - padding.right;
  const chartHeight = height - padding.top - padding.bottom;
  const allY = data.flatMap((d) => [d.actual, d.predicted]);
  const yMin = Math.min(...allY);
  const yMax = Math.max(...allY);
  const yPad = (yMax - yMin) * 0.05 || 1;
  const yScale = (v: number) => padding.top + chartHeight - ((v - yMin + yPad) / (yMax - yMin + 2 * yPad)) * chartHeight;
  const xScale = (i: number) => padding.left + (i / (data.length - 1 || 1)) * chartWidth;
  const actualPath = data.map((d, i) => `${i === 0 ? 'M' : 'L'} ${xScale(i)} ${yScale(d.actual)}`).join(' ');
  const predictedPath = data.map((d, i) => `${i === 0 ? 'M' : 'L'} ${xScale(i)} ${yScale(d.predicted)}`).join(' ');
  return (
    <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-4">
      <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-400 mb-3">
        Actual vs predicted impact
      </h3>
      <svg width="100%" height={height} viewBox={`0 0 ${width} ${height}`} className="overflow-visible">
        <line x1={padding.left} y1={padding.top} x2={padding.left} y2={padding.top + chartHeight} stroke="currentColor" className="text-slate-600" strokeWidth="1" />
        <line x1={padding.left} y1={padding.top + chartHeight} x2={padding.left + chartWidth} y2={padding.top + chartHeight} stroke="currentColor" className="text-slate-600" strokeWidth="1" />
        {[yMin, (yMin + yMax) / 2, yMax].map((v, i) => (
          <text key={i} x={padding.left - 8} y={yScale(v)} textAnchor="end" className="fill-slate-500 text-[10px]" dominantBaseline="middle">{Math.round(v)}</text>
        ))}
        {data.map((_, i) => (
          <text key={i} x={xScale(i)} y={height - 8} textAnchor="middle" className="fill-slate-500 text-[10px]">{i + 1}</text>
        ))}
        <path d={actualPath} fill="none" stroke="rgb(96 165 250)" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
        <path d={predictedPath} fill="none" stroke="rgb(251 191 36)" strokeWidth="2" strokeDasharray="6 4" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
      <div className="mt-2 flex items-center gap-4 text-[11px]">
        <span className="inline-flex items-center gap-1.5"><span className="inline-block h-0.5 w-4 rounded bg-blue-400" /> Actual</span>
        <span className="inline-flex items-center gap-1.5"><span className="inline-block h-0.5 w-4 rounded border border-amber-400 border-dashed" /> Predicted</span>
        <span className="text-slate-500">Period (e.g. week/month)</span>
      </div>
    </div>
  );
}

const formatPValue = (pValue: number): string => {
  if (pValue < 0.001) return '<0.001';
  return pValue.toFixed(3);
};

const getSignificanceColor = (pValue: number): string => {
  if (pValue < 0.001) return 'text-emerald-300';
  if (pValue < 0.01) return 'text-emerald-400';
  if (pValue < 0.05) return 'text-amber-400';
  return 'text-red-400';
};

const getSignificanceBadge = (pValue: number): string => {
  if (pValue < 0.001) return '***';
  if (pValue < 0.01) return '**';
  if (pValue < 0.05) return '*';
  return '';
};

const renderStepBadge = (
  current: Step,
  label: string,
  status: 'complete' | 'active' | 'upcoming',
  onClick?: () => void
) => {
  const isCompleted = status === 'complete';
  const isActive = status === 'active';

  const content = (
    <>
      <div
        className={[
          'flex h-7 w-7 items-center justify-center rounded-full border text-xs font-semibold',
          isCompleted
            ? 'border-emerald-400 bg-emerald-500/20 text-emerald-200'
            : isActive
              ? 'border-indigo-400 bg-indigo-500/20 text-indigo-100'
              : 'border-slate-600 bg-slate-900 text-slate-400',
        ].join(' ')}
      >
        {isCompleted ? '✓' : current}
      </div>
      <span
        className={`text-xs sm:text-sm ${
          isActive || isCompleted ? 'text-slate-100' : 'text-slate-500'
        }`}
      >
        {label}
      </span>
    </>
  );

  if (onClick) {
    return (
      <button
        type="button"
        onClick={onClick}
        className="flex items-center gap-2 rounded-lg transition hover:opacity-90 focus:outline-none focus:ring-2 focus:ring-indigo-500/50 focus:ring-offset-2 focus:ring-offset-slate-950"
      >
        {content}
      </button>
    );
  }
  return <div className="flex items-center gap-2">{content}</div>;
};

function getBestModelIdForSegment(segment: SegmentResults): string {
  const sorted = [...segment.models].sort(
    (a, b) => b.evaluationMetrics.adjustedRSquared - a.evaluationMetrics.adjustedRSquared
  );
  return sorted[0]?.modelId ?? segment.models[0]?.modelId ?? '';
}

export default function ModelResultsPage() {
  const router = useRouter();
  const [selectedSegmentId, setSelectedSegmentId] = useState<string | null>(
    MOCK_RESULTS[0]?.segmentId ?? null
  );
  const [selectedModelBySegment, setSelectedModelBySegment] = useState<Record<string, string>>(() =>
    MOCK_RESULTS.reduce<Record<string, string>>((acc, seg) => {
      acc[seg.segmentId] = getBestModelIdForSegment(seg);
      return acc;
    }, {})
  );
  const [viewMode, setViewMode] = useState<'results' | 'impact'>('results');
  const [showImpactCurve, setShowImpactCurve] = useState(false);
  const [isCalculatingImpact, setIsCalculatingImpact] = useState(false);
  const searchParams = useSearchParams();
  const [hasReachedImpact, setHasReachedImpact] = useState(() =>
    typeof window !== 'undefined' ? sessionStorage.getItem(STORAGE_KEY_IMPACT) === 'true' : false
  );

  const [salesUnitPrice, setSalesUnitPrice] = useState<number>(0);
  const [channelCostPerUnit, setChannelCostPerUnit] = useState<Record<string, number>>({});
  const [impactChannels, setImpactChannels] = useState<string[]>([]);
  useEffect(() => {
    const price = sessionStorage.getItem(STORAGE_KEY_SALES_UNIT_PRICE);
    const cost = sessionStorage.getItem(STORAGE_KEY_CHANNEL_COST);
    const channels = sessionStorage.getItem(STORAGE_KEY_CHANNELS);
    if (price != null) setSalesUnitPrice(Number(price) || 0);
    if (cost != null) {
      try {
        setChannelCostPerUnit(JSON.parse(cost) as Record<string, number>);
      } catch {
        setChannelCostPerUnit({});
      }
    }
    if (channels != null) {
      try {
        setImpactChannels(JSON.parse(channels) as string[]);
      } catch {
        setImpactChannels([]);
      }
    }
  }, []);

  useEffect(() => {
    sessionStorage.setItem(STORAGE_KEY_RESULTS, 'true');
  }, []);

  useEffect(() => {
    if (hasReachedImpact) sessionStorage.setItem(STORAGE_KEY_IMPACT, 'true');
  }, [hasReachedImpact]);

  useEffect(() => {
    if (searchParams.get('view') === 'impact') {
      setViewMode('impact');
      setHasReachedImpact(true);
    }
  }, [searchParams]);

  const handleProceedToImpact = () => {
    setIsCalculatingImpact(true);
    setTimeout(() => {
      setIsCalculatingImpact(false);
      setViewMode('impact');
      setHasReachedImpact(true);
    }, 1800);
  };

  const activeSegment = MOCK_RESULTS.find((s) => s.segmentId === selectedSegmentId) ?? MOCK_RESULTS[0];
  const activeImpact = selectedSegmentId
    ? getImpactForSegment(selectedSegmentId, selectedModelBySegment[selectedSegmentId] ?? '')
    : null;

  // Stable pseudo-random ROI/MROI per channel for display (deterministic from channel name)
  function getRandomRoiMroi(channel: string): { roiPct: number; mroi: number } {
    let h = 0;
    for (let i = 0; i < channel.length; i++) h = (h << 5) - h + channel.charCodeAt(i);
    const seed = Math.abs(h);
    const roiPct = 25 + (seed % 125);
    const mroi = 1.2 + (seed % 230) / 100;
    return { roiPct, mroi };
  }
  const modelsSortedByAdjR2 = [...activeSegment.models].sort(
    (a, b) => b.evaluationMetrics.adjustedRSquared - a.evaluationMetrics.adjustedRSquared
  );

  const setSelectedModelForSegment = (segmentId: string, modelId: string) => {
    setSelectedModelBySegment((prev) => ({ ...prev, [segmentId]: modelId }));
  };

  const goToStep = (step: Step) => {
    if (step <= 3) {
      router.push('/model-setup');
      return;
    }
    if (step === 4) {
      setViewMode('results');
      return;
    }
    if (step === 5 && !isCalculatingImpact) {
      if (viewMode === 'impact') return;
      if (hasReachedImpact) {
        setViewMode('impact');
      } else {
        handleProceedToImpact();
      }
    }
  };

  const currentStep: Step = viewMode === 'impact' ? 5 : 4;
  const isStepReached = (step: Step): boolean => {
    if (step <= 4) return true;
    return step === 5 && hasReachedImpact;
  };
  const getStepStatus = (step: Step): 'complete' | 'active' | 'upcoming' => {
    const reached = isStepReached(step);
    if (!reached) return 'upcoming';
    return step === currentStep ? 'active' : 'complete';
  };

  return (
    <main className="min-h-screen bg-slate-950 px-4 py-8 text-slate-50">
      <div className="mx-auto w-full max-w-7xl">
        {/* Header */}
        <div className="mb-4 flex items-center justify-between gap-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.2em] text-indigo-300">
              MMM Tool
            </p>
            <h1 className="mt-1 text-2xl font-semibold tracking-tight">
              {viewMode === 'results' ? 'Model results' : 'Impact'}
            </h1>
            <p className="mt-1 text-sm text-slate-400">
              {viewMode === 'results'
                ? 'Review coefficients and select a model per segment (★). Then proceed to impact calculation.'
                : 'Impact by channel, base, and carryover for each segment—based on selected model.'}
            </p>
          </div>
          {viewMode === 'results' ? (
            <button
              onClick={handleProceedToImpact}
              disabled={isCalculatingImpact}
              className="rounded-lg bg-indigo-500 px-4 py-2 text-xs font-medium text-white shadow-md shadow-indigo-500/40 hover:bg-indigo-400 disabled:cursor-not-allowed disabled:opacity-70"
            >
              Proceed to impact calculation →
            </button>
          ) : (
            <button
              onClick={() => setViewMode('results')}
              className="rounded-lg border border-slate-700 bg-slate-900/70 px-4 py-2 text-xs font-medium text-slate-100 hover:border-slate-500"
            >
              ← Back to results
            </button>
          )}
        </div>

        {/* Stepper: full path 1–5; reached = highlighted, not reached = muted */}
        <div className="mb-8 border-b border-slate-800 pb-3">
          <div className="flex items-center gap-0 overflow-x-auto overflow-y-hidden pb-1">
            {( [1, 2, 3, 4, 5] as Step[] ).map((stepNum, index) => (
              <div key={stepNum} className="flex shrink-0 items-center gap-0">
                {renderStepBadge(
                  stepNum,
                  stepNum === 1 ? 'Variables & lags' : stepNum === 2 ? 'Model options' : stepNum === 3 ? 'Review & run' : stepNum === 4 ? 'Results' : 'Impact',
                  getStepStatus(stepNum),
                  () => goToStep(stepNum)
                )}
                {index < 4 && (
                  <div
                    className={[
                      'h-px w-4 shrink-0 sm:w-8',
                      isStepReached((stepNum + 1) as Step) ? 'bg-emerald-500/40' : 'bg-slate-700',
                    ].join(' ')}
                    aria-hidden
                  />
                )}
              </div>
            ))}
          </div>
          <p className="mt-2 text-xs text-slate-500">
            Step {currentStep} of 5
          </p>
        </div>

        {/* Summary stats */}
        <div className="mb-6 grid grid-cols-2 gap-4 md:grid-cols-4">
          <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-4">
            <p className="text-[11px] uppercase tracking-wide text-slate-400">
              Total segments
            </p>
            <p className="mt-1 text-2xl font-semibold text-slate-100">
              {MOCK_RESULTS.length}
            </p>
          </div>
          <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-4">
            <p className="text-[11px] uppercase tracking-wide text-slate-400">
              Models per segment
            </p>
            <p className="mt-1 text-2xl font-semibold text-slate-100">
              {MOCK_RESULTS[0]?.models.length || 0}
            </p>
          </div>
          <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-4">
            <p className="text-[11px] uppercase tracking-wide text-slate-400">
              Total models
            </p>
            <p className="mt-1 text-2xl font-semibold text-slate-100">
              {MOCK_RESULTS.reduce((sum, seg) => sum + seg.models.length, 0)}
            </p>
          </div>
          <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-4">
            <p className="text-[11px] uppercase tracking-wide text-slate-400">
              Avg R²
            </p>
            <p className="mt-1 text-2xl font-semibold text-slate-100">
              {(
                MOCK_RESULTS.reduce(
                  (sum, seg) =>
                    sum +
                    seg.models.reduce(
                      (s, m) => s + m.evaluationMetrics.rSquared,
                      0
                    ) /
                      seg.models.length,
                  0
                ) / MOCK_RESULTS.length
              ).toFixed(3)}
            </p>
          </div>
        </div>

        {/* Results or Impact: left = segment capsules, right = content */}
        <div className="grid gap-6 lg:grid-cols-[minmax(0,12rem)_1fr]">
          {/* Left: segment capsules */}
          <div className="space-y-2">
            <p className="text-xs font-medium text-slate-400">Segment</p>
            <div className="flex flex-col gap-2">
              {MOCK_RESULTS.map((segment) => (
                <button
                  key={segment.segmentId}
                  type="button"
                  onClick={() => setSelectedSegmentId(segment.segmentId)}
                  className={[
                    'rounded-full border px-4 py-2.5 text-left text-sm font-medium transition',
                    selectedSegmentId === segment.segmentId
                      ? 'border-indigo-400 bg-indigo-500/20 text-indigo-100'
                      : 'border-slate-700 bg-slate-900/60 text-slate-300 hover:border-slate-500 hover:text-slate-100',
                  ].join(' ')}
                >
                  {segment.segmentValue}
                </button>
              ))}
            </div>
          </div>

          {/* Right: Impact view (based on selected model per segment) */}
          {viewMode === 'impact' && activeImpact && (
            <div className="min-w-0 rounded-2xl border border-slate-800 bg-slate-900/80 shadow-xl">
              <div className="border-b border-slate-800 px-6 py-4">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <h2 className="text-lg font-semibold text-slate-100">
                      Impact: {activeSegment.segmentName} {activeImpact.segmentValue}
                    </h2>
                    <p className="mt-1 text-xs text-slate-400">
                      Based on selected model (★) for this segment. Used for downstream.
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => setShowImpactCurve((v) => !v)}
                    className={[
                      'rounded-lg border px-3 py-1.5 text-xs font-medium transition',
                      showImpactCurve
                        ? 'border-indigo-400 bg-indigo-500/20 text-indigo-100'
                        : 'border-slate-700 bg-slate-900/70 text-slate-300 hover:border-slate-500 hover:text-slate-100',
                    ].join(' ')}
                  >
                    {showImpactCurve ? 'Hide' : 'Show'} actual vs predicted curve
                  </button>
                </div>
              </div>
              <div className="p-6 space-y-6">
                <div className="grid gap-4 md:grid-cols-2">
                  <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-4">
                    <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-400">
                      Impact from base
                    </h3>
                    <p className="mt-2 text-2xl font-semibold text-slate-100">
                      {activeImpact.impactFromBase.pct}%
                    </p>
                    <p className="mt-0.5 text-sm tabular-nums text-slate-300">
                      {activeImpact.impactFromBase.abs.toLocaleString()} (abs)
                    </p>
                    <p className="mt-1 text-[11px] text-slate-500">
                      Base contribution to outcome
                    </p>
                  </div>
                  <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-4">
                    <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-400">
                      Impact from carryover
                    </h3>
                    <p className="mt-2 text-2xl font-semibold text-slate-100">
                      {activeImpact.impactFromCarryover.pct}%
                    </p>
                    <p className="mt-0.5 text-sm tabular-nums text-slate-300">
                      {activeImpact.impactFromCarryover.abs.toLocaleString()} (abs)
                    </p>
                    <p className="mt-1 text-[11px] text-slate-500">
                      Carryover / lag effect
                    </p>
                  </div>
                </div>
                <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-4">
                  <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-400 mb-3">
                    Impact by channel
                  </h3>
                  <div className="overflow-x-auto">
                    <table className="w-full text-sm">
                      <thead>
                        <tr className="border-b border-slate-800 text-left text-[11px] text-slate-500">
                          <th className="py-2 pr-4 font-medium text-slate-400">Channel</th>
                          <th className="py-2 pr-4 font-medium text-slate-400 text-right">Impact %</th>
                          <th className="py-2 pr-4 font-medium text-slate-400 text-right">Impact (abs)</th>
                          <th className="py-2 pr-4 font-medium text-slate-400 text-right">ROI</th>
                          <th className="py-2 font-medium text-slate-400 text-right">MROI</th>
                        </tr>
                      </thead>
                      <tbody>
                        {(impactChannels.length > 0 ? impactChannels : Object.keys(activeImpact.channelImpacts)).map((channel) => {
                          const impact = activeImpact.channelImpacts[channel] ?? { pct: 0, abs: 0 };
                          const { pct, abs } = impact;
                          const { roiPct, mroi } = getRandomRoiMroi(channel);
                          return (
                            <tr
                              key={channel}
                              className="border-b border-slate-800/80 last:border-b-0"
                            >
                              <td className="py-2 pr-4 text-slate-200">{channel}</td>
                              <td className="py-2 pr-4 text-right tabular-nums text-slate-100">
                                {pct}%
                              </td>
                              <td className="py-2 pr-4 text-right tabular-nums text-slate-400">
                                {abs.toLocaleString()}
                              </td>
                              <td className="py-2 pr-4 text-right tabular-nums text-slate-200">
                                {roiPct.toFixed(1)}%
                              </td>
                              <td className="py-2 text-right tabular-nums text-slate-200">
                                {mroi.toFixed(2)}x
                              </td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>
                  <p className="mt-2 text-[11px] text-slate-500">
                    Channels from step 1 (Variables & lags). Impact % and Impact (abs) from model; ROI and MROI illustrative.
                  </p>
                </div>
                {showImpactCurve && (
                  <ActualVsPredictedCurve segmentId={activeSegment.segmentId} />
                )}
              </div>
            </div>
          )}

          {/* Right: Model results for selected segment (sorted by Adj. R², all expanded) */}
          {viewMode === 'results' && (
          <div className="min-w-0 rounded-2xl border border-slate-800 bg-slate-900/80 shadow-xl">
            <div className="border-b border-slate-800 px-6 py-4">
              <h2 className="text-lg font-semibold text-slate-100">
                {activeSegment.segmentName}: {activeSegment.segmentValue}
              </h2>
              <p className="mt-1 text-xs text-slate-400">
                {activeSegment.models.length} model
                {activeSegment.models.length === 1 ? '' : 's'} · sorted by Adj. R² · ★ = selected for downstream
              </p>
            </div>

            <div className="grid gap-4 p-6 md:grid-cols-2">
              {modelsSortedByAdjR2.map((model, modelIndex) => {
                const isSelected = selectedModelBySegment[activeSegment.segmentId] === model.modelId;

                return (
                  <div
                    key={model.modelId}
                    className={[
                      'rounded-xl border bg-slate-950/70',
                      isSelected ? 'border-amber-500/50 ring-1 ring-amber-500/30' : 'border-slate-800',
                    ].join(' ')}
                  >
                    {/* Model header: number + star to select for downstream */}
                    <div className="border-b border-slate-800 px-4 py-3">
                      <div className="flex items-center justify-between gap-3">
                        <h3 className="text-sm font-semibold text-slate-100">
                          {modelIndex + 1}
                        </h3>
                        <button
                          type="button"
                          onClick={() => setSelectedModelForSegment(activeSegment.segmentId, model.modelId)}
                          className="text-lg leading-none text-slate-400 hover:text-amber-400 focus:outline-none"
                          title={isSelected ? 'Selected for downstream' : 'Select for downstream'}
                          aria-label={isSelected ? 'Selected for downstream' : 'Select for downstream'}
                        >
                          {isSelected ? '★' : '☆'}
                        </button>
                      </div>
                      {isSelected && (
                        <p className="mt-1 text-[10px] text-amber-400/90">Selected for downstream</p>
                      )}
                    </div>

                    <div className="p-4 space-y-4">
                          {/* Evaluation metrics */}
                          <div>
                            <h4 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-400">
                              Model evaluation
                            </h4>
                            <div className="grid grid-cols-2 gap-2 text-xs">
                              <div className="flex justify-between">
                                <span className="text-slate-400">R²</span>
                                <span className="font-semibold text-slate-100">
                                  {model.evaluationMetrics.rSquared.toFixed(3)}
                                </span>
                              </div>
                              <div className="flex justify-between">
                                <span className="text-slate-400">Adj. R²</span>
                                <span className="font-semibold text-slate-100">
                                  {model.evaluationMetrics.adjustedRSquared.toFixed(
                                    3
                                  )}
                                </span>
                              </div>
                              <div className="flex justify-between">
                                <span className="text-slate-400">MAPE</span>
                                <span className="font-semibold text-slate-100">
                                  {model.evaluationMetrics.mape.toFixed(1)}%
                                </span>
                              </div>
                              <div className="flex justify-between">
                                <span className="text-slate-400">RMSE</span>
                                <span className="font-semibold text-slate-100">
                                  {model.evaluationMetrics.rmse.toFixed(1)}
                                </span>
                              </div>
                              <div className="flex justify-between">
                                <span className="text-slate-400">MAE</span>
                                <span className="font-semibold text-slate-100">
                                  {model.evaluationMetrics.mae.toFixed(1)}
                                </span>
                              </div>
                              <div className="flex justify-between">
                                <span className="text-slate-400">AIC</span>
                                <span className="font-semibold text-slate-100">
                                  {model.evaluationMetrics.aic.toFixed(1)}
                                </span>
                              </div>
                              <div className="flex justify-between">
                                <span className="text-slate-400">BIC</span>
                                <span className="font-semibold text-slate-100">
                                  {model.evaluationMetrics.bic.toFixed(1)}
                                </span>
                              </div>
                            </div>
                          </div>

                          {/* Coefficients table */}
                          <div>
                            <h4 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-400">
                              Coefficients
                            </h4>
                            <div className="overflow-x-auto">
                              <table className="w-full text-xs">
                                <thead>
                                  <tr className="border-b border-slate-800">
                                    <th className="px-2 py-1.5 text-left text-slate-400">
                                      Variable
                                    </th>
                                    <th className="px-2 py-1.5 text-right text-slate-400">
                                      Coef.
                                    </th>
                                    <th className="px-2 py-1.5 text-right text-slate-400">
                                      Std Err
                                    </th>
                                    <th className="px-2 py-1.5 text-right text-slate-400">
                                      t-stat
                                    </th>
                                    <th className="px-2 py-1.5 text-right text-slate-400">
                                      p-value
                                    </th>
                                  </tr>
                                </thead>
                                <tbody>
                                  {/* Intercept */}
                                  <tr className="border-b border-slate-900/70">
                                    <td className="px-2 py-1.5 font-medium text-slate-200">
                                      Intercept
                                    </td>
                                    <td className="px-2 py-1.5 text-right tabular-nums text-slate-100">
                                      {model.intercept.coefficient.toFixed(2)}
                                    </td>
                                    <td className="px-2 py-1.5 text-right tabular-nums text-slate-400">
                                      {model.intercept.stdError.toFixed(2)}
                                    </td>
                                    <td className="px-2 py-1.5 text-right tabular-nums text-slate-400">
                                      {(
                                        model.intercept.coefficient /
                                        model.intercept.stdError
                                      ).toFixed(2)}
                                    </td>
                                    <td
                                      className={`px-2 py-1.5 text-right tabular-nums ${getSignificanceColor(
                                        model.intercept.pValue
                                      )}`}
                                    >
                                      {formatPValue(model.intercept.pValue)}
                                      {getSignificanceBadge(
                                        model.intercept.pValue
                                      )}
                                    </td>
                                  </tr>

                                  {/* Sales lag */}
                                  <tr className="border-b border-slate-900/70">
                                    <td className="px-2 py-1.5 font-medium text-slate-200">
                                      Sales lag
                                    </td>
                                    <td className="px-2 py-1.5 text-right tabular-nums text-slate-100">
                                      {model.salesLag.coefficient.toFixed(3)}
                                    </td>
                                    <td className="px-2 py-1.5 text-right tabular-nums text-slate-400">
                                      {model.salesLag.stdError.toFixed(3)}
                                    </td>
                                    <td className="px-2 py-1.5 text-right tabular-nums text-slate-400">
                                      {(
                                        model.salesLag.coefficient /
                                        model.salesLag.stdError
                                      ).toFixed(2)}
                                    </td>
                                    <td
                                      className={`px-2 py-1.5 text-right tabular-nums ${getSignificanceColor(
                                        model.salesLag.pValue
                                      )}`}
                                    >
                                      {formatPValue(model.salesLag.pValue)}
                                      {getSignificanceBadge(model.salesLag.pValue)}
                                    </td>
                                  </tr>

                                  {/* Channel coefficients */}
                                  {model.coefficients.map((coef) => (
                                    <tr
                                      key={coef.variable}
                                      className="border-b border-slate-900/70"
                                    >
                                      <td className="px-2 py-1.5 text-slate-200">
                                        {coef.variable}
                                      </td>
                                      <td className="px-2 py-1.5 text-right tabular-nums text-slate-100">
                                        {coef.coefficient.toFixed(3)}
                                      </td>
                                      <td className="px-2 py-1.5 text-right tabular-nums text-slate-400">
                                        {coef.stdError.toFixed(3)}
                                      </td>
                                      <td className="px-2 py-1.5 text-right tabular-nums text-slate-400">
                                        {coef.tStat.toFixed(2)}
                                      </td>
                                      <td
                                        className={`px-2 py-1.5 text-right tabular-nums ${getSignificanceColor(
                                          coef.pValue
                                        )}`}
                                      >
                                        {formatPValue(coef.pValue)}
                                        {getSignificanceBadge(coef.pValue)}
                                      </td>
                                    </tr>
                                  ))}
                                </tbody>
                              </table>
                            </div>
                            <p className="mt-2 text-[10px] text-slate-500">
                              Significance: *** p&lt;0.001, ** p&lt;0.01, * p&lt;0.05
                            </p>
                          </div>
                    </div>
                  </div>
                  );
                })}
            </div>
          </div>
          )}
        </div>
      </div>

      {/* Impact calculation loader */}
      {isCalculatingImpact && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/80 backdrop-blur-sm">
          <div className="w-full max-w-sm rounded-2xl border border-slate-800 bg-slate-900/90 p-6 shadow-2xl shadow-slate-950/80">
            <div className="flex flex-col items-center gap-4 text-center">
              <span className="inline-flex h-10 w-10 animate-spin items-center justify-center rounded-full border-2 border-indigo-400 border-t-transparent" />
              <div>
                <p className="text-sm font-semibold text-slate-100">
                  Calculating impact
                </p>
                <p className="mt-1 text-xs text-slate-400">
                  Using selected models per segment…
                </p>
              </div>
            </div>
          </div>
        </div>
      )}
    </main>
  );
}
