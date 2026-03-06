import React from 'react';
import Badge from '../Common/Badge';
import Button from '../Common/Button';
import { format } from 'date-fns';
import { eventsAPI } from '../../api/events';

const SEVERITY_COLOR = {
  info: 'info',
  warning: 'warning',
  critical: 'critical',
};

export default function EventDetail({ event, onClose, onAcknowledge, className = '' }) {
  if (!event) return null;

  const handleAcknowledge = async () => {
    try {
      await eventsAPI.acknowledge(event.id);
      if (onAcknowledge) onAcknowledge(event.id);
    } catch (err) {
      console.error('Failed to acknowledge:', err);
    }
  };

  return (
    <div className={`card ${className}`}>
      <div className="flex items-start justify-between mb-4">
        <div>
          <div className="flex items-center gap-2 mb-2">
            <Badge color={SEVERITY_COLOR[event.severity]} dot>
              {event.severity?.toUpperCase()}
            </Badge>
            <Badge color="neutral">{event.event_type}</Badge>
            {event.acknowledged && <Badge color="success">Acknowledged</Badge>}
          </div>
          <h3 className="text-lg font-semibold text-gray-100">{event.title}</h3>
        </div>
        {onClose && (
          <button onClick={onClose} className="text-gray-500 hover:text-gray-300">
            <svg className="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
            </svg>
          </button>
        )}
      </div>

      {event.description && (
        <p className="text-sm text-gray-400 mb-4">{event.description}</p>
      )}

      <div className="space-y-3 rounded-lg bg-surface-800 p-4 text-sm">
        <div className="flex justify-between">
          <span className="text-gray-500">Camera</span>
          <span className="text-gray-300">#{event.camera_id}</span>
        </div>
        {event.zone_id && (
          <div className="flex justify-between">
            <span className="text-gray-500">Zone</span>
            <span className="text-gray-300">#{event.zone_id}</span>
          </div>
        )}
        <div className="flex justify-between">
          <span className="text-gray-500">Timestamp</span>
          <span className="text-gray-300">
            {event.created_at ? format(new Date(event.created_at), 'MMM d, yyyy HH:mm:ss') : 'N/A'}
          </span>
        </div>
        {event.track_ids && event.track_ids.length > 0 && (
          <div className="flex justify-between">
            <span className="text-gray-500">Tracks</span>
            <span className="text-gray-300">{event.track_ids.join(', ')}</span>
          </div>
        )}
      </div>

      {event.data && Object.keys(event.data).length > 0 && (
        <div className="mt-4">
          <p className="text-xs text-gray-500 mb-2 uppercase tracking-wide">Event Data</p>
          <pre className="rounded-lg bg-surface-800 p-3 text-xs text-gray-400 font-mono overflow-x-auto">
            {JSON.stringify(event.data, null, 2)}
          </pre>
        </div>
      )}

      {event.snapshot_path && (
        <div className="mt-4">
          <p className="text-xs text-gray-500 mb-2 uppercase tracking-wide">Snapshot</p>
          <img
            src={`/static/snapshots/${event.snapshot_path}`}
            alt="Event snapshot"
            className="rounded-lg border border-surface-700 max-h-60 object-contain"
          />
        </div>
      )}

      {!event.acknowledged && (
        <div className="mt-4 pt-4 border-t border-surface-700">
          <Button onClick={handleAcknowledge}>Acknowledge Event</Button>
        </div>
      )}
    </div>
  );
}
