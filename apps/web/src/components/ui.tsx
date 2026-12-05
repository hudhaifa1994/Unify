import React from 'react';
import { X } from 'lucide-react';

export function formatMoney(val: string | number | undefined | null, currency = ''): string {
  const num = Number(val ?? 0);
  const s = Number.isFinite(num)
    ? num.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
    : '0.00';
  return currency ? `${s} ${currency}` : s;
}

const STATUS_MAP: Record<string, { label: string; cls: string }> = {
  planning: { label: 'قيد التخطيط', cls: 'badge-muted' },
  pending_approval: { label: 'بانتظار الاعتماد', cls: 'badge-warn' },
  pending: { label: 'معلّق', cls: 'badge-warn' },
  approved: { label: 'معتمد', cls: 'badge-info' },
  in_progress: { label: 'قيد التنفيذ', cls: 'badge-info' },
  on_hold: { label: 'متوقف', cls: 'badge-warn' },
  completed: { label: 'مكتمل', cls: 'badge-success' },
  archived: { label: 'مؤرشف', cls: 'badge-muted' },
  draft: { label: 'مسودة', cls: 'badge-muted' },
  disbursed: { label: 'مصروف فعلياً', cls: 'badge-success' },
  partially_paid: { label: 'مدفوع جزئياً', cls: 'badge-warn' },
  paid: { label: 'مدفوع بالكامل', cls: 'badge-success' },
  overdue: { label: 'متأخر', cls: 'badge-danger' },
  cancelled: { label: 'ملغى', cls: 'badge-danger' },
  reversed: { label: 'معكوس محاسبياً', cls: 'badge-danger' },
  rejected: { label: 'مرفوض', cls: 'badge-danger' },
  new: { label: 'جديدة', cls: 'badge-info' },
  settling: { label: 'قيد التسوية', cls: 'badge-warn' },
  partially_settled: { label: 'مسوّاة جزئياً', cls: 'badge-warn' },
  fully_settled: { label: 'مسوّاة بالكامل', cls: 'badge-success' },
  issued: { label: 'صادر ومعتمد', cls: 'badge-success' },
  unapproved: { label: 'غير معتمد', cls: 'badge-muted' },
  active: { label: 'نشط', cls: 'badge-success' },
};

export function StatusBadge({ status }: { status: string }) {
  const m = STATUS_MAP[status] || { label: status, cls: 'badge-muted' };
  return <span className={`badge ${m.cls}`}>{m.label}</span>;
}

export const PAYMENT_METHOD_LABELS: Record<string, string> = {
  cash: 'نقداً',
  bank_transfer: 'تحويل بنكي',
  check: 'شيك',
  electronic_wallet: 'محفظة إلكترونية',
  other: 'أخرى',
};

export const CONTRACT_TYPE_LABELS: Record<string, string> = {
  fixed: 'مبلغ ثابت للبرنامج',
  per_episode: 'مبلغ لكل حلقة',
  daily: 'مبلغ يومي',
  monthly: 'راتب شهري',
  per_task: 'مبلغ لكل مهمة',
  installments: 'مبلغ إجمالي مقسّم لدفعات',
};

export function Modal({
  title,
  onClose,
  children,
}: {
  title: string;
  onClose: () => void;
  children: React.ReactNode;
}) {
  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal-box" onClick={(e) => e.stopPropagation()}>
        <div className="modal-head">
          <h3>{title}</h3>
          <button className="btn btn-secondary btn-sm" onClick={onClose}>
            <X size={16} /> إغلاق
          </button>
        </div>
        {children}
      </div>
    </div>
  );
}
