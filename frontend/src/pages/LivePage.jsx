import React, { useEffect, useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { useCameraStore } from '../stores/cameraStore';
import LiveFeed from '../components/Video/LiveFeed';
import CameraGrid from '../components/Camera/CameraGrid';
import CounterDisplay from '../components/Analytics/CounterDisplay';
import SpeedPanel from '../components/Analytics/SpeedPanel';
import Badge from '../components/Common/Badge';
import Button from '../components/Common/Button';

export default function LivePage() {
  const { cameraId } = useParams();
  const navigate = useNavigate();
  const { cameras, fetchCameras, selectedCamera, setSelectedCamera } = useCameraStore();
  const [viewMode, setViewMode] = useState(cameraId ? 'single' : 'grid');
  const [gridColumns, setGridColumns] = useState(2);

  useEffect(() => {
    fetchCameras();
  }, [fetchCameras]);

  useEffect(() => {
    if (cameraId) {
      const cam = cameras.find((c) => c.id === parseInt(cameraId));
      if (cam) {
        setSelectedCamera(cam);
        setViewMode('single');
      }
    }
  }, [cameraId, cameras, setSelectedCamera]);

  const activeCamId = cameraId ? parseInt(cameraId) : selectedCamera?.id;

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-100">Live View</h1>
          <p className="text-sm text-gray-500 mt-1">
            {viewMode === 'grid' ? 'Multi-camera grid view' : selectedCamera?.name || 'Select a camera'}
          </p>
        </div>

        <div className="flex items-center gap-2">
          {viewMode === 'single' && cameraId && (
            <Button variant="secondary" size="sm" onClick={() => { navigate('/live'); setViewMode('grid'); }}>
              Grid View
            </Button>
          )}

          {viewMode === 'grid' && (
            <div className="flex items-center gap-1 bg-surface-800 rounded-lg p-1">
              {[1, 2, 3, 4].map((cols) => (
                <button
                  key={cols}
                  onClick={() => setGridColumns(cols)}
                  className={`px-2.5 py-1 rounded text-xs transition-colors ${
                    gridColumns === cols ? 'bg-primary-600 text-white' : 'text-gray-500 hover:text-gray-300'
                  }`}
                >
                  {cols}x
                </button>
              ))}
            </div>
          )}

          {cameras.length > 0 && viewMode === 'single' && (
            <select
              value={activeCamId || ''}
              onChange={(e) => navigate(`/live/${e.target.value}`)}
              className="input-field w-auto text-sm"
            >
              <option value="">Select camera</option>
              {cameras.filter((c) => c.is_active).map((cam) => (
                <option key={cam.id} value={cam.id}>{cam.name}</option>
              ))}
            </select>
          )}
        </div>
      </div>

      {viewMode === 'grid' ? (
        <CameraGrid columns={gridColumns} />
      ) : activeCamId ? (
        <div className="grid grid-cols-1 lg:grid-cols-4 gap-6">
          <div className="lg:col-span-3">
            <LiveFeed cameraId={activeCamId} className="aspect-video rounded-xl" />
          </div>
          <div className="space-y-4">
            <CounterDisplay cameraId={activeCamId} />
            <SpeedPanel cameraId={activeCamId} />
          </div>
        </div>
      ) : (
        <div className="card text-center py-12">
          <p className="text-gray-500">Select a camera to start live view</p>
        </div>
      )}
    </div>
  );
}
