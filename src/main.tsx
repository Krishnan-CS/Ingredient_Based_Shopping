import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import { App } from './ui/App.tsx'
import { sampleSource } from './sources/sampleSource.ts'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App source={sampleSource} />
  </StrictMode>,
)
