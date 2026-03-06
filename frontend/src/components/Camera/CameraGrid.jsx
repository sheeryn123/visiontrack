import React, { useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { useCameraStore } from '../../stores/cameraStore';
import LiveFeed from '../Video/LiveFeed';
import Badge from '../Common/Badge';
import Loading from '../Common/Loading';

export default function CameraGrid({ columns = 2, className = '' }) {
  const { cameras, loading, fetchCameras } = useCameraStore();
  const navigate = useNavigate();

  useEffect(() => {
    fetchCameras();
  }, [fetchCameras]);

  if (loading && cameras.length === 0) {
    return <Loading text="Loading camera grid..." />;
  }

  const activeCameras = cameras.filter((c) => c.is_active);

  if (activeCameras.length === 0) {
    return (
      <div className="card text-center py-10">
        <p className="text-gray-500">No active cameras</p>
        <p className="text-gray-600 text-sm mt-1">Activate cameras to view the multi-camera grid</p>
      </div>
    );
  }

  const gridCols = {
    1: 'grid-cols-1',
    2: 'grid-cols-1 md:grid-cols-2',
    3: 'grid-cols-1 md:grid-cols-2 lg:grid-cols-3',
    4: 'grid-cols-1 md:grid-cols-2 lg:grid-cols-2 xl:grid-cols-4',
  };

  return (
    <div className={`grid ${gridCols[columns] || gridCols[2]} gap-4 ${className}`}>
      {activeCameras.map((camera) => (
        <div
          key={camera.id}
          className="card p-0 overflow-hidden cursor-pointer hover:border-primary-500/30 transition-all"
          onClick={() => navigate(`/live/${camera.id}`)}
        >
          <div className="relative aspect-video">
            <LiveFeed cameraId={camera.id} showOverlay={true} className="h-full w-full" />
          </div>

          <div className="flex items-center justify-between px-4 py-2.5 border-t border-surface-700">
            <div>
              <p className="text-sm font-medium text-gray-200">{camera.name}</p>
              <p className="text-xs text-gray-500">{camera.source_type}</p>
            </div>
            <div className="flex items-center gap-2">
              <Badge color="success" dot>Live</Badge>
              <Badge color="neutral">{camera.tracker_type}</Badge>
            </div>
          </div>
        </div>
      ))}
    </div>
  );
}
