import type { EvaluationSource } from '../services/interviews'
import { useState, type FormEvent } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { FileUp, Trash2 } from 'lucide-react'
import { DemoBadge, ErrorBox, Loading } from './UI'
import { api, errorText } from '../services/api'

export type Resume = {
  id: string; filename: string; source: EvaluationSource; created_at: string
  details: { name: string | null; skills: string[]; projects: string[]; experience: string[]; education: string[]; languages: string[] }
}

export function useResumes() {
  return useQuery({ queryKey: ['resumes'], queryFn: async () => (await api.get<Resume[]>('/resume')).data })
}

export function ResumeManager({ onUploaded, onRemoved }: { onUploaded?: (row: Resume) => void; onRemoved?: (id: string) => void }) {
  const resumes = useResumes()
  const client = useQueryClient()
  const [file, setFile] = useState<File>()
  const [fileVersion, setFileVersion] = useState(0)
  const [validation, setValidation] = useState('')
  const [pendingDelete, setPendingDelete] = useState('')
  const upload = useMutation({
    mutationFn: async (value: File) => {
      const form = new FormData()
      form.append('file', value)
      return (await api.post<Resume>('/resume/upload', form)).data
    },
    onSuccess: row => {
      client.setQueryData<Resume[]>(['resumes'], old => [row, ...(old ?? [])])
      onUploaded?.(row)
      setFile(undefined)
      setFileVersion(value => value + 1)
      void client.invalidateQueries({ queryKey: ['resumes'] })
    },
  })
  const remove = useMutation({
    mutationFn: (id: string) => api.delete('/resume/' + id),
    onSuccess: (_, id) => {
      client.setQueryData<Resume[]>(['resumes'], old => old?.filter(row => row.id !== id))
      onRemoved?.(id)
      setPendingDelete('')
      void client.invalidateQueries({ queryKey: ['resumes'] })
      void client.invalidateQueries({ queryKey: ['interview'] })
    },
  })

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setValidation('')
    if (!file) return
    if (!file.name.toLowerCase().endsWith('.pdf') || file.size > 5 * 1024 * 1024) {
      setValidation('Choose a PDF no larger than 5 MB.')
      return
    }
    upload.mutate(file)
  }

  return <section className="card resume-panel">
    <div className="section-head"><h2><FileUp size={20} aria-hidden /> Resumes</h2></div>
    <p className="muted">Upload a text-based PDF up to 5 MB to personalize questions.</p>
    <form className="form-stack mt-4" onSubmit={submit}>
      <label>Resume PDF<input key={fileVersion} type="file" accept="application/pdf,.pdf"
        onChange={event => { setFile(event.target.files?.[0]); setValidation(''); upload.reset() }} /></label>
      <button className="button secondary" disabled={!file || upload.isPending}>{upload.isPending ? 'Reading resume…' : 'Upload resume'}</button>
    </form>
    {validation && <ErrorBox message={validation} />}
    {upload.isError && <ErrorBox message={errorText(upload.error)} />}
    {upload.isSuccess && <p className="notice mt-4" role="status">Resume uploaded.</p>}
    {resumes.isPending && <Loading text="Loading resumes…" />}
    {resumes.isError && <ErrorBox message={errorText(resumes.error)} retry={() => resumes.refetch()} />}
    {remove.isError && <ErrorBox message={errorText(remove.error)} />}
    {resumes.data?.length === 0 && <p className="muted mt-4">No saved resumes.</p>}
    <ul className="resume-list">
      {resumes.data?.map(row => <li key={row.id}>
        <details><summary>{row.filename}</summary>
          {row.source === 'mock' && <DemoBadge />}
          {row.details.name && <p>{row.details.name}</p>}
          {Object.entries(row.details).filter((entry): entry is [string, string[]] => Array.isArray(entry[1]) && entry[1].length > 0)
            .map(([label, items]) => <div key={label}><strong className="capitalize">{label}</strong><p>{items.join(' · ')}</p></div>)}
          {!row.details.name && Object.values(row.details).every(value => !value?.length) && <p>No structured fields were found.</p>}
        </details>
        {pendingDelete === row.id ? <div className="button-row"><button className="button secondary small" onClick={() => setPendingDelete('')}>Cancel</button>
          <button className="button danger small" disabled={remove.isPending} onClick={() => remove.mutate(row.id)}>Delete resume</button></div> :
          <button className="icon-button" aria-label={'Delete ' + row.filename} onClick={() => { remove.reset(); setPendingDelete(row.id) }}><Trash2 size={17} aria-hidden /></button>}
      </li>)}
    </ul>
  </section>
}
