import type { ReactNode } from 'react';

export function Chip({
  children,
  tone = 'slate',
}: {
  children: ReactNode;
  tone?: 'slate' | 'green' | 'teal' | 'amber' | 'red' | 'navy' | 'primary';
}) {
  return <span className={`chip ${tone === 'slate' ? '' : tone}`}>{children}</span>;
}

export function Banner({
  tone = 'navy',
  children,
}: {
  tone?: 'amber' | 'red' | 'teal' | 'green' | 'navy';
  children: ReactNode;
}) {
  const cls = tone === 'navy' ? 'status-banner' : `status-banner ${tone}`;
  return <div className={cls}>{children}</div>;
}

export function Kpi({
  label,
  value,
  sub,
  tone,
}: {
  label: string;
  value: string;
  sub?: string;
  tone?: 'teal' | 'amber' | 'red' | 'green';
}) {
  return (
    <div className={`kpi-tile ${tone ?? ''}`}>
      <div className="kpi-label">{label}</div>
      <div className="kpi-value">{value}</div>
      {sub ? <div className="kpi-sub">{sub}</div> : null}
    </div>
  );
}

export function Card({
  title,
  subtitle,
  top,
  children,
  extra,
}: {
  title?: string;
  subtitle?: string;
  top?: 'teal' | 'navy' | 'amber' | 'red' | 'green';
  children: ReactNode;
  extra?: ReactNode;
}) {
  const topCls = top ? `card-${top}-top` : '';
  return (
    <section className={`card ${topCls}`}>
      {(title || extra) && (
        <div className="card-header">
          <div>
            {title ? <h2 className="card-title">{title}</h2> : null}
            {subtitle ? <p className="card-subtitle">{subtitle}</p> : null}
          </div>
          {extra}
        </div>
      )}
      {children}
    </section>
  );
}
