import React, { useEffect, useState } from 'react';
import {
  ArrowLeftRight,
  Building2,
  CheckCircle2,
  Eye,
  FileDown,
  Landmark,
  Lock,
  Plus,
  ShieldCheck,
  TrendingUp,
  Unlock,
} from 'lucide-react';
import { apiRequest, buildDownloadUrl } from '../api/client';
import { Modal, StatusBadge, formatMoney } from '../components/ui';

const VENDOR_CATEGORIES: Record<string, string> = {
  cameras: 'كاميرات وتصوير',
  lighting: 'إضاءة وصوت',
  studio: 'استوديوهات ومواقع',
  catering: 'تموين وإعاشة',
  transport: 'مواصلات ونقل',
  post_production: 'مونتاج وما بعد الإنتاج',
  general: 'مورد عام',
};

const REVENUE_TYPES: Record<string, string> = {
  broadcast_sale: 'عقد بيع بث لقناة',
  sponsorship: 'رعاية تجارية',
  grant: 'دعم / منحة إنتاجية',
  licensing: 'حقوق توزيع وترخيص',
  other: 'إيرادات أخرى',
};

export function TreasuryPage({ can }: { can: (perm: string) => boolean }) {
  const [data, setData] = useState<any>({ accounts: [], summary: {} });
  const [ledger, setLedger] = useState<any>(null);
  const [showAddAcc, setShowAddAcc] = useState(false);
  const [showMove, setShowMove] = useState(false);
  const [showTransfer, setShowTransfer] = useState(false);

  const [accForm, setAccForm] = useState({
    code: '',
    name_ar: '',
    account_type: 'cashbox',
    currency_code: 'SAR',
    bank_name: '',
    iban: '',
    opening_balance: '0',
    notes: '',
  });
  const [moveForm, setMoveForm] = useState({
    account_id: '',
    direction: 'inflow',
    amount: '',
    tx_date: new Date().toISOString().slice(0, 10),
    description: '',
  });
  const [xferForm, setXferForm] = useState({
    from_account_id: '',
    to_account_id: '',
    amount: '',
    description: 'تغذية خزينة الإنتاج',
  });

  const load = async () => {
    const res = await apiRequest('/treasury/accounts');
    setData(res);
    if (res.accounts?.length && !moveForm.account_id) {
      setMoveForm((f) => ({ ...f, account_id: String(res.accounts[0].id) }));
      setXferForm((f) => ({
        ...f,
        from_account_id: String(res.accounts[0].id),
        to_account_id: String(res.accounts[1]?.id || res.accounts[0].id),
      }));
    }
  };

  useEffect(() => {
    load();
  }, []);

  const cur = data.summary?.base_currency || 'SAR';

  return (
    <div>
      <div className="page-head">
        <div>
          <h2 className="page-title">الخزينة والحسابات البنكية</h2>
          <p className="page-sub">
            متابعة حية لأرصدة الصناديق النقدية والبنوك المرتبطة تلقائياً بسندات الصرف، إرجاع السلف، وتحصيل إيرادات البرامج
          </p>
        </div>
        {can('treasury.manage') && (
          <div className="actions-row">
            <button className="btn btn-secondary" onClick={() => setShowMove(true)}>
              <Plus size={15} /> إيداع / سحب يدوي
            </button>
            <button className="btn btn-gold" onClick={() => setShowTransfer(true)}>
              <ArrowLeftRight size={15} /> تحويل بين الحسابات
            </button>
            <button className="btn" onClick={() => setShowAddAcc(true)}>
              <Landmark size={15} /> حساب / صندوق جديد
            </button>
          </div>
        )}
      </div>

      <div className="kpi-grid">
        <div className="kpi-card">
          <div className="kpi-label">إجمالي الصناديق النقدية</div>
          <div className="kpi-val">{formatMoney(data.summary?.total_cashboxes || 0, cur)}</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">إجمالي الحسابات البنكية</div>
          <div className="kpi-val" style={{ color: '#0755B8' }}>
            {formatMoney(data.summary?.total_banks || 0, cur)}
          </div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">إجمالي السيولة المتاحة</div>
          <div className="kpi-val" style={{ color: '#15803D' }}>
            {formatMoney(data.summary?.total_liquidity || 0, cur)}
          </div>
        </div>
      </div>

      <div className="panel">
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>الرمز</th>
                <th>اسم الصندوق / البنك</th>
                <th>النوع</th>
                <th>الرصيد الافتتاحي</th>
                <th>إجمالي الوارد (+)</th>
                <th>إجمالي المنصرف (-)</th>
                <th>الرصيد الحالي</th>
                <th>كشف الحركة</th>
              </tr>
            </thead>
            <tbody>
              {(data.accounts || []).map((a: any) => (
                <tr key={a.id}>
                  <td><strong>{a.code}</strong></td>
                  <td>
                    <div><strong>{a.name_ar}</strong></div>
                    {a.bank_name && <div style={{ fontSize: 11, color: '#64748B' }}>{a.bank_name} {a.iban ? `• ${a.iban}` : ''}</div>}
                  </td>
                  <td>{a.account_type === 'cashbox' ? 'صندوق نقدي' : 'حساب بنكي'}</td>
                  <td>{formatMoney(a.opening_balance, a.currency_code)}</td>
                  <td style={{ color: '#15803D' }}>{formatMoney(a.total_inflow, a.currency_code)}</td>
                  <td style={{ color: '#DC2626' }}>{formatMoney(a.total_outflow, a.currency_code)}</td>
                  <td><strong>{formatMoney(a.current_balance, a.currency_code)}</strong></td>
                  <td>
                    <button
                      className="btn btn-secondary btn-sm"
                      onClick={async () => setLedger(await apiRequest(`/treasury/accounts/${a.id}/ledger`))}
                    >
                      <Eye size={13} /> كشف الحركة
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {ledger && (
        <Modal title={`كشف حركة الحساب: ${ledger.account.name_ar}`} onClose={() => setLedger(null)}>
          <div style={{ marginBottom: 12, padding: 10, background: '#F8FAFC', borderRadius: 8 }}>
            الرصيد الحالي: <strong>{formatMoney(ledger.account.current_balance, ledger.account.currency_code)}</strong>
          </div>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>التاريخ</th>
                  <th>الاتجاه</th>
                  <th>المبلغ</th>
                  <th>المصدر</th>
                  <th>البيان</th>
                </tr>
              </thead>
              <tbody>
                {ledger.transactions.map((t: any) => (
                  <tr key={t.id}>
                    <td>{t.tx_date}</td>
                    <td>
                      <span className={`badge ${t.direction === 'inflow' ? 'badge-success' : 'badge-danger'}`}>
                        {t.direction === 'inflow' ? 'وارد (+)' : 'منصرف (-)'}
                      </span>
                    </td>
                    <td><strong>{formatMoney(t.amount, t.currency_code)}</strong></td>
                    <td>{t.source_type}</td>
                    <td>{t.description}</td>
                  </tr>
                ))}
                {!ledger.transactions.length && (
                  <tr><td colSpan={5} className="empty-state">لا توجد حركات مسجلة بعد.</td></tr>
                )}
              </tbody>
            </table>
          </div>
        </Modal>
      )}

      {showAddAcc && (
        <Modal title="إنشاء صندوق نقدي أو حساب بنكي جديد" onClose={() => setShowAddAcc(false)}>
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              await apiRequest('/treasury/accounts', { method: 'POST', body: accForm });
              setShowAddAcc(false);
              setAccForm({ code: '', name_ar: '', account_type: 'cashbox', currency_code: 'SAR', bank_name: '', iban: '', opening_balance: '0', notes: '' });
              load();
            }}
          >
            <div className="form-grid">
              <div className="field"><label>رمز الحساب *</label><input required placeholder="CASH-02" value={accForm.code} onChange={(e) => setAccForm({ ...accForm, code: e.target.value })} /></div>
              <div className="field"><label>اسم الحساب *</label><input required value={accForm.name_ar} onChange={(e) => setAccForm({ ...accForm, name_ar: e.target.value })} /></div>
              <div className="field">
                <label>النوع</label>
                <select value={accForm.account_type} onChange={(e) => setAccForm({ ...accForm, account_type: e.target.value })}>
                  <option value="cashbox">صندوق نقدي</option>
                  <option value="bank">حساب بنكي</option>
                </select>
              </div>
              <div className="field"><label>الرصيد الافتتاحي</label><input type="number" step="0.01" value={accForm.opening_balance} onChange={(e) => setAccForm({ ...accForm, opening_balance: e.target.value })} /></div>
              <div className="field"><label>اسم البنك (اختياري)</label><input value={accForm.bank_name} onChange={(e) => setAccForm({ ...accForm, bank_name: e.target.value })} /></div>
              <div className="field"><label>رقم الآيبان IBAN</label><input value={accForm.iban} onChange={(e) => setAccForm({ ...accForm, iban: e.target.value })} /></div>
            </div>
            <button className="btn" type="submit">حفظ الحساب</button>
          </form>
        </Modal>
      )}

      {showMove && (
        <Modal title="تسجيل حركة إيداع أو سحب يدوي" onClose={() => setShowMove(false)}>
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              await apiRequest('/treasury/movements', {
                method: 'POST',
                body: { ...moveForm, account_id: Number(moveForm.account_id) },
              });
              setShowMove(false);
              setMoveForm((f) => ({ ...f, amount: '', description: '' }));
              load();
            }}
          >
            <div className="form-grid">
              <div className="field">
                <label>الحساب *</label>
                <select value={moveForm.account_id} onChange={(e) => setMoveForm({ ...moveForm, account_id: e.target.value })}>
                  {(data.accounts || []).map((a: any) => <option key={a.id} value={a.id}>{a.name_ar}</option>)}
                </select>
              </div>
              <div className="field">
                <label>النوع</label>
                <select value={moveForm.direction} onChange={(e) => setMoveForm({ ...moveForm, direction: e.target.value })}>
                  <option value="inflow">إيداع / تمويل (+)</option>
                  <option value="outflow">سحب نقدي (-)</option>
                </select>
              </div>
              <div className="field"><label>المبلغ *</label><input type="number" step="0.01" min="0.01" required value={moveForm.amount} onChange={(e) => setMoveForm({ ...moveForm, amount: e.target.value })} /></div>
              <div className="field"><label>التاريخ</label><input type="date" value={moveForm.tx_date} onChange={(e) => setMoveForm({ ...moveForm, tx_date: e.target.value })} /></div>
            </div>
            <div className="field"><label>البيان *</label><input required value={moveForm.description} onChange={(e) => setMoveForm({ ...moveForm, description: e.target.value })} /></div>
            <button className="btn" type="submit">تنفيذ الحركة</button>
          </form>
        </Modal>
      )}

      {showTransfer && (
        <Modal title="تحويل مالي بين الصناديق والحسابات البنكية" onClose={() => setShowTransfer(false)}>
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              try {
                await apiRequest('/treasury/transfer', {
                  method: 'POST',
                  body: {
                    from_account_id: Number(xferForm.from_account_id),
                    to_account_id: Number(xferForm.to_account_id),
                    amount: xferForm.amount,
                    description: xferForm.description,
                  },
                });
                setShowTransfer(false);
                load();
              } catch (ex: any) {
                alert(ex.message);
              }
            }}
          >
            <div className="form-grid">
              <div className="field">
                <label>من حساب *</label>
                <select value={xferForm.from_account_id} onChange={(e) => setXferForm({ ...xferForm, from_account_id: e.target.value })}>
                  {(data.accounts || []).map((a: any) => <option key={a.id} value={a.id}>{a.name_ar} ({a.current_balance})</option>)}
                </select>
              </div>
              <div className="field">
                <label>إلى حساب *</label>
                <select value={xferForm.to_account_id} onChange={(e) => setXferForm({ ...xferForm, to_account_id: e.target.value })}>
                  {(data.accounts || []).map((a: any) => <option key={a.id} value={a.id}>{a.name_ar}</option>)}
                </select>
              </div>
              <div className="field"><label>المبلغ *</label><input type="number" step="0.01" min="0.01" required value={xferForm.amount} onChange={(e) => setXferForm({ ...xferForm, amount: e.target.value })} /></div>
              <div className="field"><label>البيان</label><input value={xferForm.description} onChange={(e) => setXferForm({ ...xferForm, description: e.target.value })} /></div>
            </div>
            <button className="btn btn-gold" type="submit">تنفيذ التحويل</button>
          </form>
        </Modal>
      )}
    </div>
  );
}

export function VendorsPage({ can }: { can: (perm: string) => boolean }) {
  const [vendors, setVendors] = useState<any[]>([]);
  const [search, setSearch] = useState('');
  const [category, setCategory] = useState('');
  const [showAdd, setShowAdd] = useState(false);
  const [stmt, setStmt] = useState<any>(null);
  const [form, setForm] = useState({ name: '', category: 'cameras', phone: '', email: '', tax_number: '', bank_account_info: '', notes: '' });

  const load = async () => {
    const qs = new URLSearchParams();
    if (search.trim()) qs.set('search', search.trim());
    if (category) qs.set('category', category);
    setVendors(await apiRequest(`/vendors${qs.toString() ? `?${qs}` : ''}`));
  };

  useEffect(() => {
    load();
  }, [category]);

  return (
    <div>
      <div className="page-head">
        <div>
          <h2 className="page-title">دليل الموردين وشركات التأجير</h2>
          <p className="page-sub">إدارة شركات الكاميرات والإضاءة والاستوديوهات والتموين مع كشف حساب رسمي PDF لكل مورد عبر كافة البرامج</p>
        </div>
        <div className="actions-row">
          <select value={category} onChange={(e) => setCategory(e.target.value)} style={{ padding: 8, borderRadius: 8, border: '1px solid #CBD5E1', fontFamily: 'inherit' }}>
            <option value="">جميع التصنيفات</option>
            {Object.entries(VENDOR_CATEGORIES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </select>
          <input placeholder="بحث باسم أو رمز المورد..." value={search} onChange={(e) => setSearch(e.target.value)} onKeyDown={(e) => e.key === 'Enter' && load()} style={{ padding: 8, borderRadius: 8, border: '1px solid #CBD5E1', fontFamily: 'inherit' }} />
          <button className="btn btn-secondary btn-sm" onClick={load}>بحث</button>
          {can('vendors.manage') && (
            <button className="btn" onClick={() => setShowAdd(true)}>
              <Building2 size={15} /> إضافة مورد
            </button>
          )}
        </div>
      </div>

      <div className="panel">
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>الرمز</th>
                <th>اسم المورد / الشركة</th>
                <th>التصنيف</th>
                <th>الهاتف</th>
                <th>الرقم الضريبي</th>
                <th>عدد العمليات</th>
                <th>إجمالي المدفوع</th>
                <th>كشف الحساب</th>
              </tr>
            </thead>
            <tbody>
              {vendors.map((v) => (
                <tr key={v.id}>
                  <td><strong>{v.code}</strong></td>
                  <td><strong>{v.name}</strong></td>
                  <td>{VENDOR_CATEGORIES[v.category] || v.category}</td>
                  <td>{v.phone || '—'}</td>
                  <td>{v.tax_number || '—'}</td>
                  <td>{v.transactions_count}</td>
                  <td><strong>{formatMoney(v.total_paid_base)}</strong></td>
                  <td className="actions-row">
                    <button className="btn btn-secondary btn-sm" onClick={async () => setStmt(await apiRequest(`/vendors/${v.id}/statement`))}>
                      <Eye size={13} /> كشف تفصيلي
                    </button>
                    <a className="btn btn-navy btn-sm" href={buildDownloadUrl(`/vendors/${v.id}/statement/pdf`)} target="_blank" rel="noreferrer">
                      <FileDown size={13} /> PDF
                    </a>
                  </td>
                </tr>
              ))}
              {!vendors.length && <tr><td colSpan={8} className="empty-state">لا يوجد موردون مسجلون بعد.</td></tr>}
            </tbody>
          </table>
        </div>
      </div>

      {stmt && (
        <Modal title={`كشف حساب المورد: ${stmt.vendor.name} (${stmt.vendor.code})`} onClose={() => setStmt(null)}>
          <div style={{ marginBottom: 12, padding: 10, background: '#F8FAFC', borderRadius: 8 }}>
            إجمالي المدفوع: <strong>{formatMoney(stmt.vendor.total_paid_base, stmt.base_currency)}</strong> ({stmt.vendor.transactions_count} عملية)
          </div>
          <div className="table-wrap">
            <table>
              <thead><tr><th>التاريخ</th><th>البرنامج</th><th>رقم السند</th><th>المبلغ</th><th>البيان</th></tr></thead>
              <tbody>
                {stmt.transactions.map((t: any) => (
                  <tr key={t.id}>
                    <td>{t.expense_date}</td>
                    <td>{t.program_name}</td>
                    <td>{t.voucher_number || '—'}</td>
                    <td><strong>{formatMoney(t.amount, t.currency_code)}</strong></td>
                    <td>{t.description}</td>
                  </tr>
                ))}
                {!stmt.transactions.length && <tr><td colSpan={5} className="empty-state">لا توجد مصروفات مصروفة لهذا المورد بعد.</td></tr>}
              </tbody>
            </table>
          </div>
        </Modal>
      )}

      {showAdd && (
        <Modal title="إضافة مورد أو شركة تأجير جديدة" onClose={() => setShowAdd(false)}>
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              await apiRequest('/vendors', { method: 'POST', body: form });
              setShowAdd(false);
              setForm({ name: '', category: 'cameras', phone: '', email: '', tax_number: '', bank_account_info: '', notes: '' });
              load();
            }}
          >
            <div className="form-grid">
              <div className="field"><label>اسم المورد / الشركة *</label><input required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} /></div>
              <div className="field">
                <label>التصنيف</label>
                <select value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })}>
                  {Object.entries(VENDOR_CATEGORIES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
                </select>
              </div>
              <div className="field"><label>الهاتف</label><input value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} /></div>
              <div className="field"><label>الرقم الضريبي</label><input value={form.tax_number} onChange={(e) => setForm({ ...form, tax_number: e.target.value })} /></div>
              <div className="field"><label>البريد الإلكتروني</label><input type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} /></div>
              <div className="field"><label>بيانات الحساب البنكي</label><input value={form.bank_account_info} onChange={(e) => setForm({ ...form, bank_account_info: e.target.value })} /></div>
            </div>
            <button className="btn" type="submit">حفظ المورد</button>
          </form>
        </Modal>
      )}
    </div>
  );
}

export function RevenuesPnlPage({ can }: { can: (perm: string) => boolean }) {
  const [pnl, setPnl] = useState<any>({ programs: [], totals: {} });
  const [revs, setRevs] = useState<any[]>([]);
  const [programs, setPrograms] = useState<any[]>([]);
  const [accounts, setAccounts] = useState<any[]>([]);
  const [showAdd, setShowAdd] = useState(false);
  const [form, setForm] = useState({
    program_id: '',
    revenue_type: 'broadcast_sale',
    client_name: '',
    contract_ref: '',
    amount: '',
    currency_code: 'SAR',
    expected_date: new Date().toISOString().slice(0, 10),
    notes: '',
  });

  const load = async () => {
    const [pData, rData, progs] = await Promise.all([
      apiRequest('/revenues/pnl'),
      apiRequest('/revenues'),
      apiRequest('/programs'),
    ]);
    setPnl(pData);
    setRevs(rData);
    setPrograms(progs);
    if (progs.length && !form.program_id) {
      setForm((f) => ({ ...f, program_id: String(progs[0].id), currency_code: progs[0].currency_code || 'SAR' }));
    }
    try {
      const tr = await apiRequest('/treasury/accounts');
      setAccounts(tr.accounts || []);
    } catch {}
  };

  useEffect(() => {
    load();
  }, []);

  const cur = pnl.totals?.base_currency || 'SAR';

  return (
    <div>
      <div className="page-head">
        <div>
          <h2 className="page-title">الإيرادات وربحية البرامج (P&L)</h2>
          <p className="page-sub">عقود البيع للقنوات والرعايات التجارية مع تحليل صافي الربح والخسارة الفعلي والمتوقع لكل برنامج</p>
        </div>
        {can('revenues.manage') && (
          <button className="btn" onClick={() => setShowAdd(true)}>
            <TrendingUp size={15} /> تسجيل إيراد / رعاية
          </button>
        )}
      </div>

      <div className="kpi-grid">
        <div className="kpi-card">
          <div className="kpi-label">إجمالي الإيرادات التعاقدية</div>
          <div className="kpi-val">{formatMoney(pnl.totals?.total_contracted_revenue || 0, cur)}</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">الإيرادات المحصّلة فعلياً</div>
          <div className="kpi-val" style={{ color: '#0755B8' }}>{formatMoney(pnl.totals?.total_received_revenue || 0, cur)}</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">صافي الربح المحقق (النقدي)</div>
          <div className="kpi-val" style={{ color: Number(pnl.totals?.total_realized_profit || 0) >= 0 ? '#15803D' : '#DC2626' }}>
            {formatMoney(pnl.totals?.total_realized_profit || 0, cur)}
          </div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">صافي الربح المتوقع (شامل الالتزامات)</div>
          <div className="kpi-val" style={{ color: Number(pnl.totals?.total_projected_profit || 0) >= 0 ? '#15803D' : '#DC2626' }}>
            {formatMoney(pnl.totals?.total_projected_profit || 0, cur)}
          </div>
        </div>
      </div>

      <div className="panel">
        <div className="panel-title">تقرير ربحية كل برنامج (Program Profit & Loss)</div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>البرنامج</th>
                <th>الإيراد التعاقدي</th>
                <th>المحصّل</th>
                <th>المصروف الفعلي</th>
                <th>التكلفة المتوقعة</th>
                <th>الربح المحقق</th>
                <th>الربح المتوقع</th>
                <th>هامش الربح</th>
              </tr>
            </thead>
            <tbody>
              {(pnl.programs || []).map((p: any) => (
                <tr key={p.program_id}>
                  <td><strong>{p.program_name}</strong></td>
                  <td>{formatMoney(p.contracted_revenue_base, cur)}</td>
                  <td>{formatMoney(p.received_revenue_base, cur)}</td>
                  <td>{formatMoney(p.actual_spent_base, cur)}</td>
                  <td>{formatMoney(p.total_projected_cost_base, cur)}</td>
                  <td style={{ color: Number(p.realized_net_profit_base) >= 0 ? '#15803D' : '#DC2626', fontWeight: 700 }}>
                    {formatMoney(p.realized_net_profit_base, cur)}
                  </td>
                  <td style={{ color: Number(p.projected_net_profit_base) >= 0 ? '#15803D' : '#DC2626', fontWeight: 700 }}>
                    {formatMoney(p.projected_net_profit_base, cur)}
                  </td>
                  <td><strong>{p.profit_margin_pct}%</strong></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="panel">
        <div className="panel-title">سجل عقود الإيرادات والرعايات ({revs.length})</div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>البرنامج</th>
                <th>النوع</th>
                <th>العميل / القناة / الراعي</th>
                <th>رقم العقد</th>
                <th>المبلغ</th>
                <th>التاريخ المتوقع</th>
                <th>الحالة</th>
                <th>إجراء</th>
              </tr>
            </thead>
            <tbody>
              {revs.map((r) => (
                <tr key={r.id}>
                  <td><strong>{r.program_name}</strong></td>
                  <td>{REVENUE_TYPES[r.revenue_type] || r.revenue_type}</td>
                  <td>{r.client_name}</td>
                  <td>{r.contract_ref || '—'}</td>
                  <td><strong>{formatMoney(r.amount, r.currency_code)}</strong></td>
                  <td>{r.expected_date}</td>
                  <td><StatusBadge status={r.status === 'received' ? 'paid' : r.status === 'expected' ? 'pending_approval' : 'cancelled'} /></td>
                  <td>
                    {r.status === 'expected' && can('revenues.manage') && (
                      <button
                        className="btn btn-gold btn-sm"
                        onClick={async () => {
                          const defaultBank = accounts.find((a) => a.account_type === 'bank') || accounts[0];
                          await apiRequest(`/revenues/${r.id}/collect`, {
                            method: 'POST',
                            body: {
                              received_date: new Date().toISOString().slice(0, 10),
                              treasury_account_id: defaultBank?.id || null,
                            },
                          });
                          load();
                        }}
                      >
                        <CheckCircle2 size={13} /> تحصيل وإيداع بالخزينة
                      </button>
                    )}
                  </td>
                </tr>
              ))}
              {!revs.length && <tr><td colSpan={8} className="empty-state">لا توجد إيرادات أو رعايات مسجلة بعد.</td></tr>}
            </tbody>
          </table>
        </div>
      </div>

      {showAdd && (
        <Modal title="تسجيل عقد إيراد أو رعاية لبرنامج" onClose={() => setShowAdd(false)}>
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              await apiRequest('/revenues', {
                method: 'POST',
                body: { ...form, program_id: Number(form.program_id) },
              });
              setShowAdd(false);
              setForm((f) => ({ ...f, client_name: '', contract_ref: '', amount: '', notes: '' }));
              load();
            }}
          >
            <div className="form-grid">
              <div className="field">
                <label>البرنامج *</label>
                <select value={form.program_id} onChange={(e) => setForm({ ...form, program_id: e.target.value })}>
                  {programs.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
                </select>
              </div>
              <div className="field">
                <label>نوع الإيراد</label>
                <select value={form.revenue_type} onChange={(e) => setForm({ ...form, revenue_type: e.target.value })}>
                  {Object.entries(REVENUE_TYPES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
                </select>
              </div>
              <div className="field"><label>الجهة / القناة / الراعي *</label><input required value={form.client_name} onChange={(e) => setForm({ ...form, client_name: e.target.value })} /></div>
              <div className="field"><label>رقم العقد</label><input value={form.contract_ref} onChange={(e) => setForm({ ...form, contract_ref: e.target.value })} /></div>
              <div className="field"><label>المبلغ *</label><input type="number" step="0.01" min="0.01" required value={form.amount} onChange={(e) => setForm({ ...form, amount: e.target.value })} /></div>
              <div className="field"><label>تاريخ الاستحقاق</label><input type="date" value={form.expected_date} onChange={(e) => setForm({ ...form, expected_date: e.target.value })} /></div>
            </div>
            <button className="btn" type="submit">حفظ الإيراد</button>
          </form>
        </Modal>
      )}
    </div>
  );
}

export function GovernanceSection({ can }: { can: (perm: string) => boolean }) {
  const [locks, setLocks] = useState<any[]>([]);
  const [rules, setRules] = useState<any[]>([]);
  const [lockForm, setLockForm] = useState({ period_name: '', start_date: '', end_date: '', reason: '' });
  const [ruleForm, setRuleForm] = useState({
    entity_type: 'expense',
    step_order: '2',
    min_amount_base: '25000',
    required_role_code: 'general_manager',
    description_ar: '',
  });

  const load = async () => {
    const [l, r] = await Promise.all([
      apiRequest('/governance/period-locks'),
      apiRequest('/governance/approval-rules'),
    ]);
    setLocks(l);
    setRules(r);
  };

  useEffect(() => {
    load();
  }, []);

  return (
    <>
      <div className="panel">
        <div className="panel-title">إقفال الفترات المالية (Fiscal Period Locking)</div>
        <p style={{ fontSize: 12, color: '#64748B', marginBottom: 10 }}>
          عند إقفال فترة مالية يمنع الخادم تلقائياً إدخال أو صرف أو عكس أي حركة مالية بتاريخ يقع داخل تلك الفترة.
        </p>
        {can('governance.manage') && (
          <form
            className="actions-row"
            style={{ marginBottom: 12 }}
            onSubmit={async (e) => {
              e.preventDefault();
              try {
                await apiRequest('/governance/period-locks', { method: 'POST', body: lockForm });
                setLockForm({ period_name: '', start_date: '', end_date: '', reason: '' });
                load();
              } catch (ex: any) {
                alert(ex.message);
              }
            }}
          >
            <input required placeholder="اسم الفترة (مثلاً: الربع الأول 2026)" value={lockForm.period_name} onChange={(e) => setLockForm({ ...lockForm, period_name: e.target.value })} style={{ padding: 8, borderRadius: 8, border: '1px solid #CBD5E1', fontFamily: 'inherit' }} />
            <input required type="date" value={lockForm.start_date} onChange={(e) => setLockForm({ ...lockForm, start_date: e.target.value })} style={{ padding: 8, borderRadius: 8, border: '1px solid #CBD5E1' }} />
            <input required type="date" value={lockForm.end_date} onChange={(e) => setLockForm({ ...lockForm, end_date: e.target.value })} style={{ padding: 8, borderRadius: 8, border: '1px solid #CBD5E1' }} />
            <button className="btn btn-sm" type="submit"><Lock size={13} /> إقفال الفترة</button>
          </form>
        )}
        <div className="table-wrap">
          <table>
            <thead><tr><th>الفترة</th><th>من</th><th>إلى</th><th>الحالة</th><th>إجراء</th></tr></thead>
            <tbody>
              {locks.map((l) => (
                <tr key={l.id}>
                  <td><strong>{l.period_name}</strong></td>
                  <td>{l.start_date}</td>
                  <td>{l.end_date}</td>
                  <td><span className={`badge ${l.is_locked ? 'badge-danger' : 'badge-success'}`}>{l.is_locked ? 'مقفلة' : 'مفتوحة'}</span></td>
                  <td>
                    {can('governance.manage') && (
                      <button
                        className="btn btn-secondary btn-sm"
                        onClick={async () => {
                          await apiRequest(`/governance/period-locks/${l.id}/toggle`, { method: 'POST' });
                          load();
                        }}
                      >
                        {l.is_locked ? <><Unlock size={13} /> فتح</> : <><Lock size={13} /> إقفال</>}
                      </button>
                    )}
                  </td>
                </tr>
              ))}
              {!locks.length && <tr><td colSpan={5} className="empty-state">لا توجد فترات مقفلة حالياً.</td></tr>}
            </tbody>
          </table>
        </div>
      </div>

      <div className="panel">
        <div className="panel-title">مصفوفة الاعتمادات متعددة المستويات حسب المبلغ (Tiered Approval Matrix)</div>
        {can('governance.manage') && (
          <form
            className="actions-row"
            style={{ marginBottom: 12 }}
            onSubmit={async (e) => {
              e.preventDefault();
              await apiRequest('/governance/approval-rules', {
                method: 'POST',
                body: { ...ruleForm, step_order: Number(ruleForm.step_order) },
              });
              setRuleForm({ entity_type: 'expense', step_order: '2', min_amount_base: '25000', required_role_code: 'general_manager', description_ar: '' });
              load();
            }}
          >
            <input type="number" min="1" max="5" placeholder="المستوى" value={ruleForm.step_order} onChange={(e) => setRuleForm({ ...ruleForm, step_order: e.target.value })} style={{ width: 80, padding: 8, borderRadius: 8, border: '1px solid #CBD5E1' }} />
            <input type="number" min="0" placeholder="الحد الأدنى للمبلغ" value={ruleForm.min_amount_base} onChange={(e) => setRuleForm({ ...ruleForm, min_amount_base: e.target.value })} style={{ width: 140, padding: 8, borderRadius: 8, border: '1px solid #CBD5E1' }} />
            <select value={ruleForm.required_role_code} onChange={(e) => setRuleForm({ ...ruleForm, required_role_code: e.target.value })} style={{ padding: 8, borderRadius: 8, border: '1px solid #CBD5E1', fontFamily: 'inherit' }}>
              <option value="financial_manager">المدير المالي</option>
              <option value="general_manager">المدير العام</option>
              <option value="system_admin">مدير النظام</option>
            </select>
            <input required placeholder="وصف قاعدة الاعتماد..." value={ruleForm.description_ar} onChange={(e) => setRuleForm({ ...ruleForm, description_ar: e.target.value })} style={{ flex: 1, minWidth: 200, padding: 8, borderRadius: 8, border: '1px solid #CBD5E1', fontFamily: 'inherit' }} />
            <button className="btn btn-sm" type="submit"><ShieldCheck size={13} /> إضافة قاعدة</button>
          </form>
        )}
        <div className="table-wrap">
          <table>
            <thead><tr><th>الكيان</th><th>المستوى</th><th>الحد الأدنى (عملة الأساس)</th><th>الدور المطلوب</th><th>الوصف</th></tr></thead>
            <tbody>
              {rules.map((r) => (
                <tr key={r.id}>
                  <td>{r.entity_type}</td>
                  <td><strong>المستوى {r.step_order}</strong></td>
                  <td>{formatMoney(r.min_amount_base)}</td>
                  <td><code>{r.required_role_code}</code></td>
                  <td>{r.description_ar}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </>
  );
}
