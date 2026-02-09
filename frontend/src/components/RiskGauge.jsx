export default function RiskGauge({ score = 0, size = 200 }) {
  const radius = 45;
  const circumference = 2 * Math.PI * radius;
  const clampedScore = Math.max(0, Math.min(100, score));
  const offset = circumference - (clampedScore / 100) * circumference;

  // Renk belirleme
  let strokeColor = 'stroke-emerald-500';
  let textColor = 'text-emerald-400';
  if (clampedScore >= 60) {
    strokeColor = 'stroke-red-500';
    textColor = 'text-red-400';
  } else if (clampedScore >= 30) {
    strokeColor = 'stroke-amber-500';
    textColor = 'text-amber-400';
  }

  return (
    <div className="flex flex-col items-center">
      <svg
        width={size}
        height={size}
        viewBox="0 0 100 100"
        className="transform -rotate-90"
      >
        {/* Arka plan daire */}
        <circle
          cx="50"
          cy="50"
          r={radius}
          fill="none"
          strokeWidth="8"
          className="stroke-slate-700"
        />
        {/* Ön plan daire (skor göstergesi) */}
        <circle
          cx="50"
          cy="50"
          r={radius}
          fill="none"
          strokeWidth="8"
          strokeLinecap="round"
          className={`gauge-circle ${strokeColor}`}
          style={{
            strokeDasharray: circumference,
            strokeDashoffset: offset,
          }}
        />
      </svg>

      {/* Ortadaki skor — SVG üzerine konumlandırılmış */}
      <div
        className="flex flex-col items-center justify-center"
        style={{ marginTop: -(size * 0.62) }}
      >
        <span className={`font-bold ${textColor}`} style={{ fontSize: size * 0.22 }}>
          {clampedScore}
        </span>
        <span className="text-slate-500 text-sm">/ 100</span>
      </div>

      {/* Spacer to compensate for negative margin */}
      <div style={{ height: size * 0.16 }} />
    </div>
  );
}
