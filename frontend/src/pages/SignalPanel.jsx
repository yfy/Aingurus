import { useState, useEffect, useCallback } from 'react';
import { useScenario } from '../context/ScenarioContext';
import { getSignals, getComparison } from '../api/client';
import SignalFilters from '../components/SignalFilters';
import ComparisonTable from '../components/ComparisonTable';
import { AlertTriangle, Database, Loader2 } from 'lucide-react';

function SkeletonRows({ count = 5 }) {
  return Array.from({ length: count }).map((_, i) => (
    <div key={i} className="animate-pulse flex gap-4 py-2">
      <div className="h-3 bg-slate-700 rounded w-20" />
      <div className="h-3 bg-slate-700 rounded w-16" />
      <div className="h-3 bg-slate-700 rounded flex-1" />
      <div className="h-3 bg-slate-700 rounded w-16" />
    </div>
  ));
}

export default function SignalPanel() {
  const { selectedScenario } = useScenario();

  const [platformFilter, setPlatformFilter] = useState(null);
  const [sourceFilter, setSourceFilter] = useState(null);
  const [signalData, setSignalData] = useState(null);
  const [comparisonData, setComparisonData] = useState(null);
  const [localLoading, setLocalLoading] = useState(false);
  const [error, setError] = useState(null);

  const loadData = useCallback(async () => {
    setLocalLoading(true);
    setError(null);

    try {
      const signalParams = {};
      const compParams = {};

      if (platformFilter) {
        signalParams.platform = platformFilter;
        compParams.platform = platformFilter;
      }
      if (sourceFilter) {
        signalParams.source = sourceFilter;
      }

      const [signals, comparison] = await Promise.all([
        getSignals(selectedScenario, signalParams),
        getComparison(selectedScenario, compParams),
      ]);

      setSignalData(signals);
      setComparisonData(comparison);
    } catch (err) {
      setError(err.response?.data?.detail || err.message || 'Failed to load data');
    } finally {
      setLocalLoading(false);
    }
  }, [selectedScenario, platformFilter, sourceFilter]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  return (
    <div className="space-y-6">
      {/* Filters */}
      <SignalFilters
        platformFilter={platformFilter}
        setPlatformFilter={setPlatformFilter}
        sourceFilter={sourceFilter}
        setSourceFilter={setSourceFilter}
      />

      {/* Error */}
      {error && (
        <div className="bg-red-500/10 border border-red-500/30 rounded-xl p-4 flex items-center gap-3">
          <AlertTriangle size={18} className="text-red-400 shrink-0" />
          <p className="text-red-300 text-sm">{error}</p>
        </div>
      )}

      <div className="grid grid-cols-12 gap-6">
        {/* Left: Metric List */}
        <div className="col-span-5">
          <div className="bg-slate-800/60 rounded-xl border border-slate-700/50 overflow-hidden">
            {/* Stats */}
            <div className="px-5 py-3 border-b border-slate-700/50 flex items-center justify-between">
              <h3 className="text-slate-100 font-semibold text-sm flex items-center gap-2">
                <Database size={16} className="text-slate-400" />
                Raw Metrics
              </h3>
              {localLoading && (
                <Loader2 size={14} className="animate-spin text-orange-400" />
              )}
            </div>

            {signalData && (
              <div className="px-5 py-2 border-b border-slate-700/30 flex gap-4 text-xs text-slate-500">
                <span>
                  Total: <span className="text-slate-300">{signalData.total_count.toLocaleString('en-US')}</span>
                </span>
                <span>
                  Filtered: <span className="text-slate-300">{signalData.filtered_count.toLocaleString('en-US')}</span>
                </span>
                {signalData.truncated && (
                  <span className="text-amber-400">
                    (showing first 500)
                  </span>
                )}
              </div>
            )}

            {/* Metric list */}
            <div className="max-h-[600px] overflow-y-auto">
              {localLoading && !signalData ? (
                <div className="px-5 py-4">
                  <SkeletonRows count={8} />
                </div>
              ) : signalData?.metrics?.length > 0 ? (
                <div className="divide-y divide-slate-700/20">
                  {signalData.metrics.slice(0, 100).map((m, i) => (
                    <div
                      key={i}
                      className="px-4 py-2 hover:bg-slate-700/20 transition-colors flex items-center gap-3 text-xs"
                    >
                      <span className="text-[9px] font-mono bg-slate-700/50 px-1 py-0.5 rounded text-slate-500 uppercase shrink-0 w-14 text-center">
                        {m.source}
                      </span>
                      <div className="flex-1 min-w-0">
                        <div className="text-slate-200 truncate">
                          {m.metric_name}
                        </div>
                        <div className="text-slate-500 text-[10px] truncate">
                          {m.device_model !== 'all' ? m.device_model : m.platform} &middot; {m.app_version}
                        </div>
                      </div>
                      <span className="text-slate-300 font-mono shrink-0">
                        {typeof m.metric_value === 'number'
                          ? m.metric_value >= 1
                            ? m.metric_value.toFixed(2)
                            : m.metric_value.toFixed(4)
                          : m.metric_value}
                      </span>
                    </div>
                  ))}
                  {signalData.metrics.length > 100 && (
                    <div className="px-5 py-3 text-center text-xs text-slate-500">
                      +{signalData.metrics.length - 100} more rows...
                    </div>
                  )}
                </div>
              ) : (
                <div className="px-5 py-8 text-center text-sm text-slate-500">
                  No metrics found.
                </div>
              )}
            </div>
          </div>
        </div>

        {/* Right: Comparison Table */}
        <div className="col-span-7">
          {localLoading && !comparisonData ? (
            <div className="bg-slate-800/60 rounded-xl p-6 border border-slate-700/50">
              <div className="animate-pulse space-y-3">
                <div className="h-4 bg-slate-700 rounded w-1/3" />
                <div className="h-3 bg-slate-700 rounded w-full" />
                <div className="h-3 bg-slate-700 rounded w-5/6" />
                <div className="h-3 bg-slate-700 rounded w-4/6" />
                <div className="h-3 bg-slate-700 rounded w-full" />
                <div className="h-3 bg-slate-700 rounded w-3/6" />
              </div>
            </div>
          ) : comparisonData ? (
            <ComparisonTable
              comparisons={comparisonData.comparisons}
              versions={comparisonData.versions}
            />
          ) : null}
        </div>
      </div>
    </div>
  );
}
