import React, { useEffect, useState } from 'react';
import {
  AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer,
} from 'recharts';
import { useAnalyticsStore } from '../../stores/analyticsStore';

export default function DetectionTimeline({ cameraId, className = '' }) {
  const { timeSeries, fetchTimeSeries } = useAnalyticsStore();
  const [aggregation, setAggregation] = useState('1h');

  useEffect(() => {
    if (cameraId) {
      fetchTimeSeries(cameraId, 'detections', aggregation);
    }
  }, [cameraId, aggregation, fetchTimeSeries]);

  const data = timeSeries?.points?.map((point) => ({
    time: new Date(point.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    value: point.value,
    label: point.label,
  })) || [];

  return (
    <div className={`card ${className}`}>
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-sm font-semibold text-gray-200 uppercase tracking-wide">
          Detection Timeline
        </h3>
        <div className="flex items-center gap-1">
          {['15m', '1h', '6h', '24h'].map((agg) => (
            <button
              key={agg}
              onClick={() => setAggregation(agg)}
              className={`px-2.5 py-1 rounded text-xs transition-colors ${
                aggregation === agg
                  ? 'bg-primary-600 text-white'
                  : 'text-gray-500 hover:text-gray-300 hover:bg-surface-800'
              }`}
            >
              {agg}
            </button>
          ))}
        </div>
      </div>

      {data.length === 0 ? (
        <div className="flex items-center justify-center h-48">
          <p className="text-gray-600 text-sm">No timeline data available</p>
        </div>
      ) : (
        <ResponsiveContainer width="100%" height={240}>
          <AreaChart data={data} margin={{ top: 5, right: 10, left: 0, bottom: 5 }}>
            <defs>
              <linearGradient id="colorDetections" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor="#3b82f6" stopOpacity={0.3} />
                <stop offset="95%" stopColor="#3b82f6" stopOpacity={0} />
              </linearGradient>
            </defs>
            <CartesianGrid strokeDasharray="3 3" stroke="#334155" />
            <XAxis
              dataKey="time"
              tick={{ fill: '#94a3b8', fontSize: 11 }}
              axisLine={{ stroke: '#475569' }}
            />
            <YAxis
              tick={{ fill: '#94a3b8', fontSize: 11 }}
              axisLine={{ stroke: '#475569' }}
            />
            <Tooltip
              contentStyle={{
                backgroundColor: '#1e293b',
                border: '1px solid #334155',
                borderRadius: '8px',
                color: '#e2e8f0',
                fontSize: '12px',
              }}
            />
            <Area
              type="monotone"
              dataKey="value"
              stroke="#3b82f6"
              strokeWidth={2}
              fill="url(#colorDetections)"
              name="Detections"
            />
          </AreaChart>
        </ResponsiveContainer>
      )}
    </div>
  );
}
