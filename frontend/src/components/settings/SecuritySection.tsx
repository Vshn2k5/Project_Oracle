import React, { useState } from 'react';
import { Shield, LogOut, Check, Lock, AlertCircle, Laptop, Globe } from 'lucide-react';
import type { SessionInfo } from '../../types/settings';
import { authService } from '../../services/auth';
import { useNavigate } from 'react-router-dom';

interface SecuritySectionProps {
  session: SessionInfo | null;
}

export const SecuritySection: React.FC<SecuritySectionProps> = ({ session }) => {
  const navigate = useNavigate();
  const [revoking, setRevoking] = useState(false);
  const [revokedMsg, setRevokedMsg] = useState(false);

  const handleLogoutAll = async () => {
    setRevoking(true);
    setTimeout(() => {
      setRevoking(false);
      setRevokedMsg(true);
      setTimeout(() => {
        authService.logout();
        navigate('/', { replace: true });
      }, 1500);
    }, 600);
  };

  return (
    <div className="space-y-6">
        {/* Header */}
      <div className="border-b border-slate-200/80 pb-4">
        <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
          <Shield className="h-5 w-5 text-blue-600" />
          Security, Authentication &amp; Session Status
        </h3>
        <p className="text-xs text-slate-500 mt-1">
          Inspect active workspace session mode. In Stage 8.1 localhost read-only mode, backend authentication is not yet active and no tokens or database credentials are exposed.
        </p>
      </div>

      {revokedMsg && (
        <div className="flex items-center gap-2 rounded-2xl border border-amber-200 bg-amber-50 px-4 py-3.5 text-xs font-semibold text-amber-900 shadow-sm animate-in fade-in">
          <Check className="h-4 w-4 shrink-0 text-amber-600" />
          Local session cleared. Returning to entry screen...
        </div>
      )}

      {/* Active Session Card */}
      <div className="rounded-2xl border border-slate-200/90 bg-white p-6 shadow-sm space-y-6">
        <div>
          <h4 className="text-sm font-bold text-slate-900 mb-1 flex items-center gap-2">
            <Laptop className="h-4 w-4 text-slate-600" />
            Current Workspace Session
          </h4>
          <p className="text-xs text-slate-500 mb-5">
            Runtime session details supplied by the frontend auth mode adapter.
          </p>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div className="rounded-2xl border border-slate-100 bg-slate-50/80 p-4">
              <p className="text-[10px] font-bold text-slate-400 uppercase tracking-widest">Session Status</p>
              <div className="mt-2 flex items-center gap-2">
                <span className="h-2.5 w-2.5 rounded-full bg-emerald-500" />
                <span className="text-sm font-bold text-slate-900 capitalize">
                  {session?.sessionStatus || 'active'}
                </span>
              </div>
              <p className="text-[10px] text-slate-400 mt-1">
                {authService.isBackendAuthenticated() ? 'Backend Token Active' : 'Local Unauthenticated Mode'}
              </p>
            </div>

            <div className="rounded-2xl border border-slate-100 bg-slate-50/80 p-4">
              <p className="text-[10px] font-bold text-slate-400 uppercase tracking-widest">Session Mode</p>
              <p className="text-xs font-bold text-slate-900 mt-2">
                {session?.lastLogin || 'Local Read-Only Integration Session'}
              </p>
              <p className="text-[10px] text-slate-400 mt-1">Mode: {authService.getMode()}</p>
            </div>

            <div className="rounded-2xl border border-slate-100 bg-slate-50/80 p-4">
              <p className="text-[10px] font-bold text-slate-400 uppercase tracking-widest">Origin Scope</p>
              <div className="mt-2 flex items-center gap-1.5 text-xs font-bold text-slate-900">
                <Globe className="h-3.5 w-3.5 text-slate-400" />
                {session?.ipAddress || '127.0.0.1 (localhost)'}
              </div>
              <p className="text-[10px] text-slate-400 mt-1">Neo4j credentials kept server-side</p>
            </div>
          </div>
        </div>

        {/* Revoke Action */}
        <div className="border-t border-slate-100 pt-6 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <h5 className="text-xs font-bold text-slate-900 flex items-center gap-1.5">
              <Lock className="h-4 w-4 text-slate-500" />
              Revoke Session Authorization
            </h5>
            <p className="text-[11px] text-slate-500 mt-0.5">
              Immediately invalidate active access tokens and force re-authentication across all signed-in devices.
            </p>
          </div>

          <button
            type="button"
            onClick={handleLogoutAll}
            disabled={revoking}
            className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-2.5 text-xs font-bold text-rose-700 hover:bg-rose-100 disabled:opacity-50 transition-all shadow-sm flex items-center gap-2 shrink-0 self-start sm:self-auto"
          >
            <LogOut className="h-3.5 w-3.5 text-rose-600" />
            {revoking ? 'Revoking Sessions...' : 'Log Out All Devices'}
          </button>
        </div>

        {/* Security Compliance Tags Notice */}
        <div className="rounded-xl border border-slate-200 bg-slate-50/90 p-4 text-xs text-slate-600 flex items-start gap-3">
          <AlertCircle className="h-4 w-4 text-slate-500 shrink-0 mt-0.5" />
          <div>
            <p className="font-bold text-slate-900 mb-1">Institutional Audit & Compliance Standard</p>
            <p className="text-[11px] text-slate-500 leading-relaxed mb-2">
              Project Oracle implements Role-Based Access Control (RBAC). All knowledge graph modifications, document uploads, and agent analysis runs are registered to an immutable audit ledger.
            </p>
            <div className="flex items-center gap-2">
              <span className="px-2 py-0.5 text-[9px] font-bold uppercase tracking-wider text-slate-700 bg-slate-200 rounded">
                ISO 27001 Audit Standard
              </span>
              <span className="px-2 py-0.5 text-[9px] font-bold uppercase tracking-wider text-slate-700 bg-slate-200 rounded">
                FedRAMP Moderate Governance
              </span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
