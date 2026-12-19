import React, { Suspense, lazy, useCallback, useEffect, useState } from 'react';
import { Header } from './components/Header';
import { LoginScreen } from './components/LoginScreen';
import { Sidebar, type NavTab } from './components/Sidebar';
import { WorkspaceOnboarding } from './components/WorkspaceOnboarding';
import { WorkspaceSelector } from './components/WorkspaceSelector';
import { AuroraLogo } from './components/AuroraLogo';
import { SkeletonBlock } from './components/ui/StatePrimitives';
import { useAnalytics } from './hooks/useAnalytics';
import { useHealth } from './hooks/useHealth';
import { apiService, setUnauthorizedHandler } from './services/api';
import type { OnboardingStatusResponse, ServerAccessContext, WorkspaceOption } from './types';

const AgentWorkflow = lazy(() => import('./pages/AgentWorkflow').then((m) => ({ default: m.AgentWorkflow })));
const AnalyticsPage = lazy(() => import('./pages/AnalyticsPage').then((m) => ({ default: m.AnalyticsPage })));
const AskDataPage = lazy(() => import('./pages/AskDataPage').then((m) => ({ default: m.AskDataPage })));
const Dashboard = lazy(() => import('./pages/Dashboard').then((m) => ({ default: m.Dashboard })));
const DatasetExplorer = lazy(() => import('./pages/DatasetExplorer').then((m) => ({ default: m.DatasetExplorer })));
const GovernancePage = lazy(() => import('./pages/GovernancePage').then((m) => ({ default: m.GovernancePage })));
const SettingsPage = lazy(() => import('./pages/SettingsPage').then((m) => ({ default: m.SettingsPage })));

const PageLoader: React.FC = () => (
  <div style={{ padding: 24, display: 'flex', flexDirection: 'column', gap: 16 }}>
    <SkeletonBlock height={28} width="260px" />
    <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: 16 }}>
      <SkeletonBlock height={108} radius={12} />
      <SkeletonBlock height={108} radius={12} />
      <SkeletonBlock height={108} radius={12} />
      <SkeletonBlock height={108} radius={12} />
    </div>
    <SkeletonBlock height={280} radius={12} />
  </div>
);

export const App: React.FC = () => {
  const [currentTab, setCurrentTab] = useState<NavTab>('dashboard');
  const [agentInitialQuery, setAgentInitialQuery] = useState<string>('');
  const [authContext, setAuthContext] = useState<ServerAccessContext | null>(null);
  const [onboardingStatus, setOnboardingStatus] = useState<OnboardingStatusResponse | null>(null);
  const [workspaces, setWorkspaces] = useState<WorkspaceOption[]>([]);
  const [authChecked, setAuthChecked] = useState(false);
  const [sessionExpired, setSessionExpired] = useState(false);
  const [workspaceConfirmed, setWorkspaceConfirmed] = useState(false);
  const [switchingWorkspace, setSwitchingWorkspace] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const isWorkspaceReady = Boolean(authContext && workspaceConfirmed);
  const { health, loading: healthLoading, refreshHealth } = useHealth(20000, isWorkspaceReady);
  const { overview, summary, loading: analyticsLoading, refreshAnalytics } = useAnalytics(
    'sample_orders.csv',
    isWorkspaceReady
  );

  const refreshMe = useCallback(async (autoConfirmSingleOrExplicit = false) => {
    try {
      const me = await apiService.getMe();
      setAuthContext(me.context);
      setWorkspaces(me.workspaces);
      setSessionExpired(false);
      if (autoConfirmSingleOrExplicit || me.workspaces.length === 1) {
        setWorkspaceConfirmed(true);
      }
    } catch {
      setAuthContext(null);
      setWorkspaces([]);
      setWorkspaceConfirmed(false);
      try {
        const ob = await apiService.getOnboardingStatus();
        setOnboardingStatus(ob);
      } catch {
        setOnboardingStatus(null);
      }
    } finally {
      setAuthChecked(true);
    }
  }, []);

  useEffect(() => {
    setUnauthorizedHandler(() => {
      setAuthContext((prev) => {
        if (prev) setSessionExpired(true);
        return null;
      });
      setWorkspaces([]);
      setWorkspaceConfirmed(false);
    });
    // On initial load, confirm workspace automatically if session cookie is valid
    refreshMe(true);
  }, [refreshMe]);

  const handleLoginSuccess = async (ctx: ServerAccessContext, hadExplicitWorkspaceSlug: boolean) => {
    setSessionExpired(false);
    setOnboardingStatus(null);
    setAuthContext(ctx);
    await refreshMe(hadExplicitWorkspaceSlug);
  };

  const handleOnboardingRequired = async () => {
    setSessionExpired(false);
    try {
      const ob = await apiService.getOnboardingStatus();
      setOnboardingStatus(ob);
    } catch {
      setOnboardingStatus(null);
    }
  };

  const handleOnboardingComplete = async (ctx: ServerAccessContext) => {
    setOnboardingStatus(null);
    setAuthContext(ctx);
    await refreshMe(true);
  };

  const handleOnboardingLogout = async () => {
    await apiService.onboardingLogout();
    setOnboardingStatus(null);
  };

  const handleSelectWorkspaceFromScreen = async (workspaceId: string) => {
    const res = await apiService.switchWorkspace(workspaceId);
    setAuthContext(res.context);
    setWorkspaceConfirmed(true);
    await refreshMe(true);
  };

  const handleSwitchWorkspace = async (workspaceId: string) => {
    setSwitchingWorkspace(true);
    try {
      const res = await apiService.switchWorkspace(workspaceId);
      setAuthContext(res.context);
      setCurrentTab('dashboard');
      await refreshMe(true);
      refreshHealth();
      refreshAnalytics();
    } finally {
      setSwitchingWorkspace(false);
    }
  };

  const handleLogout = async () => {
    await apiService.logout();
    setAuthContext(null);
    setWorkspaces([]);
    setWorkspaceConfirmed(false);
    setSessionExpired(false);
    setCurrentTab('dashboard');
  };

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
        return 'Overview';
      case 'ask-data':
        return 'Ask Data';
      case 'agents':
        return 'Investigations';
      case 'analytics':
        return 'Statistical Intelligence';
      case 'dataset':
        return 'Dataset Explorer';
      case 'governance':
        return 'Governance';
      case 'settings':
        return 'System & Diagnostics';
      default:
        return 'AURORA';
    }
  };

  if (!authChecked) {
    return (
      <div
        style={{
          minHeight: '100vh',
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'center',
          gap: 14,
          backgroundColor: '#FFFFFF',
        }}
      >
        <AuroraLogo variant="blue" size="md" />
        <div style={{ color: '#64748B', fontSize: '0.88rem' }}>Initializing workspace...</div>
      </div>
    );
  }

  if (!authContext) {
    if (onboardingStatus?.onboarding_required) {
      return (
        <WorkspaceOnboarding
          status={onboardingStatus}
          onComplete={handleOnboardingComplete}
          onLogout={handleOnboardingLogout}
        />
      );
    }
    return (
      <LoginScreen
        onSuccess={handleLoginSuccess}
        onOnboardingRequired={handleOnboardingRequired}
        sessionExpired={sessionExpired}
      />
    );
  }

  if (!workspaceConfirmed || workspaces.length === 0) {
    return (
      <WorkspaceSelector
        workspaces={workspaces}
        currentWorkspaceId={authContext.workspace_id}
        onSelect={handleSelectWorkspaceFromScreen}
        onLogout={handleLogout}
      />
    );
  }

  const activeWorkspace = workspaces.find((w) => w.workspace_id === authContext.workspace_id);

  const renderPage = () => {
    switch (currentTab) {
      case 'dashboard':
        return (
          <Dashboard
            overview={overview}
            health={health}
            onNavigateToAgents={handleNavigateToAgents}
          />
        );
      case 'ask-data':
        return <AskDataPage health={health} initialQuestion={agentInitialQuery} />;
      case 'agents':
        return <AgentWorkflow health={health} initialQuery={agentInitialQuery} authContext={authContext} />;
      case 'analytics':
        return <AnalyticsPage summary={summary} />;
      case 'dataset':
        return <DatasetExplorer summary={summary} />;
      case 'governance':
        return <GovernancePage authContext={authContext} />;
      case 'settings':
        return <SettingsPage health={health} />;
      default:
        return (
          <Dashboard
            overview={overview}
            health={health}
            onNavigateToAgents={handleNavigateToAgents}
          />
        );
    }
  };

  return (
    <div className="app-layout aurora-page-enter">
      <Sidebar
        currentTab={currentTab}
        onSelectTab={setCurrentTab}
        authContext={authContext}
        workspaces={workspaces}
        onSwitchWorkspace={handleSwitchWorkspace}
        onLogout={handleLogout}
        collapsed={sidebarCollapsed}
        onToggleCollapse={() => setSidebarCollapsed((c) => !c)}
        mobileOpen={mobileMenuOpen}
        onCloseMobile={() => setMobileMenuOpen(false)}
        switchingWorkspace={switchingWorkspace}
      />

      <main className="main-content" key={authContext.workspace_id}>
        <Header
          pageTitle={getPageTitle(currentTab)}
          workspaceName={activeWorkspace?.name}
          health={health}
          loading={healthLoading || analyticsLoading || switchingWorkspace}
          onRefresh={handleGlobalRefresh}
          onOpenMobileMenu={() => setMobileMenuOpen(true)}
        />

        <div className="page-viewport">
          <Suspense fallback={<PageLoader />}>{renderPage()}</Suspense>
        </div>
      </main>
    </div>
  );
};

export default App;
