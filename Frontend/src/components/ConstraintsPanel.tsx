import { useEffect, useMemo, useState } from 'react';
import { Settings, Plus, X, AlertTriangle, MessageSquare, Sparkles } from 'lucide-react';
import { CampaignData, ConstraintSettings, ScenarioInsight } from '../types';

interface Props {
  constraints: ConstraintSettings;
  onOptimize: (constraints: ConstraintSettings) => void;
  data: CampaignData[];
  loading?: boolean;
  scenarioInsights?: ScenarioInsight[];
  onScenarioSubmit?: (text: string, category: ScenarioInsight['category']) => void;
  scenarioLoading?: boolean;
}

export function ConstraintsPanel({
  constraints,
  onOptimize,
  data,
  loading,
  scenarioInsights = [],
  onScenarioSubmit,
  scenarioLoading,
}: Props) {
  const [localConstraints, setLocalConstraints] = useState(constraints);
  const [newGeoRegion, setNewGeoRegion] = useState('');
  const [newGeoShare, setNewGeoShare] = useState(40);
  const [scenarioText, setScenarioText] = useState('');
  const [scenarioCategory, setScenarioCategory] = useState<ScenarioInsight['category']>('holiday');

  useEffect(() => {
    setLocalConstraints(constraints);
  }, [constraints]);

  const segments = [...new Set(data.map((row) => row.segment))];
  const channels = [...new Set(data.map((row) => row.channel))];
  const orderedInsights = useMemo(
    () => [...scenarioInsights].sort((a, b) => (a.createdAt < b.createdAt ? -1 : 1)),
    [scenarioInsights],
  );

  const handleAddGeoRequirement = () => {
    if (newGeoRegion) {
      setLocalConstraints({
        ...localConstraints,
        geoRequirements: [
          ...localConstraints.geoRequirements,
          { region: newGeoRegion, minShare: newGeoShare },
        ],
      });
      setNewGeoRegion('');
      setNewGeoShare(40);
    }
  };

  const handleRemoveGeoRequirement = (index: number) => {
    setLocalConstraints({
      ...localConstraints,
      geoRequirements: localConstraints.geoRequirements.filter(
        (_, i) => i !== index
      ),
    });
  };

  const handleToggleSegmentLock = (segment: string) => {
    const existing = localConstraints.segmentLocks.find(
      (lock) => lock.segment === segment
    );

    if (existing) {
      setLocalConstraints({
        ...localConstraints,
        segmentLocks: localConstraints.segmentLocks.map((lock) =>
          lock.segment === segment ? { ...lock, locked: !lock.locked } : lock
        ),
      });
    } else {
      setLocalConstraints({
        ...localConstraints,
        segmentLocks: [
          ...localConstraints.segmentLocks,
          { segment, locked: true },
        ],
      });
    }
  };

  const handleSetChannelLimit = (channel: string, maxSpend: number) => {
    const existing = localConstraints.channelLimits?.find(
      (limit) => limit.channel === channel
    );

    if (existing) {
      setLocalConstraints({
        ...localConstraints,
        channelLimits: localConstraints.channelLimits.map((limit) =>
          limit.channel === channel ? { ...limit, maxSpend } : limit
        ),
      });
    } else {
      setLocalConstraints({
        ...localConstraints,
        channelLimits: [
          ...(localConstraints.channelLimits || []),
          { channel, maxSpend },
        ],
      });
    }
  };

  const handleApplyConstraints = () => {
    onOptimize(localConstraints);
  };

  const handleScenarioSend = () => {
    if (!scenarioText.trim() || !onScenarioSubmit) return;
    onScenarioSubmit(scenarioText.trim(), scenarioCategory);
    setScenarioText('');
  };

  const calculateTotalBudget = () => {
    return data.reduce((sum, row) => sum + row.spend, 0);
  };

  const isOverBudget = calculateTotalBudget() > localConstraints.maxTotalBudget;

  return (
    <div className="space-y-6">
      <div className="bg-white rounded-lg shadow-sm border border-indigo-200">
        <div className="px-6 py-4 border-b border-indigo-100 flex flex-col gap-1">
          <div className="flex items-center gap-2">
            <MessageSquare className="w-5 h-5 text-indigo-600" />
            <h2 className="text-gray-900">Holiday · Season · News Scenario Feed</h2>
          </div>
          <p className="text-gray-600">
            EDMOND defaults to AI forecasted budgets; share qualitative intel so the optimizer reflects real-world holiday, seasonality, or PR pushes.
          </p>
        </div>
        <div className="p-6 space-y-4">
          <div className="max-h-64 overflow-y-auto space-y-3">
            {orderedInsights.length === 0 ? (
              <div className="p-4 rounded-lg border border-dashed border-gray-300 text-gray-500 text-sm">
                No scenario inputs yet. Use the composer below to brief EDMOND on holidays, seasonality, or urgent news.
              </div>
            ) : (
              orderedInsights.map((insight) => (
                <div
                  key={insight.id}
                  className={`p-3 rounded-lg border flex items-start gap-3 ${
                    insight.source === 'system' ? 'bg-blue-50 border-blue-100' : 'bg-emerald-50 border-emerald-100'
                  }`}
                >
                  <div className="flex-1">
                    <div className="flex items-center gap-2 text-sm text-gray-600">
                      <span className="uppercase tracking-wide text-xs text-gray-500">{insight.category}</span>
                      <span>•</span>
                      <span>{new Date(insight.createdAt).toLocaleString()}</span>
                      {insight.applied && (
                        <span className="inline-flex items-center gap-1 text-emerald-600 text-xs">
                          <Sparkles className="w-3 h-3" />
                          Applied in latest optimization
                        </span>
                      )}
                    </div>
                    <p className="text-gray-900 mt-1">{insight.text}</p>
                  </div>
                </div>
              ))
            )}
          </div>
          <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
            <select
              value={scenarioCategory}
              onChange={(e) => setScenarioCategory(e.target.value as ScenarioInsight['category'])}
              className="px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500"
            >
              <option value="holiday">Holiday</option>
              <option value="season">Season</option>
              <option value="news">News</option>
              <option value="custom">Custom</option>
            </select>
            <textarea
              value={scenarioText}
              onChange={(e) => setScenarioText(e.target.value)}
              placeholder="e.g., Christmas express shipping cut-off is Dec 18th; boost awareness budget."
              className="md:col-span-2 px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500 resize-none"
              rows={2}
            />
            <button
              onClick={handleScenarioSend}
              disabled={!scenarioText.trim() || scenarioLoading || !onScenarioSubmit}
              className={`px-4 py-2 rounded-lg flex items-center justify-center gap-2 ${
                scenarioText.trim() && !scenarioLoading && onScenarioSubmit
                  ? 'bg-indigo-600 text-white hover:bg-indigo-700'
                  : 'bg-gray-200 text-gray-500 cursor-not-allowed'
              }`}
            >
              {scenarioLoading ? 'Sharing...' : 'Share with EDMOND'}
            </button>
          </div>
          <p className="text-xs text-gray-500">
            Optimization recommendations remain AI-predicted by default. Scenario notes simply bias the LLM + constraint engine toward the context you provide.
          </p>
        </div>
      </div>
      <div className="bg-white rounded-lg shadow-sm border border-gray-200">
        <div className="px-6 py-4 border-b border-gray-200">
          <div className="flex items-center gap-2 mb-1">
            <Settings className="w-5 h-5 text-blue-600" />
            <h2 className="text-gray-900">Analyst Budget Constraint Adjustification</h2>
          </div>
          <p className="text-gray-600">
            Configure minimum spend, segment locks, budget caps, and regional requirements
          </p>
        </div>

        <div className="p-6 space-y-6">
          {/* Budget Constraints */}
          <div className="space-y-4">
            <h3 className="text-gray-900">Budget Constraints</h3>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div>
                <label className="block text-gray-700 mb-2">
                  Minimum Spend per Campaign ($)
                </label>
                <input
                  type="number"
                  value={localConstraints.minSpendPerCampaign}
                  onChange={(e) =>
                    setLocalConstraints({
                      ...localConstraints,
                      minSpendPerCampaign: parseInt(e.target.value),
                    })
                  }
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
                />
              </div>

              <div>
                <label className="block text-gray-700 mb-2">
                  Total Budget Cap ($)
                </label>
                <input
                  type="number"
                  value={localConstraints.maxTotalBudget}
                  onChange={(e) =>
                    setLocalConstraints({
                      ...localConstraints,
                      maxTotalBudget: parseInt(e.target.value),
                    })
                  }
                  className={`w-full px-3 py-2 border rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 ${
                    isOverBudget
                      ? 'border-red-300 bg-red-50'
                      : 'border-gray-300'
                  }`}
                />
                {isOverBudget && (
                  <p className="text-red-600 mt-1 flex items-center gap-1">
                    <AlertTriangle className="w-4 h-4" />
                    Total budget currently exceeds cap
                  </p>
                )}
              </div>

              <div>
                <label className="block text-gray-700 mb-2">
                  Target ROI (x)
                </label>
                <input
                  type="number"
                  step="0.1"
                  value={localConstraints.targetROI || ''}
                  onChange={(e) =>
                    setLocalConstraints({
                      ...localConstraints,
                      targetROI: e.target.value ? parseFloat(e.target.value) : undefined,
                    })
                  }
                  placeholder="e.g., 2.5"
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
                />
                <p className="text-xs text-gray-500 mt-1">
                  Optional: guides optimization toward desired ROI (typical range: 2.0-3.0x)
                </p>
              </div>
            </div>

            <div className="p-3 bg-gray-50 rounded border border-gray-200">
              <p className="text-gray-600">
                Current Total Budget: ${calculateTotalBudget().toLocaleString()} /{' '}
                Cap: ${localConstraints.maxTotalBudget.toLocaleString()}
              </p>
            </div>
          </div>

          {/* Segment Locks */}
          <div className="space-y-4">
            <h3 className="text-gray-900">Segment Locks</h3>
            <p className="text-gray-600">
              Maintain specific segment budgets at current levels (0% change locked)
            </p>

            <div className="grid grid-cols-2 md:grid-cols-3 gap-3">
              {segments.map((segment) => {
                const isLocked = localConstraints.segmentLocks.find(
                  (lock) => lock.segment === segment && lock.locked
                );

                return (
                  <button
                    key={segment}
                    onClick={() => handleToggleSegmentLock(segment)}
                    className={`px-4 py-2 rounded-lg border transition-colors ${
                      isLocked
                        ? 'bg-blue-100 border-blue-300 text-blue-700'
                        : 'bg-white border-gray-300 text-gray-700 hover:bg-gray-50'
                    }`}
                  >
                    {isLocked && '🔒 '}
                    {segment}
                  </button>
                );
              })}
            </div>
          </div>

          {/* Channel Limits */}
          <div className="space-y-4">
            <h3 className="text-gray-900">Channel Budget Caps</h3>
            <p className="text-gray-600">
              Set maximum spend limits for specific channels
            </p>

            <div className="space-y-3">
              {channels.map((channel) => {
                const currentSpend = data
                  .filter((row) => row.channel === channel)
                  .reduce((sum, row) => sum + row.spend, 0);

                const limit = localConstraints.channelLimits?.find(
                  (l) => l.channel === channel
                )?.maxSpend;

                return (
                  <div key={channel} className="flex items-center gap-4">
                    <label className="w-32 text-gray-700">{channel}</label>
                    <input
                      type="number"
                      placeholder="No limit"
                      value={limit || ''}
                      onChange={(e) =>
                        handleSetChannelLimit(
                          channel,
                          parseInt(e.target.value) || 0
                        )
                      }
                      className="flex-1 px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
                    />
                    <span className="text-gray-600 w-48">
                      Current: ${currentSpend.toLocaleString()}
                    </span>
                  </div>
                );
              })}
            </div>
          </div>

          {/* Geographic Requirements */}
          <div className="space-y-4">
            <h3 className="text-gray-900">Geographic Requirements</h3>
            <p className="text-gray-600">
              Set minimum budget share requirements for specific regions
            </p>

            <div className="flex gap-3">
              <input
                type="text"
                placeholder="Region name (e.g., North America)"
                value={newGeoRegion}
                onChange={(e) => setNewGeoRegion(e.target.value)}
                className="flex-1 px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
              />
              <input
                type="number"
                placeholder="Min %"
                value={newGeoShare}
                onChange={(e) => setNewGeoShare(parseInt(e.target.value))}
                className="w-32 px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
              />
              <button
                onClick={handleAddGeoRequirement}
                className="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 flex items-center gap-2"
              >
                <Plus className="w-4 h-4" />
                Add
              </button>
            </div>

            {localConstraints.geoRequirements.length > 0 && (
              <div className="space-y-2">
                {localConstraints.geoRequirements.map((req, index) => (
                  <div
                    key={index}
                    className="flex items-center justify-between p-3 bg-blue-50 rounded border border-blue-200"
                  >
                    <span className="text-gray-900">
                      {req.region}: Minimum {req.minShare}% allocation
                    </span>
                    <button
                      onClick={() => handleRemoveGeoRequirement(index)}
                      className="p-1 text-red-600 hover:bg-red-100 rounded"
                    >
                      <X className="w-4 h-4" />
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Performance Filters */}
          <div className="space-y-4">
            <h3 className="text-gray-900">Performance Filters</h3>
            <p className="text-gray-600">
              Automatically exclude underperforming segments
            </p>

            <div>
              <label className="block text-gray-700 mb-2">
                Minimum CTR Threshold (%)
              </label>
              <input
                type="number"
                step="0.1"
                value={localConstraints.ctrThreshold || 0.5}
                onChange={(e) =>
                  setLocalConstraints({
                    ...localConstraints,
                    ctrThreshold: parseFloat(e.target.value),
                  })
                }
                className="w-full md:w-64 px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
              />
              <p className="text-gray-500 mt-1">
                Campaigns below this CTR will be reduced or excluded
              </p>
            </div>
          </div>

          {/* Action Buttons */}
          <div className="flex gap-3 pt-4 border-t border-gray-200">
            <button
              onClick={handleApplyConstraints}
              disabled={loading}
              className={`flex-1 px-6 py-3 rounded-lg transition-colors ${
                loading
                  ? 'bg-gray-300 text-gray-500 cursor-not-allowed'
                  : 'bg-blue-600 text-white hover:bg-blue-700'
              }`}
            >
              {loading ? 'Optimizing...' : 'Apply Constraints & Re-optimize'}
            </button>
            <button
              onClick={() => setLocalConstraints(constraints)}
              className="px-6 py-3 bg-gray-200 text-gray-700 rounded-lg hover:bg-gray-300 transition-colors"
            >
              Reset
            </button>
          </div>

          {/* Constraint Summary */}
          <div className="p-4 bg-yellow-50 rounded-lg border border-yellow-200">
            <h4 className="text-gray-900 mb-2">Applied Constraints Summary</h4>
            <ul className="space-y-1 text-gray-700">
              <li>
                • Minimum ${localConstraints.minSpendPerCampaign.toLocaleString()}{' '}
                per campaign guaranteed
              </li>
              <li>
                • Total budget cap ${localConstraints.maxTotalBudget.toLocaleString()}
              </li>
              <li>
                • Locked segments:{' '}
                {localConstraints.segmentLocks.filter((lock) => lock.locked)
                  .length || 'None'}
              </li>
              <li>
                • Geographic requirements: {localConstraints.geoRequirements.length || 'None'}
              </li>
              <li>• CTR threshold: {localConstraints.ctrThreshold || 0.5}%</li>
            </ul>
          </div>
        </div>
      </div>
    </div>
  );
}
