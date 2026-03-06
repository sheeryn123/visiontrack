import React, { useEffect } from 'react';
import { useAnalyticsStore } from '../../stores/analyticsStore';
import Badge from '../Common/Badge';

export default function SpeedPanel({ cameraId, className = '' }) {
  const { speeds, fetchSpeeds } = useAnalyticsStore();

  useEffect(() => {
    if (cameraId) fetchSpeeds(cameraId);
    const interval = setInterval(() => {
      if (cameraId) fetchSpeeds(cameraId);
    }, 5000);
    return () => clearInterval(interval);
  }, [cameraId, fetchSpeeds]);

  const speedList = Array.isArray(speeds) ? speeds : [];

  const avgSpeed = speedList.length > 0
    ? speedList.reduce((sum, s) => sum + (s.speed_kmh || 0), 0) / speedList.length
    : 0;

  const maxSpeed = speedList.length > 0
    ? Math.max(...speedList.map((s) => s.speed_kmh || 0))
    : 0;

  return (
    <div className={`card ${className}`}>
      <h3 className="text-sm font-semibold text-gray-200 uppercase tracking-wide mb-4">
        Speed Estimation
      </h3>

      <div className="grid grid-cols-2 gap-3 mb-4">
        <div className="rounded-lg bg-surface-800 p-3 text-center">
          <p className="text-xl font-bold text-primary-400">{avgSpeed.toFixed(1)}</p>
          <p className="text-xs text-gray-500 mt-0.5">Avg km/h</p>
        </div>
        <div className="rounded-lg bg-surface-800 p-3 text-center">
          <p className="text-xl font-bold text-yellow-400">{maxSpeed.toFixed(1)}</p>
          <p className="text-xs text-gray-500 mt-0.5">Max km/h</p>
        </div>
      </div>

      {speedList.length === 0 ? (
        <p className="text-center text-gray-600 text-sm py-4">No active speed data</p>
      ) : (
        <div className="space-y-2 max-h-48 overflow-y-auto">
          {speedList.slice(0, 10).map((item) => (
            <div key={item.track_id} className="flex items-center justify-between rounded bg-surface-800 px-3 py-2">
              <div className="flex items-center gap-2">
                <Badge color="neutral">#{item.track_id}</Badge>
                <span className="text-sm text-gray-300">{item.class_name}</span>
              </div>
              <span className={`text-sm font-mono font-medium ${
                item.speed_kmh > 50 ? 'text-red-400' : 'text-gray-300'
              }`}>
                {item.speed_kmh?.toFixed(1)} km/h
              </span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
