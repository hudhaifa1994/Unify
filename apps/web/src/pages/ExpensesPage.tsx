import React, { useEffect, useState } from 'react';
import { Check, Edit3, Paperclip, Plus, RotateCcw, Send, XCircle } from 'lucide-react';
import { apiRequest, buildDownloadUrl } from '../api/client';
import { formatMoney, Modal, PAYMENT_METHOD_LABELS, StatusBadge } from '../components/ui';

export function ExpensesPage({ can }: { can: (perm: string) => boolean }) {
  const [expenses, setExpenses] = useState<any[]>([]);
  const [programs, setPrograms] = useState<any[]>([]);
  const [vendors, setVendors] = useState<any[]>([]);
  const [programItems, setProgramItems] = useState<any[]>([]);
  const [filterProgram, setFilterProgram] = useState('');
  const [filterStatus, setFilterStatus] = useState('');
  const [search, setSearch] = useState('');
  const [showAdd, setShowAdd] = useState(false);
  const [editTarget, setEditTarget] = useState<any>(null);
  const [editForm, setEditForm] = useState({ amount: '', receiver_name: '', payment_method: 'cash', description: '' });

  const [form, setForm] = useState({
    program_id: '',
    budget_item_id: '',
    vendor_id: '',
    amount: '',
    currency_code: 'SAR',
    expense_date: new Date().toISOString().slice(0, 10),
    receiver_name: '',
    payment_method: 'cash',
    voucher_number: '',
    episode_number: '',
    shooting_day: '',
    description: '',
    allow_budget_override: false,
    budget_override_reason: '',
    auto_approve_and_disburse: false,
  });

  const load = async () => {
    const qs = new URLSearchParams();
    if (filterProgram) qs.set('program_id', filterProgram);
    if (filterStatus) qs.set('status', filterStatus);
    if (search) qs.set('search', search);
    const [exps, progs] = await Promise.all([
      apiRequest(`/expenses${qs.toString() ? `?${qs}` : ''}`),
      apiRequest('/programs'),
    ]);
    setExpenses(exps);
    setPrograms(progs);
    try {
      setVendors(await apiRequest('/vendors'));
    } catch {}
  };

  useEffect(() => {
    load();
  }, [filterProgram, filterStatus]);

  const onSelectProgram = async (pid: string) => {
    setForm((f) => ({ ...f, program_id: pid, budget_item_id: '' }));
    if (!pid) {
      setProgramItems([]);
      return;
    }
    const b = await apiRequest(`/budgets/program/${pid}`);
    setProgramItems(b.items || []);
    setForm((f) => ({
      ...f,
      program_id: pid,
      currency_code: b.currency_code,
      budget_item_id: b.items?.[0]?.budget_item_id ? String(b.items[0].budget_item_id) : '',
    }));
  };

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest('/expenses', {
        method: 'POST',
        idempotent: true,
        body: {
          ...form,
          program_id: Number(form.program_id),
          budget_item_id: Number(form.budget_item_id),
          vendor_id: form.vendor_id ? Number(form.vendor_id) : null,
          episode_number: form.episode_number ? Number(form.episode_number) : null,
          shooting_day: form.shooting_day ? Number(form.shooting_day) : null,
          voucher_number: form.voucher_number || null,
          budget_override_reason: form.allow_budget_override ? form.budget_override_reason : null,
        },
      });
      setShowAdd(false);
      setForm({ ...form, vendor_id: '', amount: '', receiver_name: '', voucher_number: '', episode_number: '', shooting_day: '', description: '', allow_budget_override: false, budget_override_reason: '' });
      load();
    } catch (ex: any) {
      alert(ex.message);
    }
  };

  return (
    <div>
      <div className="page-head">
        <div>
          <h2 className="page-title">إدارة المصروفات</h2>
          <p className="page-sub">تسجيل المصروفات وربطها بالبرامج وبنود الميزانية مع التحقق الآلي من الأرصدة وسير الاعتماد ومنع التكرار</p>
        </div>
        {can('expenses.create') && (
          <button className="btn" onClick={() => setShowAdd(true)}>
            <Plus size={16} /> تسجيل مصروف جديد
          </button>
        )}
      </div>

      <div className="panel">
        <div className="actions-row" style={{ marginBottom: 14 }}>
          <select value={filterProgram} onChange={(e) => setFilterProgram(e.target.value)} style={{ padding: 8, borderRadius: 8, border: '1px solid #CBD5E1', fontFamily: 'inherit' }}>
            <option value="">جميع البرامج</option>
            {programs.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
          </select>
          <select value={filterStatus} onChange={(e) => setFilterStatus(e.target.value)} style={{ padding: 8, borderRadius: 8, border: '1px solid #CBD5E1', fontFamily: 'inherit' }}>
            <option value="">جميع الحالات</option>
            <option value="pending_approval">بانتظار الاعتماد</option>
            <option value="approved">معتمد بانتظار الصرف</option>
            <option value="disbursed">مصروف فعلياً</option>
            <option value="rejected">مرفوض</option>
            <option value="reversed">معكوس محاسبياً</option>
          </select>
          <input
            placeholder="بحث بالمستلم أو البيان أو السند..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && load()}
            style={{ padding: 8, borderRadius: 8, border: '1px solid #CBD5E1', minWidth: 220, fontFamily: 'inherit' }}
          />
          <button className="btn btn-secondary btn-sm" onClick={load}>تصفية</button>
        </div>

        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>التاريخ</th>
                <th>البرنامج</th>
                <th>بند الميزانية</th>
                <th>المستلم</th>
                <th>البيان</th>
                <th>المبلغ</th>
                <th>السند</th>
                <th>الحالة</th>
                <th>إجراءات</th>
              </tr>
            </thead>
            <tbody>
              {expenses.map((e) => (
                <tr key={e.id}>
                  <td>{e.expense_date}</td>
                  <td>{e.program_name}</td>
                  <td>{e.budget_item_name}</td>
                  <td>{e.receiver_name}</td>
                  <td>
                    {e.description}
                    {(e.episode_number || e.shooting_day) && (
                      <div style={{ marginTop: 4, display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                        {e.episode_number ? <span className="badge badge-info">حلقة #{e.episode_number}</span> : null}
                        {e.shooting_day ? <span className="badge badge-warn">يوم تصوير #{e.shooting_day}</span> : null}
                      </div>
                    )}
                  </td>
                  <td><strong>{formatMoney(e.amount, e.currency_code)}</strong></td>
                  <td>
                    {e.voucher_id ? (
                      <a href={buildDownloadUrl(`/vouchers/${e.voucher_id}/pdf`)} target="_blank" rel="noreferrer" style={{ color: '#0755B8', fontWeight: 700 }}>
                        {e.voucher_number}
                      </a>
                    ) : (
                      '—'
                    )}
                  </td>
                  <td><StatusBadge status={e.status} /></td>
                  <td className="actions-row">
                    {['draft', 'pending_approval'].includes(e.status) && can('expenses.edit') && (
                      <button
                        className="btn btn-secondary btn-sm"
                        onClick={() => {
                          setEditTarget(e);
                          setEditForm({ amount: e.amount, receiver_name: e.receiver_name, payment_method: e.payment_method, description: e.description });
                        }}
                      >
                        <Edit3 size={13} /> تعديل
                      </button>
                    )}
                    {e.status === 'pending_approval' && can('expenses.approve') && (
                      <>
                        <button className="btn btn-gold btn-sm" onClick={async () => { await apiRequest(`/expenses/${e.id}/approve`, { method: 'POST', body: {} }); load(); }}>
                          <Check size={13} /> اعتماد
                        </button>
                        <button
                          className="btn btn-danger btn-sm"
                          onClick={async () => {
                            const reason = prompt('أدخل سبب رفض المصروف:');
                            if (!reason) return;
                            await apiRequest(`/expenses/${e.id}/reject`, { method: 'POST', body: { reason } });
                            load();
                          }}
                        >
                          <XCircle size={13} /> رفض
                        </button>
                      </>
                    )}
                    {e.status === 'approved' && can('expenses.disburse') && (
                      <button className="btn btn-sm" onClick={async () => { await apiRequest(`/expenses/${e.id}/disburse`, { method: 'POST', idempotent: true }); load(); }}>
                        <Send size={13} /> صرف وإصدار سند
                      </button>
                    )}
                    {e.status === 'disbursed' && e.source_type === 'direct' && can('expenses.reverse') && (
                      <button
                        className="btn btn-danger btn-sm"
                        onClick={async () => {
                          const reason = prompt('أدخل سبب العكس المحاسبي (لا تُحذف المعاملات المعتمدة نهائياً):');
                          if (!reason) return;
                          await apiRequest(`/expenses/${e.id}/reverse`, { method: 'POST', body: { reason } });
                          load();
                        }}
                      >
                        <RotateCcw size={13} /> عكس
                      </button>
                    )}
                    {can('attachments.upload') && (
                      <label className="btn btn-secondary btn-sm" title="إرفاق فاتورة أو إيصال">
                        <Paperclip size={13} /> مرفق
                        <input
                          type="file"
                          accept=".pdf,image/*"
                          style={{ display: 'none' }}
                          onChange={async (ev) => {
                            const f = ev.target.files?.[0];
                            if (!f) return;
                            const fd = new FormData();
                            fd.append('file', f);
                            fd.append('entity_type', 'expense');
                            fd.append('entity_id', String(e.id));
                            fd.append('doc_type', 'invoice');
                            fd.append('program_id', String(e.program_id));
                            try {
                              await apiRequest('/attachments/upload', { method: 'POST', body: fd, isFormData: true });
                              alert('تم رفع المرفق وربطه بالمصروف بنجاح.');
                            } catch (ex: any) {
                              alert(ex.message);
                            }
                          }}
                        />
                      </label>
                    )}
                  </td>
                </tr>
              ))}
              {!expenses.length && <tr><td colSpan={9} className="empty-state">لا توجد مصروفات مطابقة.</td></tr>}
            </tbody>
          </table>
        </div>
      </div>

      {showAdd && (
        <Modal title="تسجيل مصروف جديد" onClose={() => setShowAdd(false)}>
          <form onSubmit={handleCreate}>
            <div className="form-grid">
              <div className="field">
                <label>البرنامج *</label>
                <select required value={form.program_id} onChange={(e) => onSelectProgram(e.target.value)}>
                  <option value="">اختر البرنامج...</option>
                  {programs.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
                </select>
              </div>
              <div className="field">
                <label>بند الميزانية *</label>
                <select required value={form.budget_item_id} onChange={(e) => setForm({ ...form, budget_item_id: e.target.value })}>
                  <option value="">اختر البند...</option>
                  {programItems.map((it) => (
                    <option key={it.budget_item_id} value={it.budget_item_id}>
                      {it.name_ar} — المتاح للالتزام: {formatMoney(it.remaining_available_for_commitment, form.currency_code)}
                    </option>
                  ))}
                </select>
              </div>
              <div className="field">
                <label>المبلغ ({form.currency_code}) *</label>
                <input type="number" step="0.01" min="0.01" required value={form.amount} onChange={(e) => setForm({ ...form, amount: e.target.value })} />
              </div>
              <div className="field">
                <label>التاريخ</label>
                <input type="date" value={form.expense_date} onChange={(e) => setForm({ ...form, expense_date: e.target.value })} />
              </div>
              <div className="field">
                <label>مورد مسجّل (اختياري)</label>
                <select
                  value={form.vendor_id}
                  onChange={(e) => {
                    const vid = e.target.value;
                    const v = vendors.find((x) => String(x.id) === vid);
                    setForm({ ...form, vendor_id: vid, receiver_name: v ? v.name : form.receiver_name });
                  }}
                >
                  <option value="">— إدخال اسم المستلم يدوياً —</option>
                  {vendors.map((v) => <option key={v.id} value={v.id}>{v.name} ({v.code})</option>)}
                </select>
              </div>
              <div className="field">
                <label>اسم المستلم *</label>
                <input required value={form.receiver_name} onChange={(e) => setForm({ ...form, receiver_name: e.target.value })} />
              </div>
              <div className="field">
                <label>وسيلة الدفع</label>
                <select value={form.payment_method} onChange={(e) => setForm({ ...form, payment_method: e.target.value })}>
                  {Object.entries(PAYMENT_METHOD_LABELS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
                </select>
              </div>
              <div className="field">
                <label>رقم الحلقة (اختياري)</label>
                <input type="number" min="1" placeholder="مثال: 1" value={form.episode_number} onChange={(e) => setForm({ ...form, episode_number: e.target.value })} />
              </div>
              <div className="field">
                <label>يوم التصوير (اختياري)</label>
                <input type="number" min="1" placeholder="مثال: 3" value={form.shooting_day} onChange={(e) => setForm({ ...form, shooting_day: e.target.value })} />
              </div>
            </div>
            <div className="field">
              <label>البيان / سبب الصرف *</label>
              <textarea required rows={2} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
            </div>
            {can('budgets.override') && (
              <div className="field">
                <label style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                  <input type="checkbox" style={{ width: 'auto' }} checked={form.allow_budget_override} onChange={(e) => setForm({ ...form, allow_budget_override: e.target.checked })} />
                  اعتماد تجاوز ميزانية البند مع توثيق السبب
                </label>
                {form.allow_budget_override && (
                  <input placeholder="سبب اعتماد التجاوز *" required value={form.budget_override_reason} onChange={(e) => setForm({ ...form, budget_override_reason: e.target.value })} />
                )}
              </div>
            )}
            {can('expenses.approve') && can('expenses.disburse') && (
              <div className="field">
                <label style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                  <input type="checkbox" style={{ width: 'auto' }} checked={form.auto_approve_and_disburse} onChange={(e) => setForm({ ...form, auto_approve_and_disburse: e.target.checked })} />
                  اعتماد وصرف فوري مع إصدار سند صرف تلقائياً
                </label>
              </div>
            )}
            <button className="btn" type="submit">حفظ المصروف</button>
          </form>
        </Modal>
      )}

      {editTarget && (
        <Modal title={`تعديل المصروف #${editTarget.id}`} onClose={() => setEditTarget(null)}>
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              try {
                await apiRequest(`/expenses/${editTarget.id}`, { method: 'PATCH', body: editForm });
                setEditTarget(null);
                load();
              } catch (ex: any) {
                alert(ex.message);
              }
            }}
          >
            <div className="form-grid">
              <div className="field"><label>المبلغ ({editTarget.currency_code}) *</label><input type="number" step="0.01" min="0.01" required value={editForm.amount} onChange={(e) => setEditForm({ ...editForm, amount: e.target.value })} /></div>
              <div className="field"><label>المستلم *</label><input required value={editForm.receiver_name} onChange={(e) => setEditForm({ ...editForm, receiver_name: e.target.value })} /></div>
              <div className="field">
                <label>وسيلة الدفع</label>
                <select value={editForm.payment_method} onChange={(e) => setEditForm({ ...editForm, payment_method: e.target.value })}>
                  {Object.entries(PAYMENT_METHOD_LABELS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
                </select>
              </div>
            </div>
            <div className="field"><label>البيان *</label><textarea required rows={2} value={editForm.description} onChange={(e) => setEditForm({ ...editForm, description: e.target.value })} /></div>
            <button className="btn" type="submit">حفظ التعديلات</button>
          </form>
        </Modal>
      )}
    </div>
  );
}
