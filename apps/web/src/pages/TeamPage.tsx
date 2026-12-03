import React, { useEffect, useState } from 'react';
import { FileDown, FileSpreadsheet, Plus, RotateCcw, SlidersHorizontal, UserPlus } from 'lucide-react';
import { apiRequest, buildDownloadUrl } from '../api/client';
import { CONTRACT_TYPE_LABELS, formatMoney, Modal, PAYMENT_METHOD_LABELS, StatusBadge } from '../components/ui';

export function TeamPage({ can }: { can: (perm: string) => boolean }) {
  const [subTab, setSubTab] = useState<'entitlements' | 'members' | 'roles'>('entitlements');
  const [members, setMembers] = useState<any[]>([]);
  const [entitlements, setEntitlements] = useState<any[]>([]);
  const [jobRoles, setJobRoles] = useState<any[]>([]);
  const [statement, setStatement] = useState<any>(null);
  const [showAddMember, setShowAddMember] = useState(false);
  const [memberForm, setMemberForm] = useState({ full_name: '', phone: '', email: '', bank_account_info: '', default_job_role_id: '', notes: '' });
  const [newRoleAr, setNewRoleAr] = useState('');
  const [newRoleEn, setNewRoleEn] = useState('');
  const [payTarget, setPayTarget] = useState<any>(null);
  const [payForm, setPayForm] = useState({ amount: '', payment_method: 'bank_transfer', notes: '' });
  const [adjTarget, setAdjTarget] = useState<any>(null);
  const [adjForm, setAdjForm] = useState({ adjustment_type: 'deduction', amount: '', reason: '' });

  const load = async () => {
    const [m, e, r] = await Promise.all([
      apiRequest('/team/members'),
      apiRequest('/team/entitlements'),
      apiRequest('/team/job-roles'),
    ]);
    setMembers(m);
    setEntitlements(e);
    setJobRoles(r);
  };

  useEffect(() => {
    load();
  }, []);

  const openStatement = async (memberId: number) => {
    const data = await apiRequest(`/team/members/${memberId}/statement`);
    setStatement(data);
  };

  return (
    <div>
      <div className="page-head">
        <div>
          <h2 className="page-title">فريق العمل والمستحقات المالية</h2>
          <p className="page-sub">ملف موحّد للأشخاص عبر جميع البرامج — فصل محاسبي صارم بين المستحقات المعتمدة (الالتزامات) والمدفوعات الفعلية</p>
        </div>
        {can('team.manage') && (
          <button className="btn" onClick={() => setShowAddMember(true)}>
            <UserPlus size={16} /> إضافة شخص جديد للملف الموحد
          </button>
        )}
      </div>

      <div className="tabs">
        <button className={`tab-btn ${subTab === 'entitlements' ? 'active' : ''}`} onClick={() => setSubTab('entitlements')}>
          المستحقات والدفعات ({entitlements.length})
        </button>
        <button className={`tab-btn ${subTab === 'members' ? 'active' : ''}`} onClick={() => setSubTab('members')}>
          الملف الموحد للأشخاص ({members.length})
        </button>
        <button className={`tab-btn ${subTab === 'roles' ? 'active' : ''}`} onClick={() => setSubTab('roles')}>
          الأدوار الوظيفية ({jobRoles.length})
        </button>
      </div>

      {subTab === 'entitlements' && (
        <div className="panel">
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>الرمز</th>
                  <th>البرنامج</th>
                  <th>عضو الفريق</th>
                  <th>الدور</th>
                  <th>التعاقد</th>
                  <th>الصافي</th>
                  <th>المدفوع</th>
                  <th>المتبقي</th>
                  <th>الاستحقاق</th>
                  <th>الحالة</th>
                  <th>إجراءات</th>
                </tr>
              </thead>
              <tbody>
                {entitlements.map((e) => (
                  <tr key={e.id}>
                    <td><strong>{e.code}</strong></td>
                    <td>{e.program_name}</td>
                    <td>
                      <button
                        style={{ background: 'none', border: 0, color: '#0755B8', fontWeight: 700, cursor: 'pointer', fontFamily: 'inherit', padding: 0 }}
                        onClick={() => openStatement(e.team_member_id)}
                      >
                        {e.team_member_name}
                      </button>
                    </td>
                    <td>{e.job_role_name}</td>
                    <td>{CONTRACT_TYPE_LABELS[e.contract_type] || e.contract_type}</td>
                    <td>{formatMoney(e.net_amount, e.currency_code)}</td>
                    <td style={{ color: '#15803D', fontWeight: 700 }}>{formatMoney(e.paid_amount, e.currency_code)}</td>
                    <td style={{ color: '#C2410C', fontWeight: 700 }}>{formatMoney(e.remaining_amount, e.currency_code)}</td>
                    <td>{e.due_date || '—'}</td>
                    <td><StatusBadge status={e.status} /></td>
                    <td className="actions-row">
                      {['unapproved', 'pending_approval'].includes(e.status) && can('entitlements.approve') && (
                        <button
                          className="btn btn-gold btn-sm"
                          onClick={async () => {
                            try {
                              await apiRequest(`/team/entitlements/${e.id}/approve`, { method: 'POST', body: {} });
                              load();
                            } catch (ex: any) {
                              alert(ex.message);
                            }
                          }}
                        >
                          اعتماد
                        </button>
                      )}
                      {['approved', 'partially_paid', 'overdue'].includes(e.status) && can('entitlements.pay') && (
                        <button
                          className="btn btn-sm"
                          onClick={() => {
                            setPayTarget(e);
                            setPayForm({ amount: e.remaining_amount, payment_method: 'bank_transfer', notes: '' });
                          }}
                        >
                          صرف دفعة
                        </button>
                      )}
                      {!['cancelled', 'paid'].includes(e.status) && can('entitlements.approve') && (
                        <button className="btn btn-secondary btn-sm" onClick={() => setAdjTarget(e)}>
                          <SlidersHorizontal size={13} /> خصم/تسوية
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
                {!entitlements.length && <tr><td colSpan={11} className="empty-state">لا توجد مستحقات مسجلة بعد.</td></tr>}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {subTab === 'members' && (
        <div className="panel">
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>المعرف الداخلي</th>
                  <th>الاسم الكامل</th>
                  <th>الدور الافتراضي</th>
                  <th>الهاتف</th>
                  <th>عدد البرامج</th>
                  <th>إجمالي المستحقات</th>
                  <th>إجمالي المدفوع</th>
                  <th>إجمالي المتبقي</th>
                  <th>الكشف الشامل</th>
                </tr>
              </thead>
              <tbody>
                {members.map((m) => (
                  <tr key={m.id}>
                    <td><strong>{m.internal_code}</strong></td>
                    <td><strong>{m.full_name}</strong></td>
                    <td>{m.default_job_role_name || '—'}</td>
                    <td>{m.phone || '—'}</td>
                    <td><span className="badge badge-info">{m.programs_count} برنامج</span></td>
                    <td>{formatMoney(m.total_entitlements_base)}</td>
                    <td style={{ color: '#15803D', fontWeight: 700 }}>{formatMoney(m.total_paid_base)}</td>
                    <td style={{ color: '#C2410C', fontWeight: 700 }}>{formatMoney(m.total_remaining_base)}</td>
                    <td>
                      <button className="btn btn-secondary btn-sm" onClick={() => openStatement(m.id)}>
                        <FileSpreadsheet size={13} /> كشف عبر البرامج
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {subTab === 'roles' && (
        <div className="panel">
          {can('team.job_roles.manage') && (
            <form
              className="actions-row"
              style={{ marginBottom: 16 }}
              onSubmit={async (e) => {
                e.preventDefault();
                if (!newRoleAr.trim()) return;
                await apiRequest('/team/job-roles', { method: 'POST', body: { name_ar: newRoleAr, name_en: newRoleEn || null } });
                setNewRoleAr('');
                setNewRoleEn('');
                load();
              }}
            >
              <input placeholder="اسم الدور الوظيفي بالعربية *" value={newRoleAr} onChange={(e) => setNewRoleAr(e.target.value)} style={{ padding: 9, borderRadius: 8, border: '1px solid #CBD5E1', minWidth: 240, fontFamily: 'inherit' }} />
              <input placeholder="الاسم بالإنجليزية (اختياري)" value={newRoleEn} onChange={(e) => setNewRoleEn(e.target.value)} style={{ padding: 9, borderRadius: 8, border: '1px solid #CBD5E1', minWidth: 200, fontFamily: 'inherit' }} />
              <button className="btn btn-sm" type="submit"><Plus size={14} /> إضافة دور وظيفي</button>
            </form>
          )}
          <div className="grid-3">
            {jobRoles.map((r) => (
              <div key={r.id} className="panel" style={{ marginBottom: 0, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <div>
                  <strong>{r.name_ar}</strong>
                  {r.name_en && <div style={{ fontSize: 11, color: '#64748B' }}>{r.name_en}</div>}
                </div>
                {!r.is_default && can('team.job_roles.manage') && (
                  <button
                    className="btn btn-danger btn-sm"
                    onClick={async () => {
                      await apiRequest(`/team/job-roles/${r.id}`, { method: 'DELETE' });
                      load();
                    }}
                  >
                    تعطيل
                  </button>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {showAddMember && (
        <Modal title="إضافة شخص جديد إلى الملف الموحد" onClose={() => setShowAddMember(false)}>
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              await apiRequest('/team/members', {
                method: 'POST',
                body: {
                  ...memberForm,
                  default_job_role_id: memberForm.default_job_role_id ? Number(memberForm.default_job_role_id) : null,
                },
              });
              setShowAddMember(false);
              setMemberForm({ full_name: '', phone: '', email: '', bank_account_info: '', default_job_role_id: '', notes: '' });
              load();
            }}
          >
            <div className="form-grid">
              <div className="field"><label>الاسم الكامل *</label><input required value={memberForm.full_name} onChange={(e) => setMemberForm({ ...memberForm, full_name: e.target.value })} /></div>
              <div className="field"><label>رقم الهاتف</label><input value={memberForm.phone} onChange={(e) => setMemberForm({ ...memberForm, phone: e.target.value })} /></div>
              <div className="field"><label>البريد الإلكتروني</label><input value={memberForm.email} onChange={(e) => setMemberForm({ ...memberForm, email: e.target.value })} /></div>
              <div className="field">
                <label>الدور الوظيفي الافتراضي</label>
                <select value={memberForm.default_job_role_id} onChange={(e) => setMemberForm({ ...memberForm, default_job_role_id: e.target.value })}>
                  <option value="">اختر...</option>
                  {jobRoles.map((r) => <option key={r.id} value={r.id}>{r.name_ar}</option>)}
                </select>
              </div>
            </div>
            <div className="field"><label>بيانات الحساب البنكي</label><input value={memberForm.bank_account_info} onChange={(e) => setMemberForm({ ...memberForm, bank_account_info: e.target.value })} /></div>
            <button className="btn" type="submit">حفظ الملف الموحد</button>
          </form>
        </Modal>
      )}

      {payTarget && (
        <Modal title={`صرف دفعة للمستحق ${payTarget.code} — ${payTarget.team_member_name}`} onClose={() => setPayTarget(null)}>
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              try {
                await apiRequest(`/team/entitlements/${payTarget.id}/pay`, {
                  method: 'POST',
                  idempotent: true,
                  body: { amount: payForm.amount, payment_method: payForm.payment_method, notes: payForm.notes || null },
                });
                setPayTarget(null);
                load();
              } catch (ex: any) {
                alert(ex.message);
              }
            }}
          >
            <div className="alert-banner alert-info">المتبقي الحالي: <strong>{formatMoney(payTarget.remaining_amount, payTarget.currency_code)}</strong></div>
            <div className="form-grid">
              <div className="field">
                <label>المبلغ ({payTarget.currency_code}) *</label>
                <input type="number" step="0.01" min="0.01" max={payTarget.remaining_amount} required value={payForm.amount} onChange={(e) => setPayForm({ ...payForm, amount: e.target.value })} />
              </div>
              <div className="field">
                <label>وسيلة الدفع</label>
                <select value={payForm.payment_method} onChange={(e) => setPayForm({ ...payForm, payment_method: e.target.value })}>
                  {Object.entries(PAYMENT_METHOD_LABELS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
                </select>
              </div>
            </div>
            <div className="field"><label>البيان</label><input value={payForm.notes} onChange={(e) => setPayForm({ ...payForm, notes: e.target.value })} /></div>
            <button className="btn" type="submit">تنفيذ الصرف وإصدار السند</button>
          </form>
        </Modal>
      )}

      {adjTarget && (
        <Modal title={`تسوية / خصم موثّق على المستحق ${adjTarget.code}`} onClose={() => setAdjTarget(null)}>
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              try {
                await apiRequest(`/team/entitlements/${adjTarget.id}/adjust`, { method: 'POST', body: adjForm });
                setAdjTarget(null);
                setAdjForm({ adjustment_type: 'deduction', amount: '', reason: '' });
                load();
              } catch (ex: any) {
                alert(ex.message);
              }
            }}
          >
            <div className="form-grid">
              <div className="field">
                <label>نوع التسوية</label>
                <select value={adjForm.adjustment_type} onChange={(e) => setAdjForm({ ...adjForm, adjustment_type: e.target.value })}>
                  <option value="deduction">خصم موثّق</option>
                  <option value="bonus">مكافأة / زيادة</option>
                  <option value="settlement_waiver">تسوية تنازل</option>
                </select>
              </div>
              <div className="field">
                <label>المبلغ ({adjTarget.currency_code}) *</label>
                <input type="number" step="0.01" min="0.01" required value={adjForm.amount} onChange={(e) => setAdjForm({ ...adjForm, amount: e.target.value })} />
              </div>
            </div>
            <div className="field"><label>سبب التسوية *</label><textarea required rows={2} value={adjForm.reason} onChange={(e) => setAdjForm({ ...adjForm, reason: e.target.value })} /></div>
            <button className="btn" type="submit">اعتماد التسوية</button>
          </form>
        </Modal>
      )}

      {statement && (
        <Modal title={`الكشف الموحد عبر جميع البرامج: ${statement.member.full_name} (${statement.member.internal_code})`} onClose={() => setStatement(null)}>
          <div style={{ display: 'flex', justifyContent: 'flex-end', marginBottom: 10 }}>
            <a
              className="btn btn-navy btn-sm"
              href={buildDownloadUrl(`/team/members/${statement.member.id}/statement/pdf`)}
              target="_blank"
              rel="noreferrer"
            >
              <FileDown size={14} /> طباعة الكشف الرسمي (PDF بشعار العقاد)
            </a>
          </div>
          <div className="grid-3" style={{ marginBottom: 14 }}>
            <div className="kpi-card"><div className="kpi-label">إجمالي المستحقات</div><div className="kpi-value" style={{ fontSize: 16 }}>{formatMoney(statement.summary_base.total_entitlements_base)}</div></div>
            <div className="kpi-card"><div className="kpi-label">إجمالي المدفوع</div><div className="kpi-value" style={{ fontSize: 16, color: '#15803D' }}>{formatMoney(statement.summary_base.total_paid_base)}</div></div>
            <div className="kpi-card"><div className="kpi-label">إجمالي المتبقي</div><div className="kpi-value" style={{ fontSize: 16, color: '#C2410C' }}>{formatMoney(statement.summary_base.total_remaining_base)}</div></div>
          </div>
          <table>
            <thead><tr><th>البرنامج</th><th>المستحق</th><th>المدفوع</th><th>المتبقي</th><th>الحالة</th></tr></thead>
            <tbody>
              {statement.entitlements.map((ent: any) => (
                <tr key={ent.id}>
                  <td><strong>{ent.program_name}</strong><div style={{ fontSize: 11, color: '#64748B' }}>{ent.job_role_name}</div></td>
                  <td>{formatMoney(ent.net_amount, ent.currency_code)}</td>
                  <td>{formatMoney(ent.paid_amount, ent.currency_code)}</td>
                  <td>{formatMoney(ent.remaining_amount, ent.currency_code)}</td>
                  <td><StatusBadge status={ent.status} /></td>
                </tr>
              ))}
            </tbody>
          </table>
          {statement.entitlements.some((e: any) => e.payments?.length) && (
            <div style={{ marginTop: 14 }}>
              <h4 style={{ margin: '0 0 6px' }}>سجل الدفعات والسندات</h4>
              <table>
                <thead><tr><th>التاريخ</th><th>السند</th><th>المبلغ</th><th>الحالة</th><th>إجراء</th></tr></thead>
                <tbody>
                  {statement.entitlements.flatMap((e: any) => e.payments).map((p: any) => (
                    <tr key={p.id}>
                      <td>{p.payment_date}</td>
                      <td>
                        <a href={buildDownloadUrl(`/vouchers/${p.voucher_id}/pdf`)} target="_blank" rel="noreferrer" style={{ color: '#0755B8', fontWeight: 700 }}>
                          {p.voucher_number}
                        </a>
                      </td>
                      <td>{formatMoney(p.amount, p.currency_code)}</td>
                      <td><StatusBadge status={p.status} /></td>
                      <td>
                        {p.status === 'completed' && can('entitlements.cancel') && (
                          <button
                            className="btn btn-danger btn-sm"
                            onClick={async () => {
                              const reason = prompt('سبب عكس الدفعة:');
                              if (!reason) return;
                              await apiRequest(`/team/payments/${p.id}/reverse`, { method: 'POST', body: { reason } });
                              openStatement(statement.member.id);
                              load();
                            }}
                          >
                            <RotateCcw size={12} /> عكس
                          </button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Modal>
      )}
    </div>
  );
}
