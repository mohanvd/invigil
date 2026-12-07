import { useEffect, useMemo, useState } from "react"
import type { ReactNode } from "react"

import { startAcks, startPresence } from "@/data/ack"
import { createDemoSource } from "@/data/demo-source"
import { createLiveSource } from "@/data/live-source"
import { createHallStore } from "@/data/store"

import { DEMO_ONLY, effectiveSource } from "./build"
import { DataContext } from "./data"
import { useSettings } from "./settings"

export function DataProvider({ children }: { children: ReactNode }) {
  const { settings, password } = useSettings()
  const [store] = useState(() => createHallStore())

  const kind = effectiveSource(settings.source, DEMO_ONLY)

  const source = useMemo(
    () =>
      kind === "live"
        ? createLiveSource({ url: settings.brokerUrl, username: settings.username, password })
        : createDemoSource(),
    [kind, settings.brokerUrl, settings.username, password]
  )

  useEffect(() => {
    store.reset()
    source.start(store)
    store.flush()
    // Live only: tell the live tests when alerts are on screen and that this page is open.
    const publish = source.publish?.bind(source)
    const stopAcks = publish ? startAcks(store, publish) : null
    const stopPresence = publish ? startPresence(publish) : null
    return () => {
      stopAcks?.()
      stopPresence?.()
      source.stop()
    }
  }, [store, source])

  const value = useMemo(() => ({ store, source }), [store, source])

  return <DataContext.Provider value={value}>{children}</DataContext.Provider>
}
