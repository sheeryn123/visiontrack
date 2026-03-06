import React, { useState } from 'react';
import CameraList from '../components/Camera/CameraList';
import CameraForm from '../components/Camera/CameraForm';
import Modal from '../components/Common/Modal';

export default function CamerasPage() {
  const [showForm, setShowForm] = useState(false);
  const [editingCamera, setEditingCamera] = useState(null);

  const handleAdd = () => {
    setEditingCamera(null);
    setShowForm(true);
  };

  const handleEdit = (camera) => {
    setEditingCamera(camera);
    setShowForm(true);
  };

  const handleSuccess = () => {
    setShowForm(false);
    setEditingCamera(null);
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-100">Cameras</h1>
        <p className="text-sm text-gray-500 mt-1">Manage your video sources and processing settings</p>
      </div>

      <CameraList onAdd={handleAdd} onEdit={handleEdit} />

      <Modal
        isOpen={showForm}
        onClose={() => setShowForm(false)}
        title={editingCamera ? 'Edit Camera' : 'Add Camera'}
        size="lg"
      >
        <CameraForm
          camera={editingCamera}
          onSuccess={handleSuccess}
          onCancel={() => setShowForm(false)}
        />
      </Modal>
    </div>
  );
}
