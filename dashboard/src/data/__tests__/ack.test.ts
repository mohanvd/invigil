import { describe, expect, it } from "vitest"

import { ACK_TOPIC, PRESENCE_TOPIC, startAcks, startPresence } from "../ack"
import { createHallStore } from "../store"
import type { Detection } from "../types"

const T0 = 1_760_000_000_000

function detection(ts: number, addr = "a91f03c2d4e8"): Detection {
  return { ts, node: "N1", addr, type: "phone", type_conf: 0.9, band: "near", band_conf: 0.8, rssi: -50 }
}

describe("startAcks", () => {
  it("acknowledges an alert once it is on screen, with the detection ts and both clocks", () => {
    const store = createHallStore({ notifyEveryMs: 0 })
    const sent: { topic: string; body: Record<string, unknown> }[] = []
    const frames: (() => void)[] = []
    startAcks(
      store,
      (topic, payload) => sent.push({ topic, body: JSON.parse(payload) }),
      () => T0 + 900,
      (cb) => frames.push(cb)
    )
    store.detection(detection(T0), T0 + 400)
    expect(sent).toHaveLength(0) // nothing before the frame is painted
    frames.splice(0).forEach((f) => f())
    expect(sent).toEqual([
      { topic: ACK_TOPIC, body: { ts: T0, node: "N1", addr: "a91f03c2d4e8", rx_ts: T0 + 400, shown_ts: T0 + 900 } },
    ])
  })

  it("acknowledges the next detection of the same device, and each detection only once", () => {
    const store = createHallStore({ notifyEveryMs: 0 })
    const sent: Record<string, unknown>[] = []
    const frames: (() => void)[] = []
    startAcks(store, (_t, p) => sent.push(JSON.parse(p)), () => T0, (cb) => frames.push(cb))
    store.detection(detection(T0), T0 + 300)
    frames.splice(0).forEach((f) => f())
    store.detection(detection(T0 + 1000), T0 + 1300)
    frames.splice(0).forEach((f) => f())
    store.setAlertState("a91f03c2d4e8", "acknowledged") // a snapshot with nothing new
    frames.splice(0).forEach((f) => f())
    expect(sent.map((a) => a.ts)).toEqual([T0, T0 + 1000])
  })

  it("does not acknowledge allowed devices, which raise no alert", () => {
    const store = createHallStore({ notifyEveryMs: 0 })
    const sent: unknown[] = []
    const frames: (() => void)[] = []
    startAcks(store, (_t, p) => sent.push(p), () => T0, (cb) => frames.push(cb))
    store.detection({ ...detection(T0), type: "allowed", type_conf: 1 }, T0 + 300)
    frames.splice(0).forEach((f) => f())
    expect(sent).toHaveLength(0)
  })
})

describe("startPresence", () => {
  it("sends the page and whether it is visible at once", () => {
    const sent: { topic: string; body: unknown }[] = []
    const stop = startPresence(
      (topic, payload) => sent.push({ topic, body: JSON.parse(payload) }),
      () => T0,
      () => "live",
      () => true
    )
    stop()
    expect(sent).toEqual([{ topic: PRESENCE_TOPIC, body: { ts: T0, page: "live", visible: true } }])
  })
})
