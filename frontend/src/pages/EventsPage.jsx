import React, { useState } from 'react';
import EventList from '../components/Events/EventList';
import EventDetail from '../components/Events/EventDetail';
import EventConfig from '../components/Events/EventConfig';
import Modal from '../components/Common/Modal';
import Button from '../components/Common/Button';

export default function EventsPage() {
  const [selectedEvent, setSelectedEvent] = useState(null);
  const [showConfig, setShowConfig] = useState(false);

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-100">Events</h1>
          <p className="text-sm text-gray-500 mt-1">View and manage analytics events and alerts</p>
        </div>

        <Button variant="secondary" size="sm" onClick={() => setShowConfig(true)}>
          Configure Events
        </Button>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2">
          <EventList onSelect={setSelectedEvent} limit={100} />
        </div>

        <div>
          {selectedEvent ? (
            <EventDetail
              event={selectedEvent}
              onClose={() => setSelectedEvent(null)}
              onAcknowledge={() => setSelectedEvent(null)}
            />
          ) : (
            <div className="card text-center py-12">
              <svg className="mx-auto h-10 w-10 text-gray-700 mb-3" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5}
                  d="M15 17h5l-1.405-1.405A2.032 2.032 0 0118 14.158V11a6.002 6.002 0 00-4-5.659V5a2 2 0 10-4 0v.341C7.67 6.165 6 8.388 6 11v3.159c0 .538-.214 1.055-.595 1.436L4 17h5m6 0v1a3 3 0 11-6 0v-1m6 0H9" />
              </svg>
              <p className="text-gray-500 text-sm">Select an event to view details</p>
            </div>
          )}
        </div>
      </div>

      <Modal
        isOpen={showConfig}
        onClose={() => setShowConfig(false)}
        title="Event Configuration"
        size="lg"
      >
        <EventConfig onSave={() => setShowConfig(false)} />
      </Modal>
    </div>
  );
}
