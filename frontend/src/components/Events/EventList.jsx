import React, { useEffect, useState } from 'react';
import { eventsAPI } from '../../api/events';
import Badge from '../Common/Badge';
import Loading from '../Common/Loading';
import { format } from 'date-fns';

const SEVERITY_COLOR = {
  info: 'info',
  warning: 'warning',
  critical: 'critical',
};

export default function EventList({ cameraId, onSelect, limit = 50, className = '' }) {
  const [events, setEvents] = useState([]);
  const [loading, setLoading] = useState(false);
  const [filter, setFilter] = useState({ severity: '', event_type: '', acknowledged: '' });

  const fetchEvents = async () => {
    setLoading(true);
    try {
      const params = { page_size: limit };
      if (cameraId) params.camera_id = cameraId;
      if (filter.severity) params.severity = filter.severity;
      if (filter.event_type) params.event_type = filter.event_type;
      if (filter.acknowledged !== '') params.acknowledged = filter.acknowledged === 'true';

      const data = await eventsAPI.list(params);
      setEvents(data.events || data || []);
    } catch (err) {
      console.error('Failed to fetch events:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchEvents();
  }, [cameraId, filter]);

  const handleAcknowledge = async (id, e) => {
    e.stopPropagation();
    try {
      await eventsAPI.acknowledge(id);
      setEvents(events.map((ev) => ev.id === id ? { ...ev, acknowledged: true } : ev));
    } catch (err) {
      console.error('Failed to acknowledge event:', err);
    }
  };

  if (loading) return <Loading text="Loading events..." />;

  return (
    <div className={className}>
      {/* Filters */}
      <div className="flex flex-wrap gap-2 mb-4">
        <select
          value={filter.severity}
          onChange={(e) => setFilter({ ...filter, severity: e.target.value })}
          className="input-field text-sm py-1.5 w-auto"
        >
          <option value="">All Severities</option>
          <option value="info">Info</option>
          <option value="warning">Warning</option>
          <option value="critical">Critical</option>
        </select>

        <select
          value={filter.acknowledged}
          onChange={(e) => setFilter({ ...filter, acknowledged: e.target.value })}
          className="input-field text-sm py-1.5 w-auto"
        >
          <option value="">All Status</option>
          <option value="false">Unacknowledged</option>
          <option value="true">Acknowledged</option>
        </select>
      </div>

      {events.length === 0 ? (
        <div className="text-center py-8 text-gray-500">No events found</div>
      ) : (
        <div className="space-y-2">
          {events.map((event) => (
            <div
              key={event.id}
              onClick={() => onSelect && onSelect(event)}
              className={`card cursor-pointer hover:border-surface-200/20 transition-colors ${
                !event.acknowledged ? 'border-l-2 border-l-yellow-500' : ''
              }`}
            >
              <div className="flex items-start justify-between gap-3">
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2 mb-1">
                    <Badge color={SEVERITY_COLOR[event.severity] || 'neutral'}>
                      {event.severity}
                    </Badge>
                    <Badge color="neutral">{event.event_type}</Badge>
                  </div>
                  <p className="text-sm font-medium text-gray-200 truncate">{event.title}</p>
                  {event.description && (
                    <p className="text-xs text-gray-500 mt-0.5 line-clamp-2">{event.description}</p>
                  )}
                  <p className="text-xs text-gray-600 mt-1">
                    {event.created_at ? format(new Date(event.created_at), 'MMM d, HH:mm:ss') : ''}
                    {event.camera_id && ` | Camera #${event.camera_id}`}
                  </p>
                </div>

                {!event.acknowledged && (
                  <button
                    onClick={(e) => handleAcknowledge(event.id, e)}
                    className="shrink-0 rounded bg-surface-700 px-2 py-1 text-xs text-gray-400 hover:bg-primary-600 hover:text-white transition-colors"
                  >
                    Ack
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
