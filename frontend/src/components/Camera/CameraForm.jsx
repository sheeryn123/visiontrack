import React, { useState } from 'react';
import { useCameraStore } from '../../stores/cameraStore';
import Button from '../Common/Button';

export default function CameraForm({ camera, onSuccess, onCancel, className = '' }) {
  const { createCamera, updateCamera, loading } = useCameraStore();
  const isEditing = !!camera;

  const [form, setForm] = useState({
    name: camera?.name || '',
    source_url: camera?.source_url || '',
    source_type: camera?.source_type || 'rtsp',
    description: camera?.description || '',
    fps_target: camera?.fps_target || 30,
    tracker_type: camera?.tracker_type || 'deepsort',
    confidence_threshold: camera?.confidence_threshold || 0.5,
    iou_threshold: camera?.iou_threshold || 0.45,
    recording_enabled: camera?.recording_enabled || false,
    target_classes: camera?.target_classes?.join(', ') || '',
  });

  const [error, setError] = useState('');

  const handleChange = (field) => (e) => {
    const value = e.target.type === 'checkbox' ? e.target.checked
      : e.target.type === 'number' ? parseFloat(e.target.value)
      : e.target.value;
    setForm((prev) => ({ ...prev, [field]: value }));
    setError('');
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');

    if (!form.name.trim()) {
      setError('Camera name is required');
      return;
    }
    if (!form.source_url.trim()) {
      setError('Source URL is required');
      return;
    }

    const payload = {
      ...form,
      target_classes: form.target_classes
        ? form.target_classes.split(',').map((s) => s.trim()).filter(Boolean)
        : null,
    };

    try {
      if (isEditing) {
        await updateCamera(camera.id, payload);
      } else {
        await createCamera(payload);
      }
      if (onSuccess) onSuccess();
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to save camera');
    }
  };

  return (
    <form onSubmit={handleSubmit} className={`space-y-4 ${className}`}>
      <div className="grid grid-cols-2 gap-4">
        <div className="col-span-2">
          <label className="block text-sm text-gray-400 mb-1">Camera Name</label>
          <input type="text" value={form.name} onChange={handleChange('name')}
            className="input-field" placeholder="e.g., Main Entrance" required />
        </div>

        <div className="col-span-2">
          <label className="block text-sm text-gray-400 mb-1">Source URL</label>
          <input type="text" value={form.source_url} onChange={handleChange('source_url')}
            className="input-field" placeholder="rtsp://192.168.1.100:554/stream" required />
        </div>

        <div>
          <label className="block text-sm text-gray-400 mb-1">Source Type</label>
          <select value={form.source_type} onChange={handleChange('source_type')} className="input-field">
            <option value="rtsp">RTSP Stream</option>
            <option value="file">Video File</option>
            <option value="webcam">Webcam</option>
          </select>
        </div>

        <div>
          <label className="block text-sm text-gray-400 mb-1">Tracker</label>
          <select value={form.tracker_type} onChange={handleChange('tracker_type')} className="input-field">
            <option value="deepsort">DeepSORT</option>
            <option value="bytetrack">ByteTrack</option>
          </select>
        </div>

        <div>
          <label className="block text-sm text-gray-400 mb-1">FPS Target</label>
          <input type="number" value={form.fps_target} onChange={handleChange('fps_target')}
            className="input-field" min={1} max={120} step={1} />
        </div>

        <div>
          <label className="block text-sm text-gray-400 mb-1">Confidence Threshold</label>
          <input type="number" value={form.confidence_threshold} onChange={handleChange('confidence_threshold')}
            className="input-field" min={0.01} max={1.0} step={0.05} />
        </div>

        <div>
          <label className="block text-sm text-gray-400 mb-1">IoU Threshold</label>
          <input type="number" value={form.iou_threshold} onChange={handleChange('iou_threshold')}
            className="input-field" min={0.01} max={1.0} step={0.05} />
        </div>

        <div>
          <label className="block text-sm text-gray-400 mb-1">Target Classes</label>
          <input type="text" value={form.target_classes} onChange={handleChange('target_classes')}
            className="input-field" placeholder="person, car, truck (comma separated)" />
        </div>

        <div className="col-span-2">
          <label className="block text-sm text-gray-400 mb-1">Description</label>
          <textarea value={form.description} onChange={handleChange('description')}
            className="input-field" rows={2} placeholder="Optional description" />
        </div>
      </div>

      <label className="flex items-center gap-2 text-sm text-gray-400">
        <input type="checkbox" checked={form.recording_enabled} onChange={handleChange('recording_enabled')}
          className="rounded border-surface-700 bg-surface-800 text-primary-500" />
        Enable recording
      </label>

      {error && (
        <div className="rounded-lg bg-red-900/30 border border-red-800 px-4 py-3 text-sm text-red-400">
          {error}
        </div>
      )}

      <div className="flex items-center gap-2 pt-2">
        <Button type="submit" loading={loading}>
          {isEditing ? 'Update Camera' : 'Add Camera'}
        </Button>
        {onCancel && <Button variant="secondary" onClick={onCancel}>Cancel</Button>}
      </div>
    </form>
  );
}
