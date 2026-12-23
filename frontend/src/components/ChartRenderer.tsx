import React from 'react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';

const PALETTE = ['#1d4ed8', '#0f766e', '#d97706', '#475569', '#be123c', '#7c3aed', '#0369a1'];

interface ChartRendererProps {
  type: string;
  data: any[];
  height?: number;
  xKey?: string;
  yKey?: string;
}

export const ChartRenderer: React.FC<ChartRendererProps> = ({
  type,
  data,
  height = 240,
  xKey = 'name',
  yKey = 'value',
}) => {
  if (!data || !data.length) {
    return (
      <div className="flex items-center justify-center text-xs text-slate-400" style={{ height }}>
        No visualization data available.
      </div>
    );
  }

  return (
    <div style={{ width: '100%', height }}>
      <ResponsiveContainer>
        {type === 'line' ? (
          <LineChart data={data} margin={{ top: 8, right: 16, left: 0, bottom: 4 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
            <XAxis dataKey={xKey} tick={{ fontSize: 11, fill: '#64748b' }} />
            <YAxis tick={{ fontSize: 11, fill: '#64748b' }} />
            <Tooltip contentStyle={{ fontSize: 12, borderColor: '#cbd5e1' }} />
            <Line type="monotone" dataKey={yKey} stroke="#1d4ed8" strokeWidth={2} dot={{ r: 3 }} />
          </LineChart>
        ) : type === 'area' ? (
          <AreaChart data={data} margin={{ top: 8, right: 16, left: 0, bottom: 4 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
            <XAxis dataKey={xKey} tick={{ fontSize: 11, fill: '#64748b' }} />
            <YAxis tick={{ fontSize: 11, fill: '#64748b' }} />
            <Tooltip contentStyle={{ fontSize: 12, borderColor: '#cbd5e1' }} />
            <Area type="monotone" dataKey={yKey} stroke="#1d4ed8" fill="#dbeafe" strokeWidth={2} />
          </AreaChart>
        ) : type === 'pie' || type === 'donut' ? (
          <PieChart>
            <Pie
              data={data}
              dataKey={yKey}
              nameKey={xKey}
              cx="50%"
              cy="50%"
              innerRadius={type === 'donut' ? 52 : 0}
              outerRadius={84}
              paddingAngle={2}
            >
              {data.map((_, i) => (
                <Cell key={i} fill={PALETTE[i % PALETTE.length]} />
              ))}
            </Pie>
            <Tooltip contentStyle={{ fontSize: 12, borderColor: '#cbd5e1' }} />
            <Legend wrapperStyle={{ fontSize: 11 }} />
          </PieChart>
        ) : type === 'scatter' ? (
          <ScatterChart margin={{ top: 8, right: 16, left: 0, bottom: 4 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
            <XAxis dataKey="x" type="number" tick={{ fontSize: 11, fill: '#64748b' }} />
            <YAxis dataKey="y" type="number" tick={{ fontSize: 11, fill: '#64748b' }} />
            <Tooltip contentStyle={{ fontSize: 12, borderColor: '#cbd5e1' }} />
            <Scatter data={data} fill="#1d4ed8" />
          </ScatterChart>
        ) : (
          <BarChart data={data} margin={{ top: 8, right: 16, left: 0, bottom: 4 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
            <XAxis dataKey={xKey} tick={{ fontSize: 11, fill: '#64748b' }} />
            <YAxis tick={{ fontSize: 11, fill: '#64748b' }} />
            <Tooltip contentStyle={{ fontSize: 12, borderColor: '#cbd5e1' }} />
            <Bar dataKey={yKey} fill="#1d4ed8" radius={[3, 3, 0, 0]} />
          </BarChart>
        )}
      </ResponsiveContainer>
    </div>
  );
};
