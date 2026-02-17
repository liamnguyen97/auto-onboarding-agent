/**
 * Progress indicator for data collection
 */

interface ProgressIndicatorProps {
  current: number;
  total: number;
  currentFieldLabel?: string;
}

export function ProgressIndicator({
  current,
  total,
  currentFieldLabel,
}: ProgressIndicatorProps) {
  const progress = (current / total) * 100;

  return (
    <div className="mb-4 p-4 bg-yellow-50 border-2 border-yellow-400 rounded-lg">
      <div className="flex items-center justify-between mb-3">
        <div className="flex items-center">
          <span className="text-2xl mr-2">💬</span>
          <span className="font-semibold">Đang thu thập thông tin</span>
        </div>
        <span className="text-sm font-mono bg-white px-3 py-1 rounded-full">
          {current}/{total}
        </span>
      </div>

      {currentFieldLabel && (
        <div className="mb-3">
          <p className="text-sm text-gray-700">
            Đang hỏi: <strong className="text-orange-700">{currentFieldLabel}</strong>
          </p>
        </div>
      )}

      {/* Progress bar */}
      <div className="w-full bg-gray-200 rounded-full h-3 overflow-hidden">
        <div
          className="bg-gradient-to-r from-yellow-500 to-orange-500 h-3 rounded-full transition-all duration-500 ease-out"
          style={{ width: `${progress}%` }}
        />
      </div>

      <div className="mt-2 text-xs text-gray-600 text-right">
        {progress.toFixed(0)}% hoàn thành
      </div>
    </div>
  );
}
