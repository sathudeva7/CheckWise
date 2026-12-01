// A simple horizontal bar chart (research R15: no chart library).
export function Bars({ data, label }: { data: { name: string; value: number }[]; label: string }) {
  const max = Math.max(1, ...data.map((d) => d.value));
  return (
    <figure className="bars" aria-label={label}>
      <figcaption>{label}</figcaption>
      {data.length === 0 ? <p className="muted">No tickets yet.</p> : null}
      {data.map((d) => (
        <div className="bar-row" key={d.name}>
          <span className="bar-name">{d.name}</span>
          <span className="bar-track">
            <span className="bar-fill" style={{ width: `${(d.value / max) * 100}%` }} />
          </span>
          <span className="bar-value">{d.value}</span>
        </div>
      ))}
    </figure>
  );
}
