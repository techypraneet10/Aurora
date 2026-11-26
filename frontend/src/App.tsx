import React, { useState } from 'react';
import { Header } from './components/Header';
import { Sidebar, type NavTab } from './components/Sidebar';
import { useAnalytics } from './hooks/useAnalytics';
import { useHealth } from './hooks/useHealth';
import { AgentWorkflow } from './pages/AgentWorkflow';
import { AnalyticsPage } from './pages/AnalyticsPage';
import { AskDataPage } from './pages/AskDataPage';
import { Dashboard } from './pages/Dashboard';
import { DatasetExplorer } from './pages/DatasetExplorer';
import { SettingsPage } from './pages/SettingsPage';

export const App: React.FC = () => {
  const [currentTab, setCurrentTab] = useState<NavTab>('dashboard');
  const [agentInitialQuery, setAgentInitialQuery] = useState<string>('');

  const { health, loading: healthLoading, refreshHealth } = useHealth(20000);
  const { overview, summary, loading: analyticsLoading, refreshAnalytics } = useAnalytics('sample_orders.csv');

  const handleNavigateToAgents = (query?: string) => {
    if (query) {
      setAgentInitialQuery(query);
    }
    setCurrentTab('ask-data');
  };

  const handleGlobalRefresh = () => {
    refreshHealth();
    refreshAnalytics();
  };

  const getPageTitle = (tab: NavTab): string => {
    switch (tab) {
      case 'dashboard':
        return 'Executive Command Center';
      case 'ask-data':
        return 'Ask Data — Agentic AI Analyst';
      case 'agents':
        return 'Autonomous Research Lab (LangGraph)';
      case 'analytics':
        return 'Statistical Intelligence & ML Modeling';
      case 'dataset':
        return 'Olist Dataset Explorer';
      case 'settings':
        return 'Diagnostics & Configuration';
      default:
        return 'AURORA';
    }
  };

  return (
    <div className="app-layout">
      {/* Sidebar Navigation */}
      <Sidebar currentTab={currentTab} onSelectTab={setCurrentTab} />

      {/* Main Application Area */}
      <div className="main-content">
        <Header
          pageTitle={getPageTitle(currentTab)}
          health={health}
          loading={healthLoading || analyticsLoading}
          onRefresh={handleGlobalRefresh}
        />

        <main className="page-viewport">
          {currentTab === 'dashboard' && (
            <Dashboard
              overview={overview}
              health={health}
              onNavigateToAgents={handleNavigateToAgents}
            />
          )}

          {currentTab === 'ask-data' && (
            <AskDataPage health={health} initialQuestion={agentInitialQuery} />
          )}

          {currentTab === 'agents' && (
            <AgentWorkflow
              health={health}
              initialQuery={agentInitialQuery}
            />
          )}

          {currentTab === 'analytics' && (
            <AnalyticsPage summary={summary} />
          )}

          {currentTab === 'dataset' && (
            <DatasetExplorer summary={summary} />
          )}

          {currentTab === 'settings' && (
            <SettingsPage health={health} />
          )}
        </main>
      </div>
    </div>
  );
};

export default App;
