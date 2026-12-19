import { useTranslation } from "react-i18next";

/** Teach-me illustrations (§7.1.6): one simple picture per concept, in the theme's colours. */
const A = "var(--color-accent)";
const B = "var(--color-warn)";
const M = "var(--text-muted, #888)";

function bell(cx: number, w: number, h: number, base = 100) {
  const pts = Array.from({ length: 41 }, (_, i) => {
    const x = cx - 2.5 * w + (i * 5 * w) / 40;
    const y = base - h * Math.exp(-(((x - cx) / w) ** 2) / 2);
    return `${x.toFixed(1)},${y.toFixed(1)}`;
  });
  return `M${pts.join(" L")}`;
}

const PICTURES: Record<string, React.ReactNode> = {
  descriptives: (
    <>
      <path d={bell(120, 28, 70)} fill="none" stroke={A} strokeWidth={3} />
      <line x1={120} y1={22} x2={120} y2={100} stroke={B} strokeWidth={2} strokeDasharray="4 3" />
      <line
        x1={92}
        y1={70}
        x2={148}
        y2={70}
        stroke={M}
        strokeWidth={2}
        markerEnd="url(#arr)"
        markerStart="url(#arr)"
      />
      <line x1={20} y1={100} x2={220} y2={100} stroke={M} />
    </>
  ),
  visualization: (
    <>
      {[30, 55, 80, 60, 38, 22].map((h, i) => (
        <rect key={i} x={40 + i * 28} y={100 - h} width={24} height={h} rx={2} fill={A} opacity={0.85} />
      ))}
      <line x1={30} y1={100} x2={220} y2={100} stroke={M} />
    </>
  ),
  comparison: (
    <>
      <path d={bell(95, 22, 70)} fill={A} fillOpacity={0.25} stroke={A} strokeWidth={2.5} />
      <path d={bell(145, 22, 70)} fill={B} fillOpacity={0.25} stroke={B} strokeWidth={2.5} />
      <line
        x1={95}
        y1={18}
        x2={145}
        y2={18}
        stroke={M}
        strokeWidth={2}
        markerEnd="url(#arr)"
        markerStart="url(#arr)"
      />
      <line x1={20} y1={100} x2={220} y2={100} stroke={M} />
    </>
  ),
  association: (
    <>
      {[
        [40, 30, 0.9],
        [100, 30, 0.35],
        [40, 66, 0.35],
        [100, 66, 0.9],
      ].map(([x, y, o], i) => (
        <rect key={i} x={x + 40} y={y - 14} width={56} height={32} rx={4} fill={A} opacity={o} />
      ))}
      <text x={60} y={40} fontSize={11} fill={M} textAnchor="end">
        A
      </text>
      <text x={60} y={76} fontSize={11} fill={M} textAnchor="end">
        B
      </text>
    </>
  ),
  regression: (
    <>
      {[
        [40, 88],
        [62, 80],
        [80, 72],
        [98, 76],
        [118, 60],
        [140, 56],
        [158, 44],
        [180, 40],
        [200, 30],
      ].map(([x, y], i) => (
        <circle key={i} cx={x} cy={y} r={4} fill={A} opacity={0.8} />
      ))}
      <line x1={30} y1={94} x2={212} y2={24} stroke={B} strokeWidth={3} />
      <line x1={30} y1={100} x2={220} y2={100} stroke={M} />
    </>
  ),
  reliability: (
    <>
      <circle cx={180} cy={60} r={22} fill={A} opacity={0.25} stroke={A} strokeWidth={2} />
      {[24, 48, 72, 96].map((y, i) => (
        <g key={i}>
          <rect x={30} y={y - 9} width={50} height={18} rx={4} fill={i === 2 ? B : A} opacity={0.85} />
          <line x1={82} y1={y} x2={156} y2={60 + (y - 60) * 0.3} stroke={i === 2 ? B : A} strokeWidth={2} />
        </g>
      ))}
    </>
  ),
  reproducibility: (
    <>
      {[30, 100, 170].map((x, i) => (
        <rect key={i} x={x} y={44} width={46} height={32} rx={6} fill="none" stroke={A} strokeWidth={2.5} />
      ))}
      <line x1={76} y1={60} x2={98} y2={60} stroke={M} strokeWidth={2} markerEnd="url(#arr)" />
      <line x1={146} y1={60} x2={168} y2={60} stroke={M} strokeWidth={2} markerEnd="url(#arr)" />
      <path
        d="M193 80 q0 22 -40 22 h-80 q-30 0 -30 -18"
        fill="none"
        stroke={B}
        strokeWidth={2}
        strokeDasharray="5 4"
        markerEnd="url(#arr)"
      />
    </>
  ),
};

export function TeachMe({ concept, className = "" }: { concept: string; className?: string }) {
  const { t } = useTranslation();
  const picture = PICTURES[concept] ?? PICTURES.descriptives;
  return (
    <figure className={className}>
      <svg viewBox="0 0 240 120" role="img" aria-labelledby={`teach-${concept}`} className="h-auto w-full">
        <title id={`teach-${concept}`}>{t(`academy.illustrations.${concept}`)}</title>
        <defs>
          <marker
            id="arr"
            viewBox="0 0 10 10"
            refX="9"
            refY="5"
            markerWidth="6"
            markerHeight="6"
            orient="auto-start-reverse"
          >
            <path d="M0 0 L10 5 L0 10 z" fill={M} />
          </marker>
        </defs>
        {picture}
      </svg>
      <figcaption className="mt-1 text-xs text-muted">{t(`academy.illustrations.${concept}`)}</figcaption>
    </figure>
  );
}
