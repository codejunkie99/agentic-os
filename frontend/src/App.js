import React, { useState } from 'react';
import { Routes, Route, Navigate } from 'react-router-dom';
import Layout from './components/Layout';
import Dashboard from './pages/Dashboard';
import DriftList from './pages/DriftList';
import DriftDetail from './pages/DriftDetail';
import EventFeed from './pages/EventFeed';
import ConnectorSetup from './pages/ConnectorSetup';
import WorkspaceSetup from './pages/WorkspaceSetup';

function App() {
  const [workspace, setWorkspace] = useState(() => {
    const saved = localStorage.getItem('agentic_workspace');
    return saved ? JSON.parse(saved) : null;
  });

  const handleWorkspaceSelect = (ws) => {
    setWorkspace(ws);
    localStorage.setItem('agentic_workspace', JSON.stringify(ws));
  };

  if (!workspace) {
    return <WorkspaceSetup onSelect={handleWorkspaceSelect} />;
  }

  return (
    <Layout workspace={workspace} onWorkspaceChange={handleWorkspaceSelect}>
      <Routes>
        <Route path="/" element={<Dashboard workspaceId={workspace.id} />} />
        <Route path="/drifts" element={<DriftList workspaceId={workspace.id} />} />
        <Route path="/drifts/:driftId" element={<DriftDetail workspaceId={workspace.id} />} />
        <Route path="/events" element={<EventFeed workspaceId={workspace.id} />} />
        <Route path="/connectors" element={<ConnectorSetup workspaceId={workspace.id} />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </Layout>
  );
}

export default App;
