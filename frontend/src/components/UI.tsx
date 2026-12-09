import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { AlertTriangle, Bot, LoaderCircle } from 'lucide-react'

export function Brand() {
  return <div className="brand"><span className="brand-icon"><Bot size={23} aria-hidden /></span><span>Interview<span className="brand-ai">AI</span></span></div>
}

export function Loading({ text = 'Loading…' }: { text?: string }) {
  return <div className="state" role="status"><LoaderCircle className="animate-spin" size={22} />{text}</div>
}

export function ErrorBox({ message, retry }: { message: string; retry?: () => void }) {
  return <div className="error" role="alert"><AlertTriangle size={18} aria-hidden /> <span>{message}</span>{retry && <button className="button secondary small" onClick={retry}>Retry</button>}</div>
}

export function DemoBadge() {
  return <span className="demo-badge">Demo mode – not real AI evaluation</span>
}

export function PageHeading({ title, description, action }: { title: string; description?: string; action?: ReactNode }) {
  return <div className="page-heading"><div><h1>{title}</h1>{description && <p>{description}</p>}</div>{action}</div>
}

export function Empty({ title, detail, action, to }: { title: string; detail: string; action?: string; to?: string }) {
  return <div className="card empty"><h2>{title}</h2><p>{detail}</p>{action && to && <Link className="button primary" to={to}>{action}</Link>}</div>
}
