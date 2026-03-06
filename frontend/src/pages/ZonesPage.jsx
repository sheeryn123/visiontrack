import React, { useEffect, useState } from 'react';
import { useCameraStore } from '../stores/cameraStore';
import { zonesAPI } from '../api/zones';
import ZoneEditor from '../components/Zone/ZoneEditor';
import ZoneList from '../components/Zone/ZoneList';
import Button from '../components/Common/Button';
import Modal from '../components/Common/Modal';

export default function ZonesPage() {
  const { cameras, fetchCameras } = useCameraStore();
  const [selectedCameraId, setSelectedCameraId] = useState(null);
  const [showEditor, setShowEditor] = useState(false);
  const [zoneType, setZoneType] = useState('roi');
  const [refreshKey, setRefreshKey] = useState(0);

  useEffect(() => {
    fetchCameras();
  }, [fetchCameras]);

  useEffect(() => {
    if (cameras.length > 0 && !selectedCameraId) {
      setSelectedCameraId(cameras[0].id);
    }
  }, [cameras, selectedCameraId]);

  const handleSaveZone = async (zoneData) => {
    try {
      await zonesAPI.create({
        camera_id: selectedCameraId,
        ...zoneData,
      });
      setShowEditor(false);
      setRefreshKey((k) => k + 1);
    } catch (err) {
      console.error('Failed to create zone:', err);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-100">Monitoring Zones</h1>
          <p className="text-sm text-gray-500 mt-1">Define counting lines, regions of interest, and exclusion areas</p>
        </div>

        <div className="flex items-center gap-3">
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

          {selectedCameraId && (
            <div className="flex items-center gap-1">
              {[
                { type: 'roi', label: 'ROI' },
                { type: 'counting_line', label: 'Line' },
                { type: 'exclusion', label: 'Exclusion' },
                { type: 'tripwire', label: 'Tripwire' },
              ].map((item) => (
                <Button
                  key={item.type}
                  variant="secondary"
                  size="sm"
                  onClick={() => { setZoneType(item.type); setShowEditor(true); }}
                >
                  + {item.label}
                </Button>
              ))}
            </div>
          )}
        </div>
      </div>

      {selectedCameraId ? (
        <ZoneList key={refreshKey} cameraId={selectedCameraId} onDelete={() => setRefreshKey((k) => k + 1)} />
      ) : (
        <div className="card text-center py-12">
          <p className="text-gray-500">Select a camera to manage its zones</p>
        </div>
      )}

      <Modal
        isOpen={showEditor}
        onClose={() => setShowEditor(false)}
        title={`Create ${zoneType.replace('_', ' ')} Zone`}
        size="xl"
      >
        <ZoneEditor
          zoneType={zoneType}
          onSave={handleSaveZone}
          onCancel={() => setShowEditor(false)}
        />
      </Modal>
    </div>
  );
}
