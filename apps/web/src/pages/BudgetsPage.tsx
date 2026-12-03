import React, { useEffect, useState } from 'react';
import { ArrowLeftRight, CheckCircle, Edit3, History, Plus, Wallet } from 'lucide-react';
import { apiRequest } from '../api/client';
import { formatMoney, Modal, StatusBadge } from '../components/ui';

export function BudgetsPage({ can }: { can: (perm: string) => boolean }) {
  const [tab, setTab] = useState<'program_budget' | 'categories'>('program_budget');
  const [programs, setPrograms] = useState<any[]>([]);
  const [categories, setCategories] = useState<any[]>([]);
  const [selectedPid, setSelectedPid] = useState<string>('');
  const [budget, setBudget] = useState<any>(null);
  const [loading, setLoading] = useState(false);

  // Modals
  const [editItem, setEditItem] = useState<any>(null);
  const [editForm, setEditForm] = useState({ approved_amount: '', custom_name_ar: '', reason: '' });
  const [showAddItem, setShowAddItem] = useState(false);
  const [addItemForm, setAddItemForm] = useState({ category_id: '', custom_name_ar: '', approved_amount: '', reason: '' });
  const [showTransfer, setShowTransfer] = useState(false);
  const [transferForm, setTransferForm] = useState({ from_item_id: '', to_item_id: '', amount: '', reason: '' });
  const [catForm, setCatForm] = useState({ code: '', name_ar: '', name_en: '', is_wages: false });

  const loadBase = async () => {
    const [progs, cats] = await Promise.all([apiRequest('/programs'), apiRequest('/budgets/categories')]);
    setPrograms(progs);
    setCategories(cats);
    if (!selectedPid && progs.length > 0) {
      setSelectedPid(String(progs[0].id));
    }
  };

  const loadBudget = async (pid: string) => {
    if (!pid) return;
    setLoading(true);
    try {
      const b = await apiRequest(`/budgets/program/${pid}`);
      setBudget(b);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadBase();
  }, []);

  useEffect(() => {
    if (selectedPid) loadBudget(selectedPid);
  }, [selectedPid]);

  const availableCatsForAdd = categories.filter(
    (c) => !(budget?.items || []).some((it: any) => it.category_id === c.id)
  );

  return (
    <div>
      <div className="page-head">
        <div>
          <h2 className="page-title">إدارة الميزانيات وبنود التكاليف</h2>
          <p className="page-sub">توزيع الميزانيات على البنود السبعة الافتراضية والبنود المخصصة، المناقلات الموثّقة، وسجل التعديلات الكامل</p>
        </div>
        <div className="actions-row">
          <select
            value={selectedPid}
            onChange={(e) => setSelectedPid(e.target.value)}
            style={{ padding: '9px 12px', borderRadius: 9, border: '1px solid #CBD5E1', minWidth: 240, fontFamily: 'inherit' }}
          >
            {programs.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name} ({p.currency_code})
              </option>
            ))}
          </select>
          {budget && budget.budget_status !== 'approved' && can('budgets.approve') && (
            <button
              className="btn btn-gold"
              onClick={async () => {
                await apiRequest(`/budgets/program/${selectedPid}/approve`, { method: 'POST' });
                loadBudget(selectedPid);
                loadBase();
              }}
            >
              <CheckCircle size={15} /> اعتماد الميزانية
            </button>
          )}
          {budget && can('budgets.edit') && (
            <>
              <button className="btn btn-secondary" onClick={() => setShowTransfer(true)}>
                <ArrowLeftRight size={15} /> مناقلة بين بندين
              </button>
              <button className="btn" onClick={() => setShowAddItem(true)} disabled={!availableCatsForAdd.length}>
                <Plus size={15} /> إضافة بند للبرنامج
              </button>
            </>
          )}
        </div>
      </div>

      <div className="tabs">
        <button className={`tab-btn ${tab === 'program_budget' ? 'active' : ''}`} onClick={() => setTab('program_budget')}>
          ميزانية البرنامج المحدد
        </button>
        <button className={`tab-btn ${tab === 'categories' ? 'active' : ''}`} onClick={() => setTab('categories')}>
          دليل بنود الميزانية ({categories.length})
        </button>
      </div>

      {tab === 'program_budget' && (
        <>
          {loading && !budget ? (
            <div className="empty-state">جارٍ تحميل بيانات الميزانية...</div>
          ) : budget ? (
            <>
              <div className="kpi-grid">
                <div className="kpi-card" style={{ ['--accent' as any]: '#071D49' }}>
                  <div className="kpi-top"><span className="kpi-label">الميزانية المعتمدة</span><Wallet size={17} color="#071D49" /></div>
                  <div className="kpi-value">{formatMoney(budget.approved_budget, budget.currency_code)}</div>
                  <div className="kpi-sub">الحالة: <StatusBadge status={budget.budget_status} /></div>
                </div>
                <div className="kpi-card" style={{ ['--accent' as any]: '#0755B8' }}>
                  <div className="kpi-label">المصروف الفعلي المنفذ</div>
                  <div className="kpi-value">{formatMoney(budget.actual_spent, budget.currency_code)}</div>
                  <div className="kpi-sub">نسبة الصرف الفعلي: {budget.actual_consumption_pct}%</div>
                </div>
                <div className="kpi-card" style={{ ['--accent' as any]: '#FF7900' }}>
                  <div className="kpi-label">الالتزامات + السلف المفتوحة</div>
                  <div className="kpi-value">
                    {formatMoney(Number(budget.committed_unpaid) + Number(budget.outstanding_advances), budget.currency_code)}
                  </div>
                  <div className="kpi-sub">مستحقات: {formatMoney(budget.committed_unpaid, budget.currency_code)} • عهد: {formatMoney(budget.outstanding_advances, budget.currency_code)}</div>
                </div>
                <div className="kpi-card" style={{ ['--accent' as any]: '#15803D' }}>
                  <div className="kpi-label">المتاح للالتزامات الجديدة</div>
                  <div className="kpi-value">{formatMoney(budget.remaining_available_for_commitment, budget.currency_code)}</div>
                  <div className="kpi-sub">المتبقي النقدي: {formatMoney(budget.remaining_cash_budget, budget.currency_code)}</div>
                </div>
              </div>

              <div className="panel">
                <div className="panel-head">
                  <h3 className="panel-title">تفصيل بنود الميزانية — {budget.program_name}</h3>
                </div>
                <div className="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>البند</th>
                        <th>المعتمد</th>
                        <th>المصروف الفعلي</th>
                        <th>التزامات غير مدفوعة</th>
                        <th>سلف محجوزة</th>
                        <th>المتبقي النقدي</th>
                        <th>المتاح للالتزام</th>
                        <th>الاستهلاك</th>
                        <th>تعديل</th>
                      </tr>
                    </thead>
                    <tbody>
                      {(budget.items || []).map((it: any) => {
                        const pct = Number(it.total_utilization_pct || 0);
                        const barColor = pct >= 100 ? '#DC2626' : pct >= 80 ? '#FF7900' : '#0755B8';
                        return (
                          <tr key={it.budget_item_id}>
                            <td>
                              <strong>{it.name_ar}</strong>
                              {it.is_wages && <span className="badge badge-info" style={{ marginInlineStart: 6 }}>أجور الفريق</span>}
                            </td>
                            <td>{formatMoney(it.approved_amount, budget.currency_code)}</td>
                            <td style={{ color: '#0755B8', fontWeight: 700 }}>{formatMoney(it.actual_spent, budget.currency_code)}</td>
                            <td style={{ color: '#C2410C' }}>{formatMoney(it.committed_unpaid, budget.currency_code)}</td>
                            <td>{formatMoney(it.outstanding_advances, budget.currency_code)}</td>
                            <td>{formatMoney(it.remaining_cash_budget, budget.currency_code)}</td>
                            <td style={{ fontWeight: 700, color: Number(it.remaining_available_for_commitment) < 0 ? '#DC2626' : '#15803D' }}>
                              {formatMoney(it.remaining_available_for_commitment, budget.currency_code)}
                            </td>
                            <td style={{ minWidth: 130 }}>
                              <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                                <div style={{ flex: 1, height: 8, background: '#E2E8F0', borderRadius: 99, overflow: 'hidden' }}>
                                  <div style={{ width: `${Math.min(100, Math.max(0, pct))}%`, height: '100%', background: barColor }} />
                                </div>
                                <span style={{ fontSize: 11.5, fontWeight: 700, color: barColor }}>{pct.toFixed(1)}%</span>
                              </div>
                            </td>
                            <td>
                              {can('budgets.edit') && (
                                <button
                                  className="btn btn-secondary btn-sm"
                                  onClick={() => {
                                    setEditItem(it);
                                    setEditForm({ approved_amount: it.approved_amount, custom_name_ar: it.name_ar, reason: '' });
                                  }}
                                >
                                  <Edit3 size={13} /> تعديل
                                </button>
                              )}
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              </div>

              <div className="panel">
                <div className="panel-head">
                  <h3 className="panel-title"><History size={16} style={{ verticalAlign: 'middle' }} /> سجل تعديلات ومناقلات الميزانية ({(budget.revisions || []).length})</h3>
                </div>
                <div className="table-wrap">
                  <table>
                    <thead><tr><th>التاريخ</th><th>البند</th><th>المبلغ السابق</th><th>المبلغ الجديد</th><th>سبب التعديل</th></tr></thead>
                    <tbody>
                      {(budget.revisions || []).map((r: any) => (
                        <tr key={r.id}>
                          <td>{r.created_at.slice(0, 16).replace('T', ' ')}</td>
                          <td>{r.new_name || r.old_name || `#${r.budget_item_id}`}</td>
                          <td>{formatMoney(r.old_amount, budget.currency_code)}</td>
                          <td><strong>{formatMoney(r.new_amount, budget.currency_code)}</strong></td>
                          <td>{r.reason}</td>
                        </tr>
                      ))}
                      {!(budget.revisions || []).length && <tr><td colSpan={5} className="empty-state">لا توجد تعديلات مسجلة بعد.</td></tr>}
                    </tbody>
                  </table>
                </div>
              </div>
            </>
          ) : (
            <div className="empty-state">اختر برنامجاً لعرض ميزانيته.</div>
          )}
        </>
      )}

      {tab === 'categories' && (
        <div className="panel">
          {can('categories.manage') && (
            <form
              className="form-grid"
              style={{ marginBottom: 16, alignItems: 'end' }}
              onSubmit={async (e) => {
                e.preventDefault();
                try {
                  await apiRequest('/budgets/categories', { method: 'POST', body: catForm });
                  setCatForm({ code: '', name_ar: '', name_en: '', is_wages: false });
                  loadBase();
                } catch (ex: any) {
                  alert(ex.message);
                }
              }}
            >
              <div className="field"><label>الرمز البرمجي *</label><input required placeholder="studio_rent" value={catForm.code} onChange={(e) => setCatForm({ ...catForm, code: e.target.value })} /></div>
              <div className="field"><label>اسم البند بالعربية *</label><input required placeholder="إيجار الاستوديوهات" value={catForm.name_ar} onChange={(e) => setCatForm({ ...catForm, name_ar: e.target.value })} /></div>
              <div className="field"><label>الاسم بالإنجليزية *</label><input required placeholder="Studio Rent" value={catForm.name_en} onChange={(e) => setCatForm({ ...catForm, name_en: e.target.value })} /></div>
              <div className="field"><button className="btn" type="submit"><Plus size={15} /> إضافة بند جديد</button></div>
            </form>
          )}
          <div className="grid-3">
            {categories.map((c) => (
              <div key={c.id} className="panel" style={{ marginBottom: 0 }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <strong>{c.name_ar}</strong>
                  {c.is_wages ? <span className="badge badge-info">مرتبط بالأجور</span> : c.is_default ? <span className="badge badge-muted">افتراضي</span> : <span className="badge badge-success">مخصص</span>}
                </div>
                <div style={{ fontSize: 12, color: '#64748B', marginTop: 4 }}>{c.name_en} ({c.code})</div>
              </div>
            ))}
          </div>
        </div>
      )}

      {editItem && (
        <Modal title={`تعديل بند الميزانية: ${editItem.name_ar}`} onClose={() => setEditItem(null)}>
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              try {
                await apiRequest(`/budgets/items/${editItem.budget_item_id}`, { method: 'PATCH', body: editForm });
                setEditItem(null);
                loadBudget(selectedPid);
              } catch (ex: any) {
                alert(ex.message);
              }
            }}
          >
            <div className="alert-banner alert-info">المصروف الفعلي على هذا البند: <strong>{formatMoney(editItem.actual_spent, budget.currency_code)}</strong> (لا يمكن التخفيض أدنى منه).</div>
            <div className="form-grid">
              <div className="field"><label>المسمى</label><input value={editForm.custom_name_ar} onChange={(e) => setEditForm({ ...editForm, custom_name_ar: e.target.value })} /></div>
              <div className="field"><label>المبلغ المعتمد الجديد *</label><input type="number" step="0.01" min="0" required value={editForm.approved_amount} onChange={(e) => setEditForm({ ...editForm, approved_amount: e.target.value })} /></div>
            </div>
            <div className="field"><label>سبب التعديل الموثّق *</label><textarea required rows={2} value={editForm.reason} onChange={(e) => setEditForm({ ...editForm, reason: e.target.value })} /></div>
            <button className="btn" type="submit">حفظ التعديل</button>
          </form>
        </Modal>
      )}

      {showAddItem && (
        <Modal title="إضافة بند ميزانية مخصص للبرنامج" onClose={() => setShowAddItem(false)}>
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              try {
                await apiRequest(`/budgets/program/${selectedPid}/items`, {
                  method: 'POST',
                  body: {
                    category_id: Number(addItemForm.category_id),
                    custom_name_ar: addItemForm.custom_name_ar || null,
                    approved_amount: addItemForm.approved_amount,
                    reason: addItemForm.reason,
                  },
                });
                setShowAddItem(false);
                setAddItemForm({ category_id: '', custom_name_ar: '', approved_amount: '', reason: '' });
                loadBudget(selectedPid);
              } catch (ex: any) {
                alert(ex.message);
              }
            }}
          >
            <div className="form-grid">
              <div className="field">
                <label>اختر البند *</label>
                <select required value={addItemForm.category_id} onChange={(e) => setAddItemForm({ ...addItemForm, category_id: e.target.value })}>
                  <option value="">اختر...</option>
                  {availableCatsForAdd.map((c) => <option key={c.id} value={c.id}>{c.name_ar}</option>)}
                </select>
              </div>
              <div className="field"><label>المبلغ المعتمد *</label><input type="number" step="0.01" min="0" required value={addItemForm.approved_amount} onChange={(e) => setAddItemForm({ ...addItemForm, approved_amount: e.target.value })} /></div>
            </div>
            <div className="field"><label>السبب *</label><input required value={addItemForm.reason} onChange={(e) => setAddItemForm({ ...addItemForm, reason: e.target.value })} /></div>
            <button className="btn" type="submit">إضافة البند</button>
          </form>
        </Modal>
      )}

      {showTransfer && budget && (
        <Modal title={`مناقلة ميزانية داخل برنامج: ${budget.program_name}`} onClose={() => setShowTransfer(false)}>
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              try {
                await apiRequest(`/budgets/program/${selectedPid}/transfer`, {
                  method: 'POST',
                  body: {
                    from_item_id: Number(transferForm.from_item_id),
                    to_item_id: Number(transferForm.to_item_id),
                    amount: transferForm.amount,
                    reason: transferForm.reason,
                  },
                });
                setShowTransfer(false);
                setTransferForm({ from_item_id: '', to_item_id: '', amount: '', reason: '' });
                loadBudget(selectedPid);
              } catch (ex: any) {
                alert(ex.message);
              }
            }}
          >
            <div className="form-grid">
              <div className="field">
                <label>من البند (المصدر) *</label>
                <select required value={transferForm.from_item_id} onChange={(e) => setTransferForm({ ...transferForm, from_item_id: e.target.value })}>
                  <option value="">اختر...</option>
                  {(budget.items || []).map((it: any) => (
                    <option key={it.budget_item_id} value={it.budget_item_id}>
                      {it.name_ar} (متاح: {formatMoney(it.remaining_available_for_commitment, budget.currency_code)})
                    </option>
                  ))}
                </select>
              </div>
              <div className="field">
                <label>إلى البند (المستفيد) *</label>
                <select required value={transferForm.to_item_id} onChange={(e) => setTransferForm({ ...transferForm, to_item_id: e.target.value })}>
                  <option value="">اختر...</option>
                  {(budget.items || []).map((it: any) => (
                    <option key={it.budget_item_id} value={it.budget_item_id}>{it.name_ar}</option>
                  ))}
                </select>
              </div>
              <div className="field"><label>المبلغ المحوّل ({budget.currency_code}) *</label><input type="number" step="0.01" min="0.01" required value={transferForm.amount} onChange={(e) => setTransferForm({ ...transferForm, amount: e.target.value })} /></div>
            </div>
            <div className="field"><label>مبرر المناقلة *</label><textarea required rows={2} value={transferForm.reason} onChange={(e) => setTransferForm({ ...transferForm, reason: e.target.value })} /></div>
            <button className="btn" type="submit">تنفيذ المناقلة وتوثيقها</button>
          </form>
        </Modal>
      )}
    </div>
  );
}
