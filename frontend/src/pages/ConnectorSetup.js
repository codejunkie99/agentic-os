import React from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { Plug, CheckCircle, XCircle, RefreshCw, ExternalLink } from 'lucide-react';
import { listConnectors, connectConnector, disconnectConnector } from '../lib/api';

const CONNECTOR_INFO = {
  linear: {
    name: 'Linear',
    description: 'Issue tracking and sprint management',
    icon: '📋',
    scope: 'Read issues, cycles, comments, and projects',
  },
  github: {
    name: 'GitHub',
    description: 'Pull requests, commits, and code review',
    icon: '🐙',
    scope: 'Read PRs, commits, reviews, and repository data',
  },
  slack: {
    name: 'Slack',
    description: 'Team communication and alerts',
    icon: '💬',
    scope: 'Send alerts and receive approval responses',
  },
  notion: {
    name: 'Notion',
    description: 'Documentation and specs',
    icon: '📝',
    scope: 'Read documents, specs, and roadmaps',
  },
  gong: {
    name: 'Gong',
    description: 'Call recordings and sales insights',
    icon: '🎙️',
    scope: 'Read call transcripts (enterprise plan)',
  },
};

export default function ConnectorSetup({ workspaceId }) {
  const queryClient = useQueryClient();

  const { data, isLoading } = useQuery({
    queryKey: ['connectors', workspaceId],
    queryFn: () => listConnectors(workspaceId),
  });

  const connectMutation = useMutation({
    mutationFn: (type) => connectConnector(workspaceId, type),
    onSuccess: (res) => {
      // Open OAuth URL in new window
      if (res.data?.auth_url) {
        window.open(res.data.auth_url, '_blank', 'width=600,height=700');
      }
      queryClient.invalidateQueries(['connectors', workspaceId]);
    },
  });

  const disconnectMutation = useMutation({
    mutationFn: (type) => disconnectConnector(workspaceId, type),
    onSuccess: () => {
      queryClient.invalidateQueries(['connectors', workspaceId]);
    },
  });

  const connectors = data?.data || [];
  const connectedTypes = new Set(connectors.filter(c => c.status === 'connected').map(c => c.type));

  const statusBadge = (status) => {
    switch (status) {
      case 'connected':
        return 'bg-green-100 text-green-800';
      case 'error':
        return 'bg-red-100 text-red-800';
      case 'pending':
        return 'bg-yellow-100 text-yellow-800';
      case 'disconnected':
        return 'bg-gray-100 text-gray-600';
      default:
        return 'bg-gray-100 text-gray-600';
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold text-gray-900">Connectors</h2>
        <p className="text-sm text-gray-500 mt-1">
          Connect your engineering tools to enable closed-loop drift detection.
          {connectedTypes.size > 0 && ` ${connectedTypes.size} connected.`}
        </p>
      </div>

      {isLoading ? (
        <div className="flex items-center justify-center h-64">
          <div className="animate-spin w-8 h-8 border-2 border-primary-600 border-t-transparent rounded-full" />
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {Object.entries(CONNECTOR_INFO).map(([type, info]) => {
            const existing = connectors.find(c => c.type === type);
            const status = existing?.status || 'not_configured';
            const isConnected = status === 'connected';

            return (
              <div key={type} className="card">
                <div className="flex items-start justify-between mb-4">
                  <div className="flex items-center gap-3">
                    <span className="text-2xl">{info.icon}</span>
                    <div>
                      <h3 className="font-semibold text-gray-900">{info.name}</h3>
                      <p className="text-sm text-gray-500">{info.description}</p>
                    </div>
                  </div>
                  <span className={`badge ${statusBadge(status)} text-xs`}>
                    {status}
                  </span>
                </div>

                <p className="text-sm text-gray-600 mb-4">
                  <span className="font-medium">Scope:</span> {info.scope}
                </p>

                <div className="flex items-center gap-2">
                  {isConnected ? (
                    <>
                      <div className="flex items-center gap-2 text-sm text-green-600">
                        <CheckCircle className="w-4 h-4" />
                        Connected
                      </div>
                      <button
                        onClick={() => disconnectMutation.mutate(type)}
                        disabled={disconnectMutation.isLoading}
                        className="ml-auto text-sm text-red-600 hover:text-red-700 flex items-center gap-1 disabled:opacity-50"
                      >
                        <XCircle className="w-4 h-4" />
                        Disconnect
                      </button>
                    </>
                  ) : (
                    <button
                      onClick={() => connectMutation.mutate(type)}
                      disabled={connectMutation.isLoading}
                      className="btn-primary flex items-center gap-2 disabled:opacity-50"
                    >
                      <Plug className="w-4 h-4" />
                      {status === 'pending' ? 'Continue Setup' : 'Connect'}
                    </button>
                  )}
                </div>

                {existing?.last_error && (
                  <p className="mt-3 text-xs text-red-600 bg-red-50 p-2 rounded">
                    Error: {existing.last_error}
                  </p>
                )}
              </div>
            );
          })}
        </div>
      )}

      {/* Quick Start Guide */}
      <div className="card bg-primary-50 border-primary-200">
        <h3 className="font-semibold text-primary-900 mb-2">Recommended Setup Order</h3>
        <ol className="space-y-2 text-sm text-primary-800">
          <li className="flex items-center gap-2">
            <span className="w-5 h-5 rounded-full bg-primary-200 flex items-center justify-center text-xs font-medium">1</span>
            Connect <strong>Linear</strong> first — it provides sprint goals and ticket data
          </li>
          <li className="flex items-center gap-2">
            <span className="w-5 h-5 rounded-full bg-primary-200 flex items-center justify-center text-xs font-medium">2</span>
            Connect <strong>GitHub</strong> — enables PR → ticket linking and code drift detection
          </li>
          <li className="flex items-center gap-2">
            <span className="w-5 h-5 rounded-full bg-primary-200 flex items-center justify-center text-xs font-medium">3</span>
            Connect <strong>Slack</strong> — receive drift alerts with approve/reject buttons
          </li>
          <li className="flex items-center gap-2">
            <span className="w-5 h-5 rounded-full bg-primary-200 flex items-center justify-center text-xs font-medium">4</span>
            Optionally connect <strong>Notion</strong> for spec documents
          </li>
        </ol>
      </div>
    </div>
  );
}
