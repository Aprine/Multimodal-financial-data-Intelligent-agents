import { Area, AreaChart, CartesianGrid, Cell, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'

export function TrendChart({ data, color = '#715cff', height = 96 }: { data: Array<{ date: string; value: number }>; color?: string; height?: number }) {
  return (
    <ResponsiveContainer width="100%" height={height}>
      <AreaChart data={data} margin={{ top: 6, right: 2, left: -28, bottom: 0 }}>
        <defs>
          <linearGradient id={`trend-${color.slice(1)}`} x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor={color} stopOpacity={.34} /><stop offset="100%" stopColor={color} stopOpacity={0} /></linearGradient>
        </defs>
        <CartesianGrid vertical={false} stroke="#232638" strokeDasharray="3 6" />
        <XAxis dataKey="date" tick={{ fill: '#59647b', fontSize: 9 }} axisLine={false} tickLine={false} minTickGap={28} />
        <YAxis tick={{ fill: '#59647b', fontSize: 9 }} axisLine={false} tickLine={false} domain={['auto', 'auto']} />
        <Tooltip contentStyle={{ background: '#111420', border: '1px solid #2b3044', borderRadius: 9, fontSize: 11 }} labelStyle={{ color: '#8e98aa' }} />
        <Area type="monotone" dataKey="value" stroke={color} strokeWidth={2} fill={`url(#trend-${color.slice(1)})`} dot={false} activeDot={{ r: 3, fill: color }} />
      </AreaChart>
    </ResponsiveContainer>
  )
}

export function RelationDonut({ data }: { data: Array<{ name: string; value: number; color: string }> }) {
  return (
    <div className="donut-wrap">
      <ResponsiveContainer width={126} height={126}>
        <PieChart><Pie data={data} dataKey="value" innerRadius={41} outerRadius={55} paddingAngle={3} stroke="none">{data.map((item) => <Cell key={item.name} fill={item.color} />)}</Pie></PieChart>
      </ResponsiveContainer>
      <div className="donut-center"><strong>100%</strong><span>关系覆盖</span></div>
    </div>
  )
}
