import React, { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import { AlertTriangle, Filter, CheckCircle, XCircle, Clock } from 'lucide-react';
import { listDrifts, getDriftStats } from '../lib/api';

export default function DriftList({ workspaceId }) {
  const [statusFilter, setStatusFilter] = useState('');
  const [severityFilter, setSeverityFilter] = useState('');

  const { data: driftsData, isLoading } = useQuery({
    queryKey: ['drifts', workspaceId, statusFilter, severityFilter],
    queryFn: () => listDrifts(workspaceId, { status: statusFilter, severity: severityFilter, limit: 100 }),
  });

  const { data: statsData } = useQuery({
    queryKey: ['drift-stats', workspaceId],
    queryFn: () => getDriftStats(workspaceId),
  });

  const drifts = driftsData?.data || [];
  const stats = statsData?.data || {};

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
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-xl font-bold text-gray-900">Drift Alerts</h2>
          <p className="text-sm text-gray-500 mt-1">
            {stats.total || 0} total detections
            {stats.precision && ` · ${(stats.precision * 100).toFixed(1)}% precision`}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <select
            value={severityFilter}
            onChange={(e) => setSeverityFilter(e.target.value)}
            className="px-3 py-2 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-primary-500 outline-none"
          >
            <option value="">All Severities</option>
            <option value="critical">Critical</option>
            <option value="high">High</option>
            <option value="medium">Medium</option>
            <option value="low">Low</option>
          </select>
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="px-3 py-2 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-primary-500 outline-none"
          >
            <option value="">All Statuses</option>
            <option value="detected">Detected</option>
            <option value="acknowledged">Acknowledged</option>
            <option value="resolved">Resolved</option>
            <option value="dismissed">Dismissed</option>
          </select>
        </div>
      </div>

      {/* Drift Cards */}
      {isLoading ? (
        <div className="flex items-center justify-center h-64">
          <div className="animate-spin w-8 h-8 border-2 border-primary-600 border-t-transparent rounded-full" />
        </div>
      ) : drifts.length === 0 ? (
        <div className="card text-center py-16">
          <AlertTriangle className="w-12 h-12 mx-auto text-gray-300 mb-3" />
          <h3 className="text-lg font-medium text-gray-900 mb-1">No drift alerts</h3>
          <p className="text-gray-500 text-sm max-w-md mx-auto">
            Drift alerts will appear here when the system detects misalignment between intent and reality.
            Connect your tools and define sprint goals to get started.
          </p>
        </div>
      ) : (
        <div className="space-y-3">
          {drifts.map((drift) => (
            <Link
              key={drift.id}
              to={`/drifts/${drift.id}`}
              className="card hover:shadow-md transition-shadow block"
            >
              <div className="flex items-start justify-between">
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2 mb-2">
                    <span className={`badge ${severityBadge(drift.severity)}`}>
                      {drift.severity}
                    </span>
                    <span className={`badge ${statusBadge(drift.status)}`}>
                      {drift.status}
                    </span>
                    <span className="text-xs text-gray-400">
                      {drift.detection_method}
                    </span>
                  </div>
                  <h3 className="font-medium text-gray-900 mb-1">{drift.drift_type}</h3>
                  <p className="text-sm text-gray-600 line-clamp-2">{drift.description}</p>

                  {drift.evidence?.length > 0 && (
                    <div className="mt-2 flex items-center gap-2 text-xs text-gray-500">
                      <span>{drift.evidence.length} evidence items</span>
                      <span>·</span>
                      <span>confidence: {drift.confidence?.toFixed(2)}</span>
                    </div>
                  )}
                </div>

                <div className="ml-4 flex-shrink-0 text-right">
                  <div className="text-lg font-semibold text-gray-900">
                    {(drift.confidence * 100).toFixed(0)}%
                  </div>
                  <div className="text-xs text-gray-500">confidence</div>
                </div>
              </div>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
