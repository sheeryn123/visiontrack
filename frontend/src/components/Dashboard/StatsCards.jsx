import React from 'react';
import clsx from 'clsx';

const iconMap = {
  detections: (
    <svg className="h-6 w-6" fill="none" viewBox="0 0 24 24" stroke="currentColor">
      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2}
        d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2" />
    </svg>
  ),
  objects: (
    <svg className="h-6 w-6" fill="none" viewBox="0 0 24 24" stroke="currentColor">
      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2}
        d="M17 20h5v-2a3 3 0 00-5.356-1.857M17 20H7m10 0v-2c0-.656-.126-1.283-.356-1.857M7 20H2v-2a3 3 0 015.356-1.857M7 20v-2c0-.656.126-1.283.356-1.857m0 0a5.002 5.002 0 019.288 0M15 7a3 3 0 11-6 0 3 3 0 016 0zm6 3a2 2 0 11-4 0 2 2 0 014 0zM7 10a2 2 0 11-4 0 2 2 0 014 0z" />
    </svg>
  ),
  cameras: (
    <svg className="h-6 w-6" fill="none" viewBox="0 0 24 24" stroke="currentColor">
      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2}
        d="M15 10l4.553-2.276A1 1 0 0121 8.618v6.764a1 1 0 01-1.447.894L15 14M5 18h8a2 2 0 002-2V8a2 2 0 00-2-2H5a2 2 0 00-2 2v8a2 2 0 002 2z" />
    </svg>
  ),
  alerts: (
    <svg className="h-6 w-6" fill="none" viewBox="0 0 24 24" stroke="currentColor">
      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2}
        d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
    </svg>
  ),
};

const colorMap = {
  blue: 'bg-blue-900/30 text-blue-400',
  green: 'bg-green-900/30 text-green-400',
  yellow: 'bg-yellow-900/30 text-yellow-400',
  red: 'bg-red-900/30 text-red-400',
  purple: 'bg-purple-900/30 text-purple-400',
};

export default function StatsCards({ stats, className = '' }) {
  const cards = [
    {
      label: 'Total Detections',
      value: stats?.total_detections?.toLocaleString() || '0',
      icon: 'detections',
      color: 'blue',
      change: stats?.detection_change,
    },
    {
      label: 'Unique Objects',
      value: stats?.unique_objects?.toLocaleString() || '0',
      icon: 'objects',
      color: 'green',
      change: stats?.object_change,
    },
    {
      label: 'Active Cameras',
      value: stats?.active_cameras?.toString() || '0',
      icon: 'cameras',
      color: 'purple',
      total: stats?.total_cameras,
    },
    {
      label: 'Active Alerts',
      value: stats?.active_alerts?.toString() || '0',
      icon: 'alerts',
      color: stats?.active_alerts > 0 ? 'red' : 'yellow',
    },
  ];

  return (
    <div className={`grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 ${className}`}>
      {cards.map((card) => (
        <div key={card.label} className="card">
          <div className="flex items-start justify-between">
            <div>
              <p className="text-xs text-gray-500 uppercase tracking-wide">{card.label}</p>
              <p className="text-2xl font-bold text-gray-100 mt-1">{card.value}</p>
              {card.total !== undefined && (
                <p className="text-xs text-gray-600 mt-0.5">of {card.total} total</p>
              )}
              {card.change !== undefined && (
                <p className={clsx(
                  'text-xs mt-0.5',
                  card.change >= 0 ? 'text-green-400' : 'text-red-400',
                )}>
                  {card.change >= 0 ? '+' : ''}{card.change}% from last period
                </p>
              )}
            </div>
            <div className={clsx('rounded-lg p-2.5', colorMap[card.color])}>
              {iconMap[card.icon]}
            </div>
          </div>
        </div>
      ))}
    </div>
  );
}
