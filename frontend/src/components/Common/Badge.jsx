import React from 'react';
import clsx from 'clsx';

const colorMap = {
  info: 'bg-blue-900/40 text-blue-400 border-blue-800',
  success: 'bg-green-900/40 text-green-400 border-green-800',
  warning: 'bg-yellow-900/40 text-yellow-400 border-yellow-800',
  critical: 'bg-red-900/40 text-red-400 border-red-800',
  error: 'bg-red-900/40 text-red-400 border-red-800',
  neutral: 'bg-surface-700 text-gray-300 border-surface-700',
  primary: 'bg-primary-900/40 text-primary-400 border-primary-800',
};

export default function Badge({ children, color = 'neutral', className = '', dot = false }) {
  return (
    <span
      className={clsx(
        'badge border',
        colorMap[color] || colorMap.neutral,
        className,
      )}
    >
      {dot && (
        <span
          className={clsx(
            'mr-1.5 h-1.5 w-1.5 rounded-full',
            color === 'success' && 'bg-green-400',
            color === 'warning' && 'bg-yellow-400',
            color === 'critical' && 'bg-red-400',
            color === 'info' && 'bg-blue-400',
            color === 'primary' && 'bg-primary-400',
            (!color || color === 'neutral') && 'bg-gray-400',
          )}
        />
      )}
      {children}
    </span>
  );
}
