import { ChartScatterIcon, CloudIcon, Grid3x3Icon } from "lucide-react"
import { useCallback } from "react"

import { useSourceQuery } from "@/app/data"
import { RssiDistanceChart } from "@/components/invigil/charts"
import { ConfusionMatrix } from "@/components/invigil/confusion-matrix"
import { EmptyState } from "@/components/invigil/empty-state"
import { Metric, StatusChip } from "@/components/invigil/metric"
import { Page, Panel } from "@/components/page"
import { Skeleton } from "@/components/ui/skeleton"
import { measuredResults } from "@/data/measured"
import { REQUIREMENTS, requirementStatus } from "@/data/requirements"
import type { DataSource, ResultsReport } from "@/data/types"
import { formatDateTime } from "@/lib/format"

const NO_RUN = "No test run has been recorded. Run the tests, then python -m invigil results to bring their numbers here."
const SAMPLE_NOTE = "Sample data, not a measurement."

/** Marks a figure whose numbers are made up to show the layout. */
function SampleChip() {
  return (
    <span className="inline-flex h-5 shrink-0 items-center rounded-sm border border-dashed border-line-strong px-1.5 label-caps text-muted-foreground">
      Sample data
    </span>
  )
}

export function ResultsPage() {
  // Measured results come from docs/results and are the same in Demo and Live.
  // Demo falls back to its samples only when nothing has been measured.
  const load = useCallback((s: DataSource) => {
    const measured = measuredResults()
    return measured ? Promise.resolve(measured) : s.loadResults()
  }, [])
  const query = useSourceQuery(load)
  const loading = query.status === "loading"
  const report = query.status === "ready" ? query.value : null
  const sample = report?.sample ?? false
  const chip = sample ? <SampleChip /> : undefined

  return (
    <Page
      title="Results"
      description={
        sample
          ? "No test has been run yet, so every requirement is pending. The figures below are samples that only show the layout."
          : report
            ? `From ${report.name}, collected ${formatDateTime(report.generatedAt)}. Live trials with the unit and sessions the model never saw, against the six design requirements.`
            : "The six design requirements, each with its target and the value measured on held-out sessions."
      }
    >
      {REQUIREMENTS.map((requirement) => {
        if (loading) {
          return <Skeleton key={requirement.id} className="col-span-12 h-[150px] rounded-lg sm:col-span-6 xl:col-span-4" />
        }
        const result = report?.requirements.find((r) => r.id === requirement.id)
        const value = result?.value ?? null
        return (
          <Metric
            key={requirement.id}
            className="col-span-12 sm:col-span-6 xl:col-span-4"
            size="lg"
            label={`${requirement.id}. ${requirement.title}`}
            value={value === null ? null : value.toFixed(requirement.decimals)}
            unit={requirement.unit}
            target={requirement.target}
            status={requirementStatus(requirement, value)}
            hint={result?.note ?? "Not measured yet."}
          />
        )
      })}

      {report && !sample ? <RequirementsTable report={report} /> : null}
      {report && !sample ? <CloudPanel report={report} /> : null}

      <Panel
        className="col-span-12 xl:col-span-7"
        title="Device type confusion matrix"
        description="Rows are the true type, columns the predicted type."
        actions={chip}
      >
        {loading ? (
          <Skeleton className="h-56" />
        ) : report ? (
          <ConfusionMatrix
            matrix={report.typeMatrix}
            caption={
              sample
                ? `Figure (1) Device type. ${SAMPLE_NOTE}`
                : "Figure (1) Device type, counted in 5 s windows from held-out sessions."
            }
          />
        ) : (
          <EmptyState icon={<Grid3x3Icon />} title="No confusion matrix yet">
            The counts of true against predicted device type appear here. {NO_RUN}
          </EmptyState>
        )}
      </Panel>

      <Panel
        className="col-span-12 xl:col-span-5"
        title="Near / not-near confusion matrix"
        description="Rows are the true answer, columns the predicted one."
        actions={chip}
      >
        {loading ? (
          <Skeleton className="h-56" />
        ) : report ? (
          <ConfusionMatrix
            matrix={report.bandMatrix}
            caption={
              sample
                ? `Figure (2) Near / not near. ${SAMPLE_NOTE}`
                : "Figure (2) Near / not near, counted in 5 s windows from held-out sessions."
            }
          />
        ) : (
          <EmptyState icon={<Grid3x3Icon />} title="No confusion matrix yet">
            The counts of true against predicted near / not near appear here. {NO_RUN}
          </EmptyState>
        )}
      </Panel>

      <Panel
        className="col-span-12"
        title="RSSI by distance"
        description="One dot per labelled session: its median RSSI at the distance it was recorded."
        actions={chip}
      >
        {loading ? (
          <Skeleton className="h-72" />
        ) : report && report.rssiByDistance.length > 0 ? (
          <figure className="flex flex-col gap-3">
            <RssiDistanceChart points={report.rssiByDistance} />
            <figcaption className="text-[13px] text-muted-foreground">
              Figure (3) Median RSSI against distance from the unit. The shaded zones are near (under 1 m) and not near.
              {sample ? ` ${SAMPLE_NOTE}` : ""}
            </figcaption>
          </figure>
        ) : (
          <EmptyState icon={<ChartScatterIcon />} title="No calibration data yet">
            Each labelled session adds one dot: its median RSSI at its measured distance, over the near and not-near
            zones. {NO_RUN}
          </EmptyState>
        )}
      </Panel>
    </Page>
  )
}

function formatValue(value: number | null, decimals: number, unit: string): string {
  if (value === null) return "Not measured"
  return `${value.toFixed(decimals)} ${unit}`.replace(" %", "%")
}

/** DR1 to DR6 in one table, for a projector. */
function RequirementsTable({ report }: { report: ResultsReport }) {
  return (
    <Panel className="col-span-12" title="Design requirements" description="Target, result and status of each one." flush>
      <table className="w-full text-left text-[14px]">
        <thead className="border-b text-muted-foreground">
          <tr>
            <th className="px-4 py-2 font-medium">#</th>
            <th className="px-4 py-2 font-medium">Requirement</th>
            <th className="px-4 py-2 font-medium">Target</th>
            <th className="px-4 py-2 font-medium">Result</th>
            <th className="px-4 py-2 font-medium">Status</th>
          </tr>
        </thead>
        <tbody>
          {REQUIREMENTS.map((r) => {
            const value = report.requirements.find((x) => x.id === r.id)?.value ?? null
            return (
              <tr key={r.id} className="border-b last:border-b-0">
                <td className="px-4 py-2 data">DR{r.id}</td>
                <td className="px-4 py-2">{r.title}</td>
                <td className="px-4 py-2 text-muted-foreground">{r.target}</td>
                <td className="px-4 py-2 data">{formatValue(value, r.decimals, r.unit)}</td>
                <td className="px-4 py-2">
                  <StatusChip status={requirementStatus(r, value)} />
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </Panel>
  )
}

/** The alerts sent to the cloud broker through the bridge, once that test has run. */
function CloudPanel({ report }: { report: ResultsReport }) {
  const cloud = report.cloud ?? null
  return (
    <Panel
      className="col-span-12"
      title="Alerts to the cloud"
      description="Only the alerts leave the laptop: hashed address, type and near / not near, over TLS."
    >
      {cloud ? (
        <p className="text-[14px]">
          {cloud.received} of {cloud.alerts} alerts came back from the cloud broker.
          {cloud.medianBackS !== null
            ? ` Laptop to the cloud and back: median ${cloud.medianBackS.toFixed(2)} s, p95 ${(cloud.p95BackS ?? cloud.medianBackS).toFixed(2)} s.`
            : ""}
        </p>
      ) : (
        <EmptyState icon={<CloudIcon />} title="Cloud test not run yet">
          The bridge is built. Its live test, python -m invigil test cloud, runs with the unit and a banned
          device switched on, and its numbers appear here.
        </EmptyState>
      )}
    </Panel>
  )
}
