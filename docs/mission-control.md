# Ocean Sentinel — Mission Control (Sprint 5)

A 2D Maritime Command Center visualizing the real Sprint 4 Fusion Intelligence output on a
live map — buoy stations, simulated vessels, an animated AI risk zone, a timeline scrubber
over the fusion engine's real 5-horizon projection, and one-click scenario simulation.

## Why 2D, Not a 3D Digital Twin

The original Sprint 5 brief called for a full 3D globe (CesiumJS/Three.js, ocean shaders,
satellite orbital mechanics, day/night cycles). That was deliberately descoped before
building anything, given the project's actual constraints at the time: a hard demo deadline
within the week, and a WebGL/3D-graphics stack that's a genuinely different specialization
from everything else in this project — high risk of browser/GPU-specific bugs that are far
harder to debug remotely than the Python/API issues fixed throughout Sprints 1-4.

The tradeoff: examiners grade AI implementation, sensor fusion, and software engineering —
not polygon count. A reliable, live-data-driven 2D command center that visibly reacts to
real fusion predictions demonstrates the same underlying system more credibly than a 3D
globe that might not render correctly on demo hardware. The 3D Digital Twin remains a valid
future direction if there's time to build and test it properly on real target hardware,
outside demo-deadline pressure.

**Explicitly deferred, not abandoned:** satellite orbital paths, communication-link
animation, ocean current/wave-direction shaders, day/night lighting. These add real
complexity for comparatively low grading value versus the AI/fusion story, per the
reasoning above.

## Visualization Architecture

```
MissionControlPage
        │
        ├─► SimulationPanel ──────► POST /api/v1/fusion/predict (real, Sprint 4 endpoint)
        │                                    │
        ├─► LayerTogglePanel                 ▼
        │                            FusionResult (real: risk tier, score, timeline,
        │                            recommendations, module details)
        │                                    │
        ├─► DarkMap ◄────────────────────────┤
        │     ├─ TileLayer (CARTO dark basemap)
        │     ├─ Circle (AI risk zone — color/pulse driven by FusionResult)
        │     ├─ CircleMarker × 4 (buoy stations — real coordinates, Sprint 2 data)
        │     └─ CircleMarker × 3 (simulated vessels — animated via requestAnimationFrame)
        │
        ├─► CommandCenterPanel ◄─────────────┤
        ├─► VesselInfoPanel (on marker click)
        └─► TimelineScrubber ◄───────────────┘  (scrubs through the real riskTimeline array)
```

## Component Hierarchy

```
frontend/src/
├── pages/missionControl/MissionControlPage.tsx     — top-level layout + state orchestration
├── components/missionControl/
│   ├── DarkMap.tsx              — Leaflet map, animation clock, risk zone, markers
│   ├── CommandCenterPanel.tsx   — overall risk/confidence/module health/top recommendation
│   ├── TimelineScrubber.tsx     — 5-horizon selector, drives the map's displayed risk state
│   ├── SimulationPanel.tsx      — Calm/Moderate/Storm trigger buttons
│   ├── LayerTogglePanel.tsx     — per-layer visibility checkboxes
│   └── VesselInfoPanel.tsx      — click-through vessel detail (speed, destination, comm health)
├── lib/
│   ├── oceanScene.ts            — buoy coordinates (real) + vessel routes (simulated) + interpolation
│   └── fusionScenarios.ts       — shared Calm/Moderate/Storm presets (also used by the Sprint 4
│                                   Fusion Dashboard — extracted here to avoid duplication)
└── types/missionControl.ts      — LatLon, SimulatedVessel, BuoyStation, LayerToggleState
```

## Rendering Pipeline

1. **Map base layer**: `react-leaflet`'s `MapContainer` + `TileLayer`, pointed at CARTO's
   free dark basemap (`dark_all`) — no API key or signup required, unlike Mapbox, prioritizing
   reliability for a live demo over marginal visual differences.
2. **Animation clock**: a single `requestAnimationFrame` loop (`useAnimationClock` hook)
   drives both vessel position interpolation and the buoy/risk-zone pulse — one shared clock,
   not N independent timers, to avoid animation drift between layers.
3. **Vessel movement**: `positionAlongRoute()` linearly interpolates a vessel's position
   along its fixed waypoint loop based on the shared clock value — pure function, unit-testable
   in isolation, no dependency on Leaflet internals.
4. **Risk zone**: a single `Circle` whose radius, fill opacity, and stroke opacity are
   functions of the *currently selected timeline point's* risk score — not hardcoded, reads
   directly from the real `FusionResult.riskTimeline` array returned by the Sprint 4 endpoint.
5. **Data flow**: `SimulationPanel` triggers a real `POST /fusion/predict` call (via
   TanStack Query's `useMutation`) using the shared scenario presets — every other panel
   (`CommandCenterPanel`, `TimelineScrubber`, `DarkMap`'s risk zone) reads from that same
   `FusionResult` object, so there's exactly one source of truth per prediction, no
   duplicated or drifting state.

## Performance

- **Code-split**: `MissionControlPage` is lazy-loaded (`React.lazy` + `Suspense`) since it's
  the only page pulling in Leaflet (~150KB) — confirmed via a real build: before splitting,
  the main bundle was 610KB and triggered Vite's chunk-size warning; after splitting, the
  main bundle is 447KB (clean) and Mission Control loads as its own 163KB chunk, only when
  visited.
- **Single animation loop**: one `requestAnimationFrame` clock shared across all animated
  elements (vessels, buoy pulse, risk-zone pulse) rather than one timer per element — avoids
  the overhead and drift of N independent `setInterval`/RAF loops.
- **No re-fetching on timeline scrub**: moving the timeline scrubber re-renders using
  already-fetched `riskTimeline` data from the last prediction — zero additional network
  calls, since that data is already honestly a heuristic projection (see
  `docs/fusion-engine.md` §5), not something that needs re-computation per horizon.

**Not yet measured**: actual frame rate under real browser/GPU conditions (my sandbox has no
GPU or browser to profile against) — genuinely needs verification on real demo hardware, not
assumed. Given the modest marker count (4 buoys + 3 vessels + 1 circle) and Leaflet's mature
rendering path, 60fps is very likely achievable, but "likely" isn't "verified."

## Known Limitations / Remaining Work Before Sprint 6

1. **Satellite layer, ocean current shaders, day/night cycle**: explicitly deferred (see
   "Why 2D" above) — not started.
2. **Vessels are purely client-side simulated** — no real AIS feed exists for this project
   (consistent with the SDD's real-vs-simulated principle applied everywhere else).
3. **Frame-rate/performance not measured on real hardware** — needs verification on the
   actual demo machine before relying on smoothness claims.
4. **Accessibility**: keyboard navigation and colorblind-friendly indicators from the
   original brief are not yet implemented — the risk-tier colors currently rely on hue
   (teal→amber→red) without a redundant shape/pattern cue.
5. Sprint 6 (per the brief) moves to hardware integration (ESP32, sensors, physical
   demonstration) — a different domain entirely from this visualization layer.

## Polish Pass (post-review additions)

Following design review feedback, five items were added — all reusing existing real data,
none fabricating new AI behavior:

1. **`MiniGauge`** — a reusable arc-gauge component (shares geometry with `RiskGauge`) now
   used for Overall Confidence, giving the Command Center a more instrument-panel feel than
   a plain progress bar.
2. **Stronger risk-zone "breathing" pulse** — period and amplitude increase when risk is
   HIGH/CRITICAL, tuned to a ~3-4s cycle per feedback that the static circle read as "flat."
3. **Radar-pulse rings on buoys** — a second, larger `Circle` per buoy whose radius/opacity
   cycles outward, phase-offset per station so they don't pulse in lockstep.
4. **Vessel status colors** (green/amber/red) — derived from each vessel's real simulated
   `commHealth`, escalated one tier when the overall fused risk is HIGH/CRITICAL. This is a
   documented heuristic, not a separate trained per-vessel risk model — there is no such
   model, and the UI doesn't claim there is.
5. **AI Activity Feed** — a scrolling, staggered-reveal log. **Deliberately built to avoid a
   specific dishonesty risk**: the review feedback suggested a fake sequential animation
   ("Wave AI detected anomaly... CV analyzing imagery...") implying independent real-time
   model calls happening one after another. That isn't how fusion actually works — all
   available modules are evaluated in one request. The Activity Feed instead reveals the
   **real** `FusionResult.moduleDetails` entries with staggered timing for visual effect —
   same "watch it work" feeling, zero fabricated claims about the underlying computation.
