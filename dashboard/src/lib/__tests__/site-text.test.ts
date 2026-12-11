import { describe, expect, it } from "vitest"

import siteText from "../../../../docs/site-text.md?raw"
import { parseSiteText } from "../site-text"

describe("parseSiteText", () => {
  it("keeps headings, paragraphs and lists, and drops the editor notes", () => {
    const blocks = parseSiteText("# Title\n\nNotes for editors.\n\n## One\n\nText.\n\n- a\n- b\n\n## Two\nMore.")
    expect(blocks).toEqual([
      { kind: "heading", text: "One" },
      { kind: "paragraph", text: "Text." },
      { kind: "list", items: ["a", "b"] },
      { kind: "heading", text: "Two" },
      { kind: "paragraph", text: "More." },
    ])
  })

  it("reads docs/site-text.md", () => {
    const headings = parseSiteText(siteText).filter((b) => b.kind === "heading")
    expect(headings.length).toBeGreaterThanOrEqual(5)
  })
})
