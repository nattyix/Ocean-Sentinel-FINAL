import { Suspense, lazy } from 'react'
import { Routes, Route } from 'react-router-dom'
import { AppLayout } from '@/components/layout/AppLayout'
import { Loading } from '@/components/ui/Loading'
import { DashboardPage } from '@/pages/DashboardPage'
import { PlaceholderPage } from '@/pages/PlaceholderPage'
import { WaveDashboardPage } from '@/pages/WaveDashboardPage'
import { GeomagneticDashboardPage } from '@/pages/GeomagneticDashboardPage'
import { CommunicationDashboardPage } from '@/pages/CommunicationDashboardPage'
import { ImageGalleryPage } from '@/pages/ImageGalleryPage'
import { DataQualityDashboardPage } from '@/pages/DataQualityDashboardPage'
import { WaveAIPage } from '@/pages/ai/WaveAIPage'
import { GeomagneticAIPage } from '@/pages/ai/GeomagneticAIPage'
import { CommunicationAIPage } from '@/pages/ai/CommunicationAIPage'
import { ComputerVisionAIPage } from '@/pages/ai/ComputerVisionAIPage'
import { AIPerformanceDashboardPage } from '@/pages/ai/AIPerformanceDashboardPage'
import { FusionDashboardPage } from '@/pages/fusion/FusionDashboardPage'
import { HardwarePage } from '@/pages/hardware/HardwarePage'

// Lazy-loaded: Mission Control pulls in Leaflet (~150kB), the heaviest
// single addition in Sprint 5. Code-splitting it out keeps the initial
// bundle lean for every other page — addresses the Sprint 5 "lazy loading"
// performance requirement concretely rather than just asserting it's done.
const MissionControlPage = lazy(() =>
  import('@/pages/missionControl/MissionControlPage').then((m) => ({
    default: m.MissionControlPage,
  })),
)

export function App() {
  return (
    <AppLayout>
      <Routes>
        <Route path="/" element={<DashboardPage />} />
        <Route
          path="/mission-control"
          element={
            <Suspense fallback={<Loading fullscreen label="Loading Mission Control" />}>
              <MissionControlPage />
            </Suspense>
          }
        />
        <Route path="/stations" element={<PlaceholderPage title="Stations" />} />
        <Route path="/sentinel-log" element={<PlaceholderPage title="Sentinel Log" />} />
        <Route path="/model-insights" element={<PlaceholderPage title="Model Insights" />} />
        <Route path="/data/wave" element={<WaveDashboardPage />} />
        <Route path="/data/geomagnetic" element={<GeomagneticDashboardPage />} />
        <Route path="/data/communication" element={<CommunicationDashboardPage />} />
        <Route path="/data/images" element={<ImageGalleryPage />} />
        <Route path="/data/quality" element={<DataQualityDashboardPage />} />
        <Route path="/ai/wave" element={<WaveAIPage />} />
        <Route path="/ai/geomagnetic" element={<GeomagneticAIPage />} />
        <Route path="/ai/communication" element={<CommunicationAIPage />} />
        <Route path="/ai/cv" element={<ComputerVisionAIPage />} />
        <Route path="/ai/performance" element={<AIPerformanceDashboardPage />} />
        <Route path="/fusion" element={<FusionDashboardPage />} />
        <Route path="/hardware" element={<HardwarePage />} />
      </Routes>
    </AppLayout>
  )
}
