import React, { useEffect, useState } from 'react';
import { CreditCard, Plus, RefreshCw, Wallet } from 'lucide-react';
import { apiRequest } from '../api/client';
import { formatMoney, Modal } from '../components/ui';

export function DebtsPage({ can, user }: { can: (perm: string) => boolean; user: any }) {
  const [debts, setDebts] = useState<any[]>([]);
  const [summary, setSummary] = useState<any>({});
  const [programs, setPrograms] = useState<any[]>([]);
  const [programFilter, setProgramFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [loading, setLoading] = useState(true);

  const [showCreate, setShowCreate] = useState(false);
  const [payDebt, setPayDebt] = useState<any>(null);
  const [form, setForm] = useState({
    program_id: '',
    creditor_name: '',
    debt_type: 'supplier',
    amount: '',
    currency_code: 'SAR',
    due_date: '',
    description: '',
    notes: '',
  });
  const [payForm, setPayForm] = useState({ amount: '', payment_method: 'bank_transfer', notes: '' });
  const [error, setError] = useState('');

  const isScoped = Boolean(user?.is_program_scoped);

  const load = async () => {
    setLoading(true);
    try {
      const qs = new URLSearchParams();
      if (programFilter) qs.set('program_id', programFilter);
      if (statusFilter) qs.set('status', statusFilter);
      const qStr = qs.toString() ? `?${qs.toString()}` : '';
      const [dRes, pRes] = await Promise.all([apiRequest(`/debts${qStr}`), apiRequest('/programs')]);
      setDebts(dRes.debts || []);
      setSummary(dRes.summary || {});
      setPrograms(pRes || []);
      if (pRes?.length && !form.program_id) {
        setForm((f) => ({ ...f, program_id: String(pRes[0].id), currency_code: pRes[0].currency_code || 'SAR' }));
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [programFilter, statusFilter]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    try {
      await apiRequest('/debts', {
        method: 'POST',
        body: {
          program_id: Number(form.program_id),
          creditor_name: form.creditor_name.trim(),
          debt_type: form.debt_type,
          amount: form.amount,
          currency_code: form.currency_code,
          due_date: form.due_date || null,
          description: form.description.trim(),
          notes: form.notes.trim() || null,
        },
      });
      setShowCreate(false);
      setForm((f) => ({ ...f, creditor_name: '', amount: '', due_date: '', description: '', notes: '' }));
      await load();
    } catch (ex: any) {
      setError(ex.message || 'تعذر تسجيل الدين');
    }
  };

  const handlePay = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!payDebt) return;
    setError('');
    try {
      const res = await apiRequest(`/debts/${payDebt.id}/pay`, {
        method: 'POST',
        body: {
          amount: payForm.amount,
          payment_method: payForm.payment_method,
          notes: payForm.notes.trim() || null,
        },
      });
      alert(`تم السداد بنجاح وإصدار سند الصرف الرسمي: ${res.voucher_number}`);
      setPayDebt(null);
      await load();
    } catch (ex: any) {
      setError(ex.message || 'تعذر تنفيذ السداد');
    }
  };

  const statusLabels: Record<string, { label: string; cls: string }> = {
    open: { label: 'دين مفتوح', cls: 'badge-danger' },
    partial: { label: 'سداد جزئي', cls: 'badge-warning' },
    paid: { label: 'مسدّد بالكامل', cls: 'badge-success' },
    cancelled: { label: 'ملغي', cls: 'badge-muted' },
  };

  const debtTypeLabels: Record<string, string> = {
    supplier: 'مورد خارجي',
    equipment: 'معدات وتصوير',
    location: 'مواقع واستوديو',
    crew: 'طاقم وفنيون',
    general: 'التزام عام',
  };

  return (
    <div>
      {isScoped && (
        <div className="alert-banner alert-info" style={{ marginBottom: 16 }}>
          <RefreshCw size={16} />
          <span>
            <strong>حساب مدير إنتاج مخصص للبرنامج:</strong>{' '}
            {(user.assigned_programs || []).map((p: any) => p.name).join('، ')} — جميع المصروفات والديون التي تُسجّلها تُزامَن تلقائياً وبشكل فوري مع حساب المدير.
          </span>
        </div>
      )}

      <div className="page-head">
        <div>
          <h2 className="page-title">الديون والالتزامات المالية</h2>
          <p className="page-sub">تسجيل ومتابعة الديون الآجلة على البرامج مع مزامنة تلقائية لحساب المدير وإصدار سند رسمي عند السداد</p>
        </div>
        {can('debts.create') && (
          <button
            className="btn"
            onClick={() => {
              setError('');
              if (programs.length) {
                setForm((f) => ({
                  ...f,
                  program_id: f.program_id || String(programs[0].id),
                  currency_code: programs[0].currency_code || 'SAR',
                }));
              }
              setShowCreate(true);
            }}
          >
            <Plus size={16} /> تسجيل دين جديد
          </button>
        )}
      </div>

      <div className="kpi-grid" style={{ marginBottom: 18 }}>
        <div className="kpi-card">
          <div className="kpi-label">إجمالي الديون المفتوحة</div>
          <div className="kpi-value" style={{ color: '#DC2626' }}>{formatMoney(summary.total_open_debts_base || 0, 'SAR')}</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">إجمالي المبالغ المسددة</div>
          <div className="kpi-value" style={{ color: '#16A34A' }}>{formatMoney(summary.total_paid_base || 0, 'SAR')}</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">عدد سجلات الديون</div>
          <div className="kpi-value" style={{ color: '#0755B8' }}>{summary.count ?? debts.length}</div>
        </div>
      </div>

      <div className="panel" style={{ marginBottom: 16 }}>
        <div className="actions-row" style={{ flexWrap: 'wrap' }}>
          {!isScoped && (
            <select value={programFilter} onChange={(e) => setProgramFilter(e.target.value)} style={{ maxWidth: 260 }}>
              <option value="">كل البرامج</option>
              {programs.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name} ({p.code})
                </option>
              ))}
            </select>
          )}
          <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} style={{ maxWidth: 200 }}>
            <option value="">جميع الحالات</option>
            <option value="open">دين مفتوح</option>
            <option value="partial">سداد جزئي</option>
            <option value="paid">مسدّد بالكامل</option>
          </select>
          <button className="btn btn-secondary btn-sm" onClick={load}>
            <RefreshCw size={14} /> تحديث
          </button>
        </div>
      </div>

      <div className="panel">
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>الرمز</th>
                <th>البرنامج</th>
                <th>الدائن / الجهة</th>
                <th>النوع</th>
                <th>قيمة الدين</th>
                <th>المدفوع</th>
                <th>المتبقي</th>
                <th>الاستحقاق</th>
                <th>الحالة</th>
                <th>إجراء</th>
              </tr>
            </thead>
            <tbody>
              {loading && (
                <tr>
                  <td colSpan={10} className="empty-state">جارٍ التحميل...</td>
                </tr>
              )}
              {!loading &&
                debts.map((d) => {
                  const st = statusLabels[d.status] || { label: d.status, cls: 'badge-muted' };
                  return (
                    <tr key={d.id}>
                      <td><code>{d.code}</code></td>
                      <td><strong>{d.program_name}</strong></td>
                      <td>
                        <div><strong>{d.creditor_name}</strong></div>
                        <div style={{ fontSize: 12, color: '#64748B' }}>{d.description}</div>
                      </td>
                      <td>{debtTypeLabels[d.debt_type] || d.debt_type}</td>
                      <td>{formatMoney(d.amount, d.currency_code)}</td>
                      <td style={{ color: '#16A34A', fontWeight: 700 }}>{formatMoney(d.paid_amount, d.currency_code)}</td>
                      <td style={{ color: '#DC2626', fontWeight: 800 }}>{formatMoney(d.remaining_amount, d.currency_code)}</td>
                      <td>{d.due_date || '—'}</td>
                      <td><span className={`badge ${st.cls}`}>{st.label}</span></td>
                      <td>
                        {can('debts.pay') && d.status !== 'paid' && d.status !== 'cancelled' ? (
                          <button
                            className="btn btn-sm btn-gold"
                            onClick={() => {
                              setError('');
                              setPayDebt(d);
                              setPayForm({ amount: String(d.remaining_amount), payment_method: 'bank_transfer', notes: '' });
                            }}
                          >
                            <Wallet size={14} /> سداد
                          </button>
                        ) : (
                          '—'
                        )}
                      </td>
                    </tr>
                  );
                })}
              {!loading && !debts.length && (
                <tr>
                  <td colSpan={10} className="empty-state">لا توجد ديون مسجلة ضمن هذا النطاق حالياً.</td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      {showCreate && (
        <Modal title="تسجيل دين / التزام جديد على البرنامج" onClose={() => setShowCreate(false)}>
          <form onSubmit={handleCreate}>
            <div className="field">
              <label>البرنامج *</label>
              <select
                required
                disabled={isScoped && programs.length === 1}
                value={form.program_id}
                onChange={(e) => {
                  const p = programs.find((x) => String(x.id) === e.target.value);
                  setForm({ ...form, program_id: e.target.value, currency_code: p?.currency_code || 'SAR' });
                }}
              >
                {programs.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name} ({p.code})
                  </option>
                ))}
              </select>
            </div>
            <div className="field">
              <label>اسم الدائن / الجهة المستحقة *</label>
              <input required value={form.creditor_name} onChange={(e) => setForm({ ...form, creditor_name: e.target.value })} />
            </div>
            <div className="form-grid-2">
              <div className="field">
                <label>نوع الدين</label>
                <select value={form.debt_type} onChange={(e) => setForm({ ...form, debt_type: e.target.value })}>
                  <option value="supplier">مورد خارجي</option>
                  <option value="equipment">معدات وتصوير</option>
                  <option value="location">مواقع واستوديو</option>
                  <option value="crew">طاقم وفنيون</option>
                  <option value="general">التزام عام</option>
                </select>
              </div>
              <div className="field">
                <label>المبلغ ({form.currency_code}) *</label>
                <input type="number" step="0.01" min="0.01" required value={form.amount} onChange={(e) => setForm({ ...form, amount: e.target.value })} />
              </div>
            </div>
            <div className="field">
              <label>تاريخ الاستحقاق</label>
              <input type="date" value={form.due_date} onChange={(e) => setForm({ ...form, due_date: e.target.value })} />
            </div>
            <div className="field">
              <label>البيان / سبب الدين *</label>
              <textarea required rows={2} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
            </div>
            {error && <div className="alert-banner alert-danger">{error}</div>}
            <div className="actions-row" style={{ justifyContent: 'flex-end', marginTop: 12 }}>
              <button type="button" className="btn btn-secondary" onClick={() => setShowCreate(false)}>إلغاء</button>
              <button type="submit" className="btn"><CreditCard size={15} /> حفظ ومزامنة الدين</button>
            </div>
          </form>
        </Modal>
      )}

      {payDebt && (
        <Modal title={`سداد دين: ${payDebt.creditor_name} (${payDebt.code})`} onClose={() => setPayDebt(null)}>
          <form onSubmit={handlePay}>
            <div className="alert-banner alert-info" style={{ marginBottom: 12 }}>
              المتبقي للسداد: <strong>{formatMoney(payDebt.remaining_amount, payDebt.currency_code)}</strong>
            </div>
            <div className="field">
              <label>مبلغ الدفعة ({payDebt.currency_code}) *</label>
              <input type="number" step="0.01" min="0.01" max={payDebt.remaining_amount} required value={payForm.amount} onChange={(e) => setPayForm({ ...payForm, amount: e.target.value })} />
            </div>
            <div className="field">
              <label>وسيلة السداد</label>
              <select value={payForm.payment_method} onChange={(e) => setPayForm({ ...payForm, payment_method: e.target.value })}>
                <option value="bank_transfer">تحويل بنكي</option>
                <option value="cash">نقداً من الصندوق</option>
                <option value="check">شيك</option>
              </select>
            </div>
            <div className="field">
              <label>ملاحظات السداد</label>
              <input value={payForm.notes} onChange={(e) => setPayForm({ ...payForm, notes: e.target.value })} />
            </div>
            {error && <div className="alert-banner alert-danger">{error}</div>}
            <div className="actions-row" style={{ justifyContent: 'flex-end', marginTop: 12 }}>
              <button type="button" className="btn btn-secondary" onClick={() => setPayDebt(null)}>إلغاء</button>
              <button type="submit" className="btn">تأكيد السداد وإصدار سند صرف</button>
            </div>
          </form>
        </Modal>
      )}
    </div>
  );
}
