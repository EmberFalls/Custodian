import { formatBytes, formatDecimal, formatNumber } from "../../runtime";
import type { useRuntimeTelemetry } from "../../hooks/useRuntimeTelemetry";
import type { RuntimeMetrics } from "../../types";
import { KeyValue, MetricCard, Sparkline } from "../Visuals";

const latencyStages = [
  ["parse", "Parsing"],
  ["flow", "Flow update"],
  ["features", "Features"],
  ["inference", "Inference"],
  ["evidence", "Evidence"],
] as const;

interface PerformancePageProps {
  runtime: ReturnType<typeof useRuntimeTelemetry>;
}

export function PerformancePage({ runtime }: PerformancePageProps) {
  const metrics = runtime.metrics;
  const latency = metrics?.latency_ms.total_pipeline;
  const processing = runtime.status?.replay_running
    ? metrics?.processing_rates
    : metrics?.average_processing_rates;

  return (
    <div className="dash-page">
      {/* Hero metric cards with Fortexa bar sparklines & tones (Zero Emojis) */}
      <section className="dash-perf-hero">
        <MetricCard
          label="PROCESSING THROUGHPUT"
          value={formatDecimal(processing?.mbps ?? 0)}
          unit="Mbps"
          detail={
            runtime.status?.replay_running
              ? "Current processing interval"
              : "Last replay average"
          }
          history={runtime.history.map((p) => p.mbps)}
          tone="purple"
        />
        <MetricCard
          label="PACKET RATE"
          value={formatDecimal(processing?.packets_per_second ?? 0)}
          unit="/ sec"
          detail="Frames through parse stage per second"
          history={runtime.history.map((p) => p.packetsPerSecond)}
          tone="teal"
        />
        <MetricCard
          label="NEW FLOW RATE"
          value={formatDecimal(processing?.flows_per_second ?? 0)}
          unit="/ sec"
          detail="Distinct flow sessions, not packet updates"
          history={runtime.history.map((p) => p.flowsPerSecond)}
          tone="orange"
        />
        <MetricCard
          label="P50 PIPELINE"
          value={latency ? formatDecimal(latency.p50) : "—"}
          unit="ms"
          detail="Snapshot to decision median latency"
          tone="pink"
        />
        <MetricCard
          label="P95 PIPELINE"
          value={latency ? formatDecimal(latency.p95) : "—"}
          unit="ms"
          detail="95th percentile including batch wait"
          tone="purple"
        />
      </section>

      {/* Resource and throughput histories: these values come directly from telemetry samples. */}
      <section className="dash-performance-charts" aria-label="Performance telemetry charts">
        <PerformanceTrend
          label="Throughput"
          value={`${formatDecimal(processing?.mbps ?? 0)} Mbps`}
          detail="Processing throughput per backend telemetry sample"
          values={runtime.history.map((point) => point.mbps)}
          tone="cyan"
        />
        <PerformanceTrend
          label="CPU"
          value={`${formatDecimal(metrics?.cpu_percent ?? 0)}%`}
          detail="Custodian process CPU sampled by the local runtime"
          values={runtime.history.map((point) => point.cpuPercent)}
          tone="amber"
        />
        <PerformanceTrend
          label="Memory"
          value={formatBytes(metrics?.memory_bytes ?? 0)}
          detail="Custodian process memory sampled by the local runtime"
          values={runtime.history.map((point) => point.memoryBytes)}
          tone="violet"
        />
      </section>

      <section className="dash-perf-grid">
        <PipelineLatencyBreakdown latency={metrics?.latency_ms} />
        <section className="panel dash-resource-panel">
          <div className="eyebrow">LOCAL PROCESS RESOURCES</div>
          <h2>Measured replay</h2>
          <div className="dash-resource-grid">
            <KeyValue label="CPU">{formatDecimal(metrics?.cpu_percent ?? 0)}%</KeyValue>
            <KeyValue label="MEMORY">{formatBytes(metrics?.memory_bytes ?? 0)}</KeyValue>
            <KeyValue label="ELAPSED">{formatDecimal(metrics?.elapsed_seconds ?? 0)} s</KeyValue>
            <KeyValue label="ACTIVE PROCESSING">
              {formatDecimal(metrics?.active_seconds ?? 0)} s
            </KeyValue>
            <KeyValue label="ORIGINAL CAPTURE AVERAGE">
              {metrics?.observed_average_mbps != null
                ? `${formatDecimal(metrics.observed_average_mbps, 4)} Mbps`
                : "Unavailable"}
            </KeyValue>
            <KeyValue label="FEATURE SNAPSHOTS">
              {formatNumber(metrics?.feature_vectors ?? 0)}
            </KeyValue>
            <KeyValue label="INFERENCE VECTORS">
              {formatNumber(metrics?.inference_vectors ?? 0)}
            </KeyValue>
            <KeyValue label="EVIDENCE DECISIONS">
              {formatNumber(metrics?.evidence_decisions ?? 0)}
            </KeyValue>
          </div>
        </section>
      </section>

    </div>
  );
}

function PerformanceTrend({
  label,
  value,
  detail,
  values,
  tone,
}: {
  label: string;
  value: string;
  detail: string;
  values: number[];
  tone: "cyan" | "violet" | "amber";
}) {
  return (
    <section className="panel dash-performance-trend">
      <div className="eyebrow">{label}</div>
      <strong className="dash-performance-trend__value">{value}</strong>
      <Sparkline values={values} label={`${label} across backend telemetry samples`} tone={tone} />
      <p>{detail}</p>
    </section>
  );
}

function PipelineLatencyBreakdown({ latency }: { latency: RuntimeMetrics["latency_ms"] | undefined }) {
  const total = latency?.total_pipeline;
  return (
    <section className="panel dash-latency-breakdown">
      <div className="panel__heading">
        <div>
          <div className="eyebrow">PIPELINE LATENCY BREAKDOWN</div>
          <h2>Measured median stage timing</h2>
        </div>
        <span className="muted font-mono">P50</span>
      </div>
      <dl className="latency-rows">
        {latencyStages.map(([id, label]) => (
          <div key={id}>
            <dt>{label}</dt>
            <dd>{latency?.[id] ? `${formatDecimal(latency[id]?.p50 ?? 0, 2)} ms` : "—"}</dd>
          </div>
        ))}
        <div className="latency-rows__total">
          <dt>Total pipeline</dt>
          <dd>{total ? `${formatDecimal(total.p50, 2)} ms` : "—"}</dd>
        </div>
      </dl>
      <p className="panel-note">P95 pipeline latency: {total ? `${formatDecimal(total.p95, 2)} ms` : "—"}.</p>
    </section>
  );
}
