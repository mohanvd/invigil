import { describe, expect, it } from "vitest"

import { measuredResults, parseMeasured } from "../measured"
import { REQUIREMENTS, requirementStatus } from "../requirements"

describe("measured results", () => {
  it("bundles the numbers from docs/results, every requirement measured", () => {
    const report = measuredResults()
    expect(report).not.toBeNull()
    expect(report?.sample).toBe(false)
    expect(report?.requirements.map((r) => r.id)).toEqual([1, 2, 3, 4, 5, 6])
    for (const [i, r] of (report?.requirements ?? []).entries()) {
      expect(requirementStatus(REQUIREMENTS[i], r.value)).toBe("pass")
    }
  })

  it("refuses samples and malformed files", () => {
    expect(parseMeasured(null)).toBeNull()
    expect(parseMeasured({ sample: true, requirements: [], rssiByDistance: [] })).toBeNull()
    const report = measuredResults()
    expect(parseMeasured({ ...report, typeMatrix: { labels: ["toaster"], counts: [[1]] } })).toBeNull()
  })
})
