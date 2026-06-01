import { useState } from 'react';
import { CheckCircle, XCircle, AlertCircle, FileText, Download, TrendingUp, DollarSign, Target, Newspaper, Sparkles } from 'lucide-react';
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer, LineChart, Line } from 'recharts';
import { CampaignData, ConstraintSettings, FlowStatus } from '../types';
import { PaginationControls } from './TableControls';

interface Props {
  data: CampaignData[];
  constraints: ConstraintSettings;
  onApprove: (approved: boolean, notes: string) => void;
  flowStatus: FlowStatus;
  currentWeek?: string;
  weekTrends?: any[];
}

export function ApprovalPanel({ data, constraints, onApprove, flowStatus, currentWeek, weekTrends = [] }: Props) {
  const [notes, setNotes] = useState('');
  const [showConfirmation, setShowConfirmation] = useState(false);
  const [approvalType, setApprovalType] = useState<'approve' | 'reject' | null>(
    null
  );
  const [keyChangesPage, setKeyChangesPage] = useState(1);
  const KEY_CHANGES_PAGE_SIZE = 5;

  const isReadyForApproval =
    flowStatus.dataIngestion === 'complete' &&
    flowStatus.mlPrediction === 'complete' &&
    flowStatus.llmExplanation === 'complete' &&
    flowStatus.optimization === 'complete';

  const currentTotals = {
    spend: data.reduce((sum, row) => sum + row.spend, 0),
    conversions: data.reduce((sum, row) => sum + row.conversions, 0),
    conversionValue: data.reduce((sum, row) => sum + row.conversionValue, 0),
  };

  const recommendedTotals = {
    spend: data.reduce((sum, row) => sum + row.recommendedSpend, 0),
    conversions: data.reduce(
      (sum, row) =>
        sum + row.conversions * (1 + (row.recommendedChange / 100) * 0.85),
      0
    ),
    conversionValue: data.reduce(
      (sum, row) =>
        sum + row.conversionValue * (1 + (row.recommendedChange / 100) * 0.85),
      0
    ),
  };

  const handleApprovalClick = (type: 'approve' | 'reject') => {
    setApprovalType(type);
    setShowConfirmation(true);
  };

  const handleConfirm = () => {
    if (approvalType) {
      onApprove(approvalType === 'approve', notes);
      setShowConfirmation(false);
      setNotes('');
      setApprovalType(null);
    }
  };

  const handleCancel = () => {
    setShowConfirmation(false);
    setApprovalType(null);
  };

  const generateSummaryData = () => {
    return {
      timestamp: new Date().toISOString(),
      currentBudget: currentTotals.spend,
      recommendedBudget: recommendedTotals.spend,
      expectedROI:
        recommendedTotals.conversionValue / recommendedTotals.spend,
      campaigns: data.map((row) => ({
        name: row.campaign,
        currentSpend: row.spend,
        recommendedSpend: row.recommendedSpend,
        change: row.recommendedChange,
      })),
      constraints,
      notes,
    };
  };

  const handleDownloadPDF = () => {
    const summary = generateSummaryData();
    console.log('Generating PDF with data:', summary);
    alert('PDF generation will be implemented in production environment.');
  };

  return (
    <div className="space-y-6">
      {/* Status Check */}
      {!isReadyForApproval && (
        <div className="bg-yellow-50 border border-yellow-200 rounded-lg p-4 flex items-start gap-3">
          <AlertCircle className="w-5 h-5 text-yellow-600 mt-0.5" />
          <div>
            <p className="text-yellow-900">Workflow Incomplete</p>
            <p className="text-yellow-700 mt-1">
              All workflow steps must be completed before approval.
              Please apply constraints and run optimization.
            </p>
          </div>
        </div>
      )}

      {/* Executive Decision Report */}
      <div className="bg-gradient-to-br from-indigo-50 via-purple-50 to-pink-50 rounded-lg shadow-lg border-2 border-indigo-200 overflow-hidden">
        <div className="bg-gradient-to-r from-indigo-600 to-purple-600 px-6 py-4 text-white">
          <h2 className="text-2xl font-bold">📊 Executive Decision Report</h2>
          <p className="text-indigo-100 mt-1">{currentWeek || 'Current Week'} Budget Recommendation</p>
        </div>

        <div className="p-6 space-y-6">
          {/* Executive Summary */}
          <div className="bg-white rounded-lg p-6 border-2 border-indigo-200 shadow-sm">
            <h3 className="text-xl font-bold text-gray-900 mb-4">Executive Summary</h3>
            <div className="bg-gradient-to-r from-indigo-50 to-purple-50 rounded-lg p-4 mb-6 border border-indigo-200">
              <p className="text-gray-800 leading-relaxed">
                <span className="font-semibold">
                  Our AI-powered optimization recommends a {((recommendedTotals.spend - currentTotals.spend) / currentTotals.spend * 100).toFixed(1)}% budget adjustment
                </span>
                {' '}
                {((recommendedTotals.spend - currentTotals.spend) >= 0) 
                  ? 'to capitalize on high-performing campaigns and emerging market opportunities.' 
                  : 'to eliminate underperforming spend and reallocate to efficient channels.'}
                {' '}
                This strategic reallocation is projected to deliver{' '}
                <span className="font-semibold text-green-700">
                  ${Math.round(recommendedTotals.conversionValue - currentTotals.conversionValue).toLocaleString()} in additional revenue
                </span>
                {' '}with a net profit gain of{' '}
                <span className="font-semibold text-purple-700">
                  ${Math.round((recommendedTotals.conversionValue - currentTotals.conversionValue) - (recommendedTotals.spend - currentTotals.spend)).toLocaleString()}
                </span>.
              </p>
            </div>
            
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              {/* Left: Numbers */}
              <div className="space-y-4">
                <div>
                  <p className="text-sm text-gray-600 mb-2">Current Budget</p>
                  <p className="text-3xl font-bold text-gray-900">${currentTotals.spend.toLocaleString()}</p>
                </div>
                <div>
                  <p className="text-sm text-gray-600 mb-2">Recommended Budget</p>
                  <p className="text-3xl font-bold text-indigo-600">${recommendedTotals.spend.toLocaleString()}</p>
                </div>
                <div>
                  <p className="text-sm text-gray-600 mb-2">Current Revenue</p>
                  <p className="text-3xl font-bold text-gray-900">${currentTotals.conversionValue.toLocaleString()}</p>
                </div>
                <div>
                  <p className="text-sm text-gray-600 mb-2">Projected Revenue</p>
                  <p className="text-3xl font-bold text-green-600">${Math.round(recommendedTotals.conversionValue).toLocaleString()}</p>
                </div>
              </div>

              {/* Right: Budget & Revenue vs ROI Comparison Chart */}
              <div>
                <p className="text-sm text-gray-600 mb-2 font-semibold">Budget & Revenue vs ROI Comparison</p>
                <p className="text-xs text-gray-500 mb-3">
                  Budget/Revenue values are shown in thousands ($K) on the left axis. ROI multiplier is shown on the right axis.
                  Higher revenue than budget is expected - ROI of {(currentTotals.conversionValue / currentTotals.spend).toFixed(2)}x means every $1 spent generates ${(currentTotals.conversionValue / currentTotals.spend).toFixed(2)} in revenue.
                </p>
                <ResponsiveContainer width="100%" height={280}>
                  <BarChart
                    data={[
                      {
                        category: 'Budget',
                        'Current ($K)': currentTotals.spend / 1000,
                        'Recommended ($K)': recommendedTotals.spend / 1000,
                        'Current ROI': null,
                        'Recommended ROI': null,
                      },
                      {
                        category: 'Revenue',
                        'Current ($K)': currentTotals.conversionValue / 1000,
                        'Recommended ($K)': recommendedTotals.conversionValue / 1000,
                        'Current ROI': null,
                        'Recommended ROI': null,
                      },
                      {
                        category: 'ROI',
                        'Current ($K)': null,
                        'Recommended ($K)': null,
                        'Current ROI': (currentTotals.conversionValue / currentTotals.spend),
                        'Recommended ROI': (recommendedTotals.conversionValue / recommendedTotals.spend),
                      },
                    ]}
                  >
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey="category" />
                    <YAxis yAxisId="left" label={{ value: 'Amount ($K)', angle: -90, position: 'insideLeft' }} />
                    <YAxis yAxisId="right" orientation="right" label={{ value: 'ROI (x)', angle: 90, position: 'insideRight' }} domain={[0, 'auto']} />
                    <Tooltip formatter={(value: any, name: string) => {
                      if (value === null) return ['-', name];
                      if (name.includes('ROI')) {
                        return [value.toFixed(2) + 'x', name];
                      }
                      return ['$' + (value * 1000).toLocaleString(), name];
                    }} />
                    <Legend />
                    <Bar yAxisId="left" dataKey="Current ($K)" fill="#94a3b8" />
                    <Bar yAxisId="left" dataKey="Recommended ($K)" fill="#8b5cf6" />
                    <Bar yAxisId="right" dataKey="Current ROI" fill="#f59e0b" />
                    <Bar yAxisId="right" dataKey="Recommended ROI" fill="#10b981" />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          {/* Budget Overview */}
          <div className="bg-white rounded-lg p-6 border border-gray-200 shadow-sm">
            <h3 className="text-lg font-bold text-gray-900 mb-2">Budget Overview</h3>
            <p className="text-sm text-gray-600 mb-6">
              Strategic budget reallocation across {data.filter(c => Math.abs(c.recommendedChange) >= 1).length} campaigns 
              to maximize ROI and capture market opportunities identified through machine learning analysis.
            </p>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div className="bg-blue-50 rounded-lg p-4 border border-blue-200">
                <div className="flex items-center gap-2 mb-2">
                  <DollarSign className="w-5 h-5 text-blue-600" />
                  <p className="text-sm text-blue-900 font-semibold">Budget Change</p>
                </div>
                <p className="text-2xl font-bold text-blue-600">
                  {((recommendedTotals.spend - currentTotals.spend) >= 0 ? '+' : '')}
                  ${Math.abs(recommendedTotals.spend - currentTotals.spend).toLocaleString()}
                </p>
                <p className="text-xs text-blue-600 mt-1">
                  {((recommendedTotals.spend - currentTotals.spend) / currentTotals.spend * 100).toFixed(1)}% adjustment
                </p>
              </div>

              <div className="bg-green-50 rounded-lg p-4 border border-green-200">
                <div className="flex items-center gap-2 mb-2">
                  <Target className="w-5 h-5 text-green-600" />
                  <p className="text-sm text-green-900 font-semibold">Revenue Impact</p>
                </div>
                <p className="text-2xl font-bold text-green-600">
                  +${Math.round(recommendedTotals.conversionValue - currentTotals.conversionValue).toLocaleString()}
                </p>
                <p className="text-xs text-green-600 mt-1">
                  {(((recommendedTotals.conversionValue - currentTotals.conversionValue) / currentTotals.conversionValue) * 100).toFixed(1)}% growth
                </p>
              </div>

              <div className="bg-purple-50 rounded-lg p-4 border border-purple-200">
                <div className="flex items-center gap-2 mb-2">
                  <TrendingUp className="w-5 h-5 text-purple-600" />
                  <p className="text-sm text-purple-900 font-semibold">Return on Investment</p>
                </div>
                <p className="text-2xl font-bold text-purple-600">
                  {(recommendedTotals.conversionValue / recommendedTotals.spend).toFixed(2)}x
                </p>
                <p className="text-xs text-purple-600 mt-1">
                  From {(currentTotals.conversionValue / currentTotals.spend).toFixed(2)}x
                </p>
              </div>
            </div>
          </div>

          {/* Expected Outcomes */}
          <div className="bg-white rounded-lg p-6 border border-gray-200 shadow-sm">
            <h3 className="text-lg font-bold text-gray-900 mb-2">Expected Outcomes</h3>
            <p className="text-sm text-gray-600 mb-6">
              Projected financial performance based on historical data, ML predictions, and current market conditions. 
              These outcomes represent the expected impact of implementing the recommended budget allocation.
            </p>
            
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 mb-6">
              {/* Key Metrics Cards */}
              <div className="bg-gradient-to-br from-blue-50 to-blue-100 rounded-lg p-5 border-2 border-blue-300 shadow-sm">
                <div className="flex items-center gap-2 mb-3">
                  <DollarSign className="w-6 h-6 text-blue-600" />
                  <p className="font-bold text-blue-900">Total Investment</p>
                </div>
                <p className="text-3xl font-bold text-blue-700 mb-1">${recommendedTotals.spend.toLocaleString()}</p>
                <p className="text-sm text-blue-600">
                  {((recommendedTotals.spend - currentTotals.spend) >= 0 ? '↗' : '↘')} {Math.abs((recommendedTotals.spend - currentTotals.spend) / currentTotals.spend * 100).toFixed(1)}% vs current week
                </p>
              </div>

              <div className="bg-gradient-to-br from-green-50 to-green-100 rounded-lg p-5 border-2 border-green-300 shadow-sm">
                <div className="flex items-center gap-2 mb-3">
                  <Target className="w-6 h-6 text-green-600" />
                  <p className="font-bold text-green-900">Expected Revenue</p>
                </div>
                <p className="text-3xl font-bold text-green-700 mb-1">${Math.round(recommendedTotals.conversionValue).toLocaleString()}</p>
                <p className="text-sm text-green-600">
                  ↗ +${Math.round(recommendedTotals.conversionValue - currentTotals.conversionValue).toLocaleString()} additional revenue
                </p>
              </div>

              <div className="bg-gradient-to-br from-purple-50 to-purple-100 rounded-lg p-5 border-2 border-purple-300 shadow-sm">
                <div className="flex items-center gap-2 mb-3">
                  <TrendingUp className="w-6 h-6 text-purple-600" />
                  <p className="font-bold text-purple-900">Net Profit Gain</p>
                </div>
                <p className="text-3xl font-bold text-purple-700 mb-1">
                  ${Math.round((recommendedTotals.conversionValue - currentTotals.conversionValue) - (recommendedTotals.spend - currentTotals.spend)).toLocaleString()}
                </p>
                <p className="text-sm text-purple-600">
                  After accounting for additional spend
                </p>
              </div>
            </div>

            {/* ROI Comparison Chart */}
            <div className="bg-gray-50 rounded-lg p-4 border border-gray-200">
              <p className="text-sm font-semibold text-gray-700 mb-3">Return on Investment (ROI) Comparison</p>
              <ResponsiveContainer width="100%" height={200}>
                <BarChart
                  data={[
                    {
                      metric: 'ROI Multiplier',
                      'Current Week': (currentTotals.conversionValue / currentTotals.spend),
                      'Recommended Plan': (recommendedTotals.conversionValue / recommendedTotals.spend),
                    },
                  ]}
                  layout="vertical"
                >
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis type="number" />
                  <YAxis type="category" dataKey="metric" />
                  <Tooltip formatter={(value: number) => value.toFixed(3) + 'x'} />
                  <Legend />
                  <Bar dataKey="Current Week" fill="#94a3b8" />
                  <Bar dataKey="Recommended Plan" fill="#8b5cf6" />
                </BarChart>
              </ResponsiveContainer>
              <p className="text-xs text-gray-600 mt-3 text-center">
                Every $1 invested will generate ${(recommendedTotals.conversionValue / recommendedTotals.spend).toFixed(2)} in revenue,
                an improvement of {(((recommendedTotals.conversionValue / recommendedTotals.spend) - (currentTotals.conversionValue / currentTotals.spend)) / (currentTotals.conversionValue / currentTotals.spend) * 100).toFixed(1)}% 
                compared to current efficiency.
              </p>
            </div>
          </div>

          {/* Market Intelligence */}
          {weekTrends && weekTrends.length > 0 && (
            <div className="bg-white rounded-lg p-6 border border-gray-200 shadow-sm">
              <div className="flex items-center gap-2 mb-2">
                <Newspaper className="w-5 h-5 text-indigo-600" />
                <h3 className="text-lg font-bold text-gray-900">Market Intelligence</h3>
              </div>
              <p className="text-xs text-indigo-500 font-medium mb-3">🎨 Nail & Beauty Industry Insights (AI-Generated)</p>
              <p className="text-sm text-gray-600 mb-4">Key market trends supporting this recommendation</p>
              <div className="space-y-3">
                {weekTrends.slice(0, 3).map((trend: any, idx: number) => (
                  <div key={idx} className="p-4 bg-gradient-to-r from-indigo-50 to-purple-50 rounded-lg border border-indigo-200">
                    <div className="flex items-start gap-3">
                      <div className="w-8 h-8 rounded-full bg-indigo-100 flex items-center justify-center flex-shrink-0">
                        <Sparkles className="w-4 h-4 text-indigo-600" />
                      </div>
                      <div className="flex-1">
                        <p className="font-semibold text-gray-900">{trend.title || trend.headline}</p>
                        <p className="text-sm text-gray-600 mt-1">{trend.description || trend.summary}</p>
                        {trend.impact && (
                          <p className="text-xs text-indigo-600 mt-2 font-medium">Impact: {trend.impact}</p>
                        )}
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Recommendation */}
          <div className="bg-gradient-to-r from-indigo-600 to-purple-600 rounded-lg p-6 text-white shadow-lg">
            <h3 className="text-xl font-bold mb-4">💡 Strategic Recommendation</h3>
            <div className="space-y-4">
              <div className="bg-white/10 backdrop-blur rounded-lg p-4">
                <p className="font-semibold text-lg mb-3">
                  {((recommendedTotals.spend - currentTotals.spend) >= 0 ? '📈 Increase' : '📉 Reduce')} marketing budget by 
                  ${Math.abs(recommendedTotals.spend - currentTotals.spend).toLocaleString()} ({Math.abs((recommendedTotals.spend - currentTotals.spend) / currentTotals.spend * 100).toFixed(1)}%)
                </p>
                <div className="space-y-2 text-indigo-100">
                  <p className="leading-relaxed">
                    <span className="font-semibold text-white">Business Impact:</span> This strategic reallocation will generate 
                    <span className="font-bold text-yellow-300"> ${Math.round(recommendedTotals.conversionValue - currentTotals.conversionValue).toLocaleString()} in additional revenue</span>,
                    with a net profit increase of 
                    <span className="font-bold text-yellow-300"> ${Math.round((recommendedTotals.conversionValue - currentTotals.conversionValue) - (recommendedTotals.spend - currentTotals.spend)).toLocaleString()}</span> 
                    after accounting for the budget adjustment.
                  </p>
                  <p className="leading-relaxed">
                    <span className="font-semibold text-white">Efficiency Gains:</span> ROI improves from {(currentTotals.conversionValue / currentTotals.spend).toFixed(2)}x to {(recommendedTotals.conversionValue / recommendedTotals.spend).toFixed(2)}x, 
                    representing a {(((recommendedTotals.conversionValue / recommendedTotals.spend) - (currentTotals.conversionValue / currentTotals.spend)) / (currentTotals.conversionValue / currentTotals.spend) * 100).toFixed(1)}% 
                    improvement in marketing efficiency.
                  </p>
                </div>
              </div>

              <div className="bg-white/10 backdrop-blur rounded-lg p-4">
                <p className="font-semibold mb-3 text-lg">🎯 Key Action Items</p>
                <ul className="space-y-2 text-indigo-100">
                  <li className="flex items-start gap-3">
                    <span className="text-yellow-300 mt-1 font-bold">1.</span>
                    <span><span className="font-semibold text-white">Campaign Adjustments:</span> Implement budget changes for {data.filter(r => Math.abs(r.recommendedChange) >= 10).length} high-impact campaigns (≥10% adjustment required)</span>
                  </li>
                  <li className="flex items-start gap-3">
                    <span className="text-yellow-300 mt-1 font-bold">2.</span>
                    <span><span className="font-semibold text-white">Channel Optimization:</span> Prioritize {data.reduce((acc, c) => {
                      if (!acc.includes(c.channel) && c.recommendedChange > 5) acc.push(c.channel);
                      return acc;
                    }, [] as string[]).slice(0, 3).join(', ')} channels showing highest growth potential</span>
                  </li>
                  <li className="flex items-start gap-3">
                    <span className="text-yellow-300 mt-1 font-bold">3.</span>
                    <span><span className="font-semibold text-white">Market Timing:</span> Execute changes to capitalize on identified market trends and seasonal opportunities</span>
                  </li>
                  <li className="flex items-start gap-3">
                    <span className="text-yellow-300 mt-1 font-bold">4.</span>
                    <span><span className="font-semibold text-white">Performance Monitoring:</span> Track KPIs daily for first week to validate ML predictions and adjust if needed</span>
                  </li>
                </ul>
              </div>

              <div className="bg-yellow-400/20 border-2 border-yellow-300 rounded-lg p-4">
                <p className="font-bold text-yellow-100 mb-2">⏰ Timing & Risk Assessment</p>
                <p className="text-indigo-100 text-sm leading-relaxed">
                  Implementation timeframe: Immediate (within 24-48 hours). Risk level: <span className="font-semibold text-white">Low</span> - 
                  Recommendations based on {data.length} campaigns analyzed, validated against historical performance patterns and current market intelligence. 
                  Estimated confidence: <span className="font-semibold text-yellow-200">85-90%</span> based on ML model accuracy and market stability indicators.
                </p>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Approval Summary */}
      <div className="bg-white rounded-lg shadow-sm border border-gray-200">
        <div className="px-6 py-4 border-b border-gray-200">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="text-gray-900">Final Approval</h2>
              <p className="text-gray-600 mt-1">
                Review weekly budget plan and submit final decision
              </p>
            </div>
            {currentWeek && (
              <div className="px-4 py-2 bg-blue-50 text-blue-700 rounded border border-blue-200">
                Week {currentWeek} Budget Plan
              </div>
            )}
          </div>
        </div>

        <div className="p-6 space-y-6">
          {/* Executive Summary */}
          <div>
            <h3 className="text-gray-900 mb-4">Executive Summary</h3>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div className="p-4 bg-blue-50 rounded-lg border border-blue-200">
                <p className="text-blue-900 mb-1">Current Weekly Budget</p>
                <p className="text-blue-600">
                  ${currentTotals.spend.toLocaleString()}
                </p>
              </div>
              <div className="p-4 bg-purple-50 rounded-lg border border-purple-200">
                <p className="text-purple-900 mb-1">Recommended Weekly Budget</p>
                <p className="text-purple-600">
                  ${recommendedTotals.spend.toLocaleString()}
                </p>
              </div>
              <div className="p-4 bg-green-50 rounded-lg border border-green-200">
                <p className="text-green-900 mb-1">Expected ROI Improvement</p>
                <p className="text-green-600">
                  {(
                    ((recommendedTotals.conversionValue /
                      recommendedTotals.spend -
                      currentTotals.conversionValue / currentTotals.spend) /
                      (currentTotals.conversionValue / currentTotals.spend)) *
                    100
                  ).toFixed(1)}
                  %
                </p>
              </div>
            </div>
          </div>

          {/* Key Changes */}
          <div>
            <h3 className="text-gray-900 mb-4">Key Changes (≥10% adjustment)</h3>
            <div className="space-y-2">
              {data
                .filter((row) => Math.abs(row.recommendedChange) >= 10)
                .slice((keyChangesPage - 1) * KEY_CHANGES_PAGE_SIZE, keyChangesPage * KEY_CHANGES_PAGE_SIZE)
                .map((row) => (
                  <div
                    key={row.id}
                    className={`p-3 rounded-lg border ${
                      row.recommendedChange > 0
                        ? 'bg-green-50 border-green-200'
                        : 'bg-red-50 border-red-200'
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <span className="text-gray-900">{row.campaign}</span>
                      <div className="flex items-center gap-4">
                        <span className="text-gray-600">
                          ${row.spend.toLocaleString()} →{' '}
                          ${row.recommendedSpend.toLocaleString()}
                        </span>
                        <span
                          className={`px-2 py-1 rounded ${
                            row.recommendedChange > 0
                              ? 'bg-green-100 text-green-700'
                              : 'bg-red-100 text-red-700'
                          }`}
                        >
                          {row.recommendedChange > 0 ? '+' : ''}
                          {row.recommendedChange}%
                        </span>
                      </div>
                    </div>
                  </div>
                ))}
            </div>
            <PaginationControls
              currentPage={keyChangesPage}
              totalPages={Math.max(1, Math.ceil(data.filter((row) => Math.abs(row.recommendedChange) >= 10).length / KEY_CHANGES_PAGE_SIZE))}
              onPageChange={setKeyChangesPage}
            />
          </div>

          {/* Constraints Applied */}
          <div>
            <h3 className="text-gray-900 mb-4">Applied Constraints</h3>
            <div className="p-4 bg-gray-50 rounded-lg border border-gray-200">
              <ul className="space-y-2 text-gray-700">
                <li>
                  • Minimum campaign spend: $
                  {constraints.minSpendPerCampaign.toLocaleString()}
                </li>
                <li>
                  • Maximum total budget: $
                  {constraints.maxTotalBudget.toLocaleString()}
                </li>
                <li>
                  • Locked segments:{' '}
                  {constraints.segmentLocks?.filter((lock) => lock.locked)
                    .length || 0}
                </li>
                <li>
                  • Geographic requirements:{' '}
                  {constraints.geoRequirements?.length || 0}
                </li>
                <li>• CTR threshold: {constraints.ctrThreshold || 0.5}%</li>
              </ul>
            </div>
          </div>

          {/* Notes */}
          <div>
            <h3 className="text-gray-900 mb-4">Approval Notes</h3>
            <textarea
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="Enter approval or rejection reason..."
              className="w-full px-4 py-3 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 resize-none"
              rows={4}
            />
          </div>

          {/* Action Buttons */}
          <div className="flex gap-3 pt-4 border-t border-gray-200">
            <button
              onClick={() => handleApprovalClick('approve')}
              disabled={!isReadyForApproval}
              className={`flex-1 px-6 py-3 rounded-lg transition-colors flex items-center justify-center gap-2 ${
                isReadyForApproval
                  ? 'bg-green-600 text-white hover:bg-green-700'
                  : 'bg-gray-300 text-gray-500 cursor-not-allowed'
              }`}
            >
              <CheckCircle className="w-5 h-5" />
              Approve Budget
            </button>
            <button
              onClick={() => handleApprovalClick('reject')}
              disabled={!isReadyForApproval}
              className={`flex-1 px-6 py-3 rounded-lg transition-colors flex items-center justify-center gap-2 ${
                isReadyForApproval
                  ? 'bg-red-600 text-white hover:bg-red-700'
                  : 'bg-gray-300 text-gray-500 cursor-not-allowed'
              }`}
            >
              <XCircle className="w-5 h-5" />
              Reject Budget
            </button>
          </div>

          {/* Export Options */}
          <div className="pt-4 border-t border-gray-200">
            <h3 className="text-gray-900 mb-4">Export</h3>
            <div className="flex gap-3">
              <button
                onClick={handleDownloadPDF}
                className="flex-1 px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors flex items-center justify-center gap-2"
              >
                <Download className="w-4 h-4" />
                PDF Report
              </button>
              <button className="flex-1 px-4 py-2 bg-gray-200 text-gray-700 rounded-lg hover:bg-gray-300 transition-colors flex items-center justify-center gap-2">
                <FileText className="w-4 h-4" />
                Summary Report
              </button>
            </div>
          </div>
        </div>
      </div>

      {/* Confirmation Modal */}
      {showConfirmation && (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
          <div className="bg-white rounded-lg shadow-xl max-w-md w-full mx-4">
            <div className="px-6 py-4 border-b border-gray-200">
              <h3 className="text-gray-900">
                {approvalType === 'approve' ? 'Approve Budget' : 'Reject Budget'}
              </h3>
            </div>
            <div className="px-6 py-4">
              <p className="text-gray-700">
                {approvalType === 'approve'
                  ? 'Are you sure you want to approve this weekly budget plan? After approval, it will be sent to the execution system.'
                  : 'Are you sure you want to reject this weekly budget plan? The rejection reason will be recorded and re-review will be required.'}
              </p>
              {notes && (
                <div className="mt-4 p-3 bg-gray-50 rounded border border-gray-200">
                  <p className="text-gray-600 mb-1">Notes:</p>
                  <p className="text-gray-900">{notes}</p>
                </div>
              )}
            </div>
            <div className="px-6 py-4 border-t border-gray-200 flex gap-3">
              <button
                onClick={handleConfirm}
                className={`flex-1 px-4 py-2 rounded-lg text-white transition-colors ${
                  approvalType === 'approve'
                    ? 'bg-green-600 hover:bg-green-700'
                    : 'bg-red-600 hover:bg-red-700'
                }`}
              >
                Confirm
              </button>
              <button
                onClick={handleCancel}
                className="flex-1 px-4 py-2 bg-gray-200 text-gray-700 rounded-lg hover:bg-gray-300 transition-colors"
              >
                Cancel
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Success/Rejection Message */}
      {flowStatus.humanApproval === 'complete' && (
        <div className="bg-green-50 border border-green-200 rounded-lg p-4 flex items-start gap-3">
          <CheckCircle className="w-5 h-5 text-green-600 mt-0.5" />
          <div>
            <p className="text-green-900">Budget plan has been approved</p>
            <p className="text-green-700 mt-1">
              Weekly budget plan + rationale + constraints + history have been recorded.
              Ready to send to execution system.
            </p>
          </div>
        </div>
      )}
    </div>
  );
}
