const PLATFORM_OPTIONS = [
  { value: null, label: 'All' },
  { value: 'android', label: 'Android' },
  { value: 'ios', label: 'iOS' },
];

const SOURCE_OPTIONS = [
  { value: null, label: 'All' },
  { value: 'firebase', label: 'Firebase' },
  { value: 'instana', label: 'Instana' },
  { value: 'dataroid', label: 'Dataroid' },
  { value: 'logs', label: 'Logs' },
];

function FilterButton({ active, label, onClick }) {
  return (
    <button
      onClick={onClick}
      className={`
        px-3 py-1.5 rounded-lg text-xs font-medium border transition-colors cursor-pointer
        ${
          active
            ? 'bg-orange-500/20 text-orange-400 border-orange-500/30'
            : 'bg-slate-800/50 text-slate-400 border-slate-700/50 hover:bg-slate-700/50 hover:text-slate-300'
        }
      `}
    >
      {label}
    </button>
  );
}

export default function SignalFilters({
  platformFilter,
  setPlatformFilter,
  sourceFilter,
  setSourceFilter,
}) {
  return (
    <div className="flex flex-wrap items-center gap-6 mb-6">
      {/* Platform filter */}
      <div className="flex items-center gap-2">
        <span className="text-xs text-slate-500 uppercase tracking-wider mr-1">
          Platform
        </span>
        {PLATFORM_OPTIONS.map((opt) => (
          <FilterButton
            key={opt.label}
            active={platformFilter === opt.value}
            label={opt.label}
            onClick={() => setPlatformFilter(opt.value)}
          />
        ))}
      </div>

      {/* Source filter */}
      <div className="flex items-center gap-2">
        <span className="text-xs text-slate-500 uppercase tracking-wider mr-1">
          Source
        </span>
        {SOURCE_OPTIONS.map((opt) => (
          <FilterButton
            key={opt.label}
            active={sourceFilter === opt.value}
            label={opt.label}
            onClick={() => setSourceFilter(opt.value)}
          />
        ))}
      </div>
    </div>
  );
}
