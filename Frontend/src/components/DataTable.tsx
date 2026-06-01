import { ArrowUp, ArrowDown, Calendar, Info } from 'lucide-react';
import { CampaignData } from '../types';
import { useEffect, useMemo, useState } from 'react';
import { PaginationControls, SortableHeader } from './TableControls';

interface Props {
  data: CampaignData[];
}

interface TooltipProps {
  text: string;
  children: React.ReactNode;
}

function Tooltip({ text, children }: TooltipProps) {
  const [show, setShow] = useState(false);

  return (
    <div className="relative inline-flex items-center">
      <div
        onMouseEnter={() => setShow(true)}
        onMouseLeave={() => setShow(false)}
        className="cursor-help"
      >
        {children}
      </div>
      {show && (
        <div className="fixed z-[9999] px-4 py-3 bg-gray-900 text-white text-sm rounded-lg shadow-2xl max-w-sm pointer-events-none"
          style={{
            transform: 'translate(-50%, -100%)',
            marginTop: '-12px',
            whiteSpace: 'normal',
            lineHeight: '1.6',
            letterSpacing: '0.01em'
          }}
        >
          {text}
          <div className="absolute top-full left-1/2 -translate-x-1/2 -mt-1 border-5 border-transparent border-t-gray-900"></div>
        </div>
      )}
    </div>
  );
}

export function DataTable({ data }: Props) {
  const PAGE_SIZE = 10;
  const [page, setPage] = useState(1);
  const [sortConfig, setSortConfig] = useState<{ key: keyof CampaignData | 'conversionValue'; direction: 'asc' | 'desc' }>({
    key: 'roi',
    direction: 'desc',
  });
  const [showEstimateInfo, setShowEstimateInfo] = useState(false);
  const totals = data.reduce(
    (acc, row) => ({
      spend: acc.spend + row.spend,
      impressions: acc.impressions + row.impressions,
      clicks: acc.clicks + row.clicks,
      conversions: acc.conversions + row.conversions,
      conversionValue: acc.conversionValue + row.conversionValue,
      recommendedSpend: acc.recommendedSpend + row.recommendedSpend,
    }),
    {
      spend: 0,
      impressions: 0,
      clicks: 0,
      conversions: 0,
      conversionValue: 0,
      recommendedSpend: 0,
    }
  );

  const avgROI = (totals.conversionValue - totals.spend) / totals.spend;
  const avgROAS = totals.conversionValue / totals.spend;
  const sorters: Record<string, (row: CampaignData) => number> = {
    roi: (row) => row.roi,
    roas: (row) => row.roas,
    spend: (row) => row.spend,
    conversions: (row) => row.conversions,
    conversionValue: (row) => row.conversionValue,
  };
  const sortedData = useMemo(() => {
    const sorter = sorters[sortConfig.key as keyof typeof sorters];
    if (!sorter) return [...data];
    return [...data].sort((a, b) => {
      const aVal = sorter(a);
      const bVal = sorter(b);
      return sortConfig.direction === 'asc' ? aVal - bVal : bVal - aVal;
    });
  }, [data, sortConfig]);
  useEffect(() => {
    setPage(1);
  }, [data, sortConfig]);
  const totalPages = Math.max(1, Math.ceil(sortedData.length / PAGE_SIZE));
  useEffect(() => {
    if (page > totalPages) {
      setPage(totalPages);
    }
  }, [page, totalPages]);
  const pagedData = sortedData.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE);
  const handleSort = (key: string) => {
    const typedKey = key as keyof CampaignData | 'conversionValue';
    setSortConfig((prev) =>
      prev.key === typedKey
        ? { key: typedKey, direction: prev.direction === 'asc' ? 'desc' : 'asc' }
        : { key: typedKey, direction: 'desc' },
    );
  };

  return (
    <div className="bg-white rounded-lg shadow-sm border border-gray-200">
      <div className="px-6 py-4 border-b border-gray-200">
        <h2 className="text-gray-900">Weekly Campaign Performance</h2>
        <p className="text-gray-600 mt-1">
          Comprehensive view of Spend, Impressions, Clicks, Conversions, and Conversion Value
        </p>
      </div>

      {/* Summary Cards */}
      <div className="grid grid-cols-2 md:grid-cols-5 gap-4 p-6 border-b border-gray-200 bg-gray-50">
        <div>
          <p className="text-gray-600 mb-1">Total Spend</p>
          <p className="text-gray-900">${totals.spend.toLocaleString()}</p>
        </div>
        <div>
          <p className="text-gray-600 mb-1">Total Conversions</p>
          <p className="text-gray-900">{totals.conversions.toLocaleString()}</p>
        </div>
        <div>
          <p className="text-gray-600 mb-1">Conversion Value</p>
          <p className="text-gray-900">${totals.conversionValue.toLocaleString()}</p>
        </div>
        <div>
          <p className="text-gray-600 mb-1">Avg ROI</p>
          <p className="text-gray-900">{avgROI.toFixed(2)}x</p>
        </div>
        <div>
          <p className="text-gray-600 mb-1">Avg ROAS</p>
          <p className="text-gray-900">{avgROAS.toFixed(2)}x</p>
        </div>
      </div>

      {/* Table */}
      <div className="overflow-x-auto">
        <table className="w-full">
          <thead className="bg-gray-50 border-b border-gray-200">
            <tr>
              <th className="px-6 py-3 text-left text-gray-900">Campaign</th>
              <th className="px-6 py-3 text-left text-gray-900">Segment</th>
              <th className="px-6 py-3 text-left text-gray-900">Channel</th>
              <th className="px-6 py-3 text-right text-gray-900">
                <div className="flex items-center justify-end gap-1">
                  <SortableHeader
                    label="Spend"
                    sortKey="spend"
                    active={sortConfig.key === 'spend'}
                    direction={sortConfig.direction}
                    onSort={handleSort}
                    align="right"
                  />
                  <Tooltip text="Total amount spent on this campaign">
                    <Info className="w-4 h-4 text-gray-400" />
                  </Tooltip>
                </div>
              </th>
              <th className="px-6 py-3 text-right text-gray-900">
                <div className="flex items-center justify-end gap-1">
                  Impressions
                  <Tooltip text="⚠️ ESTIMATED VALUE - Calculated from conversion data (clicks × 22). Not direct measurement.">
                    <Info className="w-4 h-4 text-amber-500" />
                  </Tooltip>
                </div>
              </th>
              <th className="px-6 py-3 text-right text-gray-900">
                <div className="flex items-center justify-end gap-1">
                  Clicks
                  <Tooltip text="⚠️ ESTIMATED VALUE - Calculated from conversion data (conversions × 28 + Quantity × 3 + Items × 2). Not direct measurement.">
                    <Info className="w-4 h-4 text-amber-500" />
                  </Tooltip>
                </div>
              </th>
              <th className="px-6 py-3 text-right text-gray-900">
                <div className="flex items-center justify-end gap-1">
                  CTR
                  <Tooltip text="⚠️ ESTIMATED VALUE - Click-Through Rate calculated from estimated clicks/impressions. Provides directional insight only.">
                    <Info className="w-4 h-4 text-amber-500" />
                  </Tooltip>
                </div>
              </th>
              <th className="px-6 py-3 text-right text-gray-900">
                <div className="flex items-center justify-end gap-1">
                  <SortableHeader
                    label="Conversions"
                    sortKey="conversions"
                    active={sortConfig.key === 'conversions'}
                    direction={sortConfig.direction}
                    onSort={handleSort}
                    align="right"
                  />
                  <Tooltip text="Number of desired actions completed (purchases, sign-ups, etc.)">
                    <Info className="w-4 h-4 text-gray-400" />
                  </Tooltip>
                </div>
              </th>
              <th className="px-6 py-3 text-right text-gray-900">
                <div className="flex items-center justify-end gap-1">
                  CVR
                  <Tooltip text="Conversion Rate = (Conversions / Clicks) × 100%">
                    <Info className="w-4 h-4 text-gray-400" />
                  </Tooltip>
                </div>
              </th>
              <th className="px-6 py-3 text-right text-gray-900">
                <div className="flex items-center justify-end gap-1">
                  <SortableHeader
                    label="Conv. Value"
                    sortKey="conversionValue"
                    active={sortConfig.key === 'conversionValue'}
                    direction={sortConfig.direction}
                    onSort={handleSort}
                    align="right"
                  />
                  <Tooltip text="Total revenue generated from conversions">
                    <Info className="w-4 h-4 text-gray-400" />
                  </Tooltip>
                </div>
              </th>
              <th className="px-6 py-3 text-right text-gray-900">
                <div className="flex items-center justify-end gap-1">
                  <SortableHeader
                    label="ROI"
                    sortKey="roi"
                    active={sortConfig.key === 'roi'}
                    direction={sortConfig.direction}
                    onSort={handleSort}
                    align="right"
                  />
                  <Tooltip text="Return on Investment = (Revenue - Cost) / Cost
                  
Shows PROFIT percentage.

Example: ROI of 2.0x means $2 profit per $1 spent (200% return)">
                    <Info className="w-4 h-4 text-gray-400" />
                  </Tooltip>
                </div>
              </th>
              <th className="px-6 py-3 text-right text-gray-900">
                <div className="flex items-center justify-end gap-1">
                  <SortableHeader
                    label="ROAS"
                    sortKey="roas"
                    active={sortConfig.key === 'roas'}
                    direction={sortConfig.direction}
                    onSort={handleSort}
                    align="right"
                  />
                  <Tooltip text="Return on Ad Spend = Revenue / Cost
                  
Shows TOTAL REVENUE multiple.

Example: ROAS of 3.0x means $3 total revenue per $1 spent">
                    <Info className="w-4 h-4 text-gray-400" />
                  </Tooltip>
                </div>
              </th>
              <th className="px-6 py-3 text-right text-gray-900">
                <div className="flex items-center justify-end gap-1">
                  Recommended
                  <Tooltip text="EDMOND's suggested budget change percentage">
                    <Info className="w-4 h-4 text-gray-400" />
                  </Tooltip>
                </div>
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-200">
            {pagedData.map((row) => (
              <tr key={row.id} className="hover:bg-gray-50">
                <td className="px-6 py-4 text-gray-900">{row.campaign}</td>
                <td className="px-6 py-4">
                  <span className="inline-flex px-2 py-1 rounded-full bg-blue-50 text-blue-700">
                    {row.segment}
                  </span>
                </td>
                <td className="px-6 py-4 text-gray-600">{row.channel}</td>
                <td className="px-6 py-4 text-right text-gray-900">
                  ${row.spend.toLocaleString()}
                </td>
                <td className="px-6 py-4 text-right text-gray-600">
                  {row.impressions.toLocaleString()}
                </td>
                <td className="px-6 py-4 text-right text-gray-600">
                  {row.clicks.toLocaleString()}
                </td>
                <td className="px-6 py-4 text-right text-gray-600">{row.ctr}%</td>
                <td className="px-6 py-4 text-right text-gray-900">
                  {row.conversions.toLocaleString()}
                </td>
                <td className="px-6 py-4 text-right text-gray-600">{row.cvr}%</td>
                <td className="px-6 py-4 text-right text-gray-900">
                  ${row.conversionValue.toLocaleString()}
                </td>
                <td className="px-6 py-4 text-right">
                  <span
                    className={`inline-flex px-2 py-1 rounded ${
                      row.roi >= 3
                        ? 'bg-green-50 text-green-700'
                        : row.roi >= 1.5
                        ? 'bg-yellow-50 text-yellow-700'
                        : 'bg-red-50 text-red-700'
                    }`}
                  >
                    {row.roi.toFixed(2)}x
                  </span>
                </td>
                <td className="px-6 py-4 text-right">
                  <span
                    className={`inline-flex px-2 py-1 rounded ${
                      row.roas >= 4
                        ? 'bg-green-50 text-green-700'
                        : row.roas >= 2
                        ? 'bg-yellow-50 text-yellow-700'
                        : 'bg-red-50 text-red-700'
                    }`}
                  >
                    {row.roas.toFixed(2)}x
                  </span>
                </td>
                <td className="px-6 py-4 text-right">
                  <div className="flex items-center justify-end gap-2">
                    {row.recommendedChange > 0 ? (
                      <ArrowUp className="w-4 h-4 text-green-600" />
                    ) : (
                      <ArrowDown className="w-4 h-4 text-red-600" />
                    )}
                    <span
                      className={
                        row.recommendedChange > 0 ? 'text-green-600' : 'text-red-600'
                      }
                    >
                      {row.recommendedChange > 0 ? '+' : ''}
                      {row.recommendedChange}%
                    </span>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
          <tfoot className="bg-gray-50 border-t-2 border-gray-300">
            <tr>
              <td colSpan={3} className="px-6 py-4 text-gray-900">
                Total
              </td>
              <td className="px-6 py-4 text-right text-gray-900">
                ${totals.spend.toLocaleString()}
              </td>
              <td className="px-6 py-4 text-right text-gray-900">
                {totals.impressions.toLocaleString()}
              </td>
              <td className="px-6 py-4 text-right text-gray-900">
                {totals.clicks.toLocaleString()}
              </td>
              <td className="px-6 py-4"></td>
              <td className="px-6 py-4 text-right text-gray-900">
                {totals.conversions.toLocaleString()}
              </td>
              <td className="px-6 py-4"></td>
              <td className="px-6 py-4 text-right text-gray-900">
                ${totals.conversionValue.toLocaleString()}
              </td>
              <td className="px-6 py-4 text-right text-gray-900">
                {avgROI.toFixed(2)}x
              </td>
              <td className="px-6 py-4 text-right text-gray-900">
                {avgROAS.toFixed(2)}x
              </td>
              <td className="px-6 py-4"></td>
            </tr>
          </tfoot>
        </table>
      </div>
      <PaginationControls currentPage={page} totalPages={totalPages} onPageChange={setPage} />
    </div>
  );
}
