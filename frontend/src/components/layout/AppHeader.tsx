import { useEffect, useRef, useState } from 'react';
import { Activity, Bell, Check, CircleAlert, LogOut, Menu, X } from 'lucide-react';
import { Link, useNavigate } from 'react-router-dom';
import type { UserProfile } from '../../types/auth';
import type { DashboardActivity, SystemStatus } from '../../types/dashboard';
import { authService } from '../../services/auth';

const serviceLabels: Record<keyof SystemStatus, string> = {
  documentProcessing: 'Document Processing',
  knowledgeGraph: 'Knowledge Graph',
  retrievalServices: 'Retrieval Services',
  aiAgents: 'AI Agents',
  verificationEngine: 'Verification Engine',
};

export function AppHeader({ user, onMenuClick, section = 'Overview', activities = [], systemStatus, isLoading = false, hasError = false, showLogout = true }: {
  user: UserProfile;
  onMenuClick: () => void;
  section?: string;
  activities?: DashboardActivity[];
  systemStatus?: SystemStatus;
  isLoading?: boolean;
  hasError?: boolean;
  showLogout?: boolean;
}) {
  const navigate = useNavigate();
  const [notificationsOpen, setNotificationsOpen] = useState(false);
  const [readNotifications, setReadNotifications] = useState<Set<string>>(() => new Set());
  const notificationRef = useRef<HTMLDivElement>(null);
  const initials = user.name.split(/\s+/).filter(Boolean).slice(0, 2).map((part) => part[0]).join('').toUpperCase() || 'PM';
  const serviceIssues = systemStatus
    ? (Object.entries(systemStatus) as [keyof SystemStatus, SystemStatus[keyof SystemStatus]][])
      .filter(([, status]) => status === 'degraded' || status === 'unavailable')
      .map(([key, status]) => ({
        kind: 'service' as const,
        id: `service:${key}:${status}`,
        title: `${serviceLabels[key]} ${status}`,
        detail: 'Check the current service status.',
      }))
    : [];
  const activityNotifications = activities.map((activity) => ({
    kind: 'activity' as const,
    id: `activity:${activity.id}`,
    title: activity.label,
    detail: activity.detail,
    activity,
  }));
  const notifications = [...serviceIssues, ...activityNotifications];
  const unreadCount = notifications.filter((notification) => !readNotifications.has(notification.id)).length;

  useEffect(() => {
    if (!notificationsOpen) return;
    const closeOnOutsideClick = (event: MouseEvent) => {
      if (event.target instanceof Node && !notificationRef.current?.contains(event.target)) setNotificationsOpen(false);
    };
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setNotificationsOpen(false);
    };
    document.addEventListener('mousedown', closeOnOutsideClick);
    document.addEventListener('keydown', closeOnEscape);
    return () => {
      document.removeEventListener('mousedown', closeOnOutsideClick);
      document.removeEventListener('keydown', closeOnEscape);
    };
  }, [notificationsOpen]);

  const markAsRead = (id: string) => {
    setReadNotifications((current) => new Set(current).add(id));
  };

  const markAllAsRead = () => {
    setReadNotifications((current) => new Set([...current, ...notifications.map(({ id }) => id)]));
  };

  const signOut = () => {
    authService.logout();
    navigate('/', { replace: true });
  };

  return (
    <header className="flex min-h-[68px] items-center justify-between gap-4 border-b border-slate-200 bg-white px-4 sm:px-7 dark:border-[#294663] dark:bg-[#0d233a]">
      <div className="flex min-w-0 items-center gap-3">
        <button onClick={onMenuClick} className="rounded-lg p-2 text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800 lg:hidden" aria-label="Open navigation"><Menu size={19} /></button>
        <p className="truncate text-[10px] font-bold tracking-[0.15em] text-slate-500 dark:text-slate-400 sm:text-xs">WORKSPACE <span className="px-1 text-slate-300 dark:text-slate-600">›</span> <span className="text-blue-700 dark:text-sky-300">{section.toUpperCase()}</span></p>
      </div>
      <div className="flex items-center gap-2 sm:gap-4">
        <div className="relative" ref={notificationRef}>
          <button
            type="button"
            aria-label={unreadCount ? `Notifications, ${unreadCount} unread` : 'Notifications'}
            aria-expanded={notificationsOpen}
            aria-haspopup="dialog"
            onClick={() => setNotificationsOpen((open) => !open)}
            className={`relative rounded-lg p-2 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-500 ${notificationsOpen ? 'bg-blue-50 text-blue-700' : 'text-slate-500 hover:bg-slate-100'}`}
          >
            <Bell size={18} />
            {unreadCount > 0 && <span className="absolute right-1.5 top-1.5 flex h-4 min-w-4 items-center justify-center rounded-full bg-rose-500 px-1 text-[8px] font-bold text-white" aria-hidden="true">{unreadCount > 9 ? '9+' : unreadCount}</span>}
          </button>
          {notificationsOpen && <section role="dialog" aria-label="Notifications" className="absolute right-0 top-12 z-50 w-[min(360px,calc(100vw-2rem))] overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-[0_18px_50px_rgba(15,23,42,0.18)] dark:border-slate-700 dark:bg-slate-900">
            <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3.5 dark:border-slate-700">
              <div><h2 className="text-sm font-bold text-slate-900 dark:text-white">Notifications</h2><p className="mt-0.5 text-[10px] text-slate-500 dark:text-slate-400">{unreadCount ? `${unreadCount} unread update${unreadCount === 1 ? '' : 's'}` : 'You are all caught up'}</p></div>
              <div className="flex items-center gap-1">
                {unreadCount > 0 && <button type="button" onClick={markAllAsRead} className="rounded-lg px-2 py-1.5 text-[10px] font-semibold text-blue-700 hover:bg-blue-50">Mark all read</button>}
                <button type="button" onClick={() => setNotificationsOpen(false)} aria-label="Close notifications" className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700"><X size={15} /></button>
              </div>
            </div>
            <div className="max-h-[min(420px,65vh)] overflow-y-auto">
              {isLoading ? <p className="px-4 py-8 text-center text-xs text-slate-500">Loading workspace updates…</p>
                : hasError ? <div className="px-4 py-8 text-center"><CircleAlert size={20} className="mx-auto mb-2 text-rose-500" /><p className="text-xs font-semibold text-slate-800">Updates unavailable</p><p className="mt-1 text-[10px] text-slate-500">Dashboard data could not be loaded.</p></div>
                : notifications.length ? <ul className="divide-y divide-slate-100">
                  {notifications.map((notification) => {
                    const content = <span className="flex min-w-0 flex-1 items-start gap-3">
                      <span className={`mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg ${notification.kind === 'service' ? 'bg-amber-50 text-amber-700' : 'bg-blue-50 text-blue-700'}`}>
                        {notification.kind === 'service' ? <CircleAlert size={15} /> : <Activity size={15} />}
                      </span>
                      <span className="min-w-0 flex-1">
                        <span className="block text-xs font-semibold leading-4 text-slate-800">{notification.title}</span>
                        <span className="mt-0.5 block text-[10px] leading-4 text-slate-500">{notification.detail}</span>
                        {notification.kind === 'activity' && <time className="mt-1 block text-[9px] text-slate-400">{notification.activity.occurredAt}</time>}
                      </span>
                      {!readNotifications.has(notification.id) && <span className="mt-2 h-2 w-2 shrink-0 rounded-full bg-blue-600" aria-label="Unread" />}
                    </span>;
                    return <li key={notification.id}>
                      {notification.kind === 'activity'
                        ? <Link to="/history" onClick={() => { markAsRead(notification.id); setNotificationsOpen(false); }} className="flex w-full items-center px-4 py-3 text-left transition-colors hover:bg-slate-50">{content}</Link>
                        : <button type="button" onClick={() => markAsRead(notification.id)} className="flex w-full items-center px-4 py-3 text-left transition-colors hover:bg-slate-50">{content}</button>}
                    </li>;
                  })}
                </ul>
                : <div className="flex flex-col items-center px-5 py-9 text-center">
                  <span className="mb-3 flex h-10 w-10 items-center justify-center rounded-full bg-emerald-50 text-emerald-600"><Check size={19} /></span>
                  <p className="text-xs font-semibold text-slate-800">You&apos;re all caught up</p>
                  <p className="mt-1 max-w-[230px] text-[10px] leading-relaxed text-slate-500">Backend activity and service alerts will show up here when available.</p>
                </div>}
            </div>
            <div className="border-t border-slate-100 bg-slate-50/70 px-4 py-2 text-[9px] text-slate-500">Updates are based on dashboard backend data.</div>
          </section>}
        </div>
        {showLogout && <button
          type="button"
          onClick={signOut}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-2.5 py-2 text-[10px] font-semibold text-slate-600 transition-colors hover:border-rose-200 hover:bg-rose-50 hover:text-rose-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-500 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-rose-950/50 dark:hover:text-rose-300 sm:px-3 sm:text-xs"
        >
          <LogOut size={14} aria-hidden="true" />
          <span>Log out</span>
        </button>}
        <div className="flex h-8 w-8 items-center justify-center rounded-full bg-blue-100 text-[11px] font-bold text-blue-800 dark:bg-blue-950 dark:text-blue-200" aria-label={`Signed in as ${user.name}`}>{initials}</div>
      </div>
    </header>
  );
}
