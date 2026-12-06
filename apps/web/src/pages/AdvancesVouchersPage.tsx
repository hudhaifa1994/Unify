import React, { useEffect, useState } from 'react';
import { Check, Eye, FileDown, Plus, RotateCcw, Send, Wallet, XCircle } from 'lucide-react';
import { apiRequest, buildDownloadUrl } from '../api/client';
import { formatMoney, Modal, PAYMENT_METHOD_LABELS, StatusBadge } from '../components/ui';

export function AdvancesPage({ can }: { can: (perm: string) => boolean }) {
  const [advances, setAdvances] = useState<any[]>([]);
  const [programs, setPrograms] = useState<any[]>([]);
  const [members, setMembers] = useState<any[]>([]);
  const [filterProgram, setFilterProgram] = useState('');
  const [filterStatus, setFilterStatus] = useState('');
  const [progItems, setProgItems] = useState<any[]>([]);
  const [showCreate, setShowCreate] = useState(false);
  const [detailTarget, setDetailTarget] = useState<any>(null);
  const [settleTarget, setSettleTarget] = useState<any>(null);
  const [settleItems, setSettleItems] = useState<any[]>([]);
  const [form, setForm] = useState({ program_id: '', budget_item_id: '', beneficiary_name: '', amount: '', currency_code: 'SAR', purpose: '', due_settlement_date: '' });
  const [settleForm, setSettleForm] = useState({ settlement_type: 'expense', amount: '', budget_item_id: '', receipt_number: '', description: '' });

  const load = async () => {
    const qs = new URLSearchParams();
    if (filterProgram) qs.set('program_id', filterProgram);
    if (filterStatus) qs.set('status', filterStatus);
    const [a, p, m] = await Promise.all([
      apiRequest(`/advances${qs.toString() ? `?${qs}` : ''}`),
      apiRequest('/programs'),
      apiRequest('/team/members').catch(() => []),
    ]);
    setAdvances(a);
    setPrograms(p);
    setMembers(m);
  };

  useEffect(() => {
    load();
  }, [filterProgram, filterStatus]);

  const onProgChange = async (pid: string) => {
    setForm((f) => ({ ...f, program_id: pid, budget_item_id: '' }));
    if (!pid) return;
    const b = await apiRequest(`/budgets/program/${pid}`);
    setProgItems(b.items || []);
    setForm((f) => ({ ...f, program_id: pid, currency_code: b.currency_code }));
  };

  const openSettle = async (adv: any) => {
    const b = await apiRequest(`/budgets/program/${adv.program_id}`);
    setSettleItems(b.items || []);
    setSettleTarget(adv);
    setSettleForm({
      settlement_type: 'expense',
      amount: adv.remaining_amount,
      budget_item_id: adv.budget_item_id ? String(adv.budget_item_id) : String(b.items?.[0]?.budget_item_id || ''),
      receipt_number: '',
      description: '',
    });
  };

  return (
    <div>
      <div className="page-head">
        <div>
          <h2 className="page-title">السلف والعهد والتسويات المالية</h2>
          <p className="page-sub">فصل محاسبي تام بين صرف العهدة وتسويتها بفواتير فعلية أو استرداد المتبقي النقدي — دون أي ازدواجية في المصروفات</p>
        </div>
        {can('advances.create') && (
          <button className="btn" onClick={() => setShowCreate(true)}>
            <Plus size={16} /> تسجيل سلفة جديدة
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
            <option value="approved">معتمدة بانتظار الصرف</option>
            <option value="disbursed">مصروفة / قائمة</option>
            <option value="partially_settled">مسوّاة جزئياً</option>
            <option value="settled">مسوّاة بالكامل</option>
            <option value="cancelled">ملغاة</option>
          </select>
        </div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>رقم السلفة</th>
                <th>التاريخ</th>
                <th>البرنامج</th>
                <th>المستفيد</th>
                <th>الغرض</th>
                <th>قيمة السلفة</th>
                <th>مصروف مسوّى</th>
                <th>مرتجع نقدي</th>
                <th>المتبقي</th>
                <th>الحالة</th>
                <th>إجراءات</th>
              </tr>
            </thead>
            <tbody>
              {advances.map((a) => (
                <tr key={a.id}>
                  <td><strong>{a.advance_number}</strong></td>
                  <td>{a.advance_date}</td>
                  <td>{a.program_name}</td>
                  <td>{a.beneficiary_name}</td>
                  <td>{a.purpose}</td>
                  <td>{formatMoney(a.amount, a.currency_code)}</td>
                  <td style={{ color: '#0755B8' }}>{formatMoney(a.settled_expense_amount, a.currency_code)}</td>
                  <td style={{ color: '#15803D' }}>{formatMoney(a.returned_cash_amount, a.currency_code)}</td>
                  <td><strong>{formatMoney(a.remaining_amount, a.currency_code)}</strong></td>
                  <td><StatusBadge status={a.status} /></td>
                  <td className="actions-row">
                    {['new', 'pending_approval'].includes(a.status) && can('advances.approve') && (
                      <button className="btn btn-gold btn-sm" onClick={async () => { await apiRequest(`/advances/${a.id}/approve`, { method: 'POST', body: {} }); load(); }}>
                        <Check size={13} /> اعتماد
                      </button>
                    )}
                    {a.status === 'approved' && can('advances.disburse') && (
                      <button className="btn btn-sm" onClick={async () => { await apiRequest(`/advances/${a.id}/disburse`, { method: 'POST', idempotent: true, body: { payment_method: 'cash' } }); load(); }}>
                        <Send size={13} /> صرف العهدة
                      </button>
                    )}
                    {['disbursed', 'settling', 'partially_settled'].includes(a.status) && can('advances.settle') && (
                      <button className="btn btn-navy btn-sm" onClick={() => openSettle(a)}>
                        <Wallet size={13} /> تسوية / إرجاع
                      </button>
                    )}
                    {['new', 'pending_approval', 'approved'].includes(a.status) && can('advances.approve') && (
                      <button
                        className="btn btn-danger btn-sm"
                        onClick={async () => {
                          const reason = prompt('سبب إلغاء السلفة:');
                          if (!reason) return;
                          await apiRequest(`/advances/${a.id}/cancel`, { method: 'POST', body: { reason } });
                          load();
                        }}
                      >
                        <XCircle size={13} /> إلغاء
                      </button>
                    )}
                    <button className="btn btn-secondary btn-sm" onClick={() => setDetailTarget(a)}>
                      <Eye size={13} /> التفاصيل
                    </button>
                    <a className="btn btn-secondary btn-sm" href={buildDownloadUrl(`/advances/${a.id}/settlement-report/pdf`)} target="_blank" rel="noreferrer" title="تقرير تسوية السلفة PDF">
                      <FileDown size={13} /> PDF
                    </a>
                  </td>
                </tr>
              ))}
              {!advances.length && <tr><td colSpan={11} className="empty-state">لا توجد سلف مسجلة.</td></tr>}
            </tbody>
          </table>
        </div>
      </div>

      {showCreate && (
        <Modal title="طلب / إنشاء سلفة مالية" onClose={() => setShowCreate(false)}>
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              try {
                await apiRequest('/advances', {
                  method: 'POST',
                  idempotent: true,
                  body: {
                    program_id: Number(form.program_id),
                    budget_item_id: form.budget_item_id ? Number(form.budget_item_id) : null,
                    beneficiary_name: form.beneficiary_name,
                    amount: form.amount,
                    currency_code: form.currency_code,
                    purpose: form.purpose,
                    due_settlement_date: form.due_settlement_date || null,
                  },
                });
                setShowCreate(false);
                load();
              } catch (ex: any) {
                alert(ex.message);
              }
            }}
          >
            <div className="form-grid">
              <div className="field">
                <label>البرنامج *</label>
                <select required value={form.program_id} onChange={(e) => onProgChange(e.target.value)}>
                  <option value="">اختر البرنامج...</option>
                  {programs.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
                </select>
              </div>
              <div className="field">
                <label>بند الميزانية المرتبط</label>
                <select value={form.budget_item_id} onChange={(e) => setForm({ ...form, budget_item_id: e.target.value })}>
                  <option value="">عام على البرنامج</option>
                  {progItems.map((it) => <option key={it.budget_item_id} value={it.budget_item_id}>{it.name_ar} (متاح: {formatMoney(it.remaining_available_for_commitment)})</option>)}
                </select>
              </div>
              <div className="field">
                <label>المستفيد (اكتب اسماً أو اختر من الفريق) *</label>
                <input list="team-members-list" required value={form.beneficiary_name} onChange={(e) => setForm({ ...form, beneficiary_name: e.target.value })} />
                <datalist id="team-members-list">
                  {members.map((m) => <option key={m.id} value={m.full_name} />)}
                </datalist>
              </div>
              <div className="field"><label>المبلغ ({form.currency_code}) *</label><input type="number" step="0.01" min="0.01" required value={form.amount} onChange={(e) => setForm({ ...form, amount: e.target.value })} /></div>
              <div className="field"><label>موعد التسوية المتوقع</label><input type="date" value={form.due_settlement_date} onChange={(e) => setForm({ ...form, due_settlement_date: e.target.value })} /></div>
            </div>
            <div className="field"><label>الغرض من السلفة *</label><textarea required rows={2} value={form.purpose} onChange={(e) => setForm({ ...form, purpose: e.target.value })} /></div>
            <button className="btn" type="submit">حفظ طلب السلفة</button>
          </form>
        </Modal>
      )}

      {settleTarget && (
        <Modal title={`تسوية السلفة ${settleTarget.advance_number} — ${settleTarget.beneficiary_name}`} onClose={() => setSettleTarget(null)}>
          <div className="alert-banner alert-info">
            المتبقي غير المسوّى: <strong>{formatMoney(settleTarget.remaining_amount, settleTarget.currency_code)}</strong>
          </div>
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              try {
                await apiRequest(`/advances/${settleTarget.id}/settle`, {
                  method: 'POST',
                  idempotent: true,
                  body: {
                    settlement_type: settleForm.settlement_type,
                    amount: settleForm.amount,
                    budget_item_id: settleForm.settlement_type === 'expense' ? Number(settleForm.budget_item_id) : null,
                    receipt_number: settleForm.receipt_number || null,
                    description: settleForm.description,
                  },
                });
                setSettleTarget(null);
                load();
              } catch (ex: any) {
                alert(ex.message);
              }
            }}
          >
            <div className="form-grid">
              <div className="field">
                <label>نوع التسوية *</label>
                <select value={settleForm.settlement_type} onChange={(e) => setSettleForm({ ...settleForm, settlement_type: e.target.value })}>
                  <option value="expense">مصروف فعلي بفواتير (يُرحّل للمصروفات الفعلية)</option>
                  <option value="cash_return">إرجاع مبلغ متبقٍ للصندوق (لا يُنشئ مصروفاً)</option>
                </select>
              </div>
              <div className="field">
                <label>المبلغ ({settleTarget.currency_code}) *</label>
                <input type="number" step="0.01" min="0.01" max={settleTarget.remaining_amount} required value={settleForm.amount} onChange={(e) => setSettleForm({ ...settleForm, amount: e.target.value })} />
              </div>
              {settleForm.settlement_type === 'expense' && (
                <>
                  <div className="field">
                    <label>بند الميزانية *</label>
                    <select required value={settleForm.budget_item_id} onChange={(e) => setSettleForm({ ...settleForm, budget_item_id: e.target.value })}>
                      {settleItems.map((it) => <option key={it.budget_item_id} value={it.budget_item_id}>{it.name_ar}</option>)}
                    </select>
                  </div>
                  <div className="field">
                    <label>رقم الفاتورة / الإيصال</label>
                    <input value={settleForm.receipt_number} onChange={(e) => setSettleForm({ ...settleForm, receipt_number: e.target.value })} />
                  </div>
                </>
              )}
            </div>
            <div className="field"><label>بيان التسوية *</label><textarea required rows={2} value={settleForm.description} onChange={(e) => setSettleForm({ ...settleForm, description: e.target.value })} /></div>
            <button className="btn" type="submit">اعتماد التسوية</button>
          </form>
        </Modal>
      )}

      {detailTarget && (
        <Modal title={`تفاصيل وتسويات السلفة ${detailTarget.advance_number}`} onClose={() => setDetailTarget(null)}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 }}>
            <div>
              <strong>{detailTarget.beneficiary_name}</strong> — {detailTarget.program_name}
              <div style={{ fontSize: 12, color: '#64748B' }}>{detailTarget.purpose}</div>
            </div>
            <div className="actions-row">
              {detailTarget.voucher_id && (
                <a className="btn btn-secondary btn-sm" href={buildDownloadUrl(`/vouchers/${detailTarget.voucher_id}/pdf`)} target="_blank" rel="noreferrer">
                  <FileDown size={13} /> سند الصرف
                </a>
              )}
              <a className="btn btn-navy btn-sm" href={buildDownloadUrl(`/advances/${detailTarget.id}/settlement-report/pdf`)} target="_blank" rel="noreferrer">
                <FileDown size={13} /> تقرير التسوية PDF
              </a>
            </div>
          </div>
          <div className="grid-3" style={{ marginBottom: 12 }}>
            <div className="kpi-card"><div className="kpi-label">إجمالي السلفة</div><div className="kpi-value" style={{ fontSize: 16 }}>{formatMoney(detailTarget.amount, detailTarget.currency_code)}</div></div>
            <div className="kpi-card"><div className="kpi-label">المسوّى بفواتير</div><div className="kpi-value" style={{ fontSize: 16, color: '#0755B8' }}>{formatMoney(detailTarget.settled_expense_amount, detailTarget.currency_code)}</div></div>
            <div className="kpi-card"><div className="kpi-label">المتبقي غير المسوّى</div><div className="kpi-value" style={{ fontSize: 16, color: '#C2410C' }}>{formatMoney(detailTarget.remaining_amount, detailTarget.currency_code)}</div></div>
          </div>
          <h4 style={{ margin: '8px 0' }}>سجل التسويات ({(detailTarget.settlements || []).length})</h4>
          <table>
            <thead><tr><th>التاريخ</th><th>النوع</th><th>رقم الإيصال</th><th>المبلغ</th><th>البيان</th></tr></thead>
            <tbody>
              {(detailTarget.settlements || []).map((s: any) => (
                <tr key={s.id}>
                  <td>{s.settlement_date}</td>
                  <td>{s.settlement_type === 'expense' ? 'مصروف فعلي بفاتورة' : 'إرجاع نقدي للصندوق'}</td>
                  <td>{s.receipt_number || '—'}</td>
                  <td><strong>{formatMoney(s.amount, detailTarget.currency_code)}</strong></td>
                  <td>{s.description}</td>
                </tr>
              ))}
              {!(detailTarget.settlements || []).length && <tr><td colSpan={5} className="empty-state">لا توجد تسويات مسجلة بعد.</td></tr>}
            </tbody>
          </table>
        </Modal>
      )}
    </div>
  );
}

export function VouchersPage({ can }: { can: (perm: string) => boolean }) {
  const [vouchers, setVouchers] = useState<any[]>([]);
  const [search, setSearch] = useState('');
  const [typeFilter, setTypeFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [previewVoucher, setPreviewVoucher] = useState<any>(null);

  const load = async () => {
    const qs = new URLSearchParams();
    if (search.trim()) qs.set('search', search.trim());
    if (typeFilter) qs.set('voucher_type', typeFilter);
    if (statusFilter) qs.set('status', statusFilter);
    const data = await apiRequest(`/vouchers${qs.toString() ? `?${qs}` : ''}`);
    setVouchers(data);
  };

  useEffect(() => {
    load();
  }, [typeFilter, statusFilter]);

  const VTYPE: Record<string, string> = {
    expense: 'مصروف مباشر',
    entitlement_payment: 'دفعة فريق عمل',
    advance_disbursement: 'صرف سلفة/عهدة',
  };

  return (
    <div>
      <div className="page-head">
        <div>
          <h2 className="page-title">سندات الصرف الرسمية</h2>
          <p className="page-sub">نظام موحّد لسندات الصرف المرتبطة مباشرة بالحركات المالية مع المعاينة والطباعة الرسمية بصيغة PDF بهوية العقاد</p>
        </div>
        <div className="actions-row">
          <select value={typeFilter} onChange={(e) => setTypeFilter(e.target.value)} style={{ padding: 8, borderRadius: 8, border: '1px solid #CBD5E1', fontFamily: 'inherit' }}>
            <option value="">جميع الأنواع</option>
            <option value="expense">مصروف مباشر</option>
            <option value="entitlement_payment">دفعة فريق عمل</option>
            <option value="advance_disbursement">صرف سلفة/عهدة</option>
          </select>
          <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} style={{ padding: 8, borderRadius: 8, border: '1px solid #CBD5E1', fontFamily: 'inherit' }}>
            <option value="">جميع الحالات</option>
            <option value="issued">صادر</option>
            <option value="reversed">معكوس</option>
          </select>
          <input placeholder="بحث برقم السند أو المستفيد..." value={search} onChange={(e) => setSearch(e.target.value)} onKeyDown={(e) => e.key === 'Enter' && load()} style={{ padding: 9, borderRadius: 8, border: '1px solid #CBD5E1', fontFamily: 'inherit' }} />
          <button className="btn btn-secondary btn-sm" onClick={load}>بحث</button>
        </div>
      </div>

      <div className="panel">
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>رقم السند</th>
                <th>التاريخ</th>
                <th>النوع</th>
                <th>البرنامج</th>
                <th>المستفيد</th>
                <th>وسيلة الدفع</th>
                <th>المبلغ</th>
                <th>الحالة</th>
                <th>طباعة / إجراء</th>
              </tr>
            </thead>
            <tbody>
              {vouchers.map((v) => (
                <tr key={v.id}>
                  <td><strong>{v.voucher_number}</strong></td>
                  <td>{v.issue_date}</td>
                  <td>{VTYPE[v.voucher_type] || v.voucher_type}</td>
                  <td>{v.program_name}</td>
                  <td>{v.beneficiary_name}</td>
                  <td>{PAYMENT_METHOD_LABELS[v.payment_method] || v.payment_method}</td>
                  <td><strong>{formatMoney(v.amount, v.currency_code)}</strong></td>
                  <td><StatusBadge status={v.status} /></td>
                  <td className="actions-row">
                    <button className="btn btn-secondary btn-sm" onClick={() => setPreviewVoucher(v)}>
                      <Eye size={13} /> معاينة
                    </button>
                    <button
                      className="btn btn-gold btn-sm"
                      title="التحقق الرقمي من أصالة السند (QR Signature)"
                      onClick={async () => {
                        const res = await apiRequest(`/vouchers/verify/${encodeURIComponent(v.voucher_number)}?sig=${encodeURIComponent(v.verification_signature || '')}`);
                        alert(`${res.authentic ? '✓ موثّق' : '✗ غير مطابق'}\n${res.message}\nرقم السند: ${res.voucher_number}\nالتوقيع الرقمي: ${v.verification_signature}`);
                      }}
                    >
                      تحقق QR
                    </button>
                    <a className="btn btn-navy btn-sm" href={buildDownloadUrl(`/vouchers/${v.id}/pdf`)} target="_blank" rel="noreferrer">
                      <FileDown size={13} /> PDF رسمي
                    </a>
                    {v.status === 'issued' && v.voucher_type !== 'advance_disbursement' && can('vouchers.reverse') && (
                      <button
                        className="btn btn-danger btn-sm"
                        onClick={async () => {
                          const reason = prompt('سبب عكس السند والحركة المالية المرتبطة به:');
                          if (!reason) return;
                          await apiRequest(`/vouchers/${v.id}/reverse`, { method: 'POST', body: { reason } });
                          load();
                        }}
                      >
                        <RotateCcw size={13} /> عكس
                      </button>
                    )}
                  </td>
                </tr>
              ))}
              {!vouchers.length && <tr><td colSpan={9} className="empty-state">لا توجد سندات صرف مطابقة.</td></tr>}
            </tbody>
          </table>
        </div>
      </div>

      {previewVoucher && (
        <Modal title={`معاينة سند الصرف الرسمي: ${previewVoucher.voucher_number}`} onClose={() => setPreviewVoucher(null)}>
          <iframe
            src={buildDownloadUrl(`/vouchers/${previewVoucher.id}/pdf`)}
            title={previewVoucher.voucher_number}
            style={{ width: '100%', height: '72vh', border: '1px solid #CBD5E1', borderRadius: 8 }}
          />
        </Modal>
      )}
    </div>
  );
}
