import React, { useEffect, useState } from 'react';
import { useCameraStore } from '../stores/cameraStore';
import { useAnalyticsStore } from '../stores/analyticsStore';
import StatsCards from '../components/Dashboard/StatsCards';
import DetectionTimeline from '../components/Dashboard/DetectionTimeline';
import ObjectDistribution from '../components/Dashboard/ObjectDistribution';
import EventList from '../components/Events/EventList';
import Loading from '../components/Common/Loading';

export default function DashboardPage() {
  const { cameras, fetchCameras } = useCameraStore();
  const { dashboard, fetchDashboard } = useAnalyticsStore();
  const [selectedCameraId, setSelectedCameraId] = useState(null);

  useEffect(() => {
    fetchCameras();
  }, [fetchCameras]);

  useEffect(() => {
    if (cameras.length > 0 && !selectedCameraId) {
      setSelectedCameraId(cameras[0].id);
    }
  }, [cameras, selectedCameraId]);

  useEffect(() => {
    if (selectedCameraId) {
      fetchDashboard(selectedCameraId);
    }
  }, [selectedCameraId, fetchDashboard]);

  const activeCameras = cameras.filter((c) => c.is_active).length;

  const stats = {
    total_detections: dashboard?.total_detections || 0,
    unique_objects: dashboard?.unique_objects || 0,
    active_cameras: activeCameras,
    total_cameras: cameras.length,
    active_alerts: dashboard?.active_alerts || 0,
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-100">Dashboard</h1>
          <p className="text-sm text-gray-500 mt-1">Real-time video analytics overview</p>
        </div>

        {cameras.length > 1 && (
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

      <StatsCards stats={stats} />

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2">
          <DetectionTimeline cameraId={selectedCameraId} />
        </div>
        <div>
          <ObjectDistribution cameraId={selectedCameraId} />
        </div>
      </div>

      <div>
        <h2 className="text-lg font-semibold text-gray-200 mb-3">Recent Events</h2>
        <EventList cameraId={selectedCameraId} limit={10} />
      </div>
    </div>
  );
}
