'use client';

import { useState, useEffect } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import Link from 'next/link';
import Image from 'next/image';
import axios from 'axios';
import Header from '../components/Header'; 

const STORAGE_KEY_RESULTS = 'mmmHasReachedResults';
const STORAGE_KEY_IMPACT = 'mmmHasReachedImpact';
const STORAGE_KEY_SALES_UNIT_PRICE = 'mmmSalesUnitPrice';
const STORAGE_KEY_CHANNEL_COST = 'mmmChannelCostPerUnit';
const STORAGE_KEY_CHANNELS = 'mmmChannels';
const STORAGE_KEY_SEGMENTS = 'mmmSegments';
const STORAGE_KEY_DASHBOARD = 'mmmHasReachedDashboard';
const STORAGE_KEY_RESULTS_JSON = 'mmmResultsJson';
const BRAND_CONTEXT_LOCK_KEY = 'mmmBrandContextLockedExperimentId';
const STORAGE_KEY_ID_COLUMN = 'mmmIdColumn';
const STORAGE_KEY_MONTH_COLUMN = 'mmmMonthColumn';
const AUTH_STORAGE_KEY = 'mmmAuth';

type Step = 1 | 2 | 3 | 4 | 5 | 6;

type ModelResult = {
  modelId: string;
  modelName?: string;
  coefficients: {
    variable: string;
    coefficient: number;
    pValue: number;
    stdError: number;
    tStat: number | null;
  }[];
  intercept: {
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
          {
            variable: 'salesLag',
            coefficient: 0.156,
            pValue: 0.012,
            stdError: 0.048,
            tStat: null,
          },
        ],
        intercept: {
          coefficient: 1250.5,
          pValue: 0.0001,
          stdError: 45.2,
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
          {
            variable: 'salesLag',
            coefficient: 0.142,
            pValue: 0.018,
            stdError: 0.051,
            tStat: null,
          },
        ],
        intercept: {
          coefficient: 1180.3,
          pValue: 0.0001,
          stdError: 48.7,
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
          {
            variable: 'salesLag',
            coefficient: 0.149,
            pValue: 0.014,
            stdError: 0.049,
            tStat: null,
          },
        ],
        intercept: {
          coefficient: 1215.8,
          pValue: 0.0001,
          stdError: 46.5,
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
          {
            variable: 'salesLag',
            coefficient: 0.153,
            pValue: 0.013,
            stdError: 0.050,
            tStat: null,
          },
        ],
        intercept: {
          coefficient: 1238.2,
          pValue: 0.0001,
          stdError: 47.1,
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
          {
            variable: 'salesLag',
            coefficient: 0.161,
            pValue: 0.011,
            stdError: 0.052,
            tStat: null,
          },
        ],
        intercept: {
          coefficient: 1180.2,
          pValue: 0.0001,
          stdError: 46.8,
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
          {
            variable: 'salesLag',
            coefficient: 0.148,
            pValue: 0.016,
            stdError: 0.053,
            tStat: null,
          },
        ],
        intercept: {
          coefficient: 1115.6,
          pValue: 0.0001,
          stdError: 49.2,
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
          {
            variable: 'salesLag',
            coefficient: 0.155,
            pValue: 0.012,
            stdError: 0.051,
            tStat: null,
          },
        ],
        intercept: {
          coefficient: 1150.9,
          pValue: 0.0001,
          stdError: 47.5,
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
          {
            variable: 'salesLag',
            coefficient: 0.158,
            pValue: 0.011,
            stdError: 0.052,
            tStat: null,
          },
        ],
        intercept: {
          coefficient: 1172.4,
          pValue: 0.0001,
          stdError: 48.1,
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
          { variable: 'salesLag', coefficient: 0.152, pValue: 0.013, stdError: 0.049, tStat: null },
        ],
        intercept: { coefficient: 1220.8, pValue: 0.0001, stdError: 46.1 },
        evaluationMetrics: { rSquared: 0.844, adjustedRSquared: 0.829, mape: 8.5, aic: 1252.1, bic: 1295.8, rmse: 147.1, mae: 114.2 },
      },
      {
        modelId: 'm10',
        coefficients: [
          { variable: 'Paid Search Spend', coefficient: 0.205, pValue: 0.002, stdError: 0.036, tStat: 5.69 },
          { variable: 'Social Impressions', coefficient: 0.172, pValue: 0.004, stdError: 0.044, tStat: 3.91 },
          { variable: 'TV GRPs', coefficient: 0.294, pValue: 0.0002, stdError: 0.031, tStat: 9.48 },
          { variable: 'salesLag', coefficient: 0.145, pValue: 0.017, stdError: 0.052, tStat: null },
        ],
        intercept: { coefficient: 1165.2, pValue: 0.0001, stdError: 49.0 },
        evaluationMetrics: { rSquared: 0.848, adjustedRSquared: 0.834, mape: 8.1, aic: 1245.3, bic: 1289.0, rmse: 143.4, mae: 109.8 },
      },
      {
        modelId: 'm11',
        coefficients: [
          { variable: 'Paid Search Spend', coefficient: 0.228, pValue: 0.001, stdError: 0.034, tStat: 6.71 },
          { variable: 'Social Impressions', coefficient: 0.178, pValue: 0.004, stdError: 0.043, tStat: 4.14 },
          { variable: 'TV GRPs', coefficient: 0.298, pValue: 0.0001, stdError: 0.030, tStat: 9.93 },
          { variable: 'salesLag', coefficient: 0.148, pValue: 0.015, stdError: 0.050, tStat: null },
        ],
        intercept: { coefficient: 1202.4, pValue: 0.0001, stdError: 47.2 },
        evaluationMetrics: { rSquared: 0.846, adjustedRSquared: 0.831, mape: 8.3, aic: 1248.6, bic: 1292.3, rmse: 145.0, mae: 111.5 },
      },
      {
        modelId: 'm12',
        coefficients: [
          { variable: 'Paid Search Spend', coefficient: 0.236, pValue: 0.001, stdError: 0.035, tStat: 6.74 },
          { variable: 'Social Impressions', coefficient: 0.184, pValue: 0.003, stdError: 0.044, tStat: 4.18 },
          { variable: 'TV GRPs', coefficient: 0.302, pValue: 0.0001, stdError: 0.031, tStat: 9.74 },
          { variable: 'salesLag', coefficient: 0.151, pValue: 0.014, stdError: 0.051, tStat: null },
        ],
        intercept: { coefficient: 1225.0, pValue: 0.0001, stdError: 47.8 },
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
          { variable: 'salesLag', coefficient: 0.159, pValue: 0.011, stdError: 0.047, tStat: null },
        ],
        intercept: { coefficient: 1280.2, pValue: 0.0001, stdError: 44.8 },
        evaluationMetrics: { rSquared: 0.851, adjustedRSquared: 0.836, mape: 8.0, aic: 1238.4, bic: 1282.1, rmse: 142.3, mae: 110.5 },
      },
      {
        modelId: 'm14',
        coefficients: [
          { variable: 'Paid Search Spend', coefficient: 0.192, pValue: 0.002, stdError: 0.036, tStat: 5.33 },
          { variable: 'Social Impressions', coefficient: 0.162, pValue: 0.005, stdError: 0.045, tStat: 3.60 },
          { variable: 'TV GRPs', coefficient: 0.296, pValue: 0.0002, stdError: 0.032, tStat: 9.25 },
          { variable: 'salesLag', coefficient: 0.141, pValue: 0.019, stdError: 0.052, tStat: null },
        ],
        intercept: { coefficient: 1195.6, pValue: 0.0001, stdError: 49.5 },
        evaluationMetrics: { rSquared: 0.854, adjustedRSquared: 0.840, mape: 7.7, aic: 1232.8, bic: 1276.5, rmse: 140.2, mae: 107.9 },
      },
      {
        modelId: 'm15',
        coefficients: [
          { variable: 'Paid Search Spend', coefficient: 0.218, pValue: 0.001, stdError: 0.034, tStat: 6.41 },
          { variable: 'Social Impressions', coefficient: 0.170, pValue: 0.004, stdError: 0.043, tStat: 3.95 },
          { variable: 'TV GRPs', coefficient: 0.308, pValue: 0.0001, stdError: 0.030, tStat: 10.27 },
          { variable: 'salesLag', coefficient: 0.150, pValue: 0.014, stdError: 0.050, tStat: null },
        ],
        intercept: { coefficient: 1228.4, pValue: 0.0001, stdError: 47.0 },
        evaluationMetrics: { rSquared: 0.852, adjustedRSquared: 0.837, mape: 7.9, aic: 1235.9, bic: 1279.6, rmse: 141.5, mae: 109.2 },
      },
      {
        modelId: 'm16',
        coefficients: [
          { variable: 'Paid Search Spend', coefficient: 0.226, pValue: 0.001, stdError: 0.035, tStat: 6.46 },
          { variable: 'Social Impressions', coefficient: 0.176, pValue: 0.003, stdError: 0.044, tStat: 4.00 },
          { variable: 'TV GRPs', coefficient: 0.314, pValue: 0.0001, stdError: 0.030, tStat: 10.47 },
          { variable: 'salesLag', coefficient: 0.154, pValue: 0.013, stdError: 0.050, tStat: null },
        ],
        intercept: { coefficient: 1252.6, pValue: 0.0001, stdError: 47.5 },
        evaluationMetrics: { rSquared: 0.850, adjustedRSquared: 0.835, mape: 8.1, aic: 1239.7, bic: 1283.4, rmse: 142.8, mae: 110.8 },
      },
    ],
  },
];

// Mock impact per segment (based on selected model); in production from API
function getImpactForSegment(segmentId: string, _selectedModelId: string): SegmentImpact {
  const segment = MOCK_RESULTS.find((s) => s.segmentId === segmentId);
  const channelNames = segment?.models[0]?.coefficients.map((c) => c.variable) ?? [];
  const mockBySegment: Record<
    string,
    {
      base: { pct: number; abs: number };
      carryover: { pct: number; abs: number };
      channels: Record<string, { pct: number; abs: number }>;
    }
  > = {
    'region-east': {
      base: { pct: 38, abs: 1250 },
      carryover: { pct: 22, abs: 720 },
      channels: {
        'Paid Search Spend': { pct: 14, abs: 460 },
        'Social Impressions': { pct: 11, abs: 362 },
        'TV GRPs': { pct: 15, abs: 493 },
      },
    },
    'region-west': {
      base: { pct: 35, abs: 1180 },
      carryover: { pct: 20, abs: 675 },
      channels: {
        'Paid Search Spend': { pct: 16, abs: 540 },
        'Social Impressions': { pct: 12, abs: 405 },
        'TV GRPs': { pct: 17, abs: 574 },
      },
    },
    'region-north': {
      base: { pct: 40, abs: 1320 },
      carryover: { pct: 18, abs: 594 },
      channels: {
        'Paid Search Spend': { pct: 13, abs: 429 },
        'Social Impressions': { pct: 12, abs: 396 },
        'TV GRPs': { pct: 17, abs: 561 },
      },
    },
    'region-south': {
      base: { pct: 36, abs: 1195 },
      carryover: { pct: 21, abs: 697 },
      channels: {
        'Paid Search Spend': { pct: 15, abs: 498 },
        'Social Impressions': { pct: 10, abs: 332 },
        'TV GRPs': { pct: 18, abs: 597 },
      },
    },
  };
  const mock = mockBySegment[segmentId] ?? {
    base: { pct: 37, abs: 1200 },
    carryover: { pct: 20, abs: 650 },
    channels: Object.fromEntries(
      channelNames.map((ch) => [ch, { pct: 10, abs: 330 }]),
    ),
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
  'region-east': [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12].map((p) => ({
    period: p,
    actual: 800 + p * 120 + ((p % 3) * 80),
    predicted: 820 + p * 115 + ((p % 2) * 60),
  })),
  'region-west': [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12].map((p) => ({
    period: p,
    actual: 750 + p * 130 - ((p % 2) * 40),
    predicted: 760 + p * 128 - ((p % 2) * 35),
  })),
  'region-north': [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12].map((p) => ({
    period: p,
    actual: 900 + p * 100 + ((p % 4) * 50),
    predicted: 890 + p * 105 + ((p % 4) * 45),
  })),
  'region-south': [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12].map((p) => ({
    period: p,
    actual: 850 + p * 110 + ((p % 3) * 70),
    predicted: 840 + p * 112 + ((p % 3) * 65),
  })),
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
  const yScale = (v: number) =>
    padding.top +
    chartHeight -
    ((v - yMin + yPad) / (yMax - yMin + 2 * yPad)) * chartHeight;
  const xScale = (i: number) =>
    padding.left + (i / (data.length - 1 || 1)) * chartWidth;
  const actualPath = data
    .map((d, i) => `${i === 0 ? 'M' : 'L'} ${xScale(i)} ${yScale(d.actual)}`)
    .join(' ');
  const predictedPath = data
    .map((d, i) => `${i === 0 ? 'M' : 'L'} ${xScale(i)} ${yScale(d.predicted)}`)
    .join(' ');
  return (
    <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-4">
      <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-400 mb-3">
        Actual vs predicted impact
      </h3>
      <svg
        width="100%"
        height={height}
        viewBox={`0 0 ${width} ${height}`}
        className="overflow-visible"
      >
        <line
          x1={padding.left}
          y1={padding.top}
          x2={padding.left}
          y2={padding.top + chartHeight}
          stroke="currentColor"
          className="text-slate-600"
          strokeWidth="1"
        />
        <line
          x1={padding.left}
          y1={padding.top + chartHeight}
          x2={padding.left + chartWidth}
          y2={padding.top + chartHeight}
          stroke="currentColor"
          className="text-slate-600"
          strokeWidth="1"
        />
        {[yMin, (yMin + yMax) / 2, yMax].map((v, i) => (
          <text
            key={i}
            x={padding.left - 8}
            y={yScale(v)}
            textAnchor="end"
            className="fill-slate-500 text-[10px]"
            dominantBaseline="middle"
          >
            {Math.round(v)}
          </text>
        ))}
        {data.map((_, i) => (
          <text
            key={i}
            x={xScale(i)}
            y={height - 8}
            textAnchor="middle"
            className="fill-slate-500 text-[10px]"
          >
            {i + 1}
          </text>
        ))}
        <path
          d={actualPath}
          fill="none"
          stroke="rgb(96 165 250)"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
        <path
          d={predictedPath}
          fill="none"
          stroke="rgb(251 191 36)"
          strokeWidth="2"
          strokeDasharray="6 4"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </svg>
      <div className="mt-2 flex items-center gap-4 text-[11px]">
        <span className="inline-flex items-center gap-1.5">
          <span className="inline-block h-0.5 w-4 rounded bg-blue-400" /> Actual
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="inline-block h-0.5 w-4 rounded border border-amber-400 border-dashed" />{' '}
          Predicted
        </span>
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
  if (pValue < 0.001) return 'text-emerald-500';
  if (pValue < 0.01) return 'text-emerald-600';
  if (pValue < 0.05) return 'text-amber-500';
  return 'text-slate-400';
};

const getSignificanceBadge = (pValue: number): string => {
  if (pValue < 0.001) return '***';
  if (pValue < 0.01) return '**';
  if (pValue < 0.05) return '*';
  return '';
};

const renderStepBadge = (
  current: Step | 4 | 5 | 6 | 7,
  label: string,
  index: Step | 4 | 5 | 6 | 7,
  options?: { asComplete?: boolean; onClick?: () => void },
) => {
  const isActive = index === 5 || index === 6;
  const isCompleted = index < 4 || (options?.asComplete && index >= 4);

  const content = (
    <>
      <div
        className={[
          'flex h-7 w-7 items-center justify-center rounded-full border text-xs font-semibold',
          isCompleted
            ? 'border-emerald-400 bg-emerald-50 text-emerald-700'
            : isActive
            ? 'border-sky-500 bg-sky-50 text-sky-700'
            : 'border-slate-300 bg-white text-slate-500',
        ].join(' ')}
      >
        {isCompleted ? '✓' : current}
      </div>
      <span
        className={`text-xs sm:text-sm ${
          isCompleted || isActive ? 'text-slate-900' : 'text-slate-500'
        }`}
      >
        {label}
      </span>
    </>
  );

  if (options?.onClick) {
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

function getBestModelIdForSegment(segment: SegmentResults): string {
  const sorted = [...segment.models].sort(
    (a, b) => b.evaluationMetrics.adjustedRSquared - a.evaluationMetrics.adjustedRSquared,
  );
  return sorted[0]?.modelId ?? segment.models[0]?.modelId ?? '';
}

export default function ModelResultsPage() {
  const router = useRouter();
  const [authChecked, setAuthChecked] = useState(false);
  const [user, setUser] = useState<string | null>(null);
  const [resultsData, setResultsData] = useState<SegmentResults[]>(MOCK_RESULTS);
  const [selectedSegmentId, setSelectedSegmentId] = useState<string | null>(null);
  const [selectedModelBySegment, setSelectedModelBySegment] = useState<
    Record<string, string>
  >({});
  const [viewMode, setViewMode] = useState<'results' | 'impact'>('results');
  const [showImpactCurve, setShowImpactCurve] = useState(false);
  const [isCalculatingImpact, setIsCalculatingImpact] = useState(false);
  const [showGuardrails, setShowGuardrails] = useState(false);
  const searchParams = useSearchParams();
  const [hasReachedImpact, setHasReachedImpact] = useState(false);
  const [hasReachedDashboard, setHasReachedDashboard] = useState(false);

  const [salesUnitPrice, setSalesUnitPrice] = useState<number>(0);
  const [channelCostPerUnit, setChannelCostPerUnit] = useState<
    Record<string, number>
  >({});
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
    if (typeof window === 'undefined') return;
    const auth = sessionStorage.getItem(AUTH_STORAGE_KEY);
    if (!auth) {
      router.replace('/login');
      return;
    }
    try {
      const parsed = JSON.parse(auth);
      setUser(parsed.username);
    } catch {
      setUser(null);
    }
    setHasReachedImpact(sessionStorage.getItem(STORAGE_KEY_IMPACT) === 'true');
    setHasReachedDashboard(sessionStorage.getItem(STORAGE_KEY_DASHBOARD) === 'true');
    const storedResults = sessionStorage.getItem(STORAGE_KEY_RESULTS_JSON);
    if (storedResults) {
      try {
        const parsed = JSON.parse(storedResults) as SegmentResults[];
        if (Array.isArray(parsed) && parsed.length > 0) {
          setResultsData(parsed);
        }
      } catch {
        // Ignore invalid cached results and fall back to mock data.
      }
    }
    const searchExperimentId = searchParams.get('experimentId');
    if (searchExperimentId) {
      sessionStorage.setItem(BRAND_CONTEXT_LOCK_KEY, searchExperimentId);
    }
    sessionStorage.setItem(STORAGE_KEY_RESULTS, 'true');
    setAuthChecked(true);
  }, [router, searchParams]);

  useEffect(() => {
    if (!resultsData.length) {
      setSelectedSegmentId(null);
      setSelectedModelBySegment({});
      return;
    }
    setSelectedSegmentId((prev) =>
      prev && resultsData.some((s) => s.segmentId === prev)
        ? prev
        : resultsData[0].segmentId,
    );
    setSelectedModelBySegment((prev) => {
      const next: Record<string, string> = {};
      resultsData.forEach((seg) => {
        const existing = prev[seg.segmentId];
        const existingIsValid = !!existing && seg.models.some((m) => m.modelId === existing);
        next[seg.segmentId] = existingIsValid ? existing : getBestModelIdForSegment(seg);
      });
      return next;
    });
  }, [resultsData]);

  useEffect(() => {
    if (hasReachedImpact) sessionStorage.setItem(STORAGE_KEY_IMPACT, 'true');
  }, [hasReachedImpact]);
  useEffect(() => {
    if (hasReachedDashboard) sessionStorage.setItem(STORAGE_KEY_DASHBOARD, 'true');
  }, [hasReachedDashboard]);

  useEffect(() => {
    if (searchParams.get('view') === 'impact') {
      setViewMode('impact');
      setHasReachedImpact(true);
    }
  }, [searchParams]);

  // Auto-save model setup every 10s while on results page (same as model-setup) so any user can continue from model-setup later
  const API = process.env.NEXT_PUBLIC_API_URL;
  useEffect(() => {
    if (!authChecked || !API) return;
    const intervalId = setInterval(() => {
      const raw = sessionStorage.getItem('mmmPayload');
      if (!raw) return;
      try {
        const payload = JSON.parse(raw) as {
          model_id?: string;
          idColumn?: string;
          monthColumn?: string;
          id_column?: string;
          month_column?: string;
        };
        if (!payload.model_id) return;
        const idColumn = sessionStorage.getItem(STORAGE_KEY_ID_COLUMN);
        const monthColumn = sessionStorage.getItem(STORAGE_KEY_MONTH_COLUMN);
        if (idColumn && !payload.idColumn && !payload.id_column) {
          payload.idColumn = idColumn;
        }
        if (monthColumn && !payload.monthColumn && !payload.month_column) {
          payload.monthColumn = monthColumn;
        }
        axios.post(`${API}/updatemodelsetup`, payload).catch((err) => {
          console.error('Model setup auto-save from results page failed:', err);
        });
      } catch {
        // ignore
      }
    }, 10_000);
    return () => clearInterval(intervalId);
  }, [authChecked, API]);

  const handleProceedToImpact = () => {
    if (isCalculatingImpact) return;
    setIsCalculatingImpact(true);
    setTimeout(() => {
      setIsCalculatingImpact(false);
      setViewMode('impact');
      setHasReachedImpact(true);
    }, 1800);
  };

  const activeSegment =
    resultsData.find((s) => s.segmentId === selectedSegmentId) ?? resultsData[0];
  const activeImpact = selectedSegmentId
    ? getImpactForSegment(
        selectedSegmentId,
        selectedModelBySegment[selectedSegmentId] ?? '',
      )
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
    (a, b) => b.evaluationMetrics.adjustedRSquared - a.evaluationMetrics.adjustedRSquared,
  );

  const setSelectedModelForSegment = (segmentId: string, modelId: string) => {
    setSelectedModelBySegment((prev) => ({ ...prev, [segmentId]: modelId }));
  };

  const handleProceedToDashboard = () => {
    sessionStorage.setItem(
      STORAGE_KEY_SEGMENTS,
      JSON.stringify(
        resultsData.map((s) => ({
          segmentId: s.segmentId,
          segmentName: s.segmentName,
          segmentValue: s.segmentValue,
        })),
      ),
    );
    setHasReachedDashboard(true);
    sessionStorage.setItem(STORAGE_KEY_DASHBOARD, 'true');
    router.push('/dashboard');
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
      <Header currentPage="Model Results" />

      <div className="flex min-h-[calc(100vh-4rem)]">
        {/* Sidebar */}
        <aside className="hidden md:flex w-60 flex-col border-r border-slate-200 bg-white">
          <nav className="flex-1 px-3 py-4 text-sm">
            {/* <SidebarItem label="New Experiment" href="/model-setup"  active={true} /> */}
            <SidebarItem label="Models" href="/experiments"  active={false} />
            <SidebarItem label="Settings" href="/settings" />
          </nav>
        </aside>

        {/* Main content */}
        <section className="flex-1 bg-slate-50">
          {/* Title */}
          <div className="px-4 pb-4 pt-5 lg:px-8 border-b border-slate-200 bg-white">
            <div className="flex items-start justify-between gap-4">
              <div>
                <h1 className="text-lg font-semibold text-slate-900">
                  {viewMode === 'results' ? 'Model results' : 'Impact'}
                </h1>
                <p className="mt-1 text-xs sm:text-sm text-slate-500">
                  {viewMode === 'results'
                    ? 'Review coefficients and select a model per segment (★). Then proceed to impact calculation.'
                    : 'Impact by channel, base, and carryover for each segment—based on selected model.'}
                </p>
              </div>
              {viewMode === 'results' ? (
                <button
                  onClick={handleProceedToImpact}
                  disabled={isCalculatingImpact}
                  className="hidden md:inline-flex items-center rounded-full bg-sky-700 px-4 py-2 text-xs font-medium text-white shadow-sm hover:bg-sky-600 disabled:cursor-not-allowed disabled:bg-slate-300"
                >
                  Proceed to impact calculation →
                </button>
              ) : (
                <div className="hidden md:flex items-center gap-2">
                  <button
                    onClick={() => setViewMode('results')}
                    className="rounded-full border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                  >
                    ← Back to results
                  </button>
                  <button
                    onClick={handleProceedToDashboard}
                    className="rounded-full bg-emerald-600 px-4 py-2 text-xs font-medium text-white shadow-sm hover:bg-emerald-500"
                  >
                    Proceed to dashboard →
                  </button>
                </div>
              )}
            </div>
          </div>

          {/* Stepper + environment */}
          <div className="px-4 pt-4 pb-2 lg:px-8 border-b border-slate-200 bg-slate-50">
            <div className="flex items-center justify-between gap-4">
              <div className="flex flex-1 items-center justify-between gap-4">
                <div className="flex items-center gap-0 overflow-x-auto overflow-y-hidden pb-1">
                  {renderStepBadge(1, 'Brand & context', 1, {
                    asComplete: true,
                  })}
                  <div className="h-px w-4 shrink-0 sm:w-8 bg-emerald-300" aria-hidden />

                  {renderStepBadge(2, 'Variables & lags', 2, {
                    onClick: () => router.push('/model-setup')
                  })}
                  <div className="h-px w-4 shrink-0 sm:w-8 bg-emerald-300" aria-hidden />
                  
                  {renderStepBadge(3, 'Model options', 3, {
                    onClick: () => router.push('/model-setup')
                  })}
                  <div className="h-px w-4 shrink-0 sm:w-8 bg-emerald-300" aria-hidden />
                  
                  {renderStepBadge(4, 'Review & run', 4, {
                    onClick: () => router.push('/model-setup')
                  })}
                  <div className="h-px w-4 shrink-0 sm:w-8 bg-emerald-300" aria-hidden />
                  
                  {renderStepBadge(5, 'Results', 5, {
                    asComplete: viewMode === 'impact',
                    onClick: () => setViewMode('results')
                  })}
                  
                  <div
                    className={`h-px w-4 shrink-0 sm:w-8 ${
                      hasReachedImpact || viewMode === 'impact'
                        ? 'bg-emerald-300'
                        : 'bg-slate-300'
                    }`}
                    aria-hidden
                  />
                  
                  {renderStepBadge(6, 'Impact', 6, {
                    asComplete: viewMode === 'impact',
                    onClick: () => {
                      if (hasReachedImpact) {
                        setViewMode('impact');
                      } else if (!isCalculatingImpact) {
                        handleProceedToImpact();
                      }
                    },
                  })}

                  <div
                    className={`h-px w-4 shrink-0 sm:w-8 ${
                      hasReachedDashboard ? 'bg-emerald-300' : 'bg-slate-300'
                    }`}
                    aria-hidden
                  />
                  {renderStepBadge(7, 'Dashboard', 7, {
                    asComplete: hasReachedDashboard,
                    onClick: () => {
                      if (hasReachedDashboard) router.push('/dashboard');
                    },
                  })}
                </div>

                <p className="hidden text-xs text-slate-500 sm:block shrink-0">
                  Step {viewMode === 'results' ? 5 : 6} of 7
                </p>
              </div>
              {/* <div className="hidden sm:flex items-center gap-3">
                <div className="text-right">
                  <p className="text-[11px] text-slate-400">Environment</p>
                  <p className="text-xs font-medium text-slate-700">
                    Prod <span className="text-emerald-500">●</span>
                  </p>
                  <p className="text-[11px] text-slate-400">Last run: not yet executed</p>
                </div>
                <button
                  type="button"
                  onClick={() => setShowGuardrails(true)}
                  className="inline-flex items-center gap-1 rounded-full border border-slate-300 bg-white px-3 py-1.5 text-[11px] font-medium text-slate-700 shadow-sm hover:bg-slate-50"
                >
                  <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
                  View guardrails
                </button>
              </div> */}
            </div>
          </div>

          {/* Body */}
          <div className="px-4 py-6 lg:px-8">
            <div className="mx-auto max-w-6xl">
              <div className="rounded-2xl border border-slate-200 bg-white shadow-sm">
                <div className="p-6 sm:p-8 space-y-6">
                  {/* Summary stats */}
                  <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
                    <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
                      <p className="text-[11px] uppercase tracking-wide text-slate-500">
                        Total segments
                      </p>
                      <p className="mt-1 text-2xl font-semibold text-slate-900">
                        {resultsData.length}
                      </p>
                    </div>
                    <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
                      <p className="text-[11px] uppercase tracking-wide text-slate-500">
                        Models per segment
                      </p>
                      <p className="mt-1 text-2xl font-semibold text-slate-900">
                        {resultsData[0]?.models.length || 0}
                      </p>
                    </div>
                    <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
                      <p className="text-[11px] uppercase tracking-wide text-slate-500">
                        Total models
                      </p>
                      <p className="mt-1 text-2xl font-semibold text-slate-900">
                        {resultsData.reduce((sum, seg) => sum + seg.models.length, 0)}
                      </p>
                    </div>
                    <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
                      <p className="text-[11px] uppercase tracking-wide text-slate-500">
                        Avg R²
                      </p>
                      <p className="mt-1 text-2xl font-semibold text-slate-900">
                        {(
                          resultsData.reduce(
                            (sum, seg) =>
                              sum +
                              seg.models.reduce(
                                (s, m) => s + m.evaluationMetrics.rSquared,
                                0,
                              ) /
                                seg.models.length,
                            0,
                          ) / (resultsData.length || 1)
                        ).toFixed(3)}
                      </p>
                    </div>
                  </div>

                  {/* Segment pills */}
                  <div className="space-y-2">
                    <p className="text-xs font-medium text-slate-500">Segment</p>
                    <div className="flex flex-wrap gap-2">
                      {resultsData.map((segment) => (
                        <button
                          key={segment.segmentId}
                          type="button"
                          onClick={() => setSelectedSegmentId(segment.segmentId)}
                          className={[
                            'rounded-full border px-4 py-1.5 text-xs font-medium transition',
                            selectedSegmentId === segment.segmentId
                              ? 'border-sky-500 bg-sky-50 text-sky-700'
                              : 'border-slate-200 bg-slate-50 text-slate-600 hover:border-slate-300 hover:text-slate-900',
                          ].join(' ')}
                        >
                          {segment.segmentValue}
                        </button>
                      ))}
                    </div>
                  </div>

                  {/* Results view */}
                  {viewMode === 'results' && (
                    <div className="space-y-4">
                      <div className="flex flex-wrap items-baseline justify-between gap-2">
                        <h2 className="text-sm font-semibold text-slate-900">
                          {activeSegment.segmentName}: {activeSegment.segmentValue}
                        </h2>
                        <p className="text-[11px] text-slate-500">
                          {activeSegment.models.length} model
                          {activeSegment.models.length === 1 ? '' : 's'} · sorted by Adj. R²
                          · ★ = selected for downstream
                        </p>
                      </div>

                      <div className="grid gap-4 md:grid-cols-2">
                        {modelsSortedByAdjR2.map((model, modelIndex) => {
                          const isSelected =
                            selectedModelBySegment[activeSegment.segmentId] ===
                            model.modelId;

                          return (
                            <div
                              key={model.modelId}
                              className={[
                                'rounded-xl border bg-white',
                                isSelected
                                  ? 'border-amber-400 shadow-md shadow-amber-100'
                                  : 'border-slate-200',
                              ].join(' ')}
                            >
                              <div className="border-b border-slate-200 px-4 py-3">
                                <div className="flex items-center justify-between gap-3">
                                  <h3 className="text-sm font-semibold text-slate-900">
                                    {modelIndex + 1}
                                  </h3>
                                  <button
                                    type="button"
                                    onClick={() =>
                                      setSelectedModelForSegment(
                                        activeSegment.segmentId,
                                        model.modelId,
                                      )
                                    }
                                    className="text-lg leading-none text-slate-400 hover:text-amber-500 focus:outline-none"
                                    title={
                                      isSelected
                                        ? 'Selected for downstream'
                                        : 'Select for downstream'
                                    }
                                    aria-label={
                                      isSelected
                                        ? 'Selected for downstream'
                                        : 'Select for downstream'
                                    }
                                  >
                                    {isSelected ? '★' : '☆'}
                                  </button>
                                </div>
                                {isSelected && (
                                  <p className="mt-1 text-[10px] text-amber-700">
                                    Selected for downstream
                                  </p>
                                )}
                              </div>

                              <div className="p-4 space-y-4">
                                {/* Evaluation metrics */}
                                <div>
                                  <h4 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">
                                    Model evaluation
                                  </h4>
                                  <div className="grid grid-cols-2 gap-2 text-xs">
                                    <div className="flex justify-between">
                                      <span className="text-slate-500">R²</span>
                                      <span className="font-semibold text-slate-900">
                                        {model.evaluationMetrics.rSquared.toFixed(3)}
                                      </span>
                                    </div>
                                    <div className="flex justify-between">
                                      <span className="text-slate-500">Adj. R²</span>
                                      <span className="font-semibold text-slate-900">
                                        {model.evaluationMetrics.adjustedRSquared.toFixed(
                                          3,
                                        )}
                                      </span>
                                    </div>
                                    <div className="flex justify-between">
                                      <span className="text-slate-500">MAPE</span>
                                      <span className="font-semibold text-slate-900">
                                        {model.evaluationMetrics.mape.toFixed(1)}%
                                      </span>
                                    </div>
                                    <div className="flex justify-between">
                                      <span className="text-slate-500">RMSE</span>
                                      <span className="font-semibold text-slate-900">
                                        {model.evaluationMetrics.rmse.toFixed(1)}
                                      </span>
                                    </div>
                                    <div className="flex justify-between">
                                      <span className="text-slate-500">MAE</span>
                                      <span className="font-semibold text-slate-900">
                                        {model.evaluationMetrics.mae.toFixed(1)}
                                      </span>
                                    </div>
                                    <div className="flex justify-between">
                                      <span className="text-slate-500">AIC</span>
                                      <span className="font-semibold text-slate-900">
                                        {model.evaluationMetrics.aic.toFixed(1)}
                                      </span>
                                    </div>
                                    <div className="flex justify-between">
                                      <span className="text-slate-500">BIC</span>
                                      <span className="font-semibold text-slate-900">
                                        {model.evaluationMetrics.bic.toFixed(1)}
                                      </span>
                                    </div>
                                  </div>
                                </div>

                                {/* Coefficients */}
                                <div>
                                  <h4 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">
                                    Coefficients
                                  </h4>
                                  <div className="overflow-x-auto">
                                    <table className="w-full text-xs">
                                      <thead>
                                        <tr className="border-b border-slate-200">
                                          <th className="px-2 py-1.5 text-left text-slate-500">
                                            Variable
                                          </th>
                                          <th className="px-2 py-1.5 text-right text-slate-500">
                                            Coef.
                                          </th>
                                          <th className="px-2 py-1.5 text-right text-slate-500">
                                            Std Err
                                          </th>
                                          <th className="px-2 py-1.5 text-right text-slate-500">
                                            t-stat
                                          </th>
                                          <th className="px-2 py-1.5 text-right text-slate-500">
                                            p-value
                                          </th>
                                        </tr>
                                      </thead>
                                      <tbody>
                                        {/* Intercept */}
                                        <tr className="border-b border-slate-100">
                                          <td className="px-2 py-1.5 font-medium text-slate-900">
                                            Intercept
                                          </td>
                                          <td className="px-2 py-1.5 text-right tabular-nums text-slate-900">
                                            {model.intercept.coefficient.toFixed(2)}
                                          </td>
                                          <td className="px-2 py-1.5 text-right tabular-nums text-slate-500">
                                            {model.intercept.stdError.toFixed(2)}
                                          </td>
                                          <td className="px-2 py-1.5 text-right tabular-nums text-slate-500">
                                            {(
                                              model.intercept.coefficient /
                                              model.intercept.stdError
                                            ).toFixed(2)}
                                          </td>
                                          <td
                                            className={`px-2 py-1.5 text-right tabular-nums ${getSignificanceColor(
                                              model.intercept.pValue,
                                            )}`}
                                          >
                                            {formatPValue(model.intercept.pValue)}
                                            {getSignificanceBadge(model.intercept.pValue)}
                                          </td>
                                        </tr>

                                        {/* Channel coefficients */}
                                        {[
                                          ...model.coefficients.filter(
                                            (coef) =>
                                              !coef.variable
                                                .toLowerCase()
                                                .includes('lag'),
                                          ),
                                          ...model.coefficients.filter((coef) =>
                                            coef.variable
                                              .toLowerCase()
                                              .includes('lag'),
                                          ),
                                        ].map((coef) => (
                                          <tr
                                            key={coef.variable}
                                            className="border-b border-slate-100"
                                          >
                                            <td className="px-2 py-1.5 text-slate-900">
                                              {coef.variable}
                                            </td>
                                            <td className="px-2 py-1.5 text-right tabular-nums text-slate-900">
                                              {coef.coefficient.toFixed(3)}
                                            </td>
                                            <td className="px-2 py-1.5 text-right tabular-nums text-slate-500">
                                              {coef.stdError.toFixed(3)}
                                            </td>
                                            <td className="px-2 py-1.5 text-right tabular-nums text-slate-500">
                                              {coef.tStat === null
                                                ? '-'
                                                : coef.tStat.toFixed(2)}
                                            </td>
                                            <td
                                              className={`px-2 py-1.5 text-right tabular-nums ${getSignificanceColor(
                                                coef.pValue,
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

                  {/* Impact view */}
                  {viewMode === 'impact' && activeImpact && (
                    <div className="space-y-6">
                      <div className="flex flex-wrap items-center justify-between gap-3">
                        <div>
                          <h2 className="text-sm font-semibold text-slate-900">
                            Impact: {activeSegment.segmentName} {activeImpact.segmentValue}
                          </h2>
                          <p className="mt-1 text-[11px] text-slate-500">
                            Based on selected model (★) for this segment. Used for downstream.
                          </p>
                        </div>
                        <button
                          type="button"
                          onClick={() => setShowImpactCurve((v) => !v)}
                          className="rounded-full border border-slate-300 bg-white px-3 py-1.5 text-[11px] font-medium text-slate-700 hover:bg-slate-50"
                        >
                          {showImpactCurve ? 'Hide' : 'Show'} actual vs predicted curve
                        </button>
                      </div>

                      <div className="grid gap-4 md:grid-cols-2">
                        <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
                          <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                            Impact from base
                          </h3>
                          <p className="mt-2 text-2xl font-semibold text-slate-900">
                            {activeImpact.impactFromBase.pct}%
                          </p>
                          <p className="mt-0.5 text-sm tabular-nums text-slate-700">
                            {activeImpact.impactFromBase.abs.toLocaleString()} (abs)
                          </p>
                          <p className="mt-1 text-[11px] text-slate-500">
                            Base contribution to outcome
                          </p>
                        </div>
                        <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
                          <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                            Impact from carryover
                          </h3>
                          <p className="mt-2 text-2xl font-semibold text-slate-900">
                            {activeImpact.impactFromCarryover.pct}%
                          </p>
                          <p className="mt-0.5 text-sm tabular-nums text-slate-700">
                            {activeImpact.impactFromCarryover.abs.toLocaleString()} (abs)
                          </p>
                          <p className="mt-1 text-[11px] text-slate-500">
                            Carryover / lag effect
                          </p>
                        </div>
                      </div>

                      <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
                        <h3 className="mb-3 text-xs font-semibold uppercase tracking-wide text-slate-500">
                          Impact by channel
                        </h3>
                        <div className="overflow-x-auto">
                          <table className="w-full text-sm">
                            <thead>
                              <tr className="border-b border-slate-200 text-left text-[11px] text-slate-500">
                                <th className="py-2 pr-4 font-medium">Channel</th>
                                <th className="py-2 pr-4 font-medium text-right">
                                  Impact %
                                </th>
                                <th className="py-2 pr-4 font-medium text-right">
                                  Impact (abs)
                                </th>
                                <th className="py-2 pr-4 font-medium text-right">ROI</th>
                                <th className="py-2 font-medium text-right">MROI</th>
                              </tr>
                            </thead>
                            <tbody>
                              {(impactChannels.length > 0
                                ? impactChannels
                                : Object.keys(activeImpact.channelImpacts)
                              ).map((channel) => {
                                const impact =
                                  activeImpact.channelImpacts[channel] ?? {
                                    pct: 0,
                                    abs: 0,
                                  };
                                const { pct, abs } = impact;
                                const { roiPct, mroi } = getRandomRoiMroi(channel);
                                return (
                                  <tr
                                    key={channel}
                                    className="border-b border-slate-100 last:border-b-0"
                                  >
                                    <td className="py-2 pr-4 text-slate-900">{channel}</td>
                                    <td className="py-2 pr-4 text-right tabular-nums text-slate-900">
                                      {pct}%
                                    </td>
                                    <td className="py-2 pr-4 text-right tabular-nums text-slate-700">
                                      {abs.toLocaleString()}
                                    </td>
                                    <td className="py-2 pr-4 text-right tabular-nums text-slate-900">
                                      {roiPct.toFixed(1)}%
                                    </td>
                                    <td className="py-2 text-right tabular-nums text-slate-900">
                                      {mroi.toFixed(2)}x
                                    </td>
                                  </tr>
                                );
                              })}
                            </tbody>
                          </table>
                        </div>
                        <p className="mt-2 text-[11px] text-slate-500">
                          Channels from step 1 (Variables & lags). Impact % and Impact (abs)
                          from model; ROI and MROI illustrative.
                        </p>
                      </div>

                      {showImpactCurve && (
                        <ActualVsPredictedCurve segmentId={activeSegment.segmentId} />
                      )}
                    </div>
                  )}
                </div>
              </div>
            </div>
          </div>

          {/* Mobile footer actions */}
          <div className="px-4 pb-4 pt-2 lg:px-8 border-t border-slate-200 bg-slate-50 md:hidden">
            <div className="flex items-center justify-between gap-2">
              <p className="text-[11px] text-slate-500">
                Step {viewMode === 'results' ? 5 : 6} of 7
              </p>
              <div className="flex items-center gap-2">
                {viewMode === 'impact' && (
                  <button
                    onClick={() => setViewMode('results')}
                    className="rounded-full border border-slate-300 bg-white px-3 py-1.5 text-[11px] font-medium text-slate-700"
                  >
                    Back to results
                  </button>
                )}
                {viewMode === 'results' ? (
                  <button
                    onClick={handleProceedToImpact}
                    disabled={isCalculatingImpact}
                    className="rounded-full bg-sky-700 px-4 py-1.5 text-[11px] font-medium text-white disabled:cursor-not-allowed disabled:bg-slate-300"
                  >
                    Proceed to impact
                  </button>
                ) : (
                  <button
                    onClick={handleProceedToDashboard}
                    className="rounded-full bg-emerald-600 px-4 py-1.5 text-[11px] font-medium text-white"
                  >
                    Go to dashboard
                  </button>
                )}
              </div>
            </div>
          </div>
        </section>
      </div>

      {/* Impact calculation loader */}
      {isCalculatingImpact && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 backdrop-blur-sm">
          <div className="w-full max-w-sm rounded-2xl border border-slate-200 bg-white p-6 shadow-2xl">
            <div className="flex flex-col items-center gap-4 text-center">
              <span className="inline-flex h-10 w-10 animate-spin items-center justify-center rounded-full border-2 border-sky-500 border-t-transparent" />
              <div>
                <p className="text-sm font-semibold text-slate-900">
                  Calculating impact
                </p>
                <p className="mt-1 text-xs text-slate-500">
                  Using selected models per segment…
                </p>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Guardrails side panel */}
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
    </main>
  );
}

/* Small sidebar item helper, matching dashboard/model-setup style */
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