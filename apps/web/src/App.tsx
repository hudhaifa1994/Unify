import React, { useEffect, useState } from 'react';
import {
  BarChart3,
  Bell,
  Building2,
  CreditCard,
  FileCheck2,
  FolderArchive,
  FolderKanban,
  Landmark,
  LayoutDashboard,
  LogOut,
  Menu,
  Moon,
  Receipt,
  Scale,
  Search,
  Settings,
  Shield,
  Sun,
  TrendingUp,
  Users,
  Wallet,
  WalletCards,
} from 'lucide-react';
import { apiRequest, clearTokens, getAccessToken, getRefreshToken, setTokens } from './api/client';
import { DashboardPage } from './pages/DashboardPage';
import { ProgramsPage } from './pages/ProgramsPage';
import { BudgetsPage } from './pages/BudgetsPage';
import { DebtsPage } from './pages/DebtsPage';
import { ExpensesPage } from './pages/ExpensesPage';
import { TeamPage } from './pages/TeamPage';
import { AdvancesPage, VouchersPage } from './pages/AdvancesVouchersPage';
import { ArchivePage, ReportsPage } from './pages/ReportsArchivePage';
import { NotificationsPage, SettingsPage, UsersAndAuditPage } from './pages/AdminSettingsPage';
import { RevenuesPnlPage, TreasuryPage, VendorsPage } from './pages/TreasuryFinancePage';
import { TrialBalancePage } from './pages/Phase3Page';
import { Modal } from './components/ui';

type PageKey =
  | 'dashboard'
  | 'programs'
  | 'budgets'
  | 'expenses'
  | 'debts'
  | 'team'
  | 'advances'
  | 'vouchers'
  | 'treasury'
  | 'vendors'
  | 'revenues'
  | 'trial_balance'
  | 'reports'
  | 'archive'
  | 'users'
  | 'notifications'
  | 'settings';

export function App() {
  const [user, setUser] = useState<any>(null);
  const [checkingAuth, setCheckingAuth] = useState(true);
  const [page, setPage] = useState<PageKey>('dashboard');
  const [selectedProgramId, setSelectedProgramId] = useState<number | null>(null);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [unreadCount, setUnreadCount] = useState(0);
  const [theme, setTheme] = useState<'light' | 'dark'>(() => {
    const saved = localStorage.getItem('akkad_theme');
    return saved === 'dark' ? 'dark' : 'light';
  });

  // Login state
  const [username, setUsername] = useState('admin');
  const [password, setPassword] = useState('Admin@2026!');
  const [totpCode, setTotpCode] = useState('');
  const [needs2fa, setNeeds2fa] = useState(false);
  const [loginError, setLoginError] = useState('');
  const [loggingIn, setLoggingIn] = useState(false);

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);
    localStorage.setItem('akkad_theme', theme);
  }, [theme]);

  // Global search state
  const [searchTerm, setSearchTerm] = useState('');
  const [searchResults, setSearchResults] = useState<any>(null);

  const can = (perm: string) => {
    if (!user) return false;
    return Boolean(user.is_superuser || user.permissions?.includes('*') || user.permissions?.includes(perm));
  };

  const refreshUnread = async () => {
    try {
      const r = await apiRequest('/notifications?unread_only=true');
      setUnreadCount(r.unread_count || 0);
    } catch {
      // ignore
    }
  };

  const isProgramProductionManager = (u: any) =>
    Boolean(u?.is_program_scoped && (u?.roles || []).some((r: any) => r.code === 'program_production_manager'));

  useEffect(() => {
    const token = getAccessToken();
    if (!token) {
      setCheckingAuth(false);
      return;
    }
    apiRequest('/auth/me')
      .then((u) => {
        setUser(u);
        if (isProgramProductionManager(u)) setPage('expenses');
        refreshUnread();
      })
      .catch(() => clearTokens())
      .finally(() => setCheckingAuth(false));
  }, []);

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoginError('');
    setLoggingIn(true);
    try {
      const resp = await apiRequest('/auth/login', {
        method: 'POST',
        body: {
          username,
          password,
          totp_code: totpCode.trim() || undefined,
          device_name: 'Al Akkad Web Enterprise',
        },
      });
      setTokens(resp.access_token, resp.refresh_token);
      setUser(resp.user);
      setPage(isProgramProductionManager(resp.user) ? 'expenses' : 'dashboard');
      setNeeds2fa(false);
      setTotpCode('');
      refreshUnread();
    } catch (ex: any) {
      if (String(ex.message || '').includes('2FA_REQUIRED')) {
        setNeeds2fa(true);
        setLoginError('الحساب محمي بالمصادقة الثنائية (2FA). يرجى إدخال الرمز السداسي من تطبيق Authenticator.');
      } else {
        setLoginError(ex.message);
      }
    } finally {
      setLoggingIn(false);
    }
  };

  const handleLogout = async () => {
    const rt = getRefreshToken();
    if (rt) {
      try {
        await apiRequest('/auth/logout', { method: 'POST', body: { refresh_token: rt } });
      } catch {
        // ignore
      }
    }
    clearTokens();
    setUser(null);
  };

  const runGlobalSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!searchTerm.trim()) return;
    const res = await apiRequest(`/search?q=${encodeURIComponent(searchTerm.trim())}`);
    setSearchResults(res);
  };

  if (checkingAuth) {
    return (
      <div className="login-page">
        <div style={{ textAlign: 'center', color: 'white' }}>
          <img src="/branding/logo_login_512.png" alt="شعار العقاد" style={{ width: 150, height: 150 }} />
          <h3>جارٍ تحميل نظام العقاد المحاسبي...</h3>
        </div>
      </div>
    );
  }

  if (!user) {
    return (
      <div className="login-page">
        <div className="login-card">
          <img className="login-logo" src="/branding/logo_login_512.png" alt="الشعار الرسمي لنظام العقاد المحاسبي" />
          <h1 className="login-title">العقاد – النظام المحاسبي</h1>
          <p className="login-sub">شركة العقاد للإنتاج الإعلامي والفني • AL AKKAD ACCOUNTING SYSTEM</p>

          <form onSubmit={handleLogin}>
            <div className="field">
              <label>اسم المستخدم أو البريد الإلكتروني</label>
              <input required value={username} onChange={(e) => setUsername(e.target.value)} placeholder="admin" />
            </div>
            <div className="field">
              <label>كلمة المرور</label>
              <input type="password" required value={password} onChange={(e) => setPassword(e.target.value)} />
            </div>
            {needs2fa && (
              <div className="field">
                <label>رمز المصادقة الثنائية (2FA — 6 أرقام)</label>
                <input
                  required
                  maxLength={6}
                  autoFocus
                  placeholder="123456"
                  value={totpCode}
                  onChange={(e) => setTotpCode(e.target.value)}
                />
              </div>
            )}
            {loginError && <div className="alert-banner alert-danger">{loginError}</div>}
            <button className="btn" type="submit" disabled={loggingIn} style={{ width: '100%', justifyContent: 'center', marginTop: 6 }}>
              {loggingIn ? 'جارٍ التحقق...' : 'تسجيل الدخول الآمن'}
            </button>
          </form>

          <div style={{ marginTop: 18, paddingTop: 14, borderTop: '1px solid #E2E8F0', fontSize: 12, color: '#64748B', textAlign: 'right' }}>
            <strong>حسابات الاختبار المهيأة (بيانات تجريبية منفصلة):</strong>
            <div>مدير النظام: <code>admin</code> / <code>Admin@2026!</code></div>
            <div>المدير المالي: <code>finance</code> / <code>Fin@2026!</code> • المراجع: <code>auditor</code> / <code>Audit@2026!</code></div>
            <div>مدير إنتاج برنامج 1: <code>prod_rahala</code> / <code>Prod@2026!</code></div>
          </div>

          <div
            style={{
              marginTop: 14,
              padding: '10px 12px',
              borderRadius: 10,
              background: '#F1F5F9',
              textAlign: 'center',
              fontSize: 12,
              color: '#071D49',
            }}
          >
            <div style={{ fontWeight: 700 }}>تصميم وتطوير: المهندس / حذيفة الحميري</div>
            <div dir="ltr" style={{ fontSize: 11.5, color: '#475569', marginTop: 2 }}>
              +967776604099 &nbsp;•&nbsp; @h_iaa94
            </div>
          </div>
        </div>
      </div>
    );
  }

  // Main Menu — strictly restricted to Expenses, Debts & Sync Notifications for Per-Program Production Managers
  const scopedPm = isProgramProductionManager(user);
  const allNavItems: { key: PageKey; label: string; icon: any; perm: string; badge?: number }[] = scopedPm
    ? [
        { key: 'expenses', label: 'مصروفات البرنامج', icon: Receipt, perm: 'expenses.view' },
        { key: 'debts', label: 'الديون والالتزامات', icon: CreditCard, perm: 'debts.view' },
        { key: 'notifications', label: 'إشعارات المزامنة', icon: Bell, perm: 'notifications.view', badge: unreadCount },
      ]
    : [
        { key: 'dashboard', label: 'لوحة التحكم', icon: LayoutDashboard, perm: 'dashboard.view' },
        { key: 'programs', label: 'البرامج والمشاريع', icon: FolderKanban, perm: 'programs.view' },
        { key: 'budgets', label: 'الميزانيات', icon: Wallet, perm: 'budgets.view' },
        { key: 'expenses', label: 'المصروفات', icon: Receipt, perm: 'expenses.view' },
        { key: 'debts', label: 'الديون والالتزامات', icon: CreditCard, perm: 'debts.view' },
        { key: 'team', label: 'فريق العمل والمستحقات', icon: Users, perm: 'team.view' },
        { key: 'advances', label: 'السلف والتسويات', icon: WalletCards, perm: 'advances.view' },
        { key: 'vouchers', label: 'سندات الصرف', icon: FileCheck2, perm: 'vouchers.view' },
        { key: 'treasury', label: 'الخزينة والبنوك', icon: Landmark, perm: 'treasury.view' },
        { key: 'vendors', label: 'الموردون وشركات التأجير', icon: Building2, perm: 'vendors.view' },
        { key: 'revenues', label: 'الإيرادات والربحية P&L', icon: TrendingUp, perm: 'revenues.view' },
        { key: 'trial_balance', label: 'ميزان المراجعة (GL)', icon: Scale, perm: 'reports.view' },
        { key: 'reports', label: 'التقارير', icon: BarChart3, perm: 'reports.view' },
        { key: 'archive', label: 'الأرشيف والمرفقات', icon: FolderArchive, perm: 'attachments.view' },
        { key: 'users', label: 'المستخدمون والصلاحيات', icon: Shield, perm: 'users.view' },
        { key: 'notifications', label: 'الإشعارات', icon: Bell, perm: 'notifications.view', badge: unreadCount },
        { key: 'settings', label: 'الإعدادات', icon: Settings, perm: 'settings.view' },
      ];
  const navItems = allNavItems.filter((item) => can(item.perm));

  const activeNav = navItems.find((n) => n.key === page) || navItems[0];

  const navigate = (k: PageKey) => {
    setPage(k);
    if (k !== 'programs' && k !== 'budgets') setSelectedProgramId(null);
    setSidebarOpen(false);
  };

  return (
    <div className="app-shell">
      <aside className={`sidebar ${sidebarOpen ? 'open' : ''}`}>
        <div className="sidebar-brand">
          <img src="/branding/logo_header_128.png" alt="العقاد" />
          <div>
            <div className="brand-name">العقاد المحاسبي</div>
            <div className="brand-en">AL AKKAD ACCOUNTING</div>
          </div>
        </div>

        <div className="nav-section-label">القائمة الرئيسية</div>
        <nav className="nav-list">
          {navItems.map((item) => {
            const Icon = item.icon;
            return (
              <button
                key={item.key}
                className={`nav-item ${page === item.key ? 'active' : ''}`}
                onClick={() => navigate(item.key)}
              >
                <Icon size={18} />
                <span>{item.label}</span>
                {item.badge ? <span className="nav-badge">{item.badge}</span> : null}
              </button>
            );
          })}
        </nav>

        <div
          style={{
            padding: '8px 14px',
            borderTop: '1px solid rgba(255,255,255,0.1)',
            background: 'rgba(0,0,0,0.18)',
            fontSize: 11,
          }}
        >
          <div style={{ color: '#FFC21A', fontWeight: 700 }}>تصميم: المهندس / حذيفة الحميري</div>
          <div dir="ltr" style={{ color: 'rgba(255,255,255,0.75)', fontSize: 10.5, marginTop: 2 }}>
            +967776604099 • @h_iaa94
          </div>
        </div>

        <div className="sidebar-footer">
          <div>
            <div className="user-chip-name">{user.full_name}</div>
            <div className="user-chip-role">{user.roles?.[0]?.name_ar || 'مستخدم'}</div>
          </div>
          <button className="btn btn-sm btn-gold" onClick={handleLogout} title="تسجيل الخروج">
            <LogOut size={14} />
          </button>
        </div>
      </aside>

      <div className="workspace">
        <header className="topbar">
          <div className="breadcrumb">
            <button className="btn btn-secondary btn-sm mobile-menu-btn" onClick={() => setSidebarOpen(!sidebarOpen)}>
              <Menu size={18} />
            </button>
            <span>العقاد – النظام المحاسبي</span>
            <span style={{ color: '#94A3B8' }}>/</span>
            <span style={{ color: '#0755B8' }}>{activeNav?.label}</span>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={() => setTheme(theme === 'dark' ? 'light' : 'dark')}
              title={theme === 'dark' ? 'التبديل إلى الوضع النهاري' : 'التبديل إلى الوضع الليلي'}
            >
              {theme === 'dark' ? <Sun size={15} /> : <Moon size={15} />}
              <span>{theme === 'dark' ? 'نهاري' : 'ليلي'}</span>
            </button>
            <form className="global-search" onSubmit={runGlobalSearch}>
              <Search size={16} color="#64748B" />
              <input
                placeholder="بحث موحّد: برامج، فريق، مصروفات، سلف، سندات..."
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
              />
            </form>
          </div>
        </header>

        <main className="content">
          {page === 'dashboard' && (
            <DashboardPage
              onOpenProgram={(id) => {
                setSelectedProgramId(id);
                setPage('programs');
              }}
              onNavigate={(p) => navigate(p as PageKey)}
            />
          )}
          {page === 'programs' && (
            <ProgramsPage selectedProgramId={selectedProgramId} onSelectProgram={setSelectedProgramId} can={can} />
          )}
          {page === 'budgets' && <BudgetsPage can={can} />}
          {page === 'expenses' && <ExpensesPage can={can} />}
          {page === 'debts' && <DebtsPage can={can} user={user} />}
          {page === 'team' && <TeamPage can={can} />}
          {page === 'advances' && <AdvancesPage can={can} />}
          {page === 'vouchers' && <VouchersPage can={can} />}
          {page === 'treasury' && <TreasuryPage can={can} />}
          {page === 'vendors' && <VendorsPage can={can} />}
          {page === 'revenues' && <RevenuesPnlPage can={can} />}
          {page === 'trial_balance' && <TrialBalancePage />}
          {page === 'reports' && <ReportsPage can={can} />}
          {page === 'archive' && <ArchivePage can={can} />}
          {page === 'users' && <UsersAndAuditPage can={can} />}
          {page === 'notifications' && <NotificationsPage onUnreadChange={refreshUnread} />}
          {page === 'settings' && <SettingsPage can={can} />}
        </main>
      </div>

      {searchResults && (
        <Modal title={`نتائج البحث الموحّد عن: "${searchResults.query}"`} onClose={() => setSearchResults(null)}>
          <div style={{ display: 'grid', gap: 12 }}>
            <div>
              <strong>البرامج ({searchResults.programs.length}):</strong>
              {searchResults.programs.map((p: any) => (
                <div key={p.id} style={{ padding: '4px 0' }}>
                  <button
                    className="btn btn-secondary btn-sm"
                    onClick={() => {
                      setSearchResults(null);
                      setSelectedProgramId(p.id);
                      setPage('programs');
                    }}
                  >
                    {p.name} ({p.code})
                  </button>
                </div>
              ))}
            </div>
            <div>
              <strong>فريق العمل ({searchResults.team_members.length}):</strong>{' '}
              {searchResults.team_members.map((m: any) => m.full_name).join('، ') || '—'}
            </div>
            <div>
              <strong>المصروفات ({searchResults.expenses.length}):</strong>{' '}
              {searchResults.expenses.map((e: any) => `${e.receiver_name} (${e.amount} ${e.currency_code})`).join('، ') || '—'}
            </div>
            <div>
              <strong>السلف ({searchResults.advances.length}):</strong>{' '}
              {searchResults.advances.map((a: any) => `${a.advance_number} (${a.beneficiary_name})`).join('، ') || '—'}
            </div>
            <div>
              <strong>سندات الصرف ({searchResults.vouchers.length}):</strong>{' '}
              {searchResults.vouchers.map((v: any) => v.voucher_number).join('، ') || '—'}
            </div>
          </div>
        </Modal>
      )}
    </div>
  );
}
