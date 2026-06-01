import React, { useState } from 'react';
import { GitBranch, Plus, ArrowRight } from 'lucide-react';
import { listWorkspaces, createWorkspace } from '../lib/api';
import { useQuery } from '@tanstack/react-query';

export default function WorkspaceSetup({ onSelect }) {
  const [name, setName] = useState('');
  const [slug, setSlug] = useState('');
  const [creating, setCreating] = useState(false);

  const { data: workspacesData, isLoading, refetch } = useQuery({
    queryKey: ['workspaces'],
    queryFn: listWorkspaces,
  });

  const handleCreate = async (e) => {
    e.preventDefault();
    if (!name || !slug) return;
    setCreating(true);
    try {
      const { data } = await createWorkspace(name, slug);
      onSelect(data);
    } catch (err) {
      console.error('Failed to create workspace:', err);
      alert('Failed to create workspace. Please try again.');
    } finally {
      setCreating(false);
    }
  };

  const generateSlug = (n) => {
    return n.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/(^-|-$)/g, '');
  };

  const workspaces = workspacesData?.data || [];

  return (
    <div className="min-h-screen bg-gray-50 flex items-center justify-center p-4">
      <div className="max-w-md w-full">
        {/* Logo */}
        <div className="text-center mb-8">
          <div className="inline-flex items-center justify-center w-16 h-16 rounded-2xl bg-primary-600 mb-4">
            <GitBranch className="w-8 h-8 text-white" />
          </div>
          <h1 className="text-2xl font-bold text-gray-900">Agentic OS</h1>
          <p className="text-gray-500 mt-1">Closed-loop intelligence for engineering teams</p>
        </div>

        <div className="card">
          {workspaces.length > 0 ? (
            <>
              <h2 className="text-lg font-semibold mb-4">Select Workspace</h2>
              <div className="space-y-2 mb-6">
                {workspaces.map((ws) => (
                  <button
                    key={ws.id}
                    onClick={() => onSelect(ws)}
                    className="w-full flex items-center justify-between p-3 rounded-lg border border-gray-200 hover:border-primary-300 hover:bg-primary-50 transition-colors"
                  >
                    <div className="text-left">
                      <p className="font-medium text-gray-900">{ws.name}</p>
                      <p className="text-sm text-gray-500">{ws.slug}</p>
                    </div>
                    <ArrowRight className="w-4 h-4 text-gray-400" />
                  </button>
                ))}
              </div>
              <div className="border-t pt-4">
                <p className="text-sm text-gray-500 mb-3">Or create a new workspace</p>
              </div>
            </>
          ) : (
            <h2 className="text-lg font-semibold mb-4">Create Your Workspace</h2>
          )}

          <form onSubmit={handleCreate} className="space-y-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Workspace Name
              </label>
              <input
                type="text"
                value={name}
                onChange={(e) => {
                  setName(e.target.value);
                  if (!slug) setSlug(generateSlug(e.target.value));
                }}
                placeholder="Acme Engineering"
                className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-primary-500 focus:border-primary-500 outline-none"
                required
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Slug
              </label>
              <input
                type="text"
                value={slug}
                onChange={(e) => setSlug(e.target.value)}
                placeholder="acme-engineering"
                className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-primary-500 focus:border-primary-500 outline-none"
                required
              />
              <p className="text-xs text-gray-500 mt-1">Used in URLs and API references</p>
            </div>
            <button
              type="submit"
              disabled={creating || !name || !slug}
              className="w-full btn-primary flex items-center justify-center gap-2 disabled:opacity-50"
            >
              {creating ? 'Creating...' : (
                <>
                  <Plus className="w-4 h-4" />
                  Create Workspace
                </>
              )}
            </button>
          </form>
        </div>

        <p className="text-center text-xs text-gray-400 mt-6">
          Agentic OS v0.1.0 — Pre-seed MVP
        </p>
      </div>
    </div>
  );
}
