import { ArrowUpDown, ChevronLeft, ChevronRight } from 'lucide-react';

interface PaginationControlsProps {
  currentPage: number;
  totalPages: number;
  onPageChange: (page: number) => void;
}

export function PaginationControls({ currentPage, totalPages, onPageChange }: PaginationControlsProps) {
  if (totalPages <= 1) return null;
  const pages = Array.from({ length: totalPages }, (_, idx) => idx + 1);
  const windowStart = Math.max(1, currentPage - 2);
  const windowEnd = Math.min(totalPages, currentPage + 2);
  const visiblePages = pages.filter((p) => p >= windowStart && p <= windowEnd);

  return (
    <div className="flex items-center justify-between py-3 px-4 bg-gray-50 border-t border-gray-200">
      <button
        onClick={() => onPageChange(Math.max(1, currentPage - 1))}
        disabled={currentPage === 1}
        className={`inline-flex items-center gap-1 px-3 py-1 rounded-lg text-sm ${
          currentPage === 1
            ? 'text-gray-400 cursor-not-allowed bg-gray-100'
            : 'text-gray-700 bg-white border border-gray-200 hover:bg-gray-100'
        }`}
      >
        <ChevronLeft className="w-4 h-4" />
        Prev
      </button>
      <div className="flex items-center gap-1">
        {visiblePages.map((page) => (
          <button
            key={page}
            onClick={() => onPageChange(page)}
            className={`w-8 h-8 rounded-lg text-sm ${
              page === currentPage
                ? 'bg-blue-600 text-white'
                : 'bg-white border border-gray-200 text-gray-700 hover:bg-gray-100'
            }`}
          >
            {page}
          </button>
        ))}
      </div>
      <button
        onClick={() => onPageChange(Math.min(totalPages, currentPage + 1))}
        disabled={currentPage === totalPages}
        className={`inline-flex items-center gap-1 px-3 py-1 rounded-lg text-sm ${
          currentPage === totalPages
            ? 'text-gray-400 cursor-not-allowed bg-gray-100'
            : 'text-gray-700 bg-white border border-gray-200 hover:bg-gray-100'
        }`}
      >
        Next
        <ChevronRight className="w-4 h-4" />
      </button>
    </div>
  );
}

interface SortableHeaderProps {
  label: string;
  sortKey: string;
  active: boolean;
  direction: 'asc' | 'desc';
  onSort: (key: string) => void;
  align?: 'left' | 'right' | 'center';
  className?: string;
}

export function SortableHeader({ label, sortKey, active, direction, onSort, align = 'left', className = '' }: SortableHeaderProps) {
  return (
    <button
      onClick={() => onSort(sortKey)}
      className={`flex items-center gap-1 text-sm font-medium uppercase tracking-wide ${
        align === 'right' ? 'justify-end' : align === 'center' ? 'justify-center' : 'justify-start'
      } ${className}`}
    >
      <span>{label}</span>
      <ArrowUpDown
        className={`w-4 h-4 transition-transform ${active ? 'text-blue-600' : 'text-gray-400'} ${
          active && direction === 'desc' ? 'rotate-180' : ''
        }`}
      />
    </button>
  );
}
