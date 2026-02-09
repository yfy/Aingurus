import { ArrowUpRight, ArrowDownRight, Minus } from 'lucide-react';

const STATUS_STYLES = {
  critical: {
    row: 'bg-red-500/5 border-l-2 border-red-500',
    badge: 'bg-red-500/20 text-red-400 border-red-500/30',
    text: 'text-red-400',
  },
  warning: {
    row: 'bg-amber-500/5 border-l-2 border-amber-500',
    badge: 'bg-amber-500/20 text-amber-400 border-amber-500/30',
    text: 'text-amber-400',
  },
  normal: {
    row: '',
    badge: 'bg-emerald-500/20 text-emerald-400 border-emerald-500/30',
    text: 'text-emerald-400',
  },
};

function formatValue(value) {
  if (value === null || value === undefined) return '\u2014';
  if (value >= 1000) return value.toLocaleString('en-US', { maximumFractionDigits: 1 });
  if (value >= 1) return value.toFixed(2);
  if (value >= 0.001) return value.toFixed(4);
  return value.toFixed(6);
}

function ChangeIcon({ pctChange }) {
  if (Math.abs(pctChange) < 1) return <Minus size={12} className="text-slate-500" />;
  if (pctChange > 0) return <ArrowUpRight size={12} />;
  return <ArrowDownRight size={12} />;
}

export default function ComparisonTable({ comparisons = [], versions }) {
  if (!comparisons.length) {
    return (
      <div className="bg-slate-800/60 rounded-xl p-6 border border-slate-700/50 text-center">
        <p className="text-slate-500 text-sm">No comparison data found.</p>
      </div>
    );
  }

  const statusOrder = { critical: 0, warning: 1, normal: 2 };
  const sorted = [...comparisons].sort((a, b) => {
    const orderDiff = (statusOrder[a.status] ?? 2) - (statusOrder[b.status] ?? 2);
    if (orderDiff !== 0) return orderDiff;
    return Math.abs(b.pct_change) - Math.abs(a.pct_change);
  });

  return (
    <div className="bg-slate-800/60 rounded-xl border border-slate-700/50 overflow-hidden">
      {/* Header */}
      <div className="px-5 py-3 border-b border-slate-700/50 flex items-center justify-between">
        <h3 className="text-slate-100 font-semibold text-sm">
          Version Comparison
        </h3>
        {versions && (
          <span className="text-xs text-slate-500">
            {versions.old} \u2192 {versions.new}
          </span>
        )}
      </div>

      {/* Table */}
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr className="text-slate-500 text-xs uppercase tracking-wider border-b border-slate-700/30">
              <th className="text-left px-4 py-2.5">Source</th>
              <th className="text-left px-4 py-2.5">Metric</th>
              <th className="text-left px-4 py-2.5">Device</th>
              <th className="text-right px-4 py-2.5">Old</th>
              <th className="text-right px-4 py-2.5">New</th>
              <th className="text-right px-4 py-2.5">Change</th>
              <th className="text-center px-4 py-2.5">Status</th>
            </tr>
          </thead>
          <tbody>
            {sorted.map((comp, i) => {
              const style = STATUS_STYLES[comp.status] || STATUS_STYLES.normal;
              return (
                <tr
                  key={`${comp.source}-${comp.metric_name}-${comp.platform}-${comp.device_model}-${i}`}
                  className={`border-b border-slate-700/20 hover:bg-slate-700/20 transition-colors ${style.row}`}
                >
                  <td className="px-4 py-2">
                    <span className="text-[10px] font-mono bg-slate-700/50 px-1.5 py-0.5 rounded text-slate-400 uppercase">
                      {comp.source}
                    </span>
                  </td>
                  <td className="px-4 py-2 text-slate-200">
                    {comp.metric_name}
                  </td>
                  <td className="px-4 py-2 text-slate-400 text-xs">
                    {comp.device_model !== 'all' ? comp.device_model : '\u2014'}
                  </td>
                  <td className="px-4 py-2 text-right text-slate-400 font-mono text-xs">
                    {formatValue(comp.old_avg)}
                  </td>
                  <td className="px-4 py-2 text-right text-slate-300 font-mono text-xs">
                    {formatValue(comp.new_avg)}
                  </td>
                  <td className={`px-4 py-2 text-right font-mono font-semibold ${style.text}`}>
                    <span className="inline-flex items-center gap-0.5">
                      <ChangeIcon pctChange={comp.pct_change} />
                      {comp.pct_change > 0 ? '+' : ''}
                      {comp.pct_change.toFixed(1)}%
                    </span>
                  </td>
                  <td className="px-4 py-2 text-center">
                    <span
                      className={`text-[10px] font-bold px-2 py-0.5 rounded border ${style.badge}`}
                    >
                      {comp.status.toUpperCase()}
                    </span>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      {/* Footer */}
      <div className="px-5 py-2 border-t border-slate-700/30 text-xs text-slate-500">
        {sorted.length} comparisons \u00b7{' '}
        {sorted.filter((c) => c.status === 'critical').length} critical \u00b7{' '}
        {sorted.filter((c) => c.status === 'warning').length} warning
      </div>
    </div>
  );
}
