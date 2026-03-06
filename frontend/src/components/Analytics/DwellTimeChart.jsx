import React, { useEffect, useState } from 'react';
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Cell } from 'recharts';
import { zonesAPI } from '../../api/zones';

const COLORS = ['#3b82f6', '#22c55e', '#f59e0b', '#ef4444', '#8b5cf6', '#06b6d4'];

export default function DwellTimeChart({ cameraId, className = '' }) {
  const [data, setData] = useState([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!cameraId) return;

    const fetchDwellData = async () => {
      setLoading(true);
      try {
        const zones = await zonesAPI.list(cameraId);
        const zoneList = zones.zones || zones || [];
        const dwellData = [];

        for (const zone of zoneList) {
          try {
            const dwell = await zonesAPI.getDwellTime(zone.id);
            dwellData.push({
              name: zone.name,
              avgDwell: dwell.average_seconds || 0,
              maxDwell: dwell.max_seconds || 0,
              occupancy: dwell.current_occupancy || 0,
            });
          } catch {
            dwellData.push({
              name: zone.name,
              avgDwell: 0,
              maxDwell: 0,
              occupancy: 0,
            });
          }
        }
        setData(dwellData);
      } catch (err) {
        console.error('Failed to fetch dwell time data:', err);
      } finally {
        setLoading(false);
      }
    };

    fetchDwellData();
    const interval = setInterval(fetchDwellData, 15000);
    return () => clearInterval(interval);
  }, [cameraId]);

  return (
    <div className={`card ${className}`}>
      <h3 className="text-sm font-semibold text-gray-200 uppercase tracking-wide mb-4">
        Dwell Time by Zone
      </h3>

      {data.length === 0 ? (
        <div className="flex items-center justify-center py-8">
          <p className="text-gray-600 text-sm">
            {loading ? 'Loading dwell time data...' : 'No zone data available'}
          </p>
        </div>
      ) : (
        <ResponsiveContainer width="100%" height={220}>
          <BarChart data={data} margin={{ top: 5, right: 10, left: 0, bottom: 5 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#334155" />
            <XAxis
              dataKey="name"
              tick={{ fill: '#94a3b8', fontSize: 11 }}
              axisLine={{ stroke: '#475569' }}
            />
            <YAxis
              tick={{ fill: '#94a3b8', fontSize: 11 }}
              axisLine={{ stroke: '#475569' }}
              label={{ value: 'Seconds', angle: -90, position: 'insideLeft', fill: '#64748b', fontSize: 11 }}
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
            <Bar dataKey="avgDwell" name="Avg Dwell (s)" radius={[4, 4, 0, 0]}>
              {data.map((_, idx) => (
                <Cell key={idx} fill={COLORS[idx % COLORS.length]} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      )}
    </div>
  );
}
