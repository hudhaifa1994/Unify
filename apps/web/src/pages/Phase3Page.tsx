import React, { useEffect, useState } from 'react';
import { CheckCircle2, Copy, FileDown, Film, KeyRound, Lock, Scale, ShieldCheck, ShieldOff } from 'lucide-react';
import { apiRequest, buildDownloadUrl } from '../api/client';
import { formatMoney } from '../components/ui';

const ACCOUNT_TYPE_AR: Record<string, string> = {
  asset: 'أصول',
  liability: 'التزامات',
  equity: 'حقوق ملكية',
  revenue: 'إيرادات',
  expense: 'مصروفات',
};

export function TrialBalancePage() {
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [activeTab, setActiveTab] = useState<'trial' | 'journal'>('trial');

  const load = async () => {
    setLoading(true);
    try {
      const res = await apiRequest('/gl/trial-balance');
      setData(res);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  if (loading || !data) {
    return <div className="empty-state">جارٍ احتساب دفتر الأستاذ العام وميزان المراجعة...</div>;
  }

  const accounts = data.trial_balance || [];
  const totals = data.totals || { total_debit: '0.00', total_credit: '0.00', total_net_debit: '0.00', total_net_credit: '0.00' };
  const filteredJournal = (data.journal_entries || []).filter((j: any) => {
    const q = search.trim().toLowerCase();
    if (!q) return true;
    return `${j.ref || ''} ${j.description || ''} ${j.date || ''} ${j.debit_account_name || ''} ${j.credit_account_name || ''}`
      .toLowerCase()
      .includes(q);
  });

  return (
    <div>
      <div className="page-head">
        <div>
          <h2 className="page-title">دفتر الأستاذ العام وميزان المراجعة (Double-Entry GL)</h2>
          <p className="page-sub">
            قيود يومية مزدوجة مشتقة آلياً من الدفتر المحاسبي المعتمد دون أي ازدواج احتساب — إجمالي المدين يساوي إجمالي الدائن بدقة تامة
          </p>
        </div>
        <div className="actions-row">
          <button className="btn btn-secondary" onClick={load}>
            <Scale size={15} /> تحديث الميزان
          </button>
          <a
            className="btn btn-gold"
            href={buildDownloadUrl('/gl/trial-balance/pdf')}
            target="_blank"
            rel="noreferrer"
          >
            <FileDown size={15} /> تصدير ميزان المراجعة PDF
          </a>
        </div>
      </div>

      <div className="kpi-grid">
        <div className="kpi-card" style={{ ['--accent' as any]: '#0755B8' }}>
          <div className="kpi-label">إجمالي حركة المدين (Total Debit)</div>
          <div className="kpi-value">{formatMoney(totals.total_debit, data.base_currency)}</div>
          <div className="kpi-sub">عدد القيود اليومية: {data.journal_entries_count || 0}</div>
        </div>
        <div className="kpi-card" style={{ ['--accent' as any]: '#071D49' }}>
          <div className="kpi-label">إجمالي حركة الدائن (Total Credit)</div>
          <div className="kpi-value">{formatMoney(totals.total_credit, data.base_currency)}</div>
          <div className="kpi-sub">صافي الأرصدة: {formatMoney(totals.total_net_debit, data.base_currency)}</div>
        </div>
        <div className="kpi-card" style={{ ['--accent' as any]: data.is_balanced ? '#15803D' : '#DC2626' }}>
          <div className="kpi-label">حالة التوازن المحاسبي</div>
          <div className="kpi-value" style={{ color: data.is_balanced ? '#15803D' : '#DC2626' }}>
            {data.is_balanced ? 'متوازن 100% ✓' : 'غير متوازن !'}
          </div>
          <div className="kpi-sub">
            الفرق: {formatMoney(Number(totals.total_debit) - Number(totals.total_credit), data.base_currency)}
          </div>
        </div>
      </div>

      <div className="tabs">
        <button className={`tab-btn ${activeTab === 'trial' ? 'active' : ''}`} onClick={() => setActiveTab('trial')}>
          ميزان المراجعة ({accounts.length})
        </button>
        <button className={`tab-btn ${activeTab === 'journal' ? 'active' : ''}`} onClick={() => setActiveTab('journal')}>
          دفتر القيود اليومية ({data.journal_entries_count || 0})
        </button>
      </div>

      {activeTab === 'trial' && (
        <div className="panel">
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>رقم الحساب</th>
                  <th>اسم الحساب</th>
                  <th>التصنيف</th>
                  <th>إجمالي المدين</th>
                  <th>إجمالي الدائن</th>
                  <th>رصيد مدين</th>
                  <th>رصيد دائن</th>
                </tr>
              </thead>
              <tbody>
                {accounts.map((acc: any) => (
                  <tr key={acc.account_code}>
                    <td><strong>{acc.account_code}</strong></td>
                    <td><strong>{acc.account_name_ar}</strong></td>
                    <td><span className="badge badge-info">{ACCOUNT_TYPE_AR[acc.account_type] || acc.account_type}</span></td>
                    <td style={{ fontWeight: 600 }}>{formatMoney(acc.total_debit, data.base_currency)}</td>
                    <td style={{ fontWeight: 600 }}>{formatMoney(acc.total_credit, data.base_currency)}</td>
                    <td style={{ fontWeight: 700, color: Number(acc.net_debit) > 0 ? '#0755B8' : 'var(--muted)' }}>
                      {formatMoney(acc.net_debit, data.base_currency)}
                    </td>
                    <td style={{ fontWeight: 700, color: Number(acc.net_credit) > 0 ? '#C2410C' : 'var(--muted)' }}>
                      {formatMoney(acc.net_credit, data.base_currency)}
                    </td>
                  </tr>
                ))}
                <tr style={{ background: 'rgba(7, 29, 73, 0.06)', fontWeight: 800 }}>
                  <td colSpan={3}>الإجمالي العام لميزان المراجعة</td>
                  <td>{formatMoney(totals.total_debit, data.base_currency)}</td>
                  <td>{formatMoney(totals.total_credit, data.base_currency)}</td>
                  <td>{formatMoney(totals.total_net_debit, data.base_currency)}</td>
                  <td>{formatMoney(totals.total_net_credit, data.base_currency)}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      )}

      {activeTab === 'journal' && (
        <div className="panel">
          <div className="actions-row" style={{ marginBottom: 14 }}>
            <input
              placeholder="بحث برقم المرجع أو الحساب أو البيان أو التاريخ..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              style={{ padding: 8, borderRadius: 8, border: '1px solid var(--line)', minWidth: 280, fontFamily: 'inherit' }}
            />
          </div>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>#</th>
                  <th>المرجع</th>
                  <th>التاريخ</th>
                  <th>البيان</th>
                  <th>الحساب المدين (Dr)</th>
                  <th>الحساب الدائن (Cr)</th>
                  <th>المبلغ ({data.base_currency})</th>
                </tr>
              </thead>
              <tbody>
                {filteredJournal.map((j: any) => (
                  <tr key={j.entry_no}>
                    <td>{j.entry_no}</td>
                    <td><strong>{j.ref}</strong></td>
                    <td>{j.date}</td>
                    <td>{j.description}</td>
                    <td><strong>{j.debit_account}</strong> — {j.debit_account_name}</td>
                    <td><strong>{j.credit_account}</strong> — {j.credit_account_name}</td>
                    <td style={{ fontWeight: 700 }}>{formatMoney(j.amount_base, data.base_currency)}</td>
                  </tr>
                ))}
                {!filteredJournal.length && (
                  <tr>
                    <td colSpan={7} className="empty-state">لا توجد قيود يومية مطابقة.</td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}

export function EpisodeCostingPanel({ programId }: { programId: number }) {
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    apiRequest(`/programs/${programId}/episode-costing`)
      .then(setData)
      .catch(() => setData(null))
      .finally(() => setLoading(false));
  }, [programId]);

  if (loading) return <div className="empty-state">جارٍ تحميل تحليل تكلفة الحلقات وأيام التصوير...</div>;
  if (!data) return <div className="empty-state">تعذر تحميل بيانات تحليل الحلقات.</div>;

  const cur = data.currency_code || 'SAR';
  const taggedTotal = (data.episodes || []).reduce((acc: number, ep: any) => acc + Number(ep.actual_cost || 0), 0);

  return (
    <div>
      <div className="kpi-grid">
        <div className="kpi-card">
          <div className="kpi-label">الميزانية المخططة للحلقة</div>
          <div className="kpi-value">{formatMoney(data.planned_budget_per_episode, cur)}</div>
          <div className="kpi-sub">إجمالي الحلقات: {data.episodes_count || 0}</div>
        </div>
        <div className="kpi-card" style={{ ['--accent' as any]: '#0755B8' }}>
          <div className="kpi-label">مصروفات مصنّفة بالحلقات</div>
          <div className="kpi-value">{formatMoney(taggedTotal, cur)}</div>
          <div className="kpi-sub">عدد الحلقات ذات المصروفات: {data.episodes?.length || 0}</div>
        </div>
        <div className="kpi-card" style={{ ['--accent' as any]: '#FF7900' }}>
          <div className="kpi-label">مصروفات عامة (غير مرتبطة بحلقة)</div>
          <div className="kpi-value">{formatMoney(data.unassigned_cost, cur)}</div>
          <div className="kpi-sub">عدد البنود العامة: {data.unassigned_count || 0} • أيام التصوير: {data.shooting_days?.length || 0}</div>
        </div>
      </div>

      <div className="panel" style={{ marginBottom: 16 }}>
        <div className="panel-head">
          <h3 className="panel-title"><Film size={16} style={{ verticalAlign: 'middle', marginLeft: 6 }} /> تكلفة كل حلقة (المخطط مقابل الفعلي)</h3>
        </div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>رقم الحلقة</th>
                <th>الميزانية المخططة</th>
                <th>المصروف الفعلي</th>
                <th>الانحراف (Variance)</th>
                <th>عدد المصروفات</th>
                <th>الحالة</th>
              </tr>
            </thead>
            <tbody>
              {(data.episodes || []).map((ep: any) => (
                <tr key={ep.episode_number}>
                  <td><strong>الحلقة #{ep.episode_number}</strong></td>
                  <td>{formatMoney(ep.planned_budget, cur)}</td>
                  <td style={{ fontWeight: 700 }}>{formatMoney(ep.actual_cost, cur)}</td>
                  <td style={{ fontWeight: 700, color: ep.over_budget ? '#DC2626' : '#15803D' }}>
                    {formatMoney(ep.variance, cur)}
                  </td>
                  <td>{ep.expenses_count}</td>
                  <td>
                    {ep.over_budget ? (
                      <span className="badge badge-danger">تجاوز ميزانية الحلقة</span>
                    ) : (
                      <span className="badge badge-success">ضمن الميزانية</span>
                    )}
                  </td>
                </tr>
              ))}
              {!(data.episodes || []).length && (
                <tr>
                  <td colSpan={6} className="empty-state">لم يتم ربط مصروفات بأرقام حلقات بعد. يمكنك تحديد رقم الحلقة ويوم التصوير عند تسجيل أي مصروف.</td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      <div className="panel">
        <div className="panel-head">
          <h3 className="panel-title">تكلفة أيام التصوير (Shooting Days Costing)</h3>
        </div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>يوم التصوير</th>
                <th>المصروف الفعلي</th>
                <th>عدد البنود/المصروفات</th>
              </tr>
            </thead>
            <tbody>
              {(data.shooting_days || []).map((sd: any) => (
                <tr key={sd.shooting_day}>
                  <td><strong>يوم التصوير #{sd.shooting_day}</strong></td>
                  <td style={{ fontWeight: 700 }}>{formatMoney(sd.actual_cost, cur)}</td>
                  <td>{sd.expenses_count}</td>
                </tr>
              ))}
              {!(data.shooting_days || []).length && (
                <tr>
                  <td colSpan={3} className="empty-state">لم يتم ربط مصروفات بأيام تصوير بعد.</td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

export function TwoFactorSettingsCard() {
  const [me, setMe] = useState<any>(null);
  const [setupData, setSetupData] = useState<any>(null);
  const [code, setCode] = useState('');
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');

  const loadMe = async () => {
    try {
      setMe(await apiRequest('/auth/me'));
    } catch {}
  };

  useEffect(() => {
    loadMe();
  }, []);

  const startSetup = async () => {
    setErr('');
    setMsg('');
    try {
      const res = await apiRequest('/auth/2fa/setup', { method: 'POST' });
      setSetupData(res);
    } catch (ex: any) {
      setErr(ex.message);
    }
  };

  const enable2fa = async (e: React.FormEvent) => {
    e.preventDefault();
    setErr('');
    setMsg('');
    try {
      await apiRequest('/auth/2fa/enable', { method: 'POST', body: { code } });
      setMsg('تم تفعيل المصادقة الثنائية (2FA) لحسابك بنجاح.');
      setSetupData(null);
      setCode('');
      loadMe();
    } catch (ex: any) {
      setErr(ex.message);
    }
  };

  const disable2fa = async (e: React.FormEvent) => {
    e.preventDefault();
    setErr('');
    setMsg('');
    try {
      await apiRequest('/auth/2fa/disable', { method: 'POST', body: { code } });
      setMsg('تم تعطيل المصادقة الثنائية لحسابك.');
      setCode('');
      loadMe();
    } catch (ex: any) {
      setErr(ex.message);
    }
  };

  if (!me) return null;

  return (
    <div className="panel" style={{ marginTop: 18 }}>
      <div className="panel-head">
        <h3 className="panel-title">
          <Lock size={16} style={{ verticalAlign: 'middle', marginLeft: 6 }} />
          المصادقة الثنائية لحسابك (TOTP 2FA — Google Authenticator / Authy)
        </h3>
        {me.totp_enabled ? (
          <span className="badge badge-success"><CheckCircle2 size={13} /> مفعّلة</span>
        ) : (
          <span className="badge badge-warn">غير مفعّلة</span>
        )}
      </div>

      {msg && <div className="alert-banner alert-success" style={{ marginBottom: 10 }}>{msg}</div>}
      {err && <div className="alert-banner alert-danger" style={{ marginBottom: 10 }}>{err}</div>}

      {!me.totp_enabled && !setupData && (
        <div>
          <p style={{ fontSize: 13, color: 'var(--muted)', marginTop: 0 }}>
            اربط حسابك بتطبيق المصادقة الثنائية (Google Authenticator أو Microsoft Authenticator أو Authy) لحماية العمليات المالية والاعتمادات برمز متغير كل 30 ثانية.
          </p>
          <button className="btn btn-gold" onClick={startSetup}>
            <ShieldCheck size={15} /> إعداد وتفعيل المصادقة الثنائية (2FA)
          </button>
        </div>
      )}

      {!me.totp_enabled && setupData && (
        <form onSubmit={enable2fa}>
          <div className="alert-banner alert-info" style={{ flexDirection: 'column', alignItems: 'flex-start', gap: 6, marginBottom: 12 }}>
            <strong>1. انسخ المفتاح السري وأضفه في تطبيق Authenticator:</strong>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
              <code style={{ fontSize: 15, fontWeight: 700, letterSpacing: 1.5 }}>{setupData.secret}</code>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => navigator.clipboard?.writeText(setupData.secret)}
              >
                <Copy size={13} /> نسخ المفتاح
              </button>
            </div>
            <div style={{ fontSize: 11.5, wordBreak: 'break-all', opacity: 0.85 }}>URI: {setupData.otpauth_uri}</div>
          </div>
          <div className="form-grid">
            <div className="field">
              <label>2. أدخل الرمز السداسي الظاهر في التطبيق للتأكيد *</label>
              <input required maxLength={6} placeholder="123456" value={code} onChange={(e) => setCode(e.target.value)} />
            </div>
          </div>
          <div className="actions-row">
            <button className="btn" type="submit">تفعيل المصادقة الثنائية</button>
            <button className="btn btn-secondary" type="button" onClick={() => setSetupData(null)}>إلغاء</button>
          </div>
        </form>
      )}

      {me.totp_enabled && (
        <form onSubmit={disable2fa}>
          <p style={{ fontSize: 13, color: 'var(--muted)', marginTop: 0 }}>
            المصادقة الثنائية نشطة على حسابك. لتعطيلها أدخل الرمز السداسي الحالي من تطبيق المصادقة:
          </p>
          <div className="actions-row">
            <input
              required
              maxLength={6}
              placeholder="الرمز السداسي (6 أرقام)"
              value={code}
              onChange={(e) => setCode(e.target.value)}
              style={{ padding: 8, borderRadius: 8, border: '1px solid var(--line)', width: 190, fontFamily: 'inherit' }}
            />
            <button className="btn btn-danger btn-sm" type="submit">
              <ShieldOff size={14} /> تعطيل 2FA
            </button>
          </div>
        </form>
      )}
    </div>
  );
}

export function ChangePasswordCard() {
  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');
  const [saving, setSaving] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg('');
    setErr('');
    if (newPassword.length < 8) {
      setErr('يجب أن تتكون كلمة المرور الجديدة من 8 أحرف على الأقل.');
      return;
    }
    if (newPassword !== confirmPassword) {
      setErr('تأكيد كلمة المرور الجديدة غير متطابق.');
      return;
    }
    setSaving(true);
    try {
      const res = await apiRequest('/auth/change-password', {
        method: 'POST',
        body: { current_password: currentPassword, new_password: newPassword },
      });
      setMsg(res.message || 'تم تغيير كلمة المرور بنجاح.');
      setCurrentPassword('');
      setNewPassword('');
      setConfirmPassword('');
    } catch (ex: any) {
      setErr(ex.message);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="panel" style={{ marginTop: 18 }}>
      <div className="panel-head">
        <h3 className="panel-title">
          <KeyRound size={16} style={{ verticalAlign: 'middle', marginLeft: 6 }} />
          تغيير كلمة المرور الشخصية
        </h3>
      </div>
      {msg && <div className="alert-banner alert-success" style={{ marginBottom: 10 }}>{msg}</div>}
      {err && <div className="alert-banner alert-danger" style={{ marginBottom: 10 }}>{err}</div>}
      <form onSubmit={handleSubmit}>
        <div className="form-grid">
          <div className="field">
            <label>كلمة المرور الحالية *</label>
            <input type="password" required value={currentPassword} onChange={(e) => setCurrentPassword(e.target.value)} />
          </div>
          <div className="field">
            <label>كلمة المرور الجديدة (8 أحرف فأكثر) *</label>
            <input type="password" required minLength={8} value={newPassword} onChange={(e) => setNewPassword(e.target.value)} />
          </div>
          <div className="field">
            <label>تأكيد كلمة المرور الجديدة *</label>
            <input type="password" required minLength={8} value={confirmPassword} onChange={(e) => setConfirmPassword(e.target.value)} />
          </div>
        </div>
        <button className="btn" type="submit" disabled={saving}>
          {saving ? 'جارٍ التحديث...' : 'تحديث كلمة المرور وتأمين الجلسات'}
        </button>
      </form>
    </div>
  );
}
