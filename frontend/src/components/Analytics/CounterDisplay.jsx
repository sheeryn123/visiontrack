import React, { useEffect, useState } from 'react';
import { useAnalyticsStore } from '../../stores/analyticsStore';

export default function CounterDisplay({ cameraId, className = '' }) {
  const { counting, fetchCounting } = useAnalyticsStore();
  const [autoRefresh, setAutoRefresh] = useState(true);

  useEffect(() => {
    if (cameraId) fetchCounting(cameraId);
  }, [cameraId, fetchCounting]);

  useEffect(() => {
    if (!autoRefresh || !cameraId) return;
    const interval = setInterval(() => fetchCounting(cameraId), 3000);
    return () => clearInterval(interval);
  }, [autoRefresh, cameraId, fetchCounting]);

  const data = counting || {};
  const zones = Array.isArray(data) ? data : data.zones || [];

  return (
    <div className={`card ${className}`}>
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-sm font-semibold text-gray-200 uppercase tracking-wide">
          Object Counting
        </h3>
        <button
          onClick={() => setAutoRefresh(!autoRefresh)}
          className={`text-xs px-2 py-1 rounded ${
            autoRefresh ? 'bg-green-900/30 text-green-400' : 'bg-surface-700 text-gray-500'
          }`}
        >
          {autoRefresh ? 'Auto' : 'Paused'}
        </button>
      </div>

      {zones.length === 0 ? (
        <div className="text-center py-6">
          <p className="text-gray-500 text-sm">No counting data available</p>
          <p className="text-gray-600 text-xs mt-1">Set up counting lines or zones to start</p>
        </div>
      ) : (
        <div className="space-y-4">
          {zones.map((zone, idx) => (
            <div key={zone.zone_id || idx} className="rounded-lg bg-surface-800 p-4">
              <p className="text-sm font-medium text-gray-300 mb-3">{zone.zone_name || `Zone ${idx + 1}`}</p>

              <div className="grid grid-cols-3 gap-3">
                <div className="text-center">
                  <p className="text-2xl font-bold text-green-400">{zone.total_in || 0}</p>
                  <p className="text-xs text-gray-500 mt-0.5">In</p>
                </div>
                <div className="text-center">
                  <p className="text-2xl font-bold text-red-400">{zone.total_out || 0}</p>
                  <p className="text-xs text-gray-500 mt-0.5">Out</p>
                </div>
                <div className="text-center">
                  <p className="text-2xl font-bold text-primary-400">{zone.current_count || 0}</p>
                  <p className="text-xs text-gray-500 mt-0.5">Inside</p>
                </div>
              </div>

              {zone.class_counts && Object.keys(zone.class_counts).length > 0 && (
                <div className="mt-3 pt-3 border-t border-surface-700">
                  <div className="flex flex-wrap gap-2">
                    {Object.entries(zone.class_counts).map(([cls, count]) => (
                      <span key={cls} className="text-xs bg-surface-700 rounded px-2 py-1 text-gray-400">
                        {cls}: {count}
                      </span>
                    ))}
                  </div>
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
