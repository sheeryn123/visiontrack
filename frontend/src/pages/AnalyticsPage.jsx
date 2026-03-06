import React, { useEffect, useState } from 'react';
import { useCameraStore } from '../stores/cameraStore';
import CounterDisplay from '../components/Analytics/CounterDisplay';
import HeatmapView from '../components/Analytics/HeatmapView';
import SpeedPanel from '../components/Analytics/SpeedPanel';
import DwellTimeChart from '../components/Analytics/DwellTimeChart';
import DetectionTimeline from '../components/Dashboard/DetectionTimeline';
import ObjectDistribution from '../components/Dashboard/ObjectDistribution';

export default function AnalyticsPage() {
  const { cameras, fetchCameras } = useCameraStore();
  const [selectedCameraId, setSelectedCameraId] = useState(null);

  useEffect(() => {
    fetchCameras();
  }, [fetchCameras]);

  useEffect(() => {
    if (cameras.length > 0 && !selectedCameraId) {
      setSelectedCameraId(cameras[0].id);
    }
  }, [cameras, selectedCameraId]);

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-100">Analytics</h1>
          <p className="text-sm text-gray-500 mt-1">Counting, speed, heatmap, and dwell time analytics</p>
        </div>

        {cameras.length > 0 && (
          <select
            value={selectedCameraId || ''}
            onChange={(e) => setSelectedCameraId(parseInt(e.target.value))}
            className="input-field w-auto"
          >
            {cameras.map((cam) => (
              <option key={cam.id} value={cam.id}>{cam.name}</option>
            ))}
          </select>
        )}
      </div>

      {!selectedCameraId ? (
        <div className="card text-center py-12">
          <p className="text-gray-500">Select a camera to view analytics</p>
        </div>
      ) : (
        <>
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <CounterDisplay cameraId={selectedCameraId} />
            <SpeedPanel cameraId={selectedCameraId} />
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <HeatmapView cameraId={selectedCameraId} />
            <DwellTimeChart cameraId={selectedCameraId} />
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <div className="lg:col-span-2">
              <DetectionTimeline cameraId={selectedCameraId} />
            </div>
            <ObjectDistribution cameraId={selectedCameraId} />
          </div>
        </>
      )}
    </div>
  );
}
