import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import { App } from './ui/App.tsx'
import { apiService } from './sources/apiSource.ts'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App service={apiService} />
  </StrictMode>,
)
