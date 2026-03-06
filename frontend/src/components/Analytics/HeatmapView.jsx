import React, { useRef, useEffect, useState } from 'react';
import { useAnalyticsStore } from '../../stores/analyticsStore';
import Button from '../Common/Button';

const COLORMAP = [
  [0, 0, 0],       // black (no activity)
  [0, 0, 128],     // dark blue
  [0, 0, 255],     // blue
  [0, 128, 255],   // light blue
  [0, 255, 255],   // cyan
  [0, 255, 128],   // green
  [0, 255, 0],     // bright green
  [128, 255, 0],   // yellow-green
  [255, 255, 0],   // yellow
  [255, 128, 0],   // orange
  [255, 0, 0],     // red
];

function interpolateColor(value) {
  const clamped = Math.max(0, Math.min(1, value));
  const idx = clamped * (COLORMAP.length - 1);
  const lower = Math.floor(idx);
  const upper = Math.min(lower + 1, COLORMAP.length - 1);
  const t = idx - lower;

  const r = Math.round(COLORMAP[lower][0] * (1 - t) + COLORMAP[upper][0] * t);
  const g = Math.round(COLORMAP[lower][1] * (1 - t) + COLORMAP[upper][1] * t);
  const b = Math.round(COLORMAP[lower][2] * (1 - t) + COLORMAP[upper][2] * t);
  return [r, g, b];
}

export default function HeatmapView({ cameraId, className = '' }) {
  const canvasRef = useRef(null);
  const { heatmapData, fetchHeatmap } = useAnalyticsStore();
  const [opacity, setOpacity] = useState(0.7);

  useEffect(() => {
    if (cameraId) fetchHeatmap(cameraId);
  }, [cameraId, fetchHeatmap]);

  useEffect(() => {
    if (!heatmapData?.data || !canvasRef.current) return;

    const canvas = canvasRef.current;
    const gridData = heatmapData.data;
    const gridH = gridData.length;
    const gridW = gridData[0]?.length || 0;

    canvas.width = gridW;
    canvas.height = gridH;

    const ctx = canvas.getContext('2d');
    const imageData = ctx.createImageData(gridW, gridH);

    for (let y = 0; y < gridH; y++) {
      for (let x = 0; x < gridW; x++) {
        const val = gridData[y][x] || 0;
        const [r, g, b] = interpolateColor(val);
        const offset = (y * gridW + x) * 4;
        imageData.data[offset] = r;
        imageData.data[offset + 1] = g;
        imageData.data[offset + 2] = b;
        imageData.data[offset + 3] = val > 0.01 ? Math.round(opacity * 255) : 0;
      }
    }

    ctx.putImageData(imageData, 0, 0);
  }, [heatmapData, opacity]);

  return (
    <div className={`card ${className}`}>
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-sm font-semibold text-gray-200 uppercase tracking-wide">
          Activity Heatmap
        </h3>
        <Button variant="ghost" size="sm" onClick={() => fetchHeatmap(cameraId)}>
          Refresh
        </Button>
      </div>

      <div className="relative rounded-lg overflow-hidden bg-black aspect-video">
        <canvas
          ref={canvasRef}
          className="h-full w-full object-contain"
          style={{ imageRendering: 'pixelated' }}
        />

        {!heatmapData && (
          <div className="absolute inset-0 flex items-center justify-center">
            <p className="text-gray-600 text-sm">No heatmap data available</p>
          </div>
        )}
      </div>

      <div className="mt-4 flex items-center gap-4">
        <label className="text-xs text-gray-500">Opacity:</label>
        <input
          type="range"
          min="0.1"
          max="1.0"
          step="0.05"
          value={opacity}
          onChange={(e) => setOpacity(parseFloat(e.target.value))}
          className="flex-1 accent-primary-500"
        />
        <span className="text-xs text-gray-400 w-8">{Math.round(opacity * 100)}%</span>
      </div>

      {/* Color scale legend */}
      <div className="mt-3 flex items-center gap-2">
        <span className="text-xs text-gray-600">Low</span>
        <div className="flex-1 h-2 rounded-full" style={{
          background: 'linear-gradient(to right, #000080, #0000ff, #0080ff, #00ffff, #00ff80, #00ff00, #80ff00, #ffff00, #ff8000, #ff0000)'
        }} />
        <span className="text-xs text-gray-600">High</span>
      </div>
    </div>
  );
}
