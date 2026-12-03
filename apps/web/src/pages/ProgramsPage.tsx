import React, { useEffect, useState } from 'react';
import { ArrowRight, CheckCircle, Download, Edit3, FileText, Plus, Upload, Users } from 'lucide-react';
import { apiRequest, buildDownloadUrl } from '../api/client';
import { CONTRACT_TYPE_LABELS, formatMoney, Modal, PAYMENT_METHOD_LABELS, StatusBadge } from '../components/ui';
import { EpisodeCostingPanel } from './Phase3Page';

export function ProgramsPage({
  selectedProgramId,
  onSelectProgram,
  can,
}: {
  selectedProgramId: number | null;
  onSelectProgram: (id: number | null) => void;
  can: (perm: string) => boolean;
}) {
  const [programs, setPrograms] = useState<any[]>([]);
  const [categories, setCategories] = useState<any[]>([]);
  const [showCreate, setShowCreate] = useState(false);
  const [editTarget, setEditTarget] = useState<any>(null);
  const [editForm, setEditForm] = useState<any>({});
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState('');

  // Create program form
  const [form, setForm] = useState({
    name: '',
    channel: '',
    description: '',
    episodes_count: 10,
    start_date: new Date().toISOString().slice(0, 10),
    expected_end_date: '',
    manager_name: '',
    currency_code: 'SAR',
    status: 'planning',
    notes: '',
  });
  const [catAmounts, setCatAmounts] = useState<Record<number, string>>({});

  const load = async () => {
    setLoading(true);
    try {
      const [progs, cats] = await Promise.all([apiRequest('/programs'), apiRequest('/budgets/categories')]);
      setPrograms(progs);
      setCategories(cats);
    } catch (e: any) {
      setErr(e.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  if (selectedProgramId !== null) {
    return (
      <ProgramDetailView
        programId={selectedProgramId}
        onBack={() => {
          onSelectProgram(null);
          load();
        }}
        can={can}
      />
    );
  }

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const budget_items = categories.map((c) => ({
        category_id: c.id,
        approved_amount: catAmounts[c.id] || '0',
      }));
      await apiRequest('/programs', {
        method: 'POST',
        body: {
          ...form,
          episodes_count: Number(form.episodes_count || 0),
          expected_end_date: form.expected_end_date || null,
          budget_items,
        },
      });
      setShowCreate(false);
      setForm({ ...form, name: '', channel: '', description: '', notes: '' });
      setCatAmounts({});
      load();
    } catch (ex: any) {
      alert(ex.message);
    }
  };

  return (
    <div>
      <div className="page-head">
        <div>
          <h2 className="page-title">البرامج والمشاريع الإنتاجية</h2>
          <p className="page-sub">ملف مركزي متكامل لكل برنامج يشمل الميزانية والمصروفات وفريق العمل والمستحقات والسلف والتقارير</p>
        </div>
        {can('programs.create') && (
          <button className="btn" onClick={() => setShowCreate(true)}>
            <Plus size={16} /> إنشاء برنامج جديد
          </button>
        )}
      </div>

      {err && <div className="alert-banner alert-danger">{err}</div>}

      <div className="panel">
        <div className="actions-row" style={{ marginBottom: 14 }}>
          <input
            placeholder="بحث باسم البرنامج أو الرمز أو القناة..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            style={{ padding: 8, borderRadius: 8, border: '1px solid #CBD5E1', minWidth: 240, fontFamily: 'inherit' }}
          />
          <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} style={{ padding: 8, borderRadius: 8, border: '1px solid #CBD5E1', fontFamily: 'inherit' }}>
            <option value="">جميع الحالات</option>
            <option value="planning">قيد التخطيط</option>
            <option value="pending_approval">بانتظار الاعتماد</option>
            <option value="approved">معتمد</option>
            <option value="in_progress">قيد التنفيذ</option>
            <option value="completed">مكتمل</option>
            <option value="archived">مؤرشف</option>
          </select>
        </div>
        {loading ? (
          <div className="empty-state">جارٍ تحميل البرامج...</div>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>البرنامج</th>
                  <th>القناة / الجهة</th>
                  <th>الحلقات</th>
                  <th>المدير</th>
                  <th>الحالة</th>
                  <th>الميزانية المعتمدة</th>
                  <th>المصروف الفعلي</th>
                  <th>الالتزامات</th>
                  <th>المتاح للالتزام</th>
                  <th>إجراء</th>
                </tr>
              </thead>
              <tbody>
                {programs
                  .filter((p) => {
                    const q = search.trim().toLowerCase();
                    if (q && !`${p.name} ${p.code} ${p.channel || ''}`.toLowerCase().includes(q)) return false;
                    if (statusFilter && p.status !== statusFilter) return false;
                    return true;
                  })
                  .map((p) => (
                  <tr key={p.id}>
                    <td>
                      <strong>{p.name}</strong>
                      <div style={{ fontSize: 11, color: '#64748B' }}>{p.code} • {p.start_date || '—'}</div>
                    </td>
                    <td>{p.channel || '—'}</td>
                    <td>{p.episodes_count}</td>
                    <td>{p.manager_name || '—'}</td>
                    <td><StatusBadge status={p.status} /></td>
                    <td>{formatMoney(p.financials.approved_budget, p.currency_code)}</td>
                    <td style={{ color: '#0755B8', fontWeight: 700 }}>{formatMoney(p.financials.actual_spent, p.currency_code)}</td>
                    <td style={{ color: '#C2410C' }}>{formatMoney(p.financials.committed_unpaid, p.currency_code)}</td>
                    <td style={{ fontWeight: 700 }}>{formatMoney(p.financials.remaining_available_for_commitment, p.currency_code)}</td>
                    <td className="actions-row">
                      <button className="btn btn-sm" onClick={() => onSelectProgram(p.id)}>
                        ملف البرنامج
                      </button>
                      {can('programs.edit') && (
                        <button
                          className="btn btn-secondary btn-sm"
                          onClick={() => {
                            setEditTarget(p);
                            setEditForm({
                              name: p.name,
                              channel: p.channel || '',
                              episodes_count: p.episodes_count || 0,
                              manager_name: p.manager_name || '',
                              start_date: p.start_date || '',
                              expected_end_date: p.expected_end_date || '',
                              status: p.status,
                              description: p.description || '',
                              notes: p.notes || '',
                            });
                          }}
                        >
                          <Edit3 size={13} /> تعديل
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
                {!programs.length && (
                  <tr>
                    <td colSpan={10} className="empty-state">لا توجد برامج بعد.</td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {editTarget && (
        <Modal title={`تعديل بيانات البرنامج: ${editTarget.name}`} onClose={() => setEditTarget(null)}>
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              try {
                await apiRequest(`/programs/${editTarget.id}`, {
                  method: 'PATCH',
                  body: {
                    ...editForm,
                    episodes_count: Number(editForm.episodes_count || 0),
                    start_date: editForm.start_date || null,
                    expected_end_date: editForm.expected_end_date || null,
                  },
                });
                setEditTarget(null);
                load();
              } catch (ex: any) {
                alert(ex.message);
              }
            }}
          >
            <div className="form-grid">
              <div className="field"><label>اسم البرنامج *</label><input required value={editForm.name} onChange={(e) => setEditForm({ ...editForm, name: e.target.value })} /></div>
              <div className="field"><label>القناة / الجهة</label><input value={editForm.channel} onChange={(e) => setEditForm({ ...editForm, channel: e.target.value })} /></div>
              <div className="field"><label>عدد الحلقات</label><input type="number" min={0} value={editForm.episodes_count} onChange={(e) => setEditForm({ ...editForm, episodes_count: e.target.value })} /></div>
              <div className="field"><label>مدير البرنامج</label><input value={editForm.manager_name} onChange={(e) => setEditForm({ ...editForm, manager_name: e.target.value })} /></div>
              <div className="field"><label>تاريخ البداية</label><input type="date" value={editForm.start_date} onChange={(e) => setEditForm({ ...editForm, start_date: e.target.value })} /></div>
              <div className="field"><label>تاريخ الانتهاء المتوقع</label><input type="date" value={editForm.expected_end_date} onChange={(e) => setEditForm({ ...editForm, expected_end_date: e.target.value })} /></div>
              <div className="field">
                <label>حالة البرنامج</label>
                <select value={editForm.status} onChange={(e) => setEditForm({ ...editForm, status: e.target.value })}>
                  <option value="planning">قيد التخطيط</option>
                  <option value="pending_approval">بانتظار الاعتماد</option>
                  <option value="approved">معتمد</option>
                  <option value="in_progress">قيد التنفيذ</option>
                  <option value="completed">مكتمل</option>
                  <option value="archived">مؤرشف</option>
                </select>
              </div>
            </div>
            <div className="field"><label>الوصف</label><textarea rows={2} value={editForm.description} onChange={(e) => setEditForm({ ...editForm, description: e.target.value })} /></div>
            <div className="actions-row">
              <button className="btn" type="submit">حفظ التعديلات</button>
              <button className="btn btn-secondary" type="button" onClick={() => setEditTarget(null)}>إلغاء</button>
            </div>
          </form>
        </Modal>
      )}

      {showCreate && (
        <Modal title="إنشاء برنامج إنتاجي وميزانيته" onClose={() => setShowCreate(false)}>
          <form onSubmit={handleCreate}>
            <div className="form-grid">
              <div className="field">
                <label>اسم البرنامج *</label>
                <input required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="مثال: رحّالة – الموسم الرابع" />
              </div>
              <div className="field">
                <label>القناة / الجهة المستفيدة</label>
                <input value={form.channel} onChange={(e) => setForm({ ...form, channel: e.target.value })} />
              </div>
              <div className="field">
                <label>عدد الحلقات</label>
                <input type="number" min={0} value={form.episodes_count} onChange={(e) => setForm({ ...form, episodes_count: Number(e.target.value) })} />
              </div>
              <div className="field">
                <label>العملة المعتمدة</label>
                <select value={form.currency_code} onChange={(e) => setForm({ ...form, currency_code: e.target.value })}>
                  <option value="SAR">ريال سعودي (SAR)</option>
                  <option value="USD">دولار أمريكي (USD)</option>
                  <option value="YER">ريال يمني (YER)</option>
                </select>
              </div>
              <div className="field">
                <label>تاريخ البداية</label>
                <input type="date" value={form.start_date} onChange={(e) => setForm({ ...form, start_date: e.target.value })} />
              </div>
              <div className="field">
                <label>مدير البرنامج</label>
                <input value={form.manager_name} onChange={(e) => setForm({ ...form, manager_name: e.target.value })} />
              </div>
            </div>

            <div className="field">
              <label>وصف البرنامج</label>
              <textarea rows={2} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
            </div>

            <h4 style={{ margin: '14px 0 8px', color: '#071D49' }}>توزيع الميزانية على البنود ({form.currency_code})</h4>
            <div className="form-grid">
              {categories.filter((c) => c.is_default).map((c) => (
                <div className="field" key={c.id}>
                  <label>{c.name_ar} {c.is_wages ? '(مرتبط بمستحقات الفريق)' : ''}</label>
                  <input
                    type="number"
                    min="0"
                    step="0.01"
                    value={catAmounts[c.id] || ''}
                    onChange={(e) => setCatAmounts({ ...catAmounts, [c.id]: e.target.value })}
                    placeholder="0.00"
                  />
                </div>
              ))}
            </div>
            <div className="actions-row" style={{ marginTop: 14 }}>
              <button className="btn" type="submit">حفظ البرنامج والميزانية</button>
              <button className="btn btn-secondary" type="button" onClick={() => setShowCreate(false)}>إلغاء</button>
            </div>
          </form>
        </Modal>
      )}
    </div>
  );
}

/** Complete 8-Tab Program Detail Workspace (Section 11.3) */
function ProgramDetailView({
  programId,
  onBack,
  can,
}: {
  programId: number;
  onBack: () => void;
  can: (perm: string) => boolean;
}) {
  const [tab, setTab] = useState('overview');
  const [program, setProgram] = useState<any>(null);
  const [budget, setBudget] = useState<any>(null);
  const [expenses, setExpenses] = useState<any[]>([]);
  const [teamData, setTeamData] = useState<any>(null);
  const [advances, setAdvances] = useState<any[]>([]);
  const [attachments, setAttachments] = useState<any[]>([]);
  const [allMembers, setAllMembers] = useState<any[]>([]);
  const [jobRoles, setJobRoles] = useState<any[]>([]);
  const [editItem, setEditItem] = useState<any>(null);
  const [editAmt, setEditAmt] = useState('');
  const [editReason, setEditReason] = useState('');
  const [showAssign, setShowAssign] = useState(false);
  const [payTarget, setPayTarget] = useState<any>(null);
  const [payForm, setPayForm] = useState({ amount: '', payment_method: 'bank_transfer', notes: '' });
  const [assignForm, setAssignForm] = useState({
    team_member_id: '',
    job_role_id: '',
    contract_type: 'per_episode',
    unit_rate: '',
    quantity: '1',
    due_date: '',
    notes: '',
  });

  const loadAll = async () => {
    const [p, b, exps, tm, advs, atts, members, roles] = await Promise.all([
      apiRequest(`/programs/${programId}`),
      apiRequest(`/budgets/program/${programId}`),
      apiRequest(`/expenses?program_id=${programId}`),
      apiRequest(`/team/program/${programId}`),
      apiRequest(`/advances?program_id=${programId}`),
      apiRequest(`/attachments?program_id=${programId}`),
      apiRequest('/team/members'),
      apiRequest('/team/job-roles'),
    ]);
    setProgram(p);
    setBudget(b);
    setExpenses(exps);
    setTeamData(tm);
    setAdvances(advs);
    setAttachments(atts);
    setAllMembers(members);
    setJobRoles(roles);
  };

  useEffect(() => {
    loadAll();
  }, [programId]);

  if (!program || !budget) return <div className="empty-state">جارٍ تحميل ملف البرنامج...</div>;

  const fin = program.financials;
  const cur = program.currency_code;

  const handleUpdateBudgetItem = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest(`/budgets/items/${editItem.budget_item_id}`, {
        method: 'PATCH',
        body: { approved_amount: editAmt, reason: editReason },
      });
      setEditItem(null);
      setEditReason('');
      loadAll();
    } catch (ex: any) {
      alert(ex.message);
    }
  };

  const handleAssignMember = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest(`/team/program/${programId}/assign`, {
        method: 'POST',
        body: {
          team_member_id: Number(assignForm.team_member_id),
          job_role_id: Number(assignForm.job_role_id),
          contract_type: assignForm.contract_type,
          unit_rate: assignForm.unit_rate,
          quantity: assignForm.quantity || '1',
          due_date: assignForm.due_date || null,
          notes: assignForm.notes || null,
          submit_for_approval: true,
        },
      });
      setShowAssign(false);
      loadAll();
    } catch (ex: any) {
      alert(ex.message);
    }
  };

  const handlePayEntitlement = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest(`/team/entitlements/${payTarget.id}/pay`, {
        method: 'POST',
        idempotent: true,
        body: {
          amount: payForm.amount,
          payment_method: payForm.payment_method,
          notes: payForm.notes || null,
        },
      });
      setPayTarget(null);
      setPayForm({ amount: '', payment_method: 'bank_transfer', notes: '' });
      loadAll();
    } catch (ex: any) {
      alert(ex.message);
    }
  };

  const handleUploadDoc = async (ev: React.ChangeEvent<HTMLInputElement>) => {
    const f = ev.target.files?.[0];
    if (!f) return;
    const fd = new FormData();
    fd.append('file', f);
    fd.append('entity_type', 'program');
    fd.append('entity_id', String(programId));
    fd.append('program_id', String(programId));
    fd.append('doc_type', 'general');
    try {
      await apiRequest('/attachments/upload', { method: 'POST', body: fd, isFormData: true });
      loadAll();
    } catch (ex: any) {
      alert(ex.message);
    }
  };

  return (
    <div>
      <div className="page-head">
        <div>
          <button className="btn btn-secondary btn-sm" onClick={onBack} style={{ marginBottom: 8 }}>
            <ArrowRight size={15} /> العودة لقائمة البرامج
          </button>
          <h2 className="page-title">
            {program.name} <StatusBadge status={program.status} />
          </h2>
          <p className="page-sub">
            {program.code} • القناة: {program.channel || '—'} • عدد الحلقات: {program.episodes_count} • العملة: {cur}
          </p>
        </div>
        <div className="actions-row">
          {budget.budget_status !== 'approved' && can('budgets.approve') && (
            <button
              className="btn btn-gold"
              onClick={async () => {
                await apiRequest(`/budgets/program/${programId}/approve`, { method: 'POST' });
                loadAll();
              }}
            >
              <CheckCircle size={15} /> اعتماد ميزانية البرنامج
            </button>
          )}
          <a className="btn btn-secondary" href={buildDownloadUrl(`/reports/program_budgets/export/pdf?program_id=${programId}`)} target="_blank" rel="noreferrer">
            <Download size={15} /> PDF ميزانية البرنامج
          </a>
        </div>
      </div>

      {/* Program Tabs including Phase 3 Episode & Shooting-Day Costing */}
      <div className="tabs">
        {[
          ['overview', 'نظرة عامة'],
          ['budget', 'الميزانية'],
          ['episodes', 'تكلفة الحلقات والتصوير'],
          ['expenses', 'المصروفات'],
          ['team', 'فريق العمل'],
          ['entitlements', 'المستحقات والدفعات'],
          ['advances', 'السلف والتسويات'],
          ['documents', 'المستندات'],
          ['reports', 'التقارير'],
        ].map(([k, label]) => (
          <button key={k} className={`tab-btn ${tab === k ? 'active' : ''}`} onClick={() => setTab(k)}>
            {label}
          </button>
        ))}
      </div>

      {tab === 'episodes' && <EpisodeCostingPanel programId={programId} />}

      {tab === 'overview' && (
        <div>
          <div className="kpi-grid">
            <div className="kpi-card">
              <div className="kpi-label">الميزانية المعتمدة</div>
              <div className="kpi-value">{formatMoney(fin.approved_budget, cur)}</div>
              <div className="kpi-sub">ميزانية الحلقة: {formatMoney(fin.budget_per_episode, cur)}</div>
            </div>
            <div className="kpi-card" style={{ ['--accent' as any]: '#0755B8' }}>
              <div className="kpi-label">المصروف الفعلي</div>
              <div className="kpi-value">{formatMoney(fin.actual_spent, cur)}</div>
              <div className="kpi-sub">تكلفة الحلقة الفعلية: {formatMoney(fin.cost_per_episode, cur)}</div>
            </div>
            <div className="kpi-card" style={{ ['--accent' as any]: '#FF7900' }}>
              <div className="kpi-label">الالتزامات والمستحقات غير المدفوعة</div>
              <div className="kpi-value">{formatMoney(fin.committed_unpaid, cur)}</div>
              <div className="kpi-sub">سلف قائمة: {formatMoney(fin.outstanding_advances, cur)}</div>
            </div>
            <div className="kpi-card" style={{ ['--accent' as any]: '#15803D' }}>
              <div className="kpi-label">المتبقي المتاح للالتزام</div>
              <div className="kpi-value">{formatMoney(fin.remaining_available_for_commitment, cur)}</div>
              <div className="kpi-sub">المتبقي النقدي: {formatMoney(fin.remaining_cash_budget, cur)}</div>
            </div>
          </div>
          <div className="panel">
            <h3 className="panel-title">وصف وملاحظات البرنامج</h3>
            <p style={{ color: '#475569', lineHeight: 1.8 }}>{program.description || program.notes || 'لا توجد ملاحظات إضافية.'}</p>
          </div>
        </div>
      )}

      {tab === 'budget' && (
        <div className="panel">
          <div className="panel-head">
            <h3 className="panel-title">تفاصيل بنود الميزانية والفصل المحاسبي</h3>
            <StatusBadge status={budget.budget_status} />
          </div>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>البند</th>
                  <th>المعتمد</th>
                  <th>التزامات غير مدفوعة</th>
                  <th>سلف محجوزة</th>
                  <th>المصروف الفعلي</th>
                  <th>المتبقي النقدي</th>
                  <th>المتاح للالتزام</th>
                  <th>الاستهلاك %</th>
                  <th>تعديل</th>
                </tr>
              </thead>
              <tbody>
                {budget.items.map((it: any) => (
                  <tr key={it.budget_item_id}>
                    <td>
                      <strong>{it.name_ar}</strong> {it.is_wages && <span className="badge badge-info">فريق العمل</span>}
                    </td>
                    <td>{formatMoney(it.approved_amount, cur)}</td>
                    <td style={{ color: '#C2410C' }}>{formatMoney(it.committed_unpaid, cur)}</td>
                    <td>{formatMoney(it.reserved_advances, cur)}</td>
                    <td style={{ color: '#0755B8', fontWeight: 700 }}>{formatMoney(it.actual_spent, cur)}</td>
                    <td>{formatMoney(it.remaining_cash_budget, cur)}</td>
                    <td style={{ fontWeight: 700, color: it.is_over_budget ? '#DC2626' : '#15803D' }}>
                      {formatMoney(it.remaining_available_for_commitment, cur)}
                    </td>
                    <td>{it.actual_consumption_pct}%</td>
                    <td>
                      {can('budgets.edit') && (
                        <button
                          className="btn btn-secondary btn-sm"
                          onClick={() => {
                            setEditItem(it);
                            setEditAmt(it.approved_amount);
                          }}
                        >
                          <Edit3 size={13} /> تعديل
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {budget.revisions.length > 0 && (
            <div style={{ marginTop: 18 }}>
              <h4 style={{ margin: '0 0 8px', color: '#071D49' }}>سجل تعديلات الميزانية</h4>
              <table>
                <thead>
                  <tr>
                    <th>التاريخ</th>
                    <th>المبلغ السابق</th>
                    <th>المبلغ الجديد</th>
                    <th>السبب الموثق</th>
                  </tr>
                </thead>
                <tbody>
                  {budget.revisions.map((r: any) => (
                    <tr key={r.id}>
                      <td>{r.created_at.slice(0, 16).replace('T', ' ')}</td>
                      <td>{formatMoney(r.old_amount, cur)}</td>
                      <td><strong>{formatMoney(r.new_amount, cur)}</strong></td>
                      <td>{r.reason}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {tab === 'expenses' && (
        <div className="panel">
          <div className="panel-head"><h3 className="panel-title">مصروفات البرنامج</h3></div>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>التاريخ</th>
                  <th>البند</th>
                  <th>المستلم</th>
                  <th>البيان</th>
                  <th>المبلغ</th>
                  <th>السند</th>
                  <th>الحالة</th>
                </tr>
              </thead>
              <tbody>
                {expenses.map((e) => (
                  <tr key={e.id}>
                    <td>{e.expense_date}</td>
                    <td>{e.budget_item_name}</td>
                    <td>{e.receiver_name}</td>
                    <td>{e.description}</td>
                    <td><strong>{formatMoney(e.amount, e.currency_code)}</strong></td>
                    <td>{e.voucher_number || '—'}</td>
                    <td><StatusBadge status={e.status} /></td>
                  </tr>
                ))}
                {!expenses.length && <tr><td colSpan={7} className="empty-state">لا توجد مصروفات لهذا البرنامج.</td></tr>}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === 'team' && (
        <div className="panel">
          <div className="panel-head">
            <h3 className="panel-title">فريق عمل البرنامج ({teamData?.members?.length || 0})</h3>
            {can('team.manage') && (
              <button className="btn btn-sm" onClick={() => setShowAssign(true)}>
                <Users size={15} /> إضافة عضو وعقد للبرنامج
              </button>
            )}
          </div>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>المعرف</th>
                  <th>الاسم الكامل</th>
                  <th>الدور الوظيفي</th>
                  <th>الهاتف</th>
                  <th>تاريخ البداية</th>
                  <th>الحالة</th>
                </tr>
              </thead>
              <tbody>
                {(teamData?.members || []).map((m: any) => (
                  <tr key={m.id}>
                    <td>{m.internal_code}</td>
                    <td><strong>{m.full_name}</strong></td>
                    <td>{m.job_role_name}</td>
                    <td>{m.phone || '—'}</td>
                    <td>{m.start_date || '—'}</td>
                    <td><StatusBadge status={m.status} /></td>
                  </tr>
                ))}
                {!(teamData?.members || []).length && <tr><td colSpan={6} className="empty-state">لم يُضف أعضاء لهذا البرنامج بعد.</td></tr>}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === 'entitlements' && (
        <div className="panel">
          <div className="panel-head">
            <h3 className="panel-title">المستحقات والدفعات (مرتبطة ببند الأجور)</h3>
            {teamData?.wages_budget && (
              <span className="badge badge-info">
                متبقي بند الأجور للالتزام: {formatMoney(teamData.wages_budget.remaining_available_for_commitment, cur)}
              </span>
            )}
          </div>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>الرمز</th>
                  <th>عضو الفريق</th>
                  <th>الدور</th>
                  <th>التعاقد</th>
                  <th>المستحق الصافي</th>
                  <th>المدفوع</th>
                  <th>المتبقي</th>
                  <th>الحالة</th>
                  <th>إجراءات</th>
                </tr>
              </thead>
              <tbody>
                {(teamData?.entitlements || []).map((ent: any) => (
                  <tr key={ent.id}>
                    <td><strong>{ent.code}</strong></td>
                    <td>{ent.team_member_name}</td>
                    <td>{ent.job_role_name}</td>
                    <td>{CONTRACT_TYPE_LABELS[ent.contract_type] || ent.contract_type}</td>
                    <td>{formatMoney(ent.net_amount, ent.currency_code)}</td>
                    <td style={{ color: '#15803D', fontWeight: 700 }}>{formatMoney(ent.paid_amount, ent.currency_code)}</td>
                    <td style={{ color: '#C2410C', fontWeight: 700 }}>{formatMoney(ent.remaining_amount, ent.currency_code)}</td>
                    <td><StatusBadge status={ent.status} /></td>
                    <td className="actions-row">
                      {(ent.status === 'pending_approval' || ent.status === 'unapproved') && can('entitlements.approve') && (
                        <button
                          className="btn btn-gold btn-sm"
                          onClick={async () => {
                            await apiRequest(`/team/entitlements/${ent.id}/approve`, { method: 'POST', body: {} });
                            loadAll();
                          }}
                        >
                          اعتماد
                        </button>
                      )}
                      {['approved', 'partially_paid', 'overdue'].includes(ent.status) && can('entitlements.pay') && (
                        <button
                          className="btn btn-sm"
                          onClick={() => {
                            setPayTarget(ent);
                            setPayForm({ amount: ent.remaining_amount, payment_method: 'bank_transfer', notes: '' });
                          }}
                        >
                          صرف دفعة
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
                {!(teamData?.entitlements || []).length && <tr><td colSpan={9} className="empty-state">لا توجد مستحقات مسجلة لهذا البرنامج.</td></tr>}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === 'advances' && (
        <div className="panel">
          <div className="panel-head"><h3 className="panel-title">سلف البرنامج وتسوياتها</h3></div>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>رقم السلفة</th>
                  <th>المستفيد</th>
                  <th>المبلغ</th>
                  <th>مصروف مسوّى</th>
                  <th>مرتجع نقدي</th>
                  <th>المتبقي</th>
                  <th>الحالة</th>
                </tr>
              </thead>
              <tbody>
                {advances.map((a) => (
                  <tr key={a.id}>
                    <td><strong>{a.advance_number}</strong></td>
                    <td>{a.beneficiary_name}</td>
                    <td>{formatMoney(a.amount, a.currency_code)}</td>
                    <td>{formatMoney(a.settled_expense_amount, a.currency_code)}</td>
                    <td>{formatMoney(a.returned_cash_amount, a.currency_code)}</td>
                    <td><strong>{formatMoney(a.remaining_amount, a.currency_code)}</strong></td>
                    <td><StatusBadge status={a.status} /></td>
                  </tr>
                ))}
                {!advances.length && <tr><td colSpan={7} className="empty-state">لا توجد سلف لهذا البرنامج.</td></tr>}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === 'documents' && (
        <div className="panel">
          <div className="panel-head">
            <h3 className="panel-title">مستندات ومرفقات البرنامج</h3>
            {can('attachments.upload') && (
              <label className="btn btn-sm">
                <Upload size={14} /> رفع مستند PDF أو صورة
                <input type="file" accept=".pdf,image/*" style={{ display: 'none' }} onChange={handleUploadDoc} />
              </label>
            )}
          </div>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>اسم الملف</th>
                  <th>التصنيف</th>
                  <th>الحجم</th>
                  <th>تاريخ الرفع</th>
                  <th>تحميل</th>
                </tr>
              </thead>
              <tbody>
                {attachments.map((a) => (
                  <tr key={a.id}>
                    <td><FileText size={14} style={{ verticalAlign: 'middle' }} /> {a.original_filename}</td>
                    <td>{a.doc_type}</td>
                    <td>{(a.size_bytes / 1024).toFixed(1)} KB</td>
                    <td>{a.created_at.slice(0, 10)}</td>
                    <td>
                      <a className="btn btn-secondary btn-sm" href={buildDownloadUrl(`/attachments/${a.id}/download`)} target="_blank" rel="noreferrer">
                        تحميل
                      </a>
                    </td>
                  </tr>
                ))}
                {!attachments.length && <tr><td colSpan={5} className="empty-state">لا توجد مرفقات لهذا البرنامج.</td></tr>}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === 'reports' && (
        <div className="panel">
          <h3 className="panel-title" style={{ marginBottom: 14 }}>تقارير البرنامج الرسمية (بهوية العقاد)</h3>
          <div className="grid-3">
            {[
              ['program_budgets', 'تقرير ميزانية البرنامج'],
              ['actual_expenses', 'كشف المصروفات الفعلية'],
              ['entitlements', 'كشف مستحقات فريق العمل'],
              ['team_role_cost', 'تكلفة الأدوار الوظيفية'],
              ['episode_cost', 'تقرير تكلفة الحلقة'],
              ['outstanding_advances', 'تقرير السلف القائمة'],
            ].map(([key, label]) => (
              <div key={key} className="panel" style={{ marginBottom: 0 }}>
                <strong style={{ display: 'block', marginBottom: 10 }}>{label}</strong>
                <div className="actions-row">
                  <a className="btn btn-navy btn-sm" href={buildDownloadUrl(`/reports/${key}/export/pdf?program_id=${programId}`)} target="_blank" rel="noreferrer">PDF</a>
                  <a className="btn btn-secondary btn-sm" href={buildDownloadUrl(`/reports/${key}/export/xlsx?program_id=${programId}`)} target="_blank" rel="noreferrer">Excel</a>
                  <a className="btn btn-secondary btn-sm" href={buildDownloadUrl(`/reports/${key}/export/csv?program_id=${programId}`)} target="_blank" rel="noreferrer">CSV</a>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {editItem && (
        <Modal title={`تعديل بند الميزانية: ${editItem.name_ar}`} onClose={() => setEditItem(null)}>
          <form onSubmit={handleUpdateBudgetItem}>
            <div className="field">
              <label>المبلغ المعتمد الجديد ({cur})</label>
              <input type="number" step="0.01" min="0" required value={editAmt} onChange={(e) => setEditAmt(e.target.value)} />
            </div>
            <div className="field">
              <label>سبب التعديل (يُسجّل في سجل تغييرات الميزانية) *</label>
              <textarea required rows={2} value={editReason} onChange={(e) => setEditReason(e.target.value)} />
            </div>
            <button className="btn" type="submit">حفظ التعديل</button>
          </form>
        </Modal>
      )}

      {showAssign && (
        <Modal title="إضافة عضو فريق وعقد مستحقات للبرنامج" onClose={() => setShowAssign(false)}>
          <form onSubmit={handleAssignMember}>
            <div className="form-grid">
              <div className="field">
                <label>عضو الفريق (من الملف الموحد) *</label>
                <select required value={assignForm.team_member_id} onChange={(e) => setAssignForm({ ...assignForm, team_member_id: e.target.value })}>
                  <option value="">اختر شخصاً...</option>
                  {allMembers.map((m) => <option key={m.id} value={m.id}>{m.full_name} ({m.internal_code})</option>)}
                </select>
              </div>
              <div className="field">
                <label>الدور الوظيفي *</label>
                <select required value={assignForm.job_role_id} onChange={(e) => setAssignForm({ ...assignForm, job_role_id: e.target.value })}>
                  <option value="">اختر الدور...</option>
                  {jobRoles.map((r) => <option key={r.id} value={r.id}>{r.name_ar}</option>)}
                </select>
              </div>
              <div className="field">
                <label>نوع التعاقد *</label>
                <select value={assignForm.contract_type} onChange={(e) => setAssignForm({ ...assignForm, contract_type: e.target.value })}>
                  {Object.entries(CONTRACT_TYPE_LABELS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
                </select>
              </div>
              <div className="field">
                <label>الأجر / القيمة ({cur}) *</label>
                <input type="number" step="0.01" min="0.01" required value={assignForm.unit_rate} onChange={(e) => setAssignForm({ ...assignForm, unit_rate: e.target.value })} />
              </div>
              {!['fixed', 'installments'].includes(assignForm.contract_type) && (
                <div className="field">
                  <label>الكمية (حلقات / أيام / أشهر / مهام)</label>
                  <input type="number" step="1" min="1" value={assignForm.quantity} onChange={(e) => setAssignForm({ ...assignForm, quantity: e.target.value })} />
                </div>
              )}
              <div className="field">
                <label>تاريخ الاستحقاق</label>
                <input type="date" value={assignForm.due_date} onChange={(e) => setAssignForm({ ...assignForm, due_date: e.target.value })} />
              </div>
            </div>
            <div className="alert-banner alert-info">
              إجمالي المستحق المحسوب آلياً:{' '}
              <strong>
                {formatMoney(
                  ['fixed', 'installments'].includes(assignForm.contract_type)
                    ? Number(assignForm.unit_rate || 0)
                    : Number(assignForm.unit_rate || 0) * Number(assignForm.quantity || 1),
                  cur
                )}
              </strong>
            </div>
            <button className="btn" type="submit">حفظ التعاقد والمستحق</button>
          </form>
        </Modal>
      )}

      {payTarget && (
        <Modal title={`صرف دفعة للمستحق ${payTarget.code} — ${payTarget.team_member_name}`} onClose={() => setPayTarget(null)}>
          <div className="alert-banner alert-info">
            المتبقي من المستحق: <strong>{formatMoney(payTarget.remaining_amount, payTarget.currency_code)}</strong> — ستصدر معاملة ذرية وسند صرف تلقائياً وتُرحّل لبند الأجور.
          </div>
          <form onSubmit={handlePayEntitlement}>
            <div className="form-grid">
              <div className="field">
                <label>مبلغ الدفعة ({payTarget.currency_code}) *</label>
                <input type="number" step="0.01" min="0.01" max={payTarget.remaining_amount} required value={payForm.amount} onChange={(e) => setPayForm({ ...payForm, amount: e.target.value })} />
              </div>
              <div className="field">
                <label>وسيلة الدفع</label>
                <select value={payForm.payment_method} onChange={(e) => setPayForm({ ...payForm, payment_method: e.target.value })}>
                  {Object.entries(PAYMENT_METHOD_LABELS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
                </select>
              </div>
            </div>
            <div className="field">
              <label>ملاحظات الصرف</label>
              <input value={payForm.notes} onChange={(e) => setPayForm({ ...payForm, notes: e.target.value })} />
            </div>
            <button className="btn" type="submit">تنفيذ الصرف وإصدار السند</button>
          </form>
        </Modal>
      )}
    </div>
  );
}
