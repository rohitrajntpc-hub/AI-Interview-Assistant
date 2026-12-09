import { useState, type FormEvent } from 'react'
import { ArrowRight, Clock3, Code2, FileText, Gauge, Layers3 } from 'lucide-react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Empty, ErrorBox, Loading, PageHeading } from '../components/UI'
import { ResumeManager, useResumes } from '../components/ResumeManager'
import { api, errorText } from '../services/api'
import { difficulties, levels, roles, type Interview } from '../services/interviews'

export function useInterview(id: string | null) {
  return useQuery({ queryKey: ['interview', id], enabled: Boolean(id),
    queryFn: async () => (await api.get<Interview>('/interviews/' + id)).data })
}

function SetupForm({ previous }: { previous?: Interview }) {
  const resumes = useResumes()
  const navigate = useNavigate()
  const client = useQueryClient()
  const [resumeId, setResumeId] = useState(previous?.resume_id ?? '')
  const create = useMutation({
    mutationFn: async (data: Record<string, string | number | null>) => (await api.post<Interview>('/interviews/create', data)).data,
    onSuccess: row => {
      client.setQueryData(['interview', row.id], row)
      void client.invalidateQueries({ queryKey: ['history'] })
      void client.invalidateQueries({ queryKey: ['dashboard'] })
      navigate('/interview/' + row.id)
    },
  })

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const values = Object.fromEntries(new FormData(event.currentTarget))
    create.mutate({
      role: String(values.role), level: String(values.level), difficulty: String(values.difficulty),
      duration: Number(values.duration), resume_id: resumeId || null,
    })
  }

  return <div className="setup-grid">
    <section className="card">
      <div className="section-head"><h2>Session details</h2></div>
      {create.isError && <ErrorBox message={errorText(create.error)} />}
      <form className="form-stack" onSubmit={submit}>
        <label><span><Code2 size={17} aria-hidden /> Role</span><select name="role" defaultValue={previous?.role ?? 'Software Engineer'}>
          {roles.map(role => <option key={role}>{role}</option>)}</select></label>
        <div className="setup-fields">
          <label><span><Layers3 size={17} aria-hidden /> Level</span><select name="level" defaultValue={previous?.level ?? 'Entry'}>
            {levels.map(level => <option key={level}>{level}</option>)}</select></label>
          <label><span><Gauge size={17} aria-hidden /> Difficulty</span><select name="difficulty" defaultValue={previous?.difficulty ?? 'Medium'}>
            {difficulties.map(difficulty => <option key={difficulty}>{difficulty}</option>)}</select></label>
        </div>
        <label><span><Clock3 size={17} aria-hidden /> Duration</span><select name="duration" defaultValue={previous?.duration ?? 15}>
          {[10, 15, 20, 30, 45].map(duration => <option key={duration} value={duration}>{duration} minutes</option>)}</select></label>
        <label><span><FileText size={17} aria-hidden /> Resume</span><select value={resumeId}
          onChange={event => setResumeId(event.target.value)} disabled={resumes.isPending || resumes.isError}>
          <option value="">Continue without a resume</option>
          {resumes.data?.map(row => <option key={row.id} value={row.id}>{row.filename}</option>)}</select></label>
        <button className="button primary" disabled={create.isPending || Boolean(resumeId && !resumes.data?.some(row => row.id === resumeId))}>
          {create.isPending ? 'Preparing…' : 'Create interview'} <ArrowRight size={18} aria-hidden />
        </button>
      </form>
    </section>
    <ResumeManager onUploaded={row => setResumeId(row.id)} onRemoved={id => { if (resumeId === id) setResumeId('') }} />
  </div>
}

export function Setup() {
  const [params] = useSearchParams()
  const retry = params.get('retry')
  const previous = useInterview(retry)
  return <>
    <PageHeading title="Start Interview" description="Set a role and pace for your practice session." />
    {retry && previous.isPending ? <Loading /> :
      retry && previous.isError ? <><ErrorBox message={errorText(previous.error)} retry={() => previous.refetch()} /> <Link className="button secondary" to="/interviews/new">Set up a new interview</Link></> :
      <SetupForm key={retry ?? 'new'} previous={previous.data} />}
  </>
}

export function Ready() {
  const id = useParams().id ?? null
  const interview = useInterview(id)
  if (interview.isPending) return <Loading />
  if (interview.isError) return <ErrorBox message={errorText(interview.error)} retry={() => interview.refetch()} />
  return <><PageHeading title={interview.data.role + ' interview'} />
    <Empty title="Your session is ready" detail={interview.data.level + ' · ' + interview.data.difficulty + ' · ' + interview.data.duration + ' minutes'} action="My Interviews" to="/interviews" /></>
}
