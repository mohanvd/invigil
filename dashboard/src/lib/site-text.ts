export type Block =
  | { kind: "heading"; text: string }
  | { kind: "paragraph"; text: string }
  | { kind: "list"; items: string[] }

/**
 * The few Markdown forms docs/site-text.md uses: "## " headings, "- " list lines
 * and paragraphs. The "# " title and the paragraph under it (notes for editors)
 * are left out.
 */
export function parseSiteText(markdown: string): Block[] {
  const blocks: Block[] = []
  let started = false
  for (const raw of markdown.split(/\r?\n/)) {
    const line = raw.trim()
    if (line.startsWith("## ")) {
      started = true
      blocks.push({ kind: "heading", text: line.slice(3).trim() })
    } else if (!started || line === "") {
      continue
    } else if (line.startsWith("- ")) {
      const last = blocks[blocks.length - 1]
      if (last?.kind === "list") last.items.push(line.slice(2).trim())
      else blocks.push({ kind: "list", items: [line.slice(2).trim()] })
    } else {
      blocks.push({ kind: "paragraph", text: line })
    }
  }
  return blocks
}
