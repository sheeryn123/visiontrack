import React, { useEffect, useState } from 'react';
import { zonesAPI } from '../../api/zones';
import Badge from '../Common/Badge';
import Button from '../Common/Button';

const ZONE_TYPE_LABELS = {
  roi: 'Region of Interest',
  counting_line: 'Counting Line',
  exclusion: 'Exclusion Zone',
  tripwire: 'Tripwire',
};

const ZONE_TYPE_COLORS = {
  roi: 'success',
  counting_line: 'primary',
  exclusion: 'critical',
  tripwire: 'warning',
};

export default function ZoneList({ cameraId, onEdit, onDelete, className = '' }) {
  const [zones, setZones] = useState([]);
  const [loading, setLoading] = useState(false);

  const fetchZones = async () => {
    setLoading(true);
    try {
      const data = await zonesAPI.list(cameraId);
      setZones(data.zones || data || []);
    } catch (err) {
      console.error('Failed to fetch zones:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchZones();
  }, [cameraId]);

  const handleDelete = async (zoneId) => {
    if (!confirm('Are you sure you want to delete this zone?')) return;
    try {
      await zonesAPI.delete(zoneId);
      setZones(zones.filter((z) => z.id !== zoneId));
      if (onDelete) onDelete(zoneId);
    } catch (err) {
      console.error('Failed to delete zone:', err);
    }
  };

  const handleToggleActive = async (zone) => {
    try {
      await zonesAPI.update(zone.id, { is_active: !zone.is_active });
      setZones(zones.map((z) => z.id === zone.id ? { ...z, is_active: !z.is_active } : z));
    } catch (err) {
      console.error('Failed to toggle zone:', err);
    }
  };

  if (loading) {
    return <div className="text-center py-6 text-gray-500 text-sm">Loading zones...</div>;
  }

  if (zones.length === 0) {
    return (
      <div className={`card text-center py-8 ${className}`}>
        <p className="text-gray-500">No zones configured</p>
        <p className="text-gray-600 text-sm mt-1">Create a zone to start monitoring specific areas</p>
      </div>
    );
  }

  return (
    <div className={`space-y-3 ${className}`}>
      {zones.map((zone) => (
        <div key={zone.id} className="card flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div
              className="h-3 w-3 rounded-full"
              style={{ backgroundColor: zone.color || '#22c55e' }}
            />
            <div>
              <p className="text-sm font-medium text-gray-200">{zone.name}</p>
              <div className="flex items-center gap-2 mt-1">
                <Badge color={ZONE_TYPE_COLORS[zone.zone_type] || 'neutral'}>
                  {ZONE_TYPE_LABELS[zone.zone_type] || zone.zone_type}
                </Badge>
                {zone.direction && (
                  <Badge color="neutral">{zone.direction}</Badge>
                )}
                {zone.alert_enabled && (
                  <Badge color="warning">Alerts On</Badge>
                )}
                {!zone.is_active && (
                  <Badge color="critical">Disabled</Badge>
                )}
              </div>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <Button variant="ghost" size="sm" onClick={() => handleToggleActive(zone)}>
              {zone.is_active ? 'Disable' : 'Enable'}
            </Button>
            {onEdit && (
              <Button variant="ghost" size="sm" onClick={() => onEdit(zone)}>
                Edit
              </Button>
            )}
            <Button variant="ghost" size="sm" onClick={() => handleDelete(zone.id)}>
              Delete
            </Button>
          </div>
        </div>
      ))}
    </div>
  );
}
