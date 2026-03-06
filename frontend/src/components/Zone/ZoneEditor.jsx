import React, { useRef, useState, useEffect, useCallback } from 'react';
import Button from '../Common/Button';

const ZONE_COLORS = {
  roi: '#22c55e',
  counting_line: '#3b82f6',
  exclusion: '#ef4444',
  tripwire: '#f59e0b',
};

export default function ZoneEditor({
  backgroundImage,
  existingZones = [],
  zoneType = 'roi',
  onSave,
  onCancel,
  width = 640,
  height = 480,
  className = '',
}) {
  const canvasRef = useRef(null);
  const [points, setPoints] = useState([]);
  const [isDrawing, setIsDrawing] = useState(true);
  const [hoveredPoint, setHoveredPoint] = useState(null);
  const [zoneName, setZoneName] = useState('');
  const [direction, setDirection] = useState('both');
  const [alertEnabled, setAlertEnabled] = useState(false);

  const isLine = zoneType === 'counting_line' || zoneType === 'tripwire';
  const maxPoints = isLine ? 2 : 20;
  const color = ZONE_COLORS[zoneType] || '#22c55e';

  const drawCanvas = useCallback(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    ctx.clearRect(0, 0, width, height);

    // Draw existing zones faded
    existingZones.forEach((zone) => {
      const zColor = ZONE_COLORS[zone.zone_type] || '#6b7280';
      ctx.strokeStyle = zColor;
      ctx.lineWidth = 1.5;
      ctx.globalAlpha = 0.4;

      if (zone.points.length >= 2) {
        ctx.beginPath();
        ctx.moveTo(zone.points[0].x * width, zone.points[0].y * height);
        for (let i = 1; i < zone.points.length; i++) {
          ctx.lineTo(zone.points[i].x * width, zone.points[i].y * height);
        }
        if (zone.zone_type !== 'counting_line' && zone.zone_type !== 'tripwire') {
          ctx.closePath();
          ctx.fillStyle = zColor;
          ctx.globalAlpha = 0.1;
          ctx.fill();
          ctx.globalAlpha = 0.4;
        }
        ctx.stroke();
      }
    });

    ctx.globalAlpha = 1.0;

    // Draw current points
    if (points.length === 0) return;

    ctx.strokeStyle = color;
    ctx.lineWidth = 2;
    ctx.setLineDash([]);

    // Draw polygon / line
    ctx.beginPath();
    ctx.moveTo(points[0].x * width, points[0].y * height);
    for (let i = 1; i < points.length; i++) {
      ctx.lineTo(points[i].x * width, points[i].y * height);
    }
    if (!isLine && !isDrawing && points.length >= 3) {
      ctx.closePath();
      ctx.fillStyle = color;
      ctx.globalAlpha = 0.15;
      ctx.fill();
      ctx.globalAlpha = 1.0;
    }
    ctx.stroke();

    // Draw dashed line from last point to cursor while drawing
    if (isDrawing && points.length > 0 && !isLine) {
      ctx.setLineDash([5, 5]);
      ctx.beginPath();
      ctx.moveTo(points[points.length - 1].x * width, points[points.length - 1].y * height);
      ctx.lineTo(points[0].x * width, points[0].y * height);
      ctx.stroke();
      ctx.setLineDash([]);
    }

    // Draw vertices
    points.forEach((pt, idx) => {
      const px = pt.x * width;
      const py = pt.y * height;
      const radius = idx === hoveredPoint ? 7 : 5;

      ctx.beginPath();
      ctx.arc(px, py, radius, 0, Math.PI * 2);
      ctx.fillStyle = idx === 0 ? '#ffffff' : color;
      ctx.fill();
      ctx.strokeStyle = '#000000';
      ctx.lineWidth = 1.5;
      ctx.stroke();

      // Vertex label
      ctx.fillStyle = '#ffffff';
      ctx.font = '10px Inter, sans-serif';
      ctx.fillText(`${idx + 1}`, px + 8, py - 5);
    });

    // Direction arrow for counting lines
    if (isLine && points.length === 2) {
      const mx = ((points[0].x + points[1].x) / 2) * width;
      const my = ((points[0].y + points[1].y) / 2) * height;
      ctx.fillStyle = color;
      ctx.font = 'bold 12px Inter, sans-serif';
      ctx.fillText(direction === 'both' ? '<-->' : direction === 'in' ? '-->' : '<--', mx + 10, my - 5);
    }
  }, [points, existingZones, isDrawing, hoveredPoint, color, isLine, direction, width, height]);

  useEffect(() => {
    drawCanvas();
  }, [drawCanvas]);

  const handleCanvasClick = (e) => {
    if (!isDrawing) return;
    const rect = canvasRef.current.getBoundingClientRect();
    const x = (e.clientX - rect.left) / rect.width;
    const y = (e.clientY - rect.top) / rect.height;

    const newPoints = [...points, { x: Math.max(0, Math.min(1, x)), y: Math.max(0, Math.min(1, y)) }];

    if (newPoints.length >= maxPoints) {
      setPoints(newPoints);
      setIsDrawing(false);
    } else {
      setPoints(newPoints);
    }
  };

  const handleDoubleClick = () => {
    if (points.length >= (isLine ? 2 : 3)) {
      setIsDrawing(false);
    }
  };

  const handleUndo = () => {
    if (points.length > 0) {
      setPoints(points.slice(0, -1));
      setIsDrawing(true);
    }
  };

  const handleClear = () => {
    setPoints([]);
    setIsDrawing(true);
  };

  const handleSave = () => {
    if (!zoneName.trim()) return;
    if (points.length < (isLine ? 2 : 3)) return;

    onSave({
      name: zoneName,
      zone_type: zoneType,
      points: points.map((p) => ({ x: parseFloat(p.x.toFixed(4)), y: parseFloat(p.y.toFixed(4)) })),
      direction: isLine ? direction : null,
      alert_enabled: alertEnabled,
      color,
    });
  };

  return (
    <div className={`space-y-4 ${className}`}>
      <div className="relative rounded-lg overflow-hidden bg-black cursor-crosshair" style={{ aspectRatio: `${width}/${height}` }}>
        {backgroundImage && (
          <img src={backgroundImage} alt="Camera frame" className="absolute inset-0 h-full w-full object-contain" />
        )}
        <canvas
          ref={canvasRef}
          width={width}
          height={height}
          className="absolute inset-0 h-full w-full"
          onClick={handleCanvasClick}
          onDoubleClick={handleDoubleClick}
        />
      </div>

      <div className="flex items-center gap-2 text-xs text-gray-500">
        <span>Click to place points.</span>
        {!isLine && <span>Double-click to close polygon.</span>}
        <span>{points.length} point{points.length !== 1 ? 's' : ''} placed</span>
      </div>

      <div className="grid grid-cols-2 gap-3">
        <div>
          <label className="block text-sm text-gray-400 mb-1">Zone Name</label>
          <input type="text" value={zoneName} onChange={(e) => setZoneName(e.target.value)}
            className="input-field" placeholder="Enter zone name" />
        </div>
        {isLine && (
          <div>
            <label className="block text-sm text-gray-400 mb-1">Direction</label>
            <select value={direction} onChange={(e) => setDirection(e.target.value)} className="input-field">
              <option value="both">Both</option>
              <option value="in">In</option>
              <option value="out">Out</option>
            </select>
          </div>
        )}
      </div>

      <label className="flex items-center gap-2 text-sm text-gray-400">
        <input type="checkbox" checked={alertEnabled} onChange={(e) => setAlertEnabled(e.target.checked)}
          className="rounded border-surface-700 bg-surface-800 text-primary-500 focus:ring-primary-500" />
        Enable alerts for this zone
      </label>

      <div className="flex items-center gap-2 pt-2">
        <Button onClick={handleSave} disabled={!zoneName.trim() || points.length < (isLine ? 2 : 3)}>
          Save Zone
        </Button>
        <Button variant="secondary" onClick={handleUndo} disabled={points.length === 0}>
          Undo
        </Button>
        <Button variant="secondary" onClick={handleClear} disabled={points.length === 0}>
          Clear
        </Button>
        {onCancel && (
          <Button variant="ghost" onClick={onCancel}>Cancel</Button>
        )}
      </div>
    </div>
  );
}
