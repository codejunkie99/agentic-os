import React from 'react';
import { useQuery } from '@tanstack/react-query';
import {
  Activity,
  Database,
  AlertTriangle,
  Plug,
  TrendingUp,
  CheckCircle,
  XCircle,
  Clock,
} from 'lucide-react';
import { getDashboardOverview, getDriftStats } from '../lib/api';
import { Link } from 'react-router-dom';

export default function Dashboard({ workspaceId }) {
  const { data: overview, isLoading: overviewLoading } = useQuery({
    queryKey: ['dashboard', workspaceId],
    queryFn: () => getDashboardOverview(workspaceId),
  });

  const { data: driftStats, isLoading: driftLoading } = useQuery({
    queryKey: ['drift-stats', workspaceId],
    queryFn: () => getDriftStats(workspaceId),
  });

  if (overviewLoading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin w-8 h-8 border-2 border-primary-600 border-t-transparent rounded-full" />
      </div>
    );
  }

  const data = overview?.data || {};
  const dStats = driftStats?.data || {};

  // Stats cards
  const stats = [
    {
      label: 'Total Events',
      value: data.events?.total || 0,
      icon: Activity,
      color: 'text-blue-600',
      bg: 'bg-blue-50',
    },
    {
      label: 'Entities',
      value: data.entities ? Object.values(data.entities).reduce((a, b) => a + b, 0) : 0,
      icon: Database,
      color: 'text-purple-600',
      bg: 'bg-purple-50',
    },
    {
      label: 'Drift Alerts',
      value: dStats.total || 0,
      icon: AlertTriangle,
      color: 'text-orange-600',
      bg: 'bg-orange-50',
    },
    {
      label: 'Connectors',
      value: data.connectors?.length || 0,
      icon: Plug,
      color: 'text-green-600',
      bg: 'bg-green-50',
    },
  ];

  const severityBadge = (sev) => {
    const map = {
      critical: 'badge-critical',
      high: 'badge-high',
      medium: 'badge-medium',
      low: 'badge-low',
    };
    return map[sev] || 'badge-low';
  };

  const statusBadge = (st) => {
    const map = {
      detected: 'badge-detected',
      acknowledged: 'badge-resolved',
      resolved: 'badge-resolved',
      dismissed: 'badge-dismissed',
    };
    return map[st] || 'badge-medium';
  };

  return (
    <div className="space-y-6">
      {/* Stats Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        {stats.map((stat) => (
          <div key={stat.label} className="card flex items-center gap-4">
            <div className={`w-12 h-12 rounded-xl ${stat.bg} flex items-center justify-center`}>
              <stat.icon className={`w-6 h-6 ${stat.color}`} />
            </div>
            <div>
              <p className="text-2xl font-bold text-gray-900">{stat.value}</p>
              <p className="text-sm text-gray-500">{stat.label}</p>
            </div>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Drift Status */}
        <div className="card lg:col-span-2">
          <div className="flex items-center justify-between mb-4">
            <h3 className="font-semibold text-gray-900">Drift Detection Status</h3>
            <Link to="/drifts" className="text-sm text-primary-600 hover:text-primary-700 font-medium">
              View All
            </Link>
          </div>

          {dStats.by_status && Object.keys(dStats.by_status).length > 0 ? (
            <div className="space-y-3">
              {Object.entries(dStats.by_status).map(([status, count]) => (
                <div key={status} className="flex items-center justify-between">
                  <div className="flex items-center gap-3">
                    <span className={`badge ${statusBadge(status)}`}>
                      {status}
                    </span>
                    <div className="flex-1 h-2 bg-gray-100 rounded-full w-48">
                      <div
                        className={`h-2 rounded-full ${
                          status === 'detected' ? 'bg-purple-500' :
                          status === 'acknowledged' ? 'bg-green-500' :
                          status === 'resolved' ? 'bg-blue-500' :
                          'bg-gray-400'
                        }`}
                        style={{ width: `${Math.min(100, (count / (dStats.total || 1)) * 100)}%` }}
                      />
                    </div>
                  </div>
                  <span className="text-sm font-medium text-gray-700">{count}</span>
                </div>
              ))}

              {dStats.precision && (
                <div className="mt-4 pt-4 border-t flex items-center gap-2 text-sm">
                  <TrendingUp className="w-4 h-4 text-green-600" />
                  <span className="text-gray-600">Precision:</span>
                  <span className="font-semibold text-gray-900">{(dStats.precision * 100).toFixed(1)}%</span>
                </div>
              )}
            </div>
          ) : (
            <div className="text-center py-8 text-gray-500">
              <AlertTriangle className="w-10 h-10 mx-auto mb-2 text-gray-300" />
              <p>No drift detections yet</p>
              <p className="text-sm mt-1">Connect your tools to start detecting drift</p>
            </div>
          )}
        </div>

        {/* Connectors */}
        <div className="card">
          <div className="flex items-center justify-between mb-4">
            <h3 className="font-semibold text-gray-900">Connectors</h3>
            <Link to="/connectors" className="text-sm text-primary-600 hover:text-primary-700 font-medium">
              Configure
            </Link>
          </div>

          {data.connectors?.length > 0 ? (
            <div className="space-y-3">
              {data.connectors.map((conn) => (
                <div key={conn.id} className="flex items-center justify-between p-3 bg-gray-50 rounded-lg">
                  <div className="flex items-center gap-3">
                    <div className={`w-2 h-2 rounded-full ${
                      conn.status === 'connected' ? 'bg-green-500' :
                      conn.status === 'error' ? 'bg-red-500' :
                      'bg-yellow-500'
                    }`} />
                    <span className="text-sm font-medium text-gray-700 capitalize">{conn.type}</span>
                  </div>
                  <span className={`badge ${
                    conn.status === 'connected' ? 'bg-green-100 text-green-800' :
                    conn.status === 'error' ? 'bg-red-100 text-red-800' :
                    'bg-yellow-100 text-yellow-800'
                  }`}>
                    {conn.status}
                  </span>
                </div>
              ))}
            </div>
          ) : (
            <div className="text-center py-6 text-gray-500">
              <Plug className="w-8 h-8 mx-auto mb-2 text-gray-300" />
              <p className="text-sm">No connectors configured</p>
              <Link to="/connectors" className="text-sm text-primary-600 hover:underline mt-1 inline-block">
                Connect your first tool
              </Link>
            </div>
          )}
        </div>
      </div>

      {/* Recent Activity */}
      <div className="card">
        <h3 className="font-semibold text-gray-900 mb-4">Recent Activity</h3>
        {data.recent_activity?.length > 0 ? (
          <div className="space-y-2">
            {data.recent_activity.map((event) => (
              <div key={event.id} className="flex items-center gap-3 p-2 hover:bg-gray-50 rounded-lg transition-colors">
                <div className="w-8 h-8 rounded-lg bg-gray-100 flex items-center justify-center flex-shrink-0">
                  <Activity className="w-4 h-4 text-gray-500" />
                </div>
                <div className="flex-1 min-w-0">
                  <p className="text-sm text-gray-900 text-truncate">
                    <span className="font-medium">{event.action}</span>{' '}
                    {event.object_type}: {event.title}
                  </p>
                  <p className="text-xs text-gray-500">
                    {event.source} · {event.object_id?.slice(0, 8)}
                  </p>
                </div>
              </div>
            ))}
          </div>
        ) : (
          <p className="text-gray-500 text-center py-4">No recent activity</p>
        )}
      </div>
    </div>
  );
}
