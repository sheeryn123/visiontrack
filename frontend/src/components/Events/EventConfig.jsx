import React, { useState } from 'react';
import Button from '../Common/Button';

const EVENT_TYPES = [
  { value: 'zone_intrusion', label: 'Zone Intrusion' },
  { value: 'line_crossing', label: 'Line Crossing' },
  { value: 'crowd_threshold', label: 'Crowd Threshold' },
  { value: 'loitering', label: 'Loitering' },
  { value: 'speed_violation', label: 'Speed Violation' },
  { value: 'anomaly', label: 'Anomaly Detection' },
];

export default function EventConfig({ currentConfig, onSave, className = '' }) {
  const [config, setConfig] = useState(currentConfig || {
    enabled_events: ['zone_intrusion', 'crowd_threshold', 'loitering'],
    crowd_threshold: 20,
    loiter_seconds: 120,
    speed_limit_kmh: 50,
    notification_email: '',
    webhook_url: '',
    suppression_interval: 60,
  });

  const handleToggleEvent = (eventType) => {
    setConfig((prev) => ({
      ...prev,
      enabled_events: prev.enabled_events.includes(eventType)
        ? prev.enabled_events.filter((e) => e !== eventType)
        : [...prev.enabled_events, eventType],
    }));
  };

  const handleChange = (field) => (e) => {
    const value = e.target.type === 'number' ? parseFloat(e.target.value) : e.target.value;
    setConfig((prev) => ({ ...prev, [field]: value }));
  };

  const handleSave = () => {
    if (onSave) onSave(config);
  };

  return (
    <div className={`card space-y-6 ${className}`}>
      <h3 className="text-lg font-semibold text-gray-100">Event Configuration</h3>

      {/* Event type toggles */}
      <div>
        <p className="text-sm text-gray-400 mb-3">Enabled Event Types</p>
        <div className="space-y-2">
          {EVENT_TYPES.map((et) => (
            <label key={et.value} className="flex items-center gap-3 cursor-pointer">
              <input
                type="checkbox"
                checked={config.enabled_events.includes(et.value)}
                onChange={() => handleToggleEvent(et.value)}
                className="rounded border-surface-700 bg-surface-800 text-primary-500 focus:ring-primary-500"
              />
              <span className="text-sm text-gray-300">{et.label}</span>
            </label>
          ))}
        </div>
      </div>

      {/* Thresholds */}
      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="block text-sm text-gray-400 mb-1">Crowd Threshold</label>
          <input type="number" value={config.crowd_threshold} onChange={handleChange('crowd_threshold')}
            className="input-field" min={1} />
        </div>
        <div>
          <label className="block text-sm text-gray-400 mb-1">Loiter Time (seconds)</label>
          <input type="number" value={config.loiter_seconds} onChange={handleChange('loiter_seconds')}
            className="input-field" min={10} />
        </div>
        <div>
          <label className="block text-sm text-gray-400 mb-1">Speed Limit (km/h)</label>
          <input type="number" value={config.speed_limit_kmh} onChange={handleChange('speed_limit_kmh')}
            className="input-field" min={1} />
        </div>
        <div>
          <label className="block text-sm text-gray-400 mb-1">Suppression Interval (s)</label>
          <input type="number" value={config.suppression_interval} onChange={handleChange('suppression_interval')}
            className="input-field" min={0} />
        </div>
      </div>

      {/* Notifications */}
      <div>
        <p className="text-sm text-gray-400 mb-3">Notifications</p>
        <div className="space-y-3">
          <div>
            <label className="block text-xs text-gray-500 mb-1">Email Notifications</label>
            <input type="email" value={config.notification_email} onChange={handleChange('notification_email')}
              className="input-field" placeholder="alerts@example.com" />
          </div>
          <div>
            <label className="block text-xs text-gray-500 mb-1">Webhook URL</label>
            <input type="url" value={config.webhook_url} onChange={handleChange('webhook_url')}
              className="input-field" placeholder="https://hooks.example.com/..." />
          </div>
        </div>
      </div>

      <Button onClick={handleSave}>Save Configuration</Button>
    </div>
  );
}
