import React, { useEffect } from 'react';
import { useCameraStore } from '../../stores/cameraStore';
import Badge from '../Common/Badge';
import Button from '../Common/Button';
import Loading from '../Common/Loading';

export default function CameraList({ onSelect, onEdit, onAdd, className = '' }) {
  const { cameras, loading, error, fetchCameras, deleteCamera } = useCameraStore();

  useEffect(() => {
    fetchCameras();
  }, [fetchCameras]);

  const handleDelete = async (id, e) => {
    e.stopPropagation();
    if (!confirm('Delete this camera? All associated data will be removed.')) return;
    try {
      await deleteCamera(id);
    } catch {
      // Error handled by store
    }
  };

  if (loading && cameras.length === 0) return <Loading text="Loading cameras..." />;

  return (
    <div className={className}>
      <div className="flex items-center justify-between mb-4">
        <h2 className="text-lg font-semibold text-gray-100">Cameras ({cameras.length})</h2>
        {onAdd && (
          <Button size="sm" onClick={onAdd}>Add Camera</Button>
        )}
      </div>

      {error && (
        <div className="mb-4 rounded-lg bg-red-900/30 border border-red-800 px-4 py-3 text-sm text-red-400">
          {error}
        </div>
      )}

      {cameras.length === 0 ? (
        <div className="card text-center py-10">
          <svg className="mx-auto h-12 w-12 text-gray-700 mb-3" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5}
              d="M15 10l4.553-2.276A1 1 0 0121 8.618v6.764a1 1 0 01-1.447.894L15 14M5 18h8a2 2 0 002-2V8a2 2 0 00-2-2H5a2 2 0 00-2 2v8a2 2 0 002 2z" />
          </svg>
          <p className="text-gray-500">No cameras configured</p>
          <p className="text-gray-600 text-sm mt-1 mb-4">Add a camera to start monitoring</p>
          {onAdd && <Button onClick={onAdd}>Add Your First Camera</Button>}
        </div>
      ) : (
        <div className="space-y-3">
          {cameras.map((camera) => (
            <div
              key={camera.id}
              onClick={() => onSelect && onSelect(camera)}
              className="card cursor-pointer hover:border-primary-500/30 transition-all group"
            >
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-3">
                  <div className={`h-10 w-10 rounded-lg flex items-center justify-center ${
                    camera.is_active ? 'bg-green-900/30' : 'bg-surface-800'
                  }`}>
                    <svg className={`h-5 w-5 ${camera.is_active ? 'text-green-400' : 'text-gray-600'}`}
                      fill="none" viewBox="0 0 24 24" stroke="currentColor">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2}
                        d="M15 10l4.553-2.276A1 1 0 0121 8.618v6.764a1 1 0 01-1.447.894L15 14M5 18h8a2 2 0 002-2V8a2 2 0 00-2-2H5a2 2 0 00-2 2v8a2 2 0 002 2z" />
                    </svg>
                  </div>
                  <div>
                    <p className="text-sm font-medium text-gray-200">{camera.name}</p>
                    <p className="text-xs text-gray-500 mt-0.5">{camera.source_type} | {camera.tracker_type}</p>
                  </div>
                </div>

                <div className="flex items-center gap-2">
                  <Badge color={camera.is_active ? 'success' : 'neutral'} dot>
                    {camera.is_active ? 'Active' : 'Inactive'}
                  </Badge>
                  <div className="opacity-0 group-hover:opacity-100 transition-opacity flex gap-1">
                    {onEdit && (
                      <Button variant="ghost" size="sm" onClick={(e) => { e.stopPropagation(); onEdit(camera); }}>
                        Edit
                      </Button>
                    )}
                    <Button variant="ghost" size="sm" onClick={(e) => handleDelete(camera.id, e)}>
                      Delete
                    </Button>
                  </div>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
