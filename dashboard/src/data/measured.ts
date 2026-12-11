import raw from "./measured-results.json"
import { BANDS, DEVICE_TYPES } from "./types"
import type { ResultsReport } from "./types"

/**
 * The measured results, written by `python -m invigil results` from the CSV files
 * in docs/results and bundled with the dashboard. They are the same numbers as the
 * live tests' report.md. null when the file holds no usable report.
 */
export function parseMeasured(value: unknown): ResultsReport | null {
  if (typeof value !== "object" || value === null) return null
  const r = value as Partial<ResultsReport>
  if (r.sample !== false || !Array.isArray(r.requirements) || !Array.isArray(r.rssiByDistance)) return null
  if (!r.typeMatrix || !r.bandMatrix) return null
  const typesOk = r.typeMatrix.labels.every((l) => (DEVICE_TYPES as readonly string[]).includes(l))
  const bandsOk = r.bandMatrix.labels.every((l) => (BANDS as readonly string[]).includes(l))
  if (!typesOk || !bandsOk) return null
  return r as ResultsReport
}

const MEASURED = parseMeasured(raw)

export function measuredResults(): ResultsReport | null {
  return MEASURED
}
