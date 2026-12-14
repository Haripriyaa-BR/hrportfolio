// Decorative speech-signal line (the research is about speech recognition).
// Pure SVG, no inline styles, so it works under a strict CSP.
const bars = Array.from({ length: 64 }, (_, i) => {
  const x = i / 63;
  const env = Math.sin(Math.PI * x) ** 1.4;
  const h = 6 + env * (18 + 22 * Math.abs(Math.sin(i * 1.7) * Math.cos(i * 0.45)));
  return { x: 8 + i * 12, h };
});

export function Waveform() {
  return (
    <svg className="wave" viewBox="0 0 780 100" role="img" aria-label="Stylised speech waveform">
      {bars.map((b, i) => (
        <rect key={i} x={b.x} y={50 - b.h} width="6" height={b.h * 2} rx="3" className={i % 9 === 0 ? "hot" : ""} />
      ))}
    </svg>
  );
}
