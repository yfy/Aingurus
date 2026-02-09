import { useState, useEffect } from 'react';
import { useScenario } from '../context/ScenarioContext';
import { getComparison } from '../api/client';
import ComparisonTable from '../components/ComparisonTable';
import {
  GitBranch,
  Layers,
  AlertTriangle,
  CheckCircle,
  ArrowLeftRight,
} from 'lucide-react';

/* ---------- Source Anomaly Card (per source) ---------- */
function SourceAnomalyCard({ source, metrics }) {
  const criticalCount = metrics.filter((m) => m.status === 'critical').length;
  const warningCount = metrics.filter((m) => m.status === 'warning').length;
  const totalCount = criticalCount + warningCount;

  return (
    <div className="bg-slate-800/60 rounded-xl p-5 border border-slate-700/50">
      {/* Header */}
      <div className="flex items-center justify-between mb-3">
        <span className="text-xs font-mono bg-orange-500/20 text-orange-400 px-2 py-1 rounded uppercase">
          {source}
        </span>
        <span className="text-sm">
          {totalCount > 0 ? (
            <span className="text-red-400 font-semibold">
              {totalCount} anomalies
            </span>
          ) : (
            <span className="text-emerald-400">0 anomalies</span>
          )}
        </span>
      </div>

      {/* Severity summary badges */}
      {totalCount > 0 && (
        <div className="flex items-center gap-2 mb-3">
          {criticalCount > 0 && (
            <span className="text-[10px] font-bold px-1.5 py-0.5 rounded border bg-red-500/20 text-red-400 border-red-500/30">
              {criticalCount} CRITICAL
            </span>
          )}
          {warningCount > 0 && (
            <span className="text-[10px] font-bold px-1.5 py-0.5 rounded border bg-amber-500/20 text-amber-400 border-amber-500/30">
              {warningCount} WARNING
            </span>
          )}
        </div>
      )}

      {/* No anomalies */}
      {totalCount === 0 && (
        <p className="text-slate-500 text-sm flex items-center gap-1.5">
          <CheckCircle size={14} className="text-emerald-500" />
          All signals within normal range
        </p>
      )}

      {/* Anomaly list */}
      {totalCount > 0 && (
        <div className="space-y-1.5">
          {metrics.slice(0, 8).map((m, i) => (
            <div
              key={i}
              className={`flex items-center justify-between text-sm py-1.5 px-2 rounded ${
                m.status === 'critical'
                  ? 'bg-red-500/5'
                  : m.status === 'warning'
                    ? 'bg-amber-500/5'
                    : 'bg-slate-700/20'
              }`}
            >
              <div className="flex items-center gap-2 min-w-0 flex-1">
                <span className="text-slate-300 truncate">{m.metric_name}</span>
                {m.device_model && m.device_model !== 'all' && (
                  <span className="text-[10px] text-slate-500 shrink-0">
                    ({m.device_model})
                  </span>
                )}
              </div>
              <div className="flex items-center gap-2 shrink-0 ml-3">
                <span
                  className={`font-mono font-semibold ${
                    m.status === 'critical'
                      ? 'text-red-400'
                      : m.status === 'warning'
                        ? 'text-amber-400'
                        : 'text-emerald-400'
                  }`}
                >
                  {m.pct_change > 0 ? '+' : ''}
                  {m.pct_change?.toFixed(1)}%
                </span>
                <span
                  className={`text-[10px] font-bold px-1 py-0.5 rounded uppercase ${
                    m.status === 'critical'
                      ? 'bg-red-500/20 text-red-400'
                      : 'bg-amber-500/20 text-amber-400'
                  }`}
                >
                  {m.status}
                </span>
              </div>
            </div>
          ))}
          {metrics.length > 8 && (
            <p className="text-xs text-slate-500 pl-2">
              +{metrics.length - 8} more
            </p>
          )}
        </div>
      )}
    </div>
  );
}

/* ---------- Skeleton ---------- */
function SkeletonCard() {
  return (
    <div className="bg-slate-800/60 rounded-xl p-5 border border-slate-700/50 animate-pulse">
      <div className="flex items-center gap-3 mb-4">
        <div className="h-6 bg-slate-700 rounded w-20" />
        <div className="h-4 bg-slate-700 rounded w-24" />
      </div>
      <div className="space-y-2">
        <div className="h-8 bg-slate-700 rounded" />
        <div className="h-8 bg-slate-700 rounded" />
        <div className="h-8 bg-slate-700 rounded" />
      </div>
    </div>
  );
}

/* ---------- Main Component ---------- */
export default function CorrelationView() {
  const { selectedScenario, analysisResult, loading } = useScenario();
  const [comparisonData, setComparisonData] = useState(null);
  const [localLoading, setLocalLoading] = useState(false);

  useEffect(() => {
    if (!selectedScenario) return;
    let cancelled = false;
    setLocalLoading(true);
    getComparison(selectedScenario)
      .then((res) => {
        // FIX: getComparison already extracts .data from axios response
        if (!cancelled) setComparisonData(res);
      })
      .catch(() => {
        if (!cancelled) setComparisonData(null);
      })
      .finally(() => {
        if (!cancelled) setLocalLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [selectedScenario]);

  // Loading
  if ((loading && !analysisResult) || localLoading) {
    return (
      <div className="grid grid-cols-12 gap-6">
        <div className="col-span-12">
          <div className="bg-slate-800/60 rounded-xl p-6 border border-slate-700/50 animate-pulse">
            <div className="h-5 bg-slate-700 rounded w-1/3 mb-4" />
            <div className="h-4 bg-slate-700 rounded w-1/2" />
          </div>
        </div>
        <div className="col-span-6">
          <SkeletonCard />
        </div>
        <div className="col-span-6">
          <SkeletonCard />
        </div>
      </div>
    );
  }

  if (!analysisResult) return null;

  const {
    correlation_count = 0,
    correlations = [],
    correlated_sources = [],
    top_signals = [],
    affected_platforms = [],
  } = analysisResult;

  const hasCorrelations = correlation_count > 0 && correlated_sources.length > 0;

  // Comparison data from API
  const comparisons = comparisonData?.comparisons || [];

  // Sort critical comparisons for the anomaly detail table
  const criticalComparisons = comparisons
    .filter((c) => c.status === 'warning' || c.status === 'critical')
    .sort((a, b) => {
      const priority = { critical: 0, warning: 1, normal: 2 };
      const pa = priority[a.status] ?? 2;
      const pb = priority[b.status] ?? 2;
      if (pa !== pb) return pa - pb;
      return Math.abs(b.pct_change || 0) - Math.abs(a.pct_change || 0);
    });

  // Build per-source anomaly cards from comparison data
  const allSources = ['firebase', 'instana', 'dataroid', 'logs'];
  const sourceAnomalies = allSources.map((src) => {
    const srcMetrics = comparisons
      .filter(
        (c) =>
          c.source === src &&
          (c.status === 'warning' || c.status === 'critical')
      )
      .sort((a, b) => {
        const priority = { critical: 0, warning: 1 };
        const pa = priority[a.status] ?? 2;
        const pb = priority[b.status] ?? 2;
        if (pa !== pb) return pa - pb;
        return Math.abs(b.pct_change || 0) - Math.abs(a.pct_change || 0);
      });
    return { source: src, metrics: srcMetrics };
  });

  // Count total anomalies across all sources
  const totalAnomalies = sourceAnomalies.reduce(
    (sum, s) => sum + s.metrics.length,
    0
  );

  return (
    <div className="grid grid-cols-12 gap-6">
      {/* Correlation Summary */}
      <div className="col-span-12">
        <div className="bg-slate-800/60 rounded-xl p-6 border border-slate-700/50">
          <div className="flex items-center justify-between">
            <div>
              <h3 className="text-slate-100 font-semibold text-lg flex items-center gap-2">
                <GitBranch size={20} className="text-orange-400" />
                Correlation Analysis
              </h3>
              <p className="text-slate-400 text-sm mt-1">
                Cross-source metric correlations and anomaly patterns
              </p>
            </div>

            <div className="flex items-center gap-6">
              <div className="text-center">
                <div className="text-2xl font-bold text-slate-100">
                  {correlation_count}
                </div>
                <div className="text-xs text-slate-500 uppercase tracking-wider">
                  Correlations
                </div>
              </div>
              <div className="text-center">
                <div className="text-2xl font-bold text-slate-100">
                  {correlated_sources.length}
                </div>
                <div className="text-xs text-slate-500 uppercase tracking-wider">
                  Sources
                </div>
              </div>
              <div className="text-center">
                <div className="text-2xl font-bold text-slate-100">
                  {affected_platforms.length}
                </div>
                <div className="text-xs text-slate-500 uppercase tracking-wider">
                  Platforms
                </div>
              </div>
            </div>
          </div>

          {/* Correlated source chips */}
          {correlated_sources.length > 0 && (
            <div className="flex items-center gap-2 mt-4 pt-4 border-t border-slate-700/50">
              <Layers size={14} className="text-slate-500" />
              <span className="text-xs text-slate-500 mr-1">
                Correlated Sources:
              </span>
              {correlated_sources.map((src) => (
                <span
                  key={src}
                  className="text-xs font-mono bg-slate-700/50 px-2 py-1 rounded text-slate-300 uppercase"
                >
                  {src}
                </span>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* No Correlations (Scenario A) */}
      {!hasCorrelations && totalAnomalies === 0 && (
        <div className="col-span-12">
          <div className="bg-emerald-500/5 border border-emerald-500/20 rounded-xl p-8 text-center">
            <CheckCircle
              size={48}
              className="text-emerald-400 mx-auto mb-3"
            />
            <h3 className="text-emerald-400 font-semibold text-lg">
              No meaningful correlations detected
            </h3>
            <p className="text-slate-400 text-sm mt-2 max-w-md mx-auto">
              No significant cross-source anomaly correlations were found
              in the current scenario. Metrics are within normal ranges.
            </p>
          </div>
        </div>
      )}

      {/* Section A: Source Anomaly Cards */}
      {(hasCorrelations || totalAnomalies > 0) && (
        <>
          <div className="col-span-12">
            <h3 className="text-slate-100 font-semibold flex items-center gap-2">
              <AlertTriangle size={16} className="text-amber-400" />
              Source Anomalies
              <span className="text-xs text-slate-500 font-normal ml-1">
                ({totalAnomalies} total across {sourceAnomalies.filter((s) => s.metrics.length > 0).length} sources)
              </span>
            </h3>
          </div>

          {sourceAnomalies.map((sa) => (
            <div key={sa.source} className="col-span-6 lg:col-span-3">
              <SourceAnomalyCard
                source={sa.source}
                metrics={sa.metrics}
              />
            </div>
          ))}
        </>
      )}

      {/* Section B: Cross-Source Correlation Pairs */}
      {hasCorrelations && correlations.length > 0 && (
        <div className="col-span-12">
          <div className="bg-slate-800/60 rounded-xl p-6 border border-slate-700/50">
            <h3 className="text-slate-100 font-semibold mb-4 flex items-center gap-2">
              <GitBranch size={18} className="text-orange-400" />
              Cross-Source Correlations
              <span className="text-xs text-slate-500 font-normal ml-1">
                ({correlations.length} pairs)
              </span>
            </h3>

            <div className="space-y-2">
              {correlations.slice(0, 20).map((corr, i) => (
                <div
                  key={i}
                  className="flex items-center gap-3 py-2 px-3 rounded bg-slate-700/20 hover:bg-slate-700/40 transition-colors"
                >
                  {/* Source A */}
                  <span className="text-xs font-mono bg-orange-500/20 text-orange-400 px-2 py-1 rounded uppercase shrink-0">
                    {corr.source_a}
                  </span>
                  <span className="text-sm text-slate-300 truncate min-w-0">
                    {corr.signal_a}
                  </span>

                  {/* Connector */}
                  <ArrowLeftRight size={14} className="text-orange-400 shrink-0" />

                  {/* Source B */}
                  <span className="text-xs font-mono bg-orange-500/20 text-orange-400 px-2 py-1 rounded uppercase shrink-0">
                    {corr.source_b}
                  </span>
                  <span className="text-sm text-slate-300 truncate min-w-0">
                    {corr.signal_b}
                  </span>

                  {/* Score + Platforms */}
                  <div className="ml-auto flex items-center gap-2 shrink-0">
                    {corr.affected_platforms?.map((p) => (
                      <span
                        key={p}
                        className="text-[10px] font-mono bg-slate-600/50 text-slate-400 px-1.5 py-0.5 rounded uppercase"
                      >
                        {p}
                      </span>
                    ))}
                    <span className="text-xs font-mono text-slate-500">
                      {corr.correlation_score?.toFixed(2)}
                    </span>
                  </div>
                </div>
              ))}
              {correlations.length > 20 && (
                <p className="text-xs text-slate-500 pl-3">
                  +{correlations.length - 20} more correlation pairs
                </p>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Anomaly Details Table (warning/critical only) */}
      {criticalComparisons.length > 0 && (
        <div className="col-span-12">
          <div className="bg-slate-800/60 rounded-xl p-6 border border-slate-700/50">
            <h3 className="text-slate-100 font-semibold mb-4 flex items-center gap-2">
              <AlertTriangle size={18} className="text-red-400" />
              Anomaly Details
              <span className="text-xs text-slate-500 font-normal ml-1">
                (warning/critical only)
              </span>
            </h3>
            <ComparisonTable
              comparisons={criticalComparisons}
              versions={comparisonData?.versions || {}}
            />
          </div>
        </div>
      )}
    </div>
  );
}
