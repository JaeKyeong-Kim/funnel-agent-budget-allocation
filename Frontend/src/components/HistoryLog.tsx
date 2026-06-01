import { Clock, User, FileText, TrendingUp, ChevronDown, ChevronUp } from 'lucide-react';
import { HistoryEntry } from '../types';
import { useState } from 'react';

interface Props {
  log: HistoryEntry[];
  currentWeek?: string;
}

export function HistoryLog({ log, currentWeek }: Props) {
  const [isExpanded, setIsExpanded] = useState(false);
  const formatTimestamp = (timestamp: string) => {
    const date = new Date(timestamp);
    return date.toLocaleString('en-US', {
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
    });
  };

  const getActionColor = (action: string) => {
    if (action.includes('Approved')) return 'text-green-600 bg-green-50';
    if (action.includes('Rejected')) return 'text-red-600 bg-red-50';
    if (action.includes('Optimization')) return 'text-blue-600 bg-blue-50';
    if (action.includes('Constraint')) return 'text-purple-600 bg-purple-50';
    return 'text-gray-600 bg-gray-50';
  };

  const getActionIcon = (action: string) => {
    if (action.includes('Approved') || action.includes('Rejected'))
      return <FileText className="w-4 h-4" />;
    if (action.includes('Optimization'))
      return <TrendingUp className="w-4 h-4" />;
    return <Clock className="w-4 h-4" />;
  };

  return (
    <div className="bg-white rounded-lg shadow-sm border border-gray-200">
      <button
        onClick={() => setIsExpanded(!isExpanded)}
        className="w-full px-6 py-4 border-b border-gray-200 flex items-center justify-between hover:bg-gray-50 transition-colors"
      >
        <div className="flex items-center gap-2">
          <Clock className="w-5 h-5 text-gray-600" />
          <h2 className="text-gray-900 font-semibold">History Log</h2>
          <span className="px-2 py-0.5 bg-blue-50 text-blue-700 rounded text-sm">
            {log.length} {log.length === 1 ? 'entry' : 'entries'}
          </span>
          {currentWeek && (
            <span className="px-3 py-1 bg-blue-50 text-blue-700 rounded border border-blue-200 text-sm ml-2">
              Week {currentWeek}
            </span>
          )}
        </div>
        {isExpanded ? (
          <ChevronUp className="w-5 h-5 text-gray-600" />
        ) : (
          <ChevronDown className="w-5 h-5 text-gray-600" />
        )}
      </button>

      {isExpanded && (
        <div className="p-6">{log.length === 0 ? (
          <div className="text-center py-12">
            <Clock className="w-12 h-12 text-gray-300 mx-auto mb-4" />
            <p className="text-gray-500">No logs recorded yet</p>
            <p className="text-gray-400 mt-1">
              Apply constraints or approve budgets to see activity logs here
            </p>
          </div>
        ) : (
          <div className="space-y-4">
            {/* Timeline */}
            <div className="relative">
              {/* Timeline Line */}
              <div className="absolute left-8 top-0 bottom-0 w-0.5 bg-gray-200" />

              {/* Log Entries */}
              <div className="space-y-6">
                {log.map((entry, index) => (
                  <div key={index} className="relative pl-16">
                    {/* Timeline Dot */}
                    <div className="absolute left-6 top-2 w-4 h-4 rounded-full bg-blue-500 border-4 border-white shadow" />

                    {/* Entry Card */}
                    <div className="bg-gray-50 rounded-lg border border-gray-200 p-4 hover:shadow-md transition-shadow">
                      {/* Header */}
                      <div className="flex items-start justify-between mb-3">
                        <div className="flex items-center gap-3">
                          <div
                            className={`p-2 rounded ${getActionColor(
                              entry.action
                            )}`}
                          >
                            {getActionIcon(entry.action)}
                          </div>
                          <div>
                            <h3 className="text-gray-900">{entry.action}</h3>
                            <div className="flex items-center gap-3 text-gray-600 mt-1">
                              <span className="flex items-center gap-1">
                                <User className="w-3 h-3" />
                                {entry.user}
                              </span>
                              <span className="flex items-center gap-1">
                                <Clock className="w-3 h-3" />
                                {formatTimestamp(entry.timestamp)}
                              </span>
                            </div>
                          </div>
                        </div>

                        {/* ROI Change Badge */}
                        {entry.roiChange && entry.roiChange !== 'Approved' && entry.roiChange !== 'Rejected' && (
                          <div
                            className={`px-3 py-1 rounded ${
                              entry.roiChange.startsWith('+')
                                ? 'bg-green-100 text-green-700'
                                : entry.roiChange.startsWith('-')
                                ? 'bg-red-100 text-red-700'
                                : 'bg-gray-100 text-gray-700'
                            }`}
                          >
                            ROI {entry.roiChange}
                          </div>
                        )}
                        {(entry.roiChange === 'Approved' || entry.roiChange === 'Rejected') && (
                          <div
                            className={`px-3 py-1 rounded ${
                              entry.roiChange === 'Approved'
                                ? 'bg-green-100 text-green-700'
                                : 'bg-red-100 text-red-700'
                            }`}
                          >
                            {entry.roiChange}
                          </div>
                        )}
                      </div>

                      {/* Description */}
                      <p className="text-gray-700">{entry.changes}</p>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}

        {/* Summary Stats */}
        {log.length > 0 && (
          <div className="mt-6 pt-6 border-t border-gray-200">
            <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
              <div className="p-4 bg-blue-50 rounded-lg border border-blue-200">
                <p className="text-blue-900 mb-1">Total Activities</p>
                <p className="text-blue-600">{log.length}</p>
              </div>
              <div className="p-4 bg-green-50 rounded-lg border border-green-200">
                <p className="text-green-900 mb-1">Approved</p>
                <p className="text-green-600">
                  {log.filter((l) => l.action.includes('Approved')).length}
                </p>
              </div>
              <div className="p-4 bg-purple-50 rounded-lg border border-purple-200">
                <p className="text-purple-900 mb-1">Optimizations</p>
                <p className="text-purple-600">
                  {log.filter((l) => l.action.includes('Optimization')).length}
                </p>
              </div>
              <div className="p-4 bg-orange-50 rounded-lg border border-orange-200">
                <p className="text-orange-900 mb-1">Recent Activity</p>
                <p className="text-orange-600">
                  {log.length > 0
                    ? new Date(log[0].timestamp).toLocaleDateString('en-US')
                    : 'N/A'}
                </p>
              </div>
            </div>
          </div>
        )}

        {/* Export Options */}
        {log.length > 0 && (
          <div className="mt-6 pt-6 border-t border-gray-200">
            <div className="flex gap-3">
              <button className="flex-1 px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors">
                Export to PDF
              </button>
              <button className="flex-1 px-4 py-2 bg-gray-200 text-gray-700 rounded-lg hover:bg-gray-300 transition-colors">
                Export to CSV
              </button>
              <button className="flex-1 px-4 py-2 bg-gray-200 text-gray-700 rounded-lg hover:bg-gray-300 transition-colors">
                Export to JSON
              </button>
            </div>
          </div>
        )}
      </div>
      )}
    </div>
  );
}
