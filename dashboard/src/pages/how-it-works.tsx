import siteText from "../../../docs/site-text.md?raw"

import { Page, Panel } from "@/components/page"
import { parseSiteText } from "@/lib/site-text"
import type { Block } from "@/lib/site-text"

const BLOCKS = parseSiteText(siteText)

/** The blocks under each heading, so each section gets its own panel. */
function sections(blocks: Block[]): { title: string; body: Block[] }[] {
  const out: { title: string; body: Block[] }[] = []
  for (const block of blocks) {
    if (block.kind === "heading") out.push({ title: block.text, body: [] })
    else out[out.length - 1]?.body.push(block)
  }
  return out
}

export function HowItWorksPage() {
  return (
    <Page title="How it works" description="Invigil in a few minutes: the problem, the unit, the laptop and what was measured.">
      {sections(BLOCKS).map((section) => (
        <Panel key={section.title} className="col-span-12 lg:col-span-6" title={section.title}>
          <div className="flex flex-col gap-3 text-[15px] leading-6">
            {section.body.map((block, i) =>
              block.kind === "list" ? (
                <ul key={i} className="flex list-disc flex-col gap-1.5 pl-5">
                  {block.items.map((item) => (
                    <li key={item}>{item}</li>
                  ))}
                </ul>
              ) : block.kind === "paragraph" ? (
                <p key={i}>{block.text}</p>
              ) : null
            )}
          </div>
        </Panel>
      ))}
    </Page>
  )
}
