import { NavLink, useNavigate } from 'react-router-dom';
import {
  Activity, FileText, GitBranch, LayoutDashboard,
  LogOut, MessageSquareText, Settings, X,
} from 'lucide-react';
import { authService } from '../../services/auth';
import type { UserProfile } from '../../types/auth';

const mainItems = [
  { label: 'Overview', to: '/dashboard', icon: LayoutDashboard },
  { label: 'Ask Oracle', to: '/ask', icon: MessageSquareText },
  { label: 'Knowledge Graph', to: '/graph', icon: GitBranch },
  { label: 'Documents', to: '/documents', icon: FileText },
  { label: 'Analysis History', to: '/history', icon: Activity },
];

export function Sidebar({ user, open, onClose }: { user: UserProfile; open: boolean; onClose: () => void }) {
  const navigate = useNavigate();
  const initials = user.name.split(/\s+/).filter(Boolean).slice(0, 2).map((part) => part[0]).join('').toUpperCase() || 'PM';

  const signOut = () => {
    authService.logout();
    navigate('/', { replace: true });
  };

  return (
    <>
      {open && <button className="fixed inset-0 z-30 bg-slate-950/50 lg:hidden" onClick={onClose} aria-label="Close navigation" />}
      <aside className={`fixed inset-y-0 left-0 z-40 flex w-[250px] flex-col bg-[#071a33] text-slate-200 transition-transform lg:static lg:z-auto lg:translate-x-0 ${open ? 'translate-x-0' : '-translate-x-full'}`}>
        <div className="flex items-center justify-between border-b border-white/10 px-5 py-5">
          <div className="flex items-center gap-3">
            <img src="/oracle-logo.png" alt="" className="h-10 w-10 rounded-full object-contain" />
            <div><p className="text-sm font-extrabold tracking-[0.16em] text-white">ORACLE</p><p className="text-[11px] text-slate-400">Project Oracle</p></div>
          </div>
          <button className="rounded p-1 text-slate-400 hover:text-white lg:hidden" onClick={onClose} aria-label="Close menu"><X size={18} /></button>
        </div>
        <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-5" aria-label="Main navigation">
          <p className="px-3 pb-2 text-[10px] font-bold tracking-[0.18em] text-slate-500">WORKPLACE</p>
          {mainItems.map(({ label, to, icon: Icon }) => (
            <NavLink key={to} to={to} onClick={onClose} className={({ isActive }) => `flex items-center gap-3 rounded-lg px-3 py-2.5 text-[13px] font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-300 ${isActive ? 'border-l-2 border-cyan-400 bg-blue-500/20 text-white' : 'text-slate-400 hover:bg-white/5 hover:text-slate-100'}`}>
              <Icon size={17} aria-hidden="true" /><span>{label}</span>
            </NavLink>
          ))}
          <p className="px-3 pb-2 pt-7 text-[10px] font-bold tracking-[0.18em] text-slate-500">SYSTEM</p>
          <NavLink to="/settings" onClick={onClose} className={({ isActive }) => `flex items-center gap-3 rounded-lg px-3 py-2.5 text-[13px] font-medium transition-colors ${isActive ? 'border-l-2 border-cyan-400 bg-blue-500/20 text-white' : 'text-slate-400 hover:bg-white/5 hover:text-slate-100'}`}>
            <Settings size={17} aria-hidden="true" /><span>Settings</span>
          </NavLink>
        </nav>
        <div className="space-y-3 border-t border-white/10 p-4">
          <div className="flex items-center gap-3 rounded-xl border border-white/10 bg-white/[0.04] p-3">
            <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-blue-500 text-xs font-bold text-white">{initials}</div>
            <div className="min-w-0"><p className="truncate text-xs font-semibold text-white">{user.name || 'Project Member'}</p><p className="truncate text-[10px] text-slate-400">Project Member</p></div>
          </div>
          <button onClick={signOut} className="flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-xs font-medium text-slate-300 transition-colors hover:bg-rose-500/10 hover:text-rose-200 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-300">
            <LogOut size={16} aria-hidden="true" />Log out
          </button>
        </div>
      </aside>
    </>
  );
}
