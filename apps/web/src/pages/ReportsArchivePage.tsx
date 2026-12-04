import React, { useEffect, useState } from 'react';
import { Download, Eye, FileText, Upload } from 'lucide-react';
import { apiRequest, buildDownloadUrl } from '../api/client';
import { Modal } from '../components/ui';

export function ReportsPage({ can }: { can: (perm: string) => boolean }) {
  const [catalog, setCatalog] = useState<any[]>([]);
  const [programs, setPrograms] = useState<any[]>([]);
  const [selectedKey, setSelectedKey] = useState('program_budgets');
  const [programId, setProgramId] = useState('');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');
  const [report, setReport] = useState<any>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    Promise.all([apiRequest('/reports/catalog'), apiRequest('/programs')]).then(([cat, progs]) => {
      setCatalog(cat);
      setPrograms(progs);
    });
  }, []);

  const buildQs = () => {
    const qs = new URLSearchParams();
    if (programId) qs.set('program_id', programId);
    if (dateFrom) qs.set('date_from', dateFrom);
    if (dateTo) qs.set('date_to', dateTo);
    return qs.toString() ? `?${qs.toString()}` : '';
  };

  const loadReport = async () => {
    setLoading(true);
    try {
      const data = await apiRequest(`/reports/${selectedKey}${buildQs()}`);
      setReport(data);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadReport();
  }, [selectedKey, programId, dateFrom, dateTo]);

  return (
    <div>
      <div className="page-head">
        <div>
          <h2 className="page-title">مركز التقارير والتحليلات المالية (16 تقريراً رسمياً)</h2>
          <p className="page-sub">جميع الأرقام ناتجة عن استعلامات محاسبية حقيقية — تصدير رسمي بـ PDF (بشعار العقاد الأصلي) وExcel وCSV</p>
        </div>
        {can('reports.export') && (
          <div className="actions-row">
            <a className="btn btn-navy" href={buildDownloadUrl(`/reports/${selectedKey}/export/pdf${buildQs()}`)} target="_blank" rel="noreferrer">
              <Download size={15} /> تصدير PDF رسمي
            </a>
            <a className="btn btn-gold" href={buildDownloadUrl(`/reports/${selectedKey}/export/xlsx${buildQs()}`)} target="_blank" rel="noreferrer">
              <Download size={15} /> Excel (.xlsx)
            </a>
            <a className="btn btn-secondary" href={buildDownloadUrl(`/reports/${selectedKey}/export/csv${buildQs()}`)} target="_blank" rel="noreferrer">
              <Download size={15} /> CSV
            </a>
          </div>
        )}
      </div>

      <div className="panel">
        <div className="form-grid" style={{ gridTemplateColumns: '2fr 1fr 1fr 1fr' }}>
          <div className="field">
            <label>اختر التقرير</label>
            <select value={selectedKey} onChange={(e) => setSelectedKey(e.target.value)}>
              {catalog.map((c) => <option key={c.key} value={c.key}>{c.title_ar}</option>)}
            </select>
          </div>
          <div className="field">
            <label>البرنامج</label>
            <select value={programId} onChange={(e) => setProgramId(e.target.value)}>
              <option value="">جميع البرامج</option>
              {programs.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
            </select>
          </div>
          <div className="field">
            <label>من تاريخ</label>
            <input type="date" value={dateFrom} onChange={(e) => setDateFrom(e.target.value)} />
          </div>
          <div className="field">
            <label>إلى تاريخ</label>
            <input type="date" value={dateTo} onChange={(e) => setDateTo(e.target.value)} />
          </div>
        </div>
      </div>

      <div className="panel">
        <div className="panel-head">
          <h3 className="panel-title">{report?.title_ar || 'التقرير'}</h3>
          <span style={{ fontSize: 12, color: '#64748B' }}>تاريخ الإصدار: {report?.generated_at}</span>
        </div>

        {loading ? (
          <div className="empty-state">جارٍ احتساب التقرير...</div>
        ) : (
          <>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    {(report?.columns || []).map((c: any) => <th key={c.key}>{c.label}</th>)}
                  </tr>
                </thead>
                <tbody>
                  {(report?.rows || []).map((row: any, idx: number) => (
                    <tr key={idx}>
                      {(report?.columns || []).map((c: any) => <td key={c.key}>{String(row[c.key] ?? '—')}</td>)}
                    </tr>
                  ))}
                  {!(report?.rows || []).length && (
                    <tr><td colSpan={Math.max(1, (report?.columns || []).length)} className="empty-state">لا توجد سجلات مطابقة للفلاتر.</td></tr>
                  )}
                </tbody>
              </table>
            </div>
            {report?.totals && Object.keys(report.totals).length > 0 && (
              <div className="alert-banner alert-info" style={{ marginTop: 14, flexWrap: 'wrap' }}>
                <strong>الإجماليات:</strong>
                {Object.entries(report.totals).map(([k, v]) => (
                  <span key={k} style={{ marginInlineStart: 12 }}>{k}: <strong>{String(v)}</strong></span>
                ))}
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
}

export function ArchivePage({ can }: { can: (perm: string) => boolean }) {
  const [items, setItems] = useState<any[]>([]);
  const [programs, setPrograms] = useState<any[]>([]);
  const [uploadProgram, setUploadProgram] = useState('');
  const [docType, setDocType] = useState('invoice');
  const [filterProgram, setFilterProgram] = useState('');
  const [filterDocType, setFilterDocType] = useState('');
  const [search, setSearch] = useState('');
  const [previewItem, setPreviewItem] = useState<any>(null);

  const load = async () => {
    const qs = new URLSearchParams();
    if (filterProgram) qs.set('program_id', filterProgram);
    if (filterDocType) qs.set('doc_type', filterDocType);
    if (search.trim()) qs.set('search', search.trim());
    const [atts, progs] = await Promise.all([
      apiRequest(`/attachments${qs.toString() ? `?${qs}` : ''}`),
      apiRequest('/programs'),
    ]);
    setItems(atts);
    setPrograms(progs);
  };

  useEffect(() => {
    load();
  }, [filterProgram, filterDocType]);

  const handleUpload = async (ev: React.ChangeEvent<HTMLInputElement>) => {
    const file = ev.target.files?.[0];
    if (!file) return;
    const fd = new FormData();
    fd.append('file', file);
    fd.append('entity_type', uploadProgram ? 'program' : 'general');
    fd.append('entity_id', uploadProgram || '0');
    fd.append('doc_type', docType);
    if (uploadProgram) fd.append('program_id', uploadProgram);
    try {
      await apiRequest('/attachments/upload', { method: 'POST', body: fd, isFormData: true });
      load();
    } catch (ex: any) {
      alert(ex.message);
    }
  };

  return (
    <div>
      <div className="page-head">
        <div>
          <h2 className="page-title">الأرشيف المركزي والمرفقات</h2>
          <p className="page-sub">تخزين مركزي منظّم للمستندات والفواتير حسب البرنامج والسنة ونوع المستند مع التحقق من النوع والحجم والبصمة SHA-256</p>
        </div>
        {can('attachments.upload') && (
          <div className="actions-row">
            <select value={uploadProgram} onChange={(e) => setUploadProgram(e.target.value)} style={{ padding: 8, borderRadius: 8, border: '1px solid #CBD5E1', fontFamily: 'inherit' }}>
              <option value="">أرشيف عام</option>
              {programs.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
            </select>
            <select value={docType} onChange={(e) => setDocType(e.target.value)} style={{ padding: 8, borderRadius: 8, border: '1px solid #CBD5E1', fontFamily: 'inherit' }}>
              <option value="invoice">فاتورة</option>
              <option value="receipt">إيصال</option>
              <option value="voucher">سند صرف</option>
              <option value="contract">عقد</option>
              <option value="general">مستند عام</option>
            </select>
            <label className="btn">
              <Upload size={15} /> رفع ملف (PDF/صورة)
              <input type="file" accept=".pdf,image/*" style={{ display: 'none' }} onChange={handleUpload} />
            </label>
          </div>
        )}
      </div>

      <div className="panel">
        <div className="actions-row" style={{ marginBottom: 14 }}>
          <select value={filterProgram} onChange={(e) => setFilterProgram(e.target.value)} style={{ padding: 8, borderRadius: 8, border: '1px solid #CBD5E1', fontFamily: 'inherit' }}>
            <option value="">جميع البرامج</option>
            {programs.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
          </select>
          <select value={filterDocType} onChange={(e) => setFilterDocType(e.target.value)} style={{ padding: 8, borderRadius: 8, border: '1px solid #CBD5E1', fontFamily: 'inherit' }}>
            <option value="">جميع التصنيفات</option>
            <option value="invoice">فواتير</option>
            <option value="receipt">إيصالات</option>
            <option value="voucher">سندات صرف</option>
            <option value="contract">عقود</option>
            <option value="general">مستندات عامة</option>
          </select>
          <input
            placeholder="بحث باسم الملف..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && load()}
            style={{ padding: 8, borderRadius: 8, border: '1px solid #CBD5E1', minWidth: 200, fontFamily: 'inherit' }}
          />
          <button className="btn btn-secondary btn-sm" onClick={load}>بحث</button>
        </div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>اسم الملف</th>
                <th>البرنامج</th>
                <th>التصنيف</th>
                <th>الحجم</th>
                <th>تاريخ الرفع</th>
                <th>معاينة / تحميل</th>
              </tr>
            </thead>
            <tbody>
              {items.map((a) => (
                <tr key={a.id}>
                  <td><FileText size={14} style={{ verticalAlign: 'middle' }} /> <strong>{a.original_filename}</strong></td>
                  <td>{a.program_name}</td>
                  <td>{a.doc_type}</td>
                  <td>{(a.size_bytes / 1024).toFixed(1)} KB</td>
                  <td>{a.created_at.slice(0, 16).replace('T', ' ')}</td>
                  <td className="actions-row">
                    <button className="btn btn-secondary btn-sm" onClick={() => setPreviewItem(a)}>
                      <Eye size={13} /> معاينة
                    </button>
                    <a className="btn btn-navy btn-sm" href={buildDownloadUrl(`/attachments/${a.id}/download`)} target="_blank" rel="noreferrer">
                      <Download size={13} /> تحميل
                    </a>
                  </td>
                </tr>
              ))}
              {!items.length && <tr><td colSpan={6} className="empty-state">لا توجد مستندات مؤرشفة مطابقة.</td></tr>}
            </tbody>
          </table>
        </div>
      </div>

      {previewItem && (
        <Modal title={`معاينة المستند: ${previewItem.original_filename}`} onClose={() => setPreviewItem(null)}>
          {String(previewItem.content_type || '').startsWith('image/') ? (
            <img
              src={buildDownloadUrl(`/attachments/${previewItem.id}/download`)}
              alt={previewItem.original_filename}
              style={{ maxWidth: '100%', maxHeight: '70vh', display: 'block', margin: '0 auto', borderRadius: 8 }}
            />
          ) : (
            <iframe
              src={buildDownloadUrl(`/attachments/${previewItem.id}/download`)}
              title={previewItem.original_filename}
              style={{ width: '100%', height: '70vh', border: '1px solid #CBD5E1', borderRadius: 8 }}
            />
          )}
        </Modal>
      )}
    </div>
  );
}
