import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { formatDate, type Interview } from '../services/interviews'

export default function TrendChart({ interviews }: { interviews: Interview[] }) {
  const data = interviews.map(item => ({ score: item.overall, date: formatDate(item.completed_at ?? item.created_at) }))
  return <div className="chart" role="img" aria-label={'Recent scores out of 10: ' + data.map(item => item.score).join(', ')}>
    <ResponsiveContainer width="100%" height={220}>
      <LineChart data={data}>
        <CartesianGrid stroke="var(--line)" vertical={false} />
        <XAxis dataKey="date" tick={{ fontSize: 10, fill: 'var(--muted)' }} />
        <YAxis width={30} domain={[0, 10]} tick={{ fontSize: 11, fill: 'var(--muted)' }} />
        <Tooltip contentStyle={{ backgroundColor: 'var(--surface)', color: 'var(--ink)', borderColor: 'var(--line)' }} />
        <Line type="monotone" dataKey="score" name="Score" stroke="var(--accent)" strokeWidth={3} dot={{ r: 4 }} />
      </LineChart>
    </ResponsiveContainer>
  </div>
}
