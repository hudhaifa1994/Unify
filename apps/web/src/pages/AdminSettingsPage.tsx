import React, { useEffect, useState } from 'react';
import { Bell, CheckCircle, Database, Download, Plus, RefreshCw, ShieldCheck, Upload, UserPlus } from 'lucide-react';
import { apiRequest, buildDownloadUrl } from '../api/client';
import { Modal, StatusBadge } from '../components/ui';

export function UsersAndAuditPage({ can }: { can: (perm: string) => boolean }) {
  const [tab, setTab] = useState<'users' | 'roles' | 'approvals' | 'audit'>('users');
  const [users, setUsers] = useState<any[]>([]);
  const [roles, setRoles] = useState<any[]>([]);
  const [allPermissions, setAllPermissions] = useState<any[]>([]);
  const [approvals, setApprovals] = useState<any[]>([]);
  const [auditLogs, setAuditLogs] = useState<any[]>([]);
  const [showAddUser, setShowAddUser] = useState(false);
  const [showAddRole, setShowAddRole] = useState(false);
  const [userForm, setUserForm] = useState({ username: '', email: '', full_name: '', phone: '', password: '', role_id: '' });
  const [roleForm, setRoleForm] = useState({ code: '', name_ar: '', description: '', permission_codes: [] as string[] });

  const load = async () => {
    const tasks: Promise<any>[] = [];
    if (can('users.view')) {
      tasks.push(apiRequest('/users').then(setUsers));
      tasks.push(apiRequest('/roles').then(setRoles));
      tasks.push(apiRequest('/permissions').then(setAllPermissions));
    }
    if (can('approvals.view')) tasks.push(apiRequest('/approvals?status=pending').then(setApprovals));
    if (can('audit.view')) tasks.push(apiRequest('/audit-logs?limit=80').then(setAuditLogs));
    await Promise.allSettled(tasks);
  };

  useEffect(() => {
    load();
  }, []);

  return (
    <div>
      <div className="page-head">
        <div>
          <h2 className="page-title">المستخدمون والصلاحيات وسجل التدقيق</h2>
          <p className="page-sub">نظام صلاحيات RBAC حقيقي مُنفّذ على مستوى الخادم مع سلسلة الموافقات وسجل تدقيق غير قابل للتعديل</p>
        </div>
        {can('users.manage') && (
          <div className="actions-row">
            <button className="btn btn-secondary" onClick={() => setShowAddRole(true)}>
              <Plus size={16} /> إنشاء دور مخصص
            </button>
            <button className="btn" onClick={() => setShowAddUser(true)}>
              <UserPlus size={16} /> إنشاء مستخدم جديد
            </button>
          </div>
        )}
      </div>

      <div className="tabs">
        <button className={`tab-btn ${tab === 'users' ? 'active' : ''}`} onClick={() => setTab('users')}>المستخدمون ({users.length})</button>
        <button className={`tab-btn ${tab === 'roles' ? 'active' : ''}`} onClick={() => setTab('roles')}>الأدوار والصلاحيات ({roles.length})</button>
        <button className={`tab-btn ${tab === 'approvals' ? 'active' : ''}`} onClick={() => setTab('approvals')}>طلبات الاعتماد المعلقة ({approvals.length})</button>
        <button className={`tab-btn ${tab === 'audit' ? 'active' : ''}`} onClick={() => setTab('audit')}>سجل التدقيق ({auditLogs.length})</button>
      </div>

      {tab === 'users' && (
        <div className="panel">
          <div className="table-wrap">
            <table>
              <thead><tr><th>اسم المستخدم</th><th>الاسم الكامل</th><th>البريد</th><th>الأدوار</th><th>الحالة</th><th>آخر دخول</th><th>إجراء</th></tr></thead>
              <tbody>
                {users.map((u) => (
                  <tr key={u.id}>
                    <td><strong>{u.username}</strong></td>
                    <td>{u.full_name}</td>
                    <td>{u.email}</td>
                    <td>{u.roles.map((r: any) => r.name_ar).join('، ') || '—'}</td>
                    <td><StatusBadge status={u.is_active ? 'active' : 'cancelled'} /></td>
                    <td>{u.last_login_at ? u.last_login_at.slice(0, 16).replace('T', ' ') : '—'}</td>
                    <td>
                      {can('users.manage') && !u.is_superuser && (
                        <button
                          className="btn btn-secondary btn-sm"
                          onClick={async () => {
                            await apiRequest(`/users/${u.id}`, { method: 'PATCH', body: { is_active: !u.is_active } });
                            load();
                          }}
                        >
                          {u.is_active ? 'تعطيل' : 'تفعيل'}
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === 'roles' && (
        <div className="grid-2">
          {roles.map((r) => (
            <div key={r.id} className="panel" style={{ marginBottom: 0 }}>
              <div className="panel-head">
                <h3 className="panel-title">{r.name_ar} ({r.code})</h3>
                <span className="badge badge-info">{r.permissions.length} صلاحية</span>
              </div>
              <p style={{ fontSize: 13, color: '#64748B', marginTop: 0 }}>{r.description}</p>
            </div>
          ))}
        </div>
      )}

      {tab === 'approvals' && (
        <div className="panel">
          <div className="table-wrap">
            <table>
              <thead><tr><th>التاريخ</th><th>العنوان</th><th>البرنامج</th><th>الملخص</th><th>مقدم الطلب</th><th>إجراء</th></tr></thead>
              <tbody>
                {approvals.map((r) => (
                  <tr key={r.id}>
                    <td>{r.created_at.slice(0, 16).replace('T', ' ')}</td>
                    <td><strong>{r.title}</strong></td>
                    <td>{r.program_name}</td>
                    <td>{r.summary}</td>
                    <td>{r.requested_by_name}</td>
                    <td className="actions-row">
                      {can('approvals.decide') && (
                        <>
                          <button className="btn btn-gold btn-sm" onClick={async () => { await apiRequest(`/approvals/${r.id}/approve`, { method: 'POST', body: {} }); load(); }}>اعتماد</button>
                          <button
                            className="btn btn-danger btn-sm"
                            onClick={async () => {
                              const reason = prompt('سبب الرفض:');
                              if (!reason) return;
                              await apiRequest(`/approvals/${r.id}/reject`, { method: 'POST', body: { reason } });
                              load();
                            }}
                          >
                            رفض
                          </button>
                        </>
                      )}
                    </td>
                  </tr>
                ))}
                {!approvals.length && <tr><td colSpan={6} className="empty-state">لا توجد طلبات اعتماد معلقة حالياً.</td></tr>}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === 'audit' && (
        <div className="panel">
          <div className="table-wrap">
            <table>
              <thead><tr><th>الوقت</th><th>المستخدم</th><th>الإجراء</th><th>الكيان</th><th>الملخص</th></tr></thead>
              <tbody>
                {auditLogs.map((l) => (
                  <tr key={l.id}>
                    <td>{l.created_at.slice(0, 19).replace('T', ' ')}</td>
                    <td><strong>{l.actor_username}</strong></td>
                    <td><span className="badge badge-muted">{l.action}</span></td>
                    <td>{l.entity_type} #{l.entity_id}</td>
                    <td>{l.summary}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {showAddUser && (
        <Modal title="إنشاء حساب مستخدم جديد" onClose={() => setShowAddUser(false)}>
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              try {
                await apiRequest('/users', {
                  method: 'POST',
                  body: {
                    username: userForm.username,
                    email: userForm.email,
                    full_name: userForm.full_name,
                    phone: userForm.phone || null,
                    password: userForm.password,
                    role_ids: userForm.role_id ? [Number(userForm.role_id)] : [],
                  },
                });
                setShowAddUser(false);
                load();
              } catch (ex: any) {
                alert(ex.message);
              }
            }}
          >
            <div className="form-grid">
              <div className="field"><label>اسم المستخدم *</label><input required value={userForm.username} onChange={(e) => setUserForm({ ...userForm, username: e.target.value })} /></div>
              <div className="field"><label>الاسم الكامل *</label><input required value={userForm.full_name} onChange={(e) => setUserForm({ ...userForm, full_name: e.target.value })} /></div>
              <div className="field"><label>البريد الإلكتروني *</label><input type="email" required value={userForm.email} onChange={(e) => setUserForm({ ...userForm, email: e.target.value })} /></div>
              <div className="field"><label>كلمة المرور (8 أحرف+) *</label><input type="password" required minLength={8} value={userForm.password} onChange={(e) => setUserForm({ ...userForm, password: e.target.value })} /></div>
              <div className="field">
                <label>الدور الوظيفي في النظام *</label>
                <select required value={userForm.role_id} onChange={(e) => setUserForm({ ...userForm, role_id: e.target.value })}>
                  <option value="">اختر الدور...</option>
                  {roles.map((r) => <option key={r.id} value={r.id}>{r.name_ar}</option>)}
                </select>
              </div>
            </div>
            <button className="btn" type="submit">إنشاء المستخدم</button>
          </form>
        </Modal>
      )}

      {showAddRole && (
        <Modal title="إنشاء دور صلاحيات مخصص (Custom RBAC Role)" onClose={() => setShowAddRole(false)}>
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              try {
                await apiRequest('/roles', { method: 'POST', body: roleForm });
                setShowAddRole(false);
                setRoleForm({ code: '', name_ar: '', description: '', permission_codes: [] });
                load();
              } catch (ex: any) {
                alert(ex.message);
              }
            }}
          >
            <div className="form-grid">
              <div className="field"><label>رمز الدور (إنجليزي) *</label><input required placeholder="production_lead" value={roleForm.code} onChange={(e) => setRoleForm({ ...roleForm, code: e.target.value })} /></div>
              <div className="field"><label>اسم الدور بالعربية *</label><input required placeholder="مشرف إنتاج تنفيذي" value={roleForm.name_ar} onChange={(e) => setRoleForm({ ...roleForm, name_ar: e.target.value })} /></div>
            </div>
            <div className="field"><label>الوصف</label><input value={roleForm.description} onChange={(e) => setRoleForm({ ...roleForm, description: e.target.value })} /></div>
            <div className="field">
              <label>الصلاحيات الممنوحة ({roleForm.permission_codes.length})</label>
              <div style={{ maxHeight: 220, overflowY: 'auto', border: '1px solid #CBD5E1', borderRadius: 8, padding: 10, display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 6 }}>
                {allPermissions.map((perm) => {
                  const checked = roleForm.permission_codes.includes(perm.code);
                  return (
                    <label key={perm.code} style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 12.5, cursor: 'pointer' }}>
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={() =>
                          setRoleForm((rf) => ({
                            ...rf,
                            permission_codes: checked
                              ? rf.permission_codes.filter((c) => c !== perm.code)
                              : [...rf.permission_codes, perm.code],
                          }))
                        }
                      />
                      <span>{perm.name_ar} ({perm.code})</span>
                    </label>
                  );
                })}
              </div>
            </div>
            <button className="btn" type="submit">حفظ الدور المخصص</button>
          </form>
        </Modal>
      )}
    </div>
  );
}

export function NotificationsPage({ onUnreadChange }: { onUnreadChange: () => void }) {
  const [data, setData] = useState<any>({ unread_count: 0, items: [] });

  const load = async () => {
    const res = await apiRequest('/notifications');
    setData(res);
    onUnreadChange();
  };

  useEffect(() => {
    load();
  }, []);

  return (
    <div>
      <div className="page-head">
        <div>
          <h2 className="page-title">مركز الإشعارات والتنبيهات الذكية</h2>
          <p className="page-sub">تنبيهات فورية لطلبات الاعتماد، تأخر المستحقات، تجاوز الميزانيات، والسلف غير المسوّاة</p>
        </div>
        <div className="actions-row">
          <button
            className="btn btn-gold"
            onClick={async () => {
              await apiRequest('/notifications/sweep-alerts', { method: 'POST' });
              load();
            }}
          >
            <RefreshCw size={15} /> فحص المتأخرات والتنبيهات الآن
          </button>
          <button
            className="btn btn-secondary"
            onClick={async () => {
              await apiRequest('/notifications/read-all', { method: 'POST' });
              load();
            }}
          >
            <CheckCircle size={15} /> تعليم الكل كمقروء
          </button>
        </div>
      </div>

      <div className="panel">
        {data.items.map((n: any) => (
          <div key={n.id} className={`alert-banner ${n.severity === 'danger' ? 'alert-danger' : n.severity === 'warning' ? 'alert-warning' : 'alert-info'}`} style={{ justifyContent: 'space-between', opacity: n.is_read ? 0.72 : 1 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
              <Bell size={18} />
              <div>
                <strong>{n.title}</strong>
                <div style={{ fontSize: 12.5, fontWeight: 500 }}>{n.message}</div>
              </div>
            </div>
            {!n.is_read && (
              <button className="btn btn-secondary btn-sm" onClick={async () => { await apiRequest(`/notifications/${n.id}/read`, { method: 'POST' }); load(); }}>
                تمت القراءة
              </button>
            )}
          </div>
        ))}
        {!data.items.length && <div className="empty-state">لا توجد إشعارات حالياً.</div>}
      </div>
    </div>
  );
}

export function SettingsPage({ can }: { can: (perm: string) => boolean }) {
  const [settings, setSettings] = useState<any>(null);
  const [backups, setBackups] = useState<any[]>([]);
  const [rateForm, setRateForm] = useState({ from_currency_code: 'USD', to_currency_code: 'SAR', rate: '3.75', effective_date: new Date().toISOString().slice(0, 10), notes: '' });
  const [migReport, setMigReport] = useState<any>(null);

  const load = async () => {
    const s = await apiRequest('/settings');
    setSettings(s);
    if (can('backup.manage')) {
      const b = await apiRequest('/backups');
      setBackups(b);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleMigrateLegacy = async (ev: React.ChangeEvent<HTMLInputElement>) => {
    const f = ev.target.files?.[0];
    if (!f) return;
    const fd = new FormData();
    fd.append('file', f);
    try {
      const rep = await apiRequest('/migration/legacy-file', { method: 'POST', body: fd, isFormData: true });
      setMigReport(rep);
      load();
    } catch (ex: any) {
      alert(ex.message);
    }
  };

  return (
    <div>
      <div className="page-head">
        <div>
          <h2 className="page-title">إعدادات النظام والعملات والنسخ الاحتياطي والترحيل</h2>
          <p className="page-sub">إدارة العملات وأسعار الصرف التاريخية، النسخ الاحتياطي الشامل، وترحيل بيانات النموذج الأولي بأمان</p>
        </div>
      </div>

      {/* Official Brand Identity & About Card */}
      <div className="panel" style={{ display: 'flex', alignItems: 'center', gap: 20, background: 'linear-gradient(120deg, #071D49, #0C2A63)', color: 'white' }}>
        <img src="/branding/logo_report_256.png" alt="شعار العقاد المحاسبي الرسمي" style={{ width: 92, height: 92, objectFit: 'contain' }} />
        <div>
          <h3 style={{ margin: 0, fontSize: 20, color: '#FFC21A' }}>العقاد – النظام المحاسبي (AL AKKAD – ACCOUNTING SYSTEM)</h3>
          <p style={{ margin: '4px 0', color: '#E2E8F0', fontSize: 13.5 }}>شركة العقاد للإنتاج الإعلامي والفني — الإصدار الإنتاجي 1.0.0</p>
          <p style={{ margin: 0, color: '#6DAFFF', fontSize: 12 }}>خادم مركزي FastAPI + SQLAlchemy 2.0 + Alembic + PostgreSQL/SQLite + تطبيق Flutter لسطح المكتب والهاتف</p>
        </div>
      </div>

      {/* Currencies & Exchange Rates */}
      <div className="grid-2">
        <div className="panel">
          <h3 className="panel-title" style={{ marginBottom: 12 }}>العملات المدعومة وأسعار الصرف التاريخية</h3>
          <div className="alert-banner alert-info">تحديث سعر الصرف يُطبّق على العمليات الجديدة فقط ولا يغيّر القيم المحاسبية التاريخية أبداً.</div>
          {can('settings.manage') && (
            <form
              onSubmit={async (e) => {
                e.preventDefault();
                await apiRequest('/settings/exchange-rates', { method: 'POST', body: rateForm });
                load();
              }}
              style={{ marginBottom: 14 }}
            >
              <div className="form-grid">
                <div className="field">
                  <label>من عملة</label>
                  <select value={rateForm.from_currency_code} onChange={(e) => setRateForm({ ...rateForm, from_currency_code: e.target.value })}>
                    <option value="USD">USD</option><option value="SAR">SAR</option><option value="YER">YER</option>
                  </select>
                </div>
                <div className="field">
                  <label>إلى عملة</label>
                  <select value={rateForm.to_currency_code} onChange={(e) => setRateForm({ ...rateForm, to_currency_code: e.target.value })}>
                    <option value="SAR">SAR</option><option value="USD">USD</option><option value="YER">YER</option>
                  </select>
                </div>
                <div className="field"><label>سعر الصرف</label><input type="number" step="0.000001" required value={rateForm.rate} onChange={(e) => setRateForm({ ...rateForm, rate: e.target.value })} /></div>
                <div className="field"><label>تاريخ السريان</label><input type="date" required value={rateForm.effective_date} onChange={(e) => setRateForm({ ...rateForm, effective_date: e.target.value })} /></div>
              </div>
              <button className="btn btn-sm" type="submit">حفظ سعر صرف جديد</button>
            </form>
          )}
          <table>
            <thead><tr><th>الزوج</th><th>سعر الصرف</th><th>تاريخ السريان</th></tr></thead>
            <tbody>
              {(settings?.exchange_rates || []).map((r: any) => (
                <tr key={r.id}>
                  <td><strong>{r.from_currency_code} → {r.to_currency_code}</strong></td>
                  <td>{r.rate}</td>
                  <td>{r.effective_date}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {/* Backup & Verified Restore + Legacy Migration */}
        <div className="panel">
          <div className="panel-head">
            <h3 className="panel-title">النسخ الاحتياطي الشامل والاستعادة</h3>
            {can('backup.manage') && (
              <div className="actions-row">
                <label className="btn btn-secondary btn-sm">
                  <Upload size={14} /> استعادة من ملف ZIP
                  <input
                    type="file"
                    accept=".zip,application/zip"
                    style={{ display: 'none' }}
                    onChange={async (ev) => {
                      const f = ev.target.files?.[0];
                      if (!f) return;
                      if (!confirm('سيتم التحقق من سلامة الملف ثم أخذ نسخة أمان تلقائية واستعادة هذه النسخة. متابعة؟')) return;
                      const fd = new FormData();
                      fd.append('file', f);
                      try {
                        await apiRequest('/backups/upload-restore', { method: 'POST', body: fd, isFormData: true });
                        alert('تمت الاستعادة بنجاح!');
                        window.location.reload();
                      } catch (ex: any) {
                        alert(ex.message);
                      }
                    }}
                  />
                </label>
                <button
                  className="btn btn-navy btn-sm"
                  onClick={async () => {
                    await apiRequest('/backups', { method: 'POST', body: { notes: 'نسخة احتياطية يدوية شاملة' } });
                    load();
                  }}
                >
                  <Database size={14} /> إنشاء نسخة احتياطية
                </button>
              </div>
            )}
          </div>
          <div className="table-wrap">
            <table>
              <thead><tr><th>الملف</th><th>الحجم</th><th>النوع</th><th>إجراءات</th></tr></thead>
              <tbody>
                {backups.map((b) => (
                  <tr key={b.id}>
                    <td style={{ fontSize: 12 }}><strong>{b.filename}</strong></td>
                    <td>{(b.size_bytes / 1024).toFixed(1)} KB</td>
                    <td>{b.backup_type}</td>
                    <td className="actions-row">
                      <button
                        className="btn btn-secondary btn-sm"
                        onClick={async () => {
                          const v = await apiRequest(`/backups/${b.id}/verify`, { method: 'POST' });
                          alert(`تم التحقق بنجاح! عدد الملفات المفحوصة بـ SHA-256: ${v.files_verified}`);
                        }}
                      >
                        <ShieldCheck size={13} /> تحقق
                      </button>
                      <a className="btn btn-secondary btn-sm" href={buildDownloadUrl(`/backups/${b.id}/download`)}>
                        <Download size={13} />
                      </a>
                      <button
                        className="btn btn-danger btn-sm"
                        onClick={async () => {
                          if (!confirm('سيتم أخذ نسخة أمان تلقائية أولاً ثم استعادة هذه النسخة. هل تريد المتابعة؟')) return;
                          await apiRequest(`/backups/${b.id}/restore`, { method: 'POST' });
                          alert('تمت الاستعادة بنجاح!');
                          window.location.reload();
                        }}
                      >
                        استعادة
                      </button>
                    </td>
                  </tr>
                ))}
                {!backups.length && <tr><td colSpan={4} className="empty-state">لم تُنشأ نسخ احتياطية بعد.</td></tr>}
              </tbody>
            </table>
          </div>

          {can('backup.manage') && (
            <div style={{ marginTop: 18, paddingTop: 14, borderTop: '1px solid #E2E8F0' }}>
              <h4 style={{ margin: '0 0 6px', color: '#071D49' }}>ترحيل بيانات النموذج الأولي السابق (JSON)</h4>
              <p style={{ margin: '0 0 10px', fontSize: 12.5, color: '#64748B' }}>
                ارفع ملف النسخة الاحتياطية المصدّر من <code>akkad_accounting_prototype.html</code> لترحيله بأمان دون تكرار ومع تقرير مطابقة إجماليات.
              </p>
              <label className="btn btn-gold btn-sm">
                <Upload size={14} /> اختيار ملف JSON للترحيل
                <input type="file" accept=".json,application/json" style={{ display: 'none' }} onChange={handleMigrateLegacy} />
              </label>
              {migReport && (
                <div className="alert-banner alert-success" style={{ marginTop: 10, flexDirection: 'column', alignItems: 'flex-start' }}>
                  <strong>تقرير مطابقة الترحيل:</strong>
                  <span>برامج مرحّلة: {migReport.migrated.programs} • مصروفات: {migReport.migrated.expenses} • سلف: {migReport.migrated.advances} • مرفقات: {migReport.migrated.attachments}</span>
                  <span>تطابق الميزانيات: {migReport.reconciliation.budgets.matched ? 'نعم ✓' : 'مراجعة'} ({migReport.reconciliation.budgets.before} → {migReport.reconciliation.budgets.after})</span>
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
