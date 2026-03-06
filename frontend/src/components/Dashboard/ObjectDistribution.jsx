import React, { useEffect } from 'react';
import { PieChart, Pie, Cell, ResponsiveContainer, Tooltip, Legend } from 'recharts';
import { useAnalyticsStore } from '../../stores/analyticsStore';

const COLORS = [
  '#3b82f6', '#22c55e', '#f59e0b', '#ef4444', '#8b5cf6',
  '#06b6d4', '#ec4899', '#f97316', '#14b8a6', '#a855f7',
];

export default function ObjectDistribution({ cameraId, className = '' }) {
  const { dashboard, fetchDashboard } = useAnalyticsStore();

  useEffect(() => {
    if (cameraId) fetchDashboard(cameraId);
  }, [cameraId, fetchDashboard]);

  const distribution = dashboard?.class_distribution || {};
  const data = Object.entries(distribution).map(([name, count]) => ({
    name,
    value: count,
  }));

  const total = data.reduce((sum, d) => sum + d.value, 0);

  const renderCustomLabel = ({ name, percent }) => {
    if (percent < 0.05) return null;
    return `${name} ${(percent * 100).toFixed(0)}%`;
  };

  return (
    <div className={`card ${className}`}>
      <h3 className="text-sm font-semibold text-gray-200 uppercase tracking-wide mb-4">
        Object Distribution
      </h3>

      {data.length === 0 ? (
        <div className="flex items-center justify-center h-48">
          <p className="text-gray-600 text-sm">No detection data available</p>
        </div>
      ) : (
        <>
          <ResponsiveContainer width="100%" height={220}>
            <PieChart>
              <Pie
                data={data}
                cx="50%"
                cy="50%"
                innerRadius={50}
                outerRadius={80}
                paddingAngle={2}
                dataKey="value"
                label={renderCustomLabel}
                labelLine={false}
              >
                {data.map((_, idx) => (
                  <Cell key={idx} fill={COLORS[idx % COLORS.length]} />
                ))}
              </Pie>
              <Tooltip
                contentStyle={{
                  backgroundColor: '#1e293b',
                  border: '1px solid #334155',
                  borderRadius: '8px',
                  color: '#e2e8f0',
                  fontSize: '12px',
                }}
              />
            </PieChart>
          </ResponsiveContainer>

          <div className="mt-3 space-y-1.5">
            {data.slice(0, 6).map((item, idx) => (
              <div key={item.name} className="flex items-center justify-between text-sm">
                <div className="flex items-center gap-2">
                  <div
                    className="h-2.5 w-2.5 rounded-full"
                    style={{ backgroundColor: COLORS[idx % COLORS.length] }}
                  />
                  <span className="text-gray-400 capitalize">{item.name}</span>
                </div>
                <div className="flex items-center gap-2">
                  <span className="text-gray-300 font-medium">{item.value.toLocaleString()}</span>
                  <span className="text-gray-600 text-xs">
                    ({total > 0 ? ((item.value / total) * 100).toFixed(1) : 0}%)
                  </span>
                </div>
              </div>
            ))}
          </div>
        </>
      )}
    </div>
  );
}
