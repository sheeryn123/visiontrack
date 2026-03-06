import React, { useRef, useEffect, useCallback } from 'react';

const CLASS_COLORS = {
  person: '#22c55e',
  car: '#3b82f6',
  truck: '#8b5cf6',
  bus: '#f59e0b',
  motorcycle: '#ef4444',
  bicycle: '#06b6d4',
  dog: '#ec4899',
  cat: '#f97316',
  default: '#6b7280',
};

function getColor(className) {
  return CLASS_COLORS[className] || CLASS_COLORS.default;
}

export default function DetectionOverlay({ detections, width, height, className = '' }) {
  const canvasRef = useRef(null);

  const drawDetections = useCallback(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const ctx = canvas.getContext('2d');
    ctx.clearRect(0, 0, canvas.width, canvas.height);

    if (!detections || detections.length === 0) return;

    detections.forEach((det) => {
      // Support both normalised (0-1) and pixel coordinates
      let x1, y1, x2, y2;
      if (det.bbox_x1 !== undefined) {
        // Normalised coordinates from API
        x1 = det.bbox_x1 * width;
        y1 = det.bbox_y1 * height;
        x2 = det.bbox_x2 * width;
        y2 = det.bbox_y2 * height;
      } else if (det.bbox) {
        // Array format [x1, y1, x2, y2]
        [x1, y1, x2, y2] = det.bbox;
        if (x1 <= 1 && y1 <= 1 && x2 <= 1 && y2 <= 1) {
          x1 *= width;
          y1 *= height;
          x2 *= width;
          y2 *= height;
        }
      } else {
        return;
      }

      const boxW = x2 - x1;
      const boxH = y2 - y1;
      const color = getColor(det.class_name);
      const confidence = det.confidence ? (det.confidence * 100).toFixed(0) : '';

      // Draw bounding box
      ctx.strokeStyle = color;
      ctx.lineWidth = 2;
      ctx.strokeRect(x1, y1, boxW, boxH);

      // Draw corner accents for a modern look
      const cornerLen = Math.min(boxW, boxH) * 0.15;
      ctx.lineWidth = 3;
      // Top-left
      ctx.beginPath();
      ctx.moveTo(x1, y1 + cornerLen);
      ctx.lineTo(x1, y1);
      ctx.lineTo(x1 + cornerLen, y1);
      ctx.stroke();
      // Top-right
      ctx.beginPath();
      ctx.moveTo(x2 - cornerLen, y1);
      ctx.lineTo(x2, y1);
      ctx.lineTo(x2, y1 + cornerLen);
      ctx.stroke();
      // Bottom-left
      ctx.beginPath();
      ctx.moveTo(x1, y2 - cornerLen);
      ctx.lineTo(x1, y2);
      ctx.lineTo(x1 + cornerLen, y2);
      ctx.stroke();
      // Bottom-right
      ctx.beginPath();
      ctx.moveTo(x2 - cornerLen, y2);
      ctx.lineTo(x2, y2);
      ctx.lineTo(x2, y2 - cornerLen);
      ctx.stroke();

      // Label background
      const label = det.track_id
        ? `#${det.track_id} ${det.class_name} ${confidence}%`
        : `${det.class_name} ${confidence}%`;

      ctx.font = '12px Inter, sans-serif';
      const textMetrics = ctx.measureText(label);
      const labelH = 18;
      const labelW = textMetrics.width + 10;
      const labelY = y1 - labelH > 0 ? y1 - labelH : y1;

      ctx.fillStyle = color;
      ctx.globalAlpha = 0.85;
      ctx.fillRect(x1, labelY, labelW, labelH);
      ctx.globalAlpha = 1.0;

      // Label text
      ctx.fillStyle = '#ffffff';
      ctx.font = 'bold 11px Inter, sans-serif';
      ctx.fillText(label, x1 + 5, labelY + 13);

      // Draw track trail if available
      if (det.trail && det.trail.length > 1) {
        ctx.strokeStyle = color;
        ctx.lineWidth = 1.5;
        ctx.globalAlpha = 0.5;
        ctx.beginPath();
        const first = det.trail[0];
        ctx.moveTo(first[0] * width, first[1] * height);
        for (let i = 1; i < det.trail.length; i++) {
          ctx.lineTo(det.trail[i][0] * width, det.trail[i][1] * height);
        }
        ctx.stroke();
        ctx.globalAlpha = 1.0;
      }

      // Speed indicator
      if (det.speed_kmh && det.speed_kmh > 0) {
        const speedLabel = `${det.speed_kmh.toFixed(1)} km/h`;
        ctx.font = '10px Inter, sans-serif';
        ctx.fillStyle = '#fbbf24';
        ctx.fillText(speedLabel, x1, y2 + 12);
      }
    });
  }, [detections, width, height]);

  useEffect(() => {
    drawDetections();
  }, [drawDetections]);

  return (
    <canvas
      ref={canvasRef}
      width={width}
      height={height}
      className={`absolute inset-0 h-full w-full pointer-events-none ${className}`}
      style={{ imageRendering: 'auto' }}
    />
  );
}
