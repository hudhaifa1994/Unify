import React, { useEffect, useState } from 'react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  DollarSign,
  FolderKanban,
  Receipt,
  RefreshCw,
  Users,
  Wallet,
} from 'lucide-react';
import { apiRequest } from '../api/client';
import { formatMoney, StatusBadge } from '../components/ui';

const CHART_COLORS = ['#071D49', '#0755B8', '#6DAFFF', '#FFC21A', '#FF7900', '#15803D', '#7C3AED'];

export function DashboardPage({
  onOpenProgram,
  onNavigate,
}: {
  onOpenProgram: (id: number) => void;
  onNavigate?: (page: string) => void;
}) {
  const [data, setData] = useState<any>(null);
  const [programsList, setProgramsList] = useState<any[]>([]);
  const [programFilter, setProgramFilter] = useState<string>('');
  const [statusFilter, setStatusFilter] = useState<string>('');
  const [dateFrom, setDateFrom] = useState<string>('');
  const [dateTo, setDateTo] = useState<string>('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const load = async () => {
    setLoading(true);
    setError('');
    try {
      const qs = new URLSearchParams();
      if (programFilter) qs.set('program_id', programFilter);
      if (statusFilter) qs.set('status', statusFilter);
      if (dateFrom) qs.set('date_from', dateFrom);
      if (dateTo) qs.set('date_to', dateTo);
      const [summary, progs] = await Promise.all([
        apiRequest(`/dashboard/summary${qs.toString() ? `?${qs}` : ''}`),
        apiRequest('/programs'),
      ]);
      setData(summary);
      setProgramsList(progs);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [programFilter, statusFilter, dateFrom, dateTo]);

  if (loading && !data) return <div className="empty-state">جارٍ تحميل المؤشرات المالية...</div>;
  if (error) return <div className="alert-banner alert-danger">{error}</div>;

  const kpis = data?.kpis || {};
  const cur = data?.base_currency || 'SAR';
  const charts = data?.charts || {};

  return (
    <div>
      <div className="page-head">
        <div>
          <h2 className="page-title">لوحة التحكم المالية والإدارية</h2>
          <p className="page-sub">مؤشرات فورية دقيقة من قاعدة البيانات المركزية بعملة الأساس ({cur}) — مع فصل كامل بين الالتزامات والمصروف الفعلي</p>
        </div>
        <div className="actions-row">
          <select
            value={programFilter}
            onChange={(e) => setProgramFilter(e.target.value)}
            style={{ padding: '8px 12px', borderRadius: 9, border: '1px solid #CBD5E1', fontFamily: 'inherit' }}
          >
            <option value="">جميع البرامج</option>
            {programsList.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            style={{ padding: '8px 12px', borderRadius: 9, border: '1px solid #CBD5E1', fontFamily: 'inherit' }}
          >
            <option value="">جميع الحالات</option>
            <option value="in_progress">قيد التنفيذ</option>
            <option value="approved">معتمد</option>
            <option value="planning">قيد التخطيط</option>
            <option value="completed">مكتمل</option>
          </select>
          <input type="date" value={dateFrom} onChange={(e) => setDateFrom(e.target.value)} title="من تاريخ" style={{ padding: '7px 10px', borderRadius: 9, border: '1px solid #CBD5E1', fontFamily: 'inherit' }} />
          <input type="date" value={dateTo} onChange={(e) => setDateTo(e.target.value)} title="إلى تاريخ" style={{ padding: '7px 10px', borderRadius: 9, border: '1px solid #CBD5E1', fontFamily: 'inherit' }} />
          <button className="btn btn-secondary" onClick={load}>
            <RefreshCw size={15} /> تحديث
          </button>
        </div>
      </div>

      {onNavigate && (
        <div className="panel" style={{ padding: '12px 16px', display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10 }}>
          <span style={{ fontWeight: 700, color: '#071D49', fontSize: 13.5 }}>إجراءات سريعة:</span>
          <div className="actions-row">
            <button className="btn btn-sm" onClick={() => onNavigate('programs')}>+ برنامج جديد</button>
            <button className="btn btn-navy btn-sm" onClick={() => onNavigate('expenses')}>+ تسجيل مصروف</button>
            <button className="btn btn-gold btn-sm" onClick={() => onNavigate('team')}>+ مستحق فريق عمل</button>
            <button className="btn btn-secondary btn-sm" onClick={() => onNavigate('advances')}>+ سلفة جديدة</button>
            <button className="btn btn-secondary btn-sm" onClick={() => onNavigate('reports')}>التقارير الرسمية</button>
          </div>
        </div>
      )}

      {/* Overrun Alerts */}
      {(data?.alerts || []).map((al: any, i: number) => (
        <div key={i} className={`alert-banner ${al.severity === 'danger' ? 'alert-danger' : 'alert-warning'}`}>
          <AlertTriangle size={18} />
          <span>{al.message}</span>
        </div>
      ))}

      {/* Core KPI Cards */}
      <div className="kpi-grid">
        <div className="kpi-card" style={{ ['--accent' as any]: '#071D49' }}>
          <div className="kpi-top">
            <span className="kpi-label">إجمالي الميزانيات المعتمدة</span>
            <Wallet size={18} color="#071D49" />
          </div>
          <div className="kpi-value">{formatMoney(kpis.total_approved_budget, cur)}</div>
          <div className="kpi-sub">برامج نشطة: {kpis.active_programs_count ?? 0} • مكتملة: {kpis.completed_programs_count ?? 0}</div>
        </div>

        <div className="kpi-card" style={{ ['--accent' as any]: '#0755B8' }}>
          <div className="kpi-top">
            <span className="kpi-label">إجمالي المصروفات الفعلية</span>
            <Receipt size={18} color="#0755B8" />
          </div>
          <div className="kpi-value">{formatMoney(kpis.total_actual_spent, cur)}</div>
          <div className="kpi-sub">المدفوع فعلياً للفريق: {formatMoney(kpis.total_team_paid, cur)}</div>
        </div>

        <div className="kpi-card" style={{ ['--accent' as any]: '#FF7900' }}>
          <div className="kpi-top">
            <span className="kpi-label">المستحقات المعتمدة غير المدفوعة</span>
            <Users size={18} color="#FF7900" />
          </div>
          <div className="kpi-value">{formatMoney(kpis.total_committed_unpaid_entitlements, cur)}</div>
          <div className="kpi-sub">مستحقات متأخرة: {kpis.overdue_entitlements_count ?? 0}</div>
        </div>

        <div className="kpi-card" style={{ ['--accent' as any]: '#15803D' }}>
          <div className="kpi-top">
            <span className="kpi-label">المتبقي المتاح للالتزامات الجديدة</span>
            <CheckCircle2 size={18} color="#15803D" />
          </div>
          <div className="kpi-value">{formatMoney(kpis.total_remaining_available_for_commitment, cur)}</div>
          <div className="kpi-sub">المتبقي النقدي من الميزانية: {formatMoney(kpis.total_remaining_cash_budget, cur)}</div>
        </div>

        <div className="kpi-card" style={{ ['--accent' as any]: '#FFC21A' }}>
          <div className="kpi-top">
            <span className="kpi-label">السلف القائمة غير المسوّاة</span>
            <DollarSign size={18} color="#B45309" />
          </div>
          <div className="kpi-value">{formatMoney(kpis.total_outstanding_advances, cur)}</div>
          <div className="kpi-sub">محجوزة كعهد دون احتسابها مصروفاً فعلياً</div>
        </div>

        <div className="kpi-card" style={{ ['--accent' as any]: '#0755B8' }}>
          <div className="kpi-top">
            <span className="kpi-label">المدفوعات لفريق العمل</span>
            <Users size={18} color="#0755B8" />
          </div>
          <div className="kpi-value">{formatMoney(kpis.total_team_paid, cur)}</div>
          <div className="kpi-sub">مرتبطة تلقائياً ببند الأجور</div>
        </div>

        <div className="kpi-card" style={{ ['--accent' as any]: '#FF7900' }}>
          <div className="kpi-top">
            <span className="kpi-label">طلبات الاعتماد المعلقة</span>
            <Clock size={18} color="#FF7900" />
          </div>
          <div className="kpi-value">{kpis.pending_approvals_count ?? 0}</div>
          <div className="kpi-sub">بانتظار موافقة الإدارة أو المالية</div>
        </div>

        <div className="kpi-card" style={{ ['--accent' as any]: '#071D49' }}>
          <div className="kpi-top">
            <span className="kpi-label">البرامج النشطة / المكتملة</span>
            <FolderKanban size={18} color="#071D49" />
          </div>
          <div className="kpi-value">
            {kpis.active_programs_count ?? 0} / {kpis.completed_programs_count ?? 0}
          </div>
          <div className="kpi-sub">إجمالي البرامج المطابقة للفلتر: {(data?.programs || []).length}</div>
        </div>
      </div>

      {/* Charts Row 1 */}
      <div className="grid-2">
        <div className="panel">
          <div className="panel-head">
            <h3 className="panel-title">الميزانية المعتمدة مقابل المصروف الفعلي والالتزامات</h3>
          </div>
          <div style={{ width: '100%', height: 270 }}>
            <ResponsiveContainer>
              <BarChart data={charts.budget_vs_actual || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="program_name" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend />
                <Bar dataKey="approved_budget" name="الميزانية المعتمدة" fill="#071D49" radius={[6, 6, 0, 0]} />
                <Bar dataKey="actual_spent" name="المصروف الفعلي" fill="#0755B8" radius={[6, 6, 0, 0]} />
                <Bar dataKey="committed_unpaid" name="التزامات غير مدفوعة" fill="#FFC21A" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="panel">
          <div className="panel-head">
            <h3 className="panel-title">المصروفات حسب بنود الميزانية</h3>
          </div>
          <div style={{ width: '100%', height: 270 }}>
            <ResponsiveContainer>
              <BarChart data={charts.expenses_by_category || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="category" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend />
                <Bar dataKey="approved" name="المعتمد" fill="#6DAFFF" radius={[6, 6, 0, 0]} />
                <Bar dataKey="actual" name="المصروف الفعلي" fill="#0755B8" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Charts Row 2 */}
      <div className="grid-2">
        <div className="panel">
          <div className="panel-head">
            <h3 className="panel-title">تطور الإنفاق الفعلي عبر الزمن</h3>
          </div>
          <div style={{ width: '100%', height: 240 }}>
            <ResponsiveContainer>
              <AreaChart data={charts.spending_over_time || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Area type="monotone" dataKey="amount" name="المصروف الفعلي" stroke="#0755B8" fill="#6DAFFF" fillOpacity={0.35} />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="panel">
          <div className="panel-head">
            <h3 className="panel-title">مستحقات فريق العمل: المدفوع مقابل غير المدفوع</h3>
          </div>
          <div style={{ width: '100%', height: 240 }}>
            <ResponsiveContainer>
              <PieChart>
                <Pie
                  data={charts.entitlements_paid_vs_unpaid || []}
                  dataKey="value"
                  nameKey="name"
                  cx="50%"
                  cy="50%"
                  innerRadius={52}
                  outerRadius={86}
                  paddingAngle={4}
                >
                  {(charts.entitlements_paid_vs_unpaid || []).map((_: any, idx: number) => (
                    <Cell key={idx} fill={idx === 0 ? '#0755B8' : '#FF7900'} />
                  ))}
                </Pie>
                <Tooltip />
                <Legend />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Active Programs Financial Matrix */}
      <div className="panel">
        <div className="panel-head">
          <h3 className="panel-title">ملخص البرامج والمشاريع الإنتاجية</h3>
        </div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>البرنامج</th>
                <th>الحالة</th>
                <th>الميزانية المعتمدة</th>
                <th>المصروف الفعلي</th>
                <th>الالتزامات غير المدفوعة</th>
                <th>السلف القائمة</th>
                <th>المتاح للالتزام</th>
                <th>نسبة الارتباط</th>
                <th>إجراء</th>
              </tr>
            </thead>
            <tbody>
              {(data?.programs || []).map((p: any) => (
                <tr key={p.id}>
                  <td>
                    <strong>{p.name}</strong>
                    <div style={{ fontSize: 11, color: '#64748B' }}>{p.code} • {p.channel || '—'}</div>
                  </td>
                  <td><StatusBadge status={p.status} /></td>
                  <td>{formatMoney(p.approved_budget, p.currency_code)}</td>
                  <td style={{ color: '#0755B8', fontWeight: 700 }}>{formatMoney(p.actual_spent, p.currency_code)}</td>
                  <td style={{ color: '#C2410C' }}>{formatMoney(p.committed_unpaid, p.currency_code)}</td>
                  <td>{formatMoney(p.outstanding_advances, p.currency_code)}</td>
                  <td style={{ fontWeight: 700, color: Number(p.remaining_available_for_commitment) < 0 ? '#DC2626' : '#15803D' }}>
                    {formatMoney(p.remaining_available_for_commitment, p.currency_code)}
                  </td>
                  <td>
                    <div style={{ fontSize: 11, fontWeight: 700 }}>{p.total_utilization_pct}%</div>
                    <div className="progress-track">
                      <div
                        className={`progress-fill ${p.alert_level === 'exceeded' ? 'danger' : p.alert_level === 'warning' ? 'warn' : ''}`}
                        style={{ width: `${Math.min(100, p.total_utilization_pct)}%` }}
                      />
                    </div>
                  </td>
                  <td>
                    <button className="btn btn-secondary btn-sm" onClick={() => onOpenProgram(p.id)}>
                      فتح الملف
                    </button>
                  </td>
                </tr>
              ))}
              {!(data?.programs || []).length && (
                <tr>
                  <td colSpan={9} className="empty-state">لا توجد برامج مسجلة بعد.</td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Recent Transactions */}
      <div className="panel">
        <div className="panel-head">
          <h3 className="panel-title">آخر العمليات والسندات المالية</h3>
        </div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>التاريخ</th>
                <th>رقم السند</th>
                <th>البرنامج</th>
                <th>المستفيد</th>
                <th>البيان</th>
                <th>المبلغ</th>
                <th>الحالة</th>
              </tr>
            </thead>
            <tbody>
              {(data?.recent_transactions || []).map((t: any) => (
                <tr key={t.id}>
                  <td>{t.issue_date}</td>
                  <td><strong>{t.voucher_number}</strong></td>
                  <td>{t.program_name}</td>
                  <td>{t.beneficiary_name}</td>
                  <td>{t.purpose}</td>
                  <td><strong>{formatMoney(t.amount, t.currency_code)}</strong></td>
                  <td><StatusBadge status={t.status} /></td>
                </tr>
              ))}
              {!(data?.recent_transactions || []).length && (
                <tr>
                  <td colSpan={7} className="empty-state">لا توجد عمليات مالية مسجلة بعد.</td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
