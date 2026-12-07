import type { HallStore } from "./store"

/** Topics the dashboard publishes, from docs/contract.md (Dashboard messages). */
export const ACK_TOPIC = "invigil/dashboard/ack"
export const PRESENCE_TOPIC = "invigil/dashboard/presence"
export const PRESENCE_EVERY_MS = 2000

type Publish = (topic: string, payload: string) => void

/**
 * Tell the broker each time a detection is on screen, so the live tests can
 * measure the real alert latency (design requirement 4): the time the alert
 * was drawn minus the time of the last reading the detection used.
 *
 * The store publishes a snapshot, the page renders it, and the ack is sent on
 * the next animation frame, which is after React has painted that snapshot.
 * Every alert whose latest detection has not been acknowledged yet gets one
 * ack, so a device that is still there is acknowledged again at each decision.
 */
export function startAcks(
  store: HallStore,
  publish: Publish,
  now: () => number = Date.now,
  nextFrame: (cb: () => void) => void = (cb) => requestAnimationFrame(() => cb())
): () => void {
  const sent = new Map<string, number>() // alert id -> lastTs already acknowledged
  let stopped = false

  const unsubscribe = store.subscribe(() => {
    const pending = store.getSnapshot().alerts.filter((a) => sent.get(a.id) !== a.lastTs)
    if (pending.length === 0) return
    for (const a of pending) sent.set(a.id, a.lastTs)
    nextFrame(() => {
      if (stopped) return
      const shownTs = now()
      for (const a of pending) {
        publish(
          ACK_TOPIC,
          JSON.stringify({ ts: a.lastTs, node: a.node, addr: a.addr, rx_ts: a.lastRxTs, shown_ts: shownTs })
        )
      }
    })
  })

  return () => {
    stopped = true
    unsubscribe()
  }
}

/** Say every 2 s that the dashboard is open, and which page it shows. */
export function startPresence(
  publish: Publish,
  now: () => number = Date.now,
  page: () => string = () => window.location.hash.replace(/^#\/?/, "") || "live",
  visible: () => boolean = () => document.visibilityState === "visible"
): () => void {
  const send = () =>
    publish(PRESENCE_TOPIC, JSON.stringify({ ts: now(), page: page().slice(0, 32) || "live", visible: visible() }))
  send()
  const timer = setInterval(send, PRESENCE_EVERY_MS)
  return () => clearInterval(timer)
}
