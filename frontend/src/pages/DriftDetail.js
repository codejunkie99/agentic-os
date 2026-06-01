import React from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { ArrowLeft, AlertTriangle, CheckCircle, XCircle, MessageSquare, ExternalLink } from 'lucide-react';
import { getDrift, submitFeedback } from '../lib/api';

export default function DriftDetail({ workspaceId }) {
  const { driftId } = useParams();
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const { data, isLoading } = useQuery({
    queryKey: ['drift', workspaceId, driftId],
    queryFn: () => getDrift(workspaceId, driftId),
  });

  const feedbackMutation = useMutation({
    mutationFn: ({ feedback, reason }) => submitFeedback(workspaceId, driftId, feedback, reason),
    onSuccess: () => {
      queryClient.invalidateQueries(['drift', workspaceId, driftId]);
      queryClient.invalidateQueries(['drifts', workspaceId]);
      queryClient.invalidateQueries(['drift-stats', workspaceId]);
    },
  });

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin w-8 h-8 border-2 border-primary-600 border-t-transparent rounded-full" />
      </div>
    );
  }

  const drift = data?.data;
  if (!drift) {
    return (
      <div className="card text-center py-16">
        <AlertTriangle className="w-12 h-12 mx-auto text-gray-300 mb-3" />
        <h3 className="text-lg font-medium text-gray-900">Drift not found</h3>
        <button onClick={() => navigate('/drifts')} className="btn-primary mt-4">
          <ArrowLeft className="w-4 h-4 mr-2" />
          Back to Drifts
        </button>
      </div>
    );
  }

  const severityColors = {
    critical: 'text-red-600 bg-red-50 border-red-200',
    high: 'text-orange-600 bg-orange-50 border-orange-200',
    medium: 'text-yellow-600 bg-yellow-50 border-yellow-200',
    low: 'text-blue-600 bg-blue-50 border-blue-200',
  };

  return (
    <div className="space-y-6">
      {/* Back + Header */}
      <div>
        <button
          onClick={() => navigate('/drifts')}
          className="flex items-center gap-2 text-sm text-gray-500 hover:text-gray-700 mb-4"
        >
          <ArrowLeft className="w-4 h-4" />
          Back to drift alerts
        </button>

        <div className="flex items-center gap-3 mb-2">
          <span className={`px-3 py-1 rounded-full text-xs font-semibold border ${
            severityColors[drift.severity] || severityColors.low
          }`}>
            {drift.severity?.toUpperCase()}
          </span>
          <span className="text-sm text-gray-500">{drift.drift_type}</span>
        </div>
        <h1 className="text-2xl font-bold text-gray-900">{drift.drift_type}</h1>
        <p className="text-gray-600 mt-1">{drift.drift_description}</p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Main Content */}
        <div className="lg:col-span-2 space-y-4">
          {/* Expected vs Observed */}
          <div className="card">
            <h3 className="font-semibold text-gray-900 mb-4">Expected vs. Observed</h3>
            <div className="space-y-4">
              <div className="p-4 bg-green-50 rounded-lg border border-green-200">
                <p className="text-xs font-medium text-green-700 uppercase tracking-wide mb-1">Expected</p>
                <p className="text-sm text-gray-800">{drift.expected_state}</p>
              </div>
              <div className="p-4 bg-red-50 rounded-lg border border-red-200">
                <p className="text-xs font-medium text-red-700 uppercase tracking-wide mb-1">Observed</p>
                <p className="text-sm text-gray-800">{drift.observed_state}</p>
              </div>
            </div>
          </div>

          {/* Evidence */}
          {drift.evidence?.length > 0 && (
            <div className="card">
              <h3 className="font-semibold text-gray-900 mb-4">Evidence Chain</h3>
              <div className="space-y-3">
                {drift.evidence.map((ev, i) => (
                  <div key={i} className="flex items-start gap-3 p-3 bg-gray-50 rounded-lg">
                    <div className={`w-2 h-2 rounded-full mt-2 flex-shrink-0 ${
                      ev.type === 'supporting' ? 'bg-green-500' :
                      ev.type === 'contradicting' ? 'bg-red-500' :
                      'bg-gray-400'
                    }`} />
                    <div className="flex-1">
                      <div className="flex items-center gap-2 mb-1">
                        <span className="text-xs font-medium text-gray-600 capitalize">{ev.type}</span>
                        <span className="text-xs text-gray-400">from {ev.source}</span>
                      </div>
                      <p className="text-sm text-gray-700">{ev.excerpt}</p>
                      {ev.url && (
                        <a href={ev.url} target="_blank" rel="noopener noreferrer"
                          className="text-xs text-primary-600 hover:underline flex items-center gap-1 mt-1">
                          <ExternalLink className="w-3 h-3" />
                          View source
                        </a>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Reasoning Trace */}
          {drift.reasoning_trace && (
            <div className="card">
              <h3 className="font-semibold text-gray-900 mb-3">Reasoning Trace</h3>
              <div className="p-3 bg-gray-50 rounded-lg">
                <p className="text-sm text-gray-700 font-mono whitespace-pre-wrap">{drift.reasoning_trace}</p>
              </div>
            </div>
          )}
        </div>

        {/* Sidebar */}
        <div className="space-y-4">
          {/* Meta */}
          <div className="card space-y-3">
            <h3 className="font-semibold text-gray-900">Details</h3>
            <div className="space-y-2 text-sm">
              <div className="flex justify-between">
                <span className="text-gray-500">Method</span>
                <span className="font-medium text-gray-900">{drift.detection_method}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-500">Confidence</span>
                <span className="font-medium text-gray-900">{(drift.confidence * 100).toFixed(1)}%</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-500">Status</span>
                <span className="font-medium text-gray-900 capitalize">{drift.status}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-500">Created</span>
                <span className="text-gray-700">{drift.created_at ? new Date(drift.created_at).toLocaleString() : 'N/A'}</span>
              </div>
            </div>
          </div>

          {/* Actions */}
          {drift.status === 'detected' && (
            <div className="card space-y-3">
              <h3 className="font-semibold text-gray-900">Your Feedback</h3>
              <p className="text-sm text-gray-500">Is this drift detection accurate?</p>
              <div className="space-y-2">
                <button
                  onClick={() => feedbackMutation.mutate({ feedback: 'confirmed', reason: 'Accurate detection' })}
                  disabled={feedbackMutation.isLoading}
                  className="w-full btn-primary flex items-center justify-center gap-2 disabled:opacity-50"
                >
                  <CheckCircle className="w-4 h-4" />
                  Confirm — This is accurate
                </button>
                <button
                  onClick={() => feedbackMutation.mutate({ feedback: 'false_positive', reason: 'False positive' })}
                  disabled={feedbackMutation.isLoading}
                  className="w-full btn-secondary flex items-center justify-center gap-2 disabled:opacity-50"
                >
                  <XCircle className="w-4 h-4" />
                  Dismiss — False positive
                </button>
              </div>
              {feedbackMutation.isSuccess && (
                <p className="text-sm text-green-600 text-center">Feedback submitted!</p>
              )}
            </div>
          )}

          {drift.human_feedback && (
            <div className="card bg-gray-50">
              <h3 className="font-semibold text-gray-900 mb-2">Human Feedback</h3>
              <div className="flex items-center gap-2 mb-2">
                {drift.human_feedback === 'confirmed' ? (
                  <CheckCircle className="w-5 h-5 text-green-600" />
                ) : (
                  <XCircle className="w-5 h-5 text-red-600" />
                )}
                <span className="font-medium text-gray-900 capitalize">{drift.human_feedback}</span>
              </div>
              {drift.feedback_reason && (
                <p className="text-sm text-gray-600">{drift.feedback_reason}</p>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
