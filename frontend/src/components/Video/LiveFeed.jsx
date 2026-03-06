import React, { useEffect, useRef, useState, useCallback } from 'react';
import DetectionOverlay from './DetectionOverlay';
import Badge from '../Common/Badge';

const WS_BASE = import.meta.env.VITE_WS_URL || `ws://${window.location.hostname}:8000`;

export default function LiveFeed({ cameraId, showOverlay = true, className = '' }) {
  const canvasRef = useRef(null);
  const wsRef = useRef(null);
  const animFrameRef = useRef(null);
  const [connected, setConnected] = useState(false);
  const [detections, setDetections] = useState([]);
  const [fps, setFps] = useState(0);
  const [frameSize, setFrameSize] = useState({ width: 640, height: 480 });
  const frameCountRef = useRef(0);
  const fpsIntervalRef = useRef(null);

  const connectWebSocket = useCallback(() => {
    if (!cameraId) return;

    const token = localStorage.getItem('vt_access_token');
    const wsUrl = `${WS_BASE}/ws/camera/${cameraId}?token=${token}`;
    const ws = new WebSocket(wsUrl);
    ws.binaryType = 'arraybuffer';
    wsRef.current = ws;

    ws.onopen = () => {
      setConnected(true);
      console.log(`WebSocket connected for camera ${cameraId}`);
    };

    ws.onmessage = (event) => {
      if (typeof event.data === 'string') {
        // JSON message with detections
        try {
          const msg = JSON.parse(event.data);
          if (msg.type === 'detections') {
            setDetections(msg.detections || []);
          } else if (msg.type === 'frame_info') {
            setFrameSize({ width: msg.width, height: msg.height });
          }
        } catch {
          // ignore parse errors
        }
      } else {
        // Binary frame data (JPEG)
        frameCountRef.current += 1;
        const blob = new Blob([event.data], { type: 'image/jpeg' });
        const url = URL.createObjectURL(blob);
        const img = new Image();
        img.onload = () => {
          const canvas = canvasRef.current;
          if (canvas) {
            canvas.width = img.width;
            canvas.height = img.height;
            setFrameSize({ width: img.width, height: img.height });
            const ctx = canvas.getContext('2d');
            ctx.drawImage(img, 0, 0);
          }
          URL.revokeObjectURL(url);
        };
        img.src = url;
      }
    };

    ws.onclose = () => {
      setConnected(false);
      // Auto-reconnect after 3 seconds
      setTimeout(() => {
        if (wsRef.current === ws) {
          connectWebSocket();
        }
      }, 3000);
    };

    ws.onerror = (err) => {
      console.error('WebSocket error:', err);
      ws.close();
    };
  }, [cameraId]);

  useEffect(() => {
    connectWebSocket();

    // FPS counter
    fpsIntervalRef.current = setInterval(() => {
      setFps(frameCountRef.current);
      frameCountRef.current = 0;
    }, 1000);

    return () => {
      if (wsRef.current) {
        wsRef.current.close();
        wsRef.current = null;
      }
      if (animFrameRef.current) {
        cancelAnimationFrame(animFrameRef.current);
      }
      if (fpsIntervalRef.current) {
        clearInterval(fpsIntervalRef.current);
      }
    };
  }, [connectWebSocket]);

  return (
    <div className={`relative overflow-hidden rounded-xl bg-black ${className}`}>
      {/* Status indicators */}
      <div className="absolute left-3 top-3 z-10 flex items-center gap-2">
        <Badge color={connected ? 'success' : 'critical'} dot>
          {connected ? 'LIVE' : 'DISCONNECTED'}
        </Badge>
        {fps > 0 && (
          <Badge color="neutral">{fps} FPS</Badge>
        )}
        <Badge color="neutral">
          {frameSize.width}x{frameSize.height}
        </Badge>
      </div>

      {/* Video canvas */}
      <canvas
        ref={canvasRef}
        className="h-full w-full object-contain"
        width={frameSize.width}
        height={frameSize.height}
      />

      {/* Detection overlay */}
      {showOverlay && detections.length > 0 && (
        <DetectionOverlay
          detections={detections}
          width={frameSize.width}
          height={frameSize.height}
        />
      )}

      {/* Disconnected overlay */}
      {!connected && (
        <div className="absolute inset-0 flex items-center justify-center bg-black/70">
          <div className="text-center">
            <svg className="mx-auto h-12 w-12 text-gray-600 mb-3 animate-pulse" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5}
                d="M15 10l4.553-2.276A1 1 0 0121 8.618v6.764a1 1 0 01-1.447.894L15 14M5 18h8a2 2 0 002-2V8a2 2 0 00-2-2H5a2 2 0 00-2 2v8a2 2 0 002 2z" />
            </svg>
            <p className="text-gray-500 text-sm">Connecting to camera...</p>
          </div>
        </div>
      )}
    </div>
  );
}
