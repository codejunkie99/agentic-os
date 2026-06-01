import React, { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Activity, Filter, ArrowDownAZ } from 'lucide-react';
import { listEvents, getEventStats } from '../lib/api';

const sourceColors = {
  linear: 'bg-purple-100 text-purple-800',
  github: 'bg-gray-100 text-gray-800',
  slack: 'bg-green-100 text-green-800',
  notion: 'bg-yellow-100 text-yellow-800',
  gong: 'bg-blue-100 text-blue-800',
};

export default function EventFeed({ workspaceId }) {
  const [sourceFilter, setSourceFilter] = useState('');
  const [typeFilter, setTypeFilter] = useState('');

  const { data: eventsData, isLoading } = useQuery({
    queryKey: ['events', workspaceId, sourceFilter, typeFilter],
    queryFn: () => listEvents(workspaceId, { source_system: sourceFilter, object_type: typeFilter, limit: 100 }),
  });

  const { data: statsData } = useQuery({
    queryKey: ['event-stats', workspaceId],
    queryFn: () => getEventStats(workspaceId),
  });

  const events = eventsData?.data || [];
  const stats = statsData?.data || {};

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between flex-wrap gap-4">
        <div>
          <h2 className="text-xl font-bold text-gray-900">Event Feed</h2>
          <p className="text-sm text-gray-500 mt-1">
            {stats.total || 0} events ingested
            {stats.unprocessed ? ` · ${stats.unprocessed} unprocessed` : ''}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <select
            value={sourceFilter}
            onChange={(e) => setSourceFilter(e.target.value)}
            className="px-3 py-2 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-primary-500 outline-none"
          >
            <option value="">All Sources</option>
            <option value="linear">Linear</option>
            <option value="github">GitHub</option>
            <option value="slack">Slack</option>
            <option value="notion">Notion</option>
          </select>
          <select
            value={typeFilter}
            onChange={(e) => setTypeFilter(e.target.value)}
            className="px-3 py-2 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-primary-500 outline-none"
          >
            <option value="">All Types</option>
            <option value="ticket">Ticket</option>
            <option value="pull_request">PR</option>
            <option value="commit">Commit</option>
            <option value="message">Message</option>
          </select>
        </div>
      </div>

      {/* Stats bar */}
      {stats.by_source && (
        <div className="flex items-center gap-4 flex-wrap">
          {Object.entries(stats.by_source).map(([source, count]) => (
            <div key={source} className="flex items-center gap-2 text-sm">
              <span className={`badge ${sourceColors[source] || 'bg-gray-100 text-gray-600'}`}>
                {source}
              </span>
              <span className="font-medium text-gray-700">{count}</span>
            </div>
          ))}
        </div>
      )}

      {/* Event List */}
      {isLoading ? (
        <div className="flex items-center justify-center h-64">
          <div className="animate-spin w-8 h-8 border-2 border-primary-600 border-t-transparent rounded-full" />
        </div>
      ) : events.length === 0 ? (
        <div className="card text-center py-16">
          <Activity className="w-12 h-12 mx-auto text-gray-300 mb-3" />
          <h3 className="text-lg font-medium text-gray-900">No events yet</h3>
          <p className="text-gray-500 text-sm mt-1">
            Events will appear here once your connectors start ingesting data.
          </p>
        </div>
      ) : (
        <div className="card overflow-hidden p-0">
          <div className="divide-y divide-gray-200">
            {events.map((event) => (
              <div key={event.id} className="p-4 hover:bg-gray-50 transition-colors">
                <div className="flex items-start gap-4">
                  {/* Source badge */}
                  <div className={`badge ${sourceColors[event.source_system] || 'bg-gray-100 text-gray-600'} flex-shrink-0 mt-0.5`}>
                    {event.source_system}
                  </div>

                  {/* Content */}
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2 mb-1">
                      <span className="text-xs font-medium text-gray-500 uppercase">
                        {event.action}
                      </span>
                      <span className="text-xs text-gray-300">·</span>
                      <span className="text-xs text-gray-500">{event.object_type}</span>
                      <span className="text-xs text-gray-300">·</span>
                      <span className="text-xs text-gray-400">{event.object_id?.slice(0, 8)}</span>
                    </div>
                    <p className="text-sm font-medium text-gray-900 text-truncate">
                      {event.title}
                    </p>
                    {event.body && (
                      <p className="text-sm text-gray-500 mt-1 line-clamp-2">{event.body}</p>
                    )}
                    <div className="flex items-center gap-3 mt-2">
                      <span className="text-xs text-gray-400">by {event.actor_id}</span>
                      {event.url && (
                        <a href={event.url} target="_blank" rel="noopener noreferrer"
                          className="text-xs text-primary-600 hover:underline">
                          View in {event.source_system}
                        </a>
                      )}
                    </div>
                  </div>

                  {/* Timestamp */}
                  <div className="flex-shrink-0 text-xs text-gray-400">
                    {event.event_timestamp && new Date(event.event_timestamp).toLocaleTimeString()}
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
