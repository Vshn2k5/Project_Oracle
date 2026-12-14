import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import {
  User, Lock, Eye, EyeOff, ArrowRight, Loader2, Waves, Landmark,
  WalletCards, FileText, Sprout, ShieldCheck, X,
} from 'lucide-react';
import { loginSchema } from '../schemas/authSchema';
import type { LoginFormValues } from '../schemas/authSchema';
import { authService } from '../services/auth';
import type { UserProfile } from '../types/auth';

// ─────────────────────────────────────────────
// Oracle brand mark
// ─────────────────────────────────────────────
const OracleLogo: React.FC<{ dark?: boolean; size?: 'sm' | 'md' | 'lg'; stacked?: boolean }> = ({
  dark = false,
  size = 'md',
  stacked = false,
}) => {
  const iconSize = size === 'sm' ? 'w-9 h-9' : size === 'lg' ? 'w-16 h-16' : 'w-12 h-12';
  const titleSize = size === 'sm' ? 'text-base' : size === 'lg' ? 'text-2xl' : 'text-lg';
  const subSize = size === 'sm' ? 'text-[10px]' : 'text-xs';
  return (
    <div className={`flex ${stacked ? 'flex-col items-center text-center gap-1' : 'items-center gap-2.5'}`}>
      <img src="/oracle-logo.png" alt="" className={`${iconSize} rounded-full object-contain flex-shrink-0 drop-shadow-lg`} />
      <div className="leading-tight">
        <div className={`${titleSize} font-extrabold tracking-widest ${dark ? 'text-white' : 'text-slate-900'}`}>ORACLE</div>
        <div className={`${subSize} font-medium tracking-wide ${dark ? 'text-sky-200' : 'text-slate-500'}`}>Project Oracle</div>
      </div>
    </div>
  );
};

// ─────────────────────────────────────────────
// Success / Info Modal
// ─────────────────────────────────────────────
type ModalType = 'about'|'docs'|'contact'|'forgot-password'|'login-success'|null;
const Modal: React.FC<{type: ModalType; user: UserProfile|null; isPreview: boolean; onClose: ()=>void; onSignOut: ()=>void; onContinue: ()=>void}> = ({type,user,isPreview,onClose,onSignOut,onContinue})=>{
  if(!type) return null;
  return(
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-950/60 backdrop-blur-md"
      onClick={(e)=>{ if(e.target===e.currentTarget) onClose(); }}
    >
      <div
        className="relative w-full max-w-md rounded-2xl shadow-2xl p-8 text-slate-900 border border-white/30"
        style={{ background: 'linear-gradient(135deg, rgba(255,255,255,0.97) 0%, rgba(241,248,255,0.97) 100%)' }}
      >
        <button
          onClick={onClose}
          className="absolute top-4 right-4 w-8 h-8 flex items-center justify-center rounded-full bg-slate-100 hover:bg-slate-200 text-slate-500 hover:text-slate-700 transition-all"
          aria-label="Close"
        >
          <X className="w-4 h-4" />
        </button>

        {type==='login-success'&&user&&(
          <div>
            <div className="flex items-center gap-3 mb-5">
              <div className="w-12 h-12 rounded-xl bg-gradient-to-br from-emerald-400 to-teal-500 text-white flex items-center justify-center shadow-lg shadow-emerald-500/30">
                <ShieldCheck className="w-6 h-6"/>
              </div>
              <div>
                <h3 className="text-lg font-bold text-slate-900">{isPreview ? 'Preview Session Ready' : 'Sign-in Successful'}</h3>
                <p className="text-xs text-emerald-600 font-semibold tracking-wide uppercase">{isPreview ? 'Local preview · credentials not verified' : 'Authenticated with Oracle backend'}</p>
              </div>
            </div>
            <div className="space-y-2.5 text-sm text-slate-600 bg-slate-50 rounded-xl p-4 border border-slate-100">
              <div className="flex justify-between items-center"><span className="text-slate-400 font-medium">User</span><span className="font-semibold text-slate-800">{user.name}</span></div>
              <div className="w-full h-px bg-slate-100"/>
              <div className="flex justify-between items-center"><span className="text-slate-400 font-medium">Account</span><span className="text-sky-600 font-mono text-xs bg-sky-50 px-2 py-0.5 rounded">{user.username}</span></div>
              <div className="w-full h-px bg-slate-100"/>
              <div className="flex justify-between items-center"><span className="text-slate-400 font-medium">Role</span><span className="text-slate-700 font-medium">{user.role}</span></div>
            </div>
            <p className="text-xs text-slate-400 text-center mt-4">{isPreview ? 'Local preview mode accepts any valid username and password. This does not authenticate you with the Oracle backend.' : 'Your credentials were verified by the configured Oracle authentication service.'}</p>
            <div className="flex gap-3 mt-5 justify-end">
              <button onClick={()=>{onSignOut();onClose();}} className="px-4 py-2 text-sm text-rose-500 hover:text-rose-700 font-medium transition-colors">Sign Out</button>
              <button onClick={onContinue} className="px-5 py-2 bg-gradient-to-r from-sky-500 to-blue-600 hover:from-sky-600 hover:to-blue-700 text-white text-sm font-semibold rounded-xl shadow-md shadow-sky-500/25 transition-all">Continue →</button>
            </div>
          </div>
        )}
        {type==='forgot-password'&&(
          <div>
            <div className="w-12 h-12 rounded-xl bg-gradient-to-br from-amber-400 to-orange-500 text-white flex items-center justify-center shadow-lg shadow-amber-500/30 mb-4">
              <Lock className="w-6 h-6"/>
            </div>
            <h3 className="text-lg font-bold mb-2 text-slate-900">Password Recovery</h3>
            <p className="text-sm text-slate-600 mb-5 leading-relaxed">Contact your project administrator to reset your workspace password. They will verify your identity and issue new credentials.</p>
            <button onClick={onClose} className="w-full py-2.5 bg-gradient-to-r from-sky-500 to-blue-600 text-white text-sm font-semibold rounded-xl shadow-md shadow-sky-500/25 hover:shadow-sky-500/40 transition-all">Understood</button>
          </div>
        )}
        {(type==='about'||type==='docs'||type==='contact')&&(
          <div>
            <div className={`w-12 h-12 rounded-xl flex items-center justify-center shadow-lg mb-4 text-white ${
              type==='about' ? 'bg-gradient-to-br from-cyan-400 to-blue-500 shadow-cyan-500/30' :
              type==='docs'  ? 'bg-gradient-to-br from-purple-400 to-indigo-500 shadow-purple-500/30' :
                               'bg-gradient-to-br from-emerald-400 to-teal-500 shadow-emerald-500/30'
            }`}>
              {type==='about' && <Waves className="w-6 h-6"/>}
              {type==='docs'  && <FileText className="w-6 h-6"/>}
              {type==='contact' && <User className="w-6 h-6"/>}
            </div>
            <h3 className="text-lg font-bold mb-2 text-slate-900 capitalize">{type==='docs'?'Documentation':type}</h3>
            {type==='about'&&<p className="text-sm text-slate-600 leading-relaxed">Project Oracle brings flood risk, infrastructure, budgets, and policy into one evidence-based workspace for urban resilience planning.</p>}
            {type==='docs'&&<p className="text-sm text-slate-600 leading-relaxed">Workspace guidance and identity setup details are provided by your project administrator.</p>}
            {type==='contact'&&<p className="text-sm text-slate-600 leading-relaxed">Contact your project administrator for workspace access and support.</p>}
            <button onClick={onClose} className="w-full mt-5 py-2.5 bg-gradient-to-r from-sky-500 to-blue-600 text-white text-sm font-semibold rounded-xl shadow-md shadow-sky-500/25 hover:shadow-sky-500/40 transition-all">Close</button>
          </div>
        )}
      </div>
    </div>
  );
};

// ─────────────────────────────────────────────
// Main App
// ─────────────────────────────────────────────
export const App: React.FC = () => {
  const navigate = useNavigate();
  const [currentUser, setCurrentUser] = useState<UserProfile|null>(() => authService.getCurrentUser());
  const [activeModal, setActiveModal] = useState<ModalType>(null);
  const [showPw, setShowPw] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [apiError, setApiError] = useState<string|null>(null);
  const runtimeMode = authService.getMode();
  const isPreview = runtimeMode === 'preview';
  const isLocalReadOnly = runtimeMode === 'local_integration';

  const { register, handleSubmit, formState: { errors } } = useForm<LoginFormValues>({
    resolver: zodResolver(loginSchema),
    defaultValues: { username:'', password:'', rememberMe:false },
  });

  const onSubmit = async (data: LoginFormValues) => {
    setIsSubmitting(true); setApiError(null);
    try {
      const res = await authService.login(data);
      if(res.success) { setCurrentUser(res.user!); setActiveModal('login-success'); }
      else setApiError(res.error||'Invalid credentials.');
    } catch(e: unknown) { setApiError(e instanceof Error ? e.message : 'An error occurred. Please try again.'); }
    finally { setIsSubmitting(false); }
  };

  const capabilities = [
    { icon: Waves,       title: 'Flood Risk',              desc: 'Assess hazards & vulnerabilities', color: 'text-cyan-300',   border: 'border-cyan-300/40',   bg: 'bg-cyan-300/10'    },
    { icon: Landmark,    title: 'Infrastructure',          desc: 'Assess critical systems',          color: 'text-blue-300',   border: 'border-blue-300/40',   bg: 'bg-blue-300/10'    },
    { icon: WalletCards, title: 'Budget & Finance',        desc: 'Evaluate costs & allocation',      color: 'text-amber-300',  border: 'border-amber-300/40',  bg: 'bg-amber-300/10'   },
    { icon: FileText,    title: 'Policy & Regulations',    desc: 'Check policies & compliance',      color: 'text-purple-300', border: 'border-purple-300/40', bg: 'bg-purple-300/10'  },
    { icon: Sprout,      title: 'Mitigation & Planning',   desc: 'Explore preparedness measures',    color: 'text-emerald-300',border: 'border-emerald-300/40',bg: 'bg-emerald-300/10' },
    { icon: ShieldCheck, title: 'Evidence-Based Decisions',desc: 'Trace decisions to evidence',      color: 'text-sky-200',    border: 'border-sky-200/40',    bg: 'bg-sky-200/10'     },
  ];

  return (
    <div className="relative isolate min-h-screen w-full overflow-hidden bg-[#06162c] font-sans flex flex-col text-white">

      {/* ── BACKGROUND ── */}
      <div aria-hidden="true" className="pointer-events-none fixed inset-0 -z-10">

        {/* SVG sharpening filter */}
        <svg width="0" height="0" style={{ position: 'absolute' }}>
          <defs>
            <filter id="sharpen" x="0" y="0" width="100%" height="100%" colorInterpolationFilters="linearRGB">
              <feGaussianBlur stdDeviation="0.35" result="blurred" />
              <feComposite in="SourceGraphic" in2="blurred" operator="arithmetic" k1="0" k2="1.8" k3="-0.8" k4="0" result="sharpened" />
              <feComponentTransfer in="sharpened">
                <feFuncR type="linear" slope="1.08" intercept="-0.02" />
                <feFuncG type="linear" slope="1.08" intercept="-0.02" />
                <feFuncB type="linear" slope="1.06" intercept="-0.01" />
              </feComponentTransfer>
            </filter>
          </defs>
        </svg>

        {/* Keep the city image visible while adding enough depth for readable text. */}
        <img
          src="/images/oracle-login-bg.png"
          alt=""
          className="absolute inset-0 h-full w-full object-cover object-center"
          style={{
            filter: 'url(#sharpen) brightness(0.82) saturate(1.16) contrast(1.08)',
            transform: 'translateZ(0)',
            willChange: 'transform',
          }}
        />

        {/* Deep blue wash replaces the white haze and keeps the left-side copy legible. */}
        <div
          className="absolute inset-0"
          style={{
            background: 'linear-gradient(105deg, rgba(3,12,29,0.88) 0%, rgba(5,23,49,0.78) 30%, rgba(8,36,68,0.48) 55%, rgba(3,12,29,0.12) 82%)',
          }}
        />

        {/* A subtle dark vignette adds depth without washing out the image. */}
        <div
          className="absolute inset-0"
          style={{
            background: 'linear-gradient(180deg, rgba(2,10,24,0.30) 0%, transparent 28%, transparent 72%, rgba(2,10,24,0.52) 100%)',
          }}
        />
      </div>

      {/* ══════════════ NAVBAR ══════════════ */}
      <header className="w-full max-w-[1920px] mx-auto flex flex-wrap items-center justify-between gap-y-3 px-5 sm:px-8 lg:px-12 2xl:px-16 py-4 sm:py-5 z-20 relative">
        <OracleLogo dark />
        <nav className="w-full sm:w-auto flex items-center justify-between sm:justify-normal gap-4 sm:gap-8">
          {(['About','Documentation','Contact'] as const).map(label=>(
            <button key={label}
              onClick={()=>setActiveModal(label.toLowerCase() as ModalType)}
              className="text-xs sm:text-sm font-semibold text-slate-100 hover:text-cyan-200 transition-colors relative group focus-visible:outline-none"
            >
              {label}
              <span className="absolute -bottom-0.5 left-0 w-0 h-0.5 bg-cyan-300 group-hover:w-full transition-all duration-300"/>
            </button>
          ))}
        </nav>
      </header>

      {/* ══════════════ MAIN TWO-COLUMN ══════════════ */}
      <main className="relative z-10 flex flex-1 w-full max-w-[1920px] mx-auto items-center px-3 sm:px-6 lg:px-12 2xl:px-16 py-4">
        <div className="w-full grid grid-cols-1 xl:grid-cols-[minmax(0,1fr)_440px] items-center gap-8 lg:gap-16 2xl:gap-24">

          {/* ── LEFT PANEL ── */}
          <div className="min-h-[560px] xl:min-h-0 flex flex-col justify-center relative">
            <div className="px-2 sm:px-4 xl:px-0 pt-4 sm:pt-6 pb-4 relative z-10">

              {/* Eyebrow badge */}
              <div className="inline-flex items-center gap-2.5 mb-6 rounded-full px-4 py-2"
                style={{
                  background: 'rgba(8,47,73,0.72)',
                  border: '1px solid rgba(103,232,249,0.38)',
                  backdropFilter: 'blur(8px)',
                }}>
                <span className="w-2 h-2 rounded-full bg-emerald-400 shadow-[0_0_10px_rgba(52,211,153,0.9)] animate-pulse flex-shrink-0" />
                <p className="text-xs sm:text-sm font-bold tracking-[0.16em] text-cyan-100 uppercase">
                  Evidence · Knowledge · Better Decisions
                </p>
              </div>

              {/* Main Headline */}
              <h1
                className="text-4xl sm:text-5xl xl:text-6xl 2xl:text-[4.5rem] font-extrabold text-white tracking-tight leading-[1.06] mb-5"
                style={{ textShadow: '0 3px 20px rgba(2,10,24,0.75)' }}
              >
                From fragmented
                <br />
                information to
                <br />
                <span
                  className="bg-gradient-to-r from-cyan-200 via-sky-300 to-blue-300 bg-clip-text text-transparent"
                  style={{
                    filter: 'drop-shadow(0 2px 12px rgba(2,10,24,0.9))',
                  }}
                >
                  resilient cities.
                </span>
              </h1>

              {/* Description */}
              <p
                className="text-base sm:text-lg font-medium text-slate-100 leading-relaxed max-w-2xl mt-2 mb-8"
                style={{ textShadow: '0 2px 10px rgba(2,10,24,0.85)' }}
              >
                Bring flood risk, infrastructure, budgets, and policy into one evidence-based
                workspace for faster, traceable decisions.
              </p>

              {/* Capability Cards */}
              <div className="grid grid-cols-2 gap-x-6 gap-y-5 max-w-2xl">
                {capabilities.map(({ icon: Icon, title, desc, color, border, bg }) => (
                  <div key={title} className="flex items-start gap-3 group">
                    <div
                      className={`w-12 h-12 rounded-xl border ${border} ${bg} ${color} flex items-center justify-center shrink-0 group-hover:scale-110 transition-transform duration-200`}
                      style={{ boxShadow: '0 2px 16px rgba(0,0,0,0.22), 0 1px 4px rgba(255,255,255,0.5) inset' }}
                    >
                      <Icon className="w-5 h-5" aria-hidden="true"/>
                    </div>
                    <div className="pt-0.5">
                      <h4
                        className="text-sm font-extrabold text-white leading-tight mb-0.5"
                        style={{ textShadow: '0 2px 8px rgba(2,10,24,0.85)' }}
                      >{title}</h4>
                      <p
                        className="text-xs font-medium text-slate-200 leading-snug"
                        style={{ textShadow: '0 1px 6px rgba(2,10,24,0.85)' }}
                      >{desc}</p>
                    </div>
                  </div>
                ))}
              </div>

              {/* Tagline */}
              <div
                className="mt-9 pl-5"
                style={{
                  borderLeft: '4px solid',
                  borderImage: 'linear-gradient(180deg, #2563eb, #38bdf8) 1',
                }}
              >
                <p
                className="text-white font-extrabold text-base sm:text-xl leading-tight"
                style={{ textShadow: '0 2px 8px rgba(2,10,24,0.85)' }}
                >Better decisions. More resilient communities.</p>
                <p
                className="text-cyan-200 text-xs font-bold tracking-[0.22em] uppercase mt-2"
                >Project Oracle</p>
              </div>
            </div>
          </div>

          {/* ── RIGHT PANEL — Glassmorphism Login Card ── */}
          <div className="min-w-0 w-full max-w-[440px] mx-auto xl:mx-0 xl:ml-auto relative z-10">
            {/* Ambient glow behind card */}
            <div
              className="absolute -inset-6 rounded-3xl -z-10 opacity-60 blur-3xl"
              style={{ background: 'radial-gradient(ellipse, rgba(14,165,233,0.20) 0%, transparent 70%)' }}
            />

            <div
              className="w-full rounded-2xl border overflow-hidden"
              style={{
                background: 'linear-gradient(155deg, rgba(7,25,49,0.96) 0%, rgba(8,38,67,0.94) 100%)',
                backdropFilter: 'blur(20px) saturate(1.8)',
                WebkitBackdropFilter: 'blur(20px) saturate(1.8)',
                borderColor: 'rgba(103,232,249,0.24)',
                boxShadow: '0 24px 60px -10px rgba(2,10,24,0.62), 0 2px 12px rgba(14,165,233,0.16), 0 0 0 1px rgba(255,255,255,0.08) inset',
              }}
            >
              {/* Accent gradient bar at top */}
              <div className="h-[3px] w-full bg-gradient-to-r from-cyan-400 via-sky-500 to-blue-600" />

              <div className="px-7 py-8 sm:px-8 sm:py-9">

                {/* Card Header */}
                <div className="mb-7 text-center">
                  <div className="mb-4 flex justify-center">
                    <div className="relative">
                      <div
                        className="absolute -inset-3 rounded-full blur-xl opacity-50"
                        style={{ background: 'radial-gradient(circle, rgba(14,165,233,0.6) 0%, transparent 70%)' }}
                      />
                      <img
                        src="/oracle-logo.png"
                        alt="Oracle Logo"
                        className="relative w-14 h-14 rounded-full object-contain drop-shadow-[0_4px_16px_rgba(14,165,233,0.4)]"
                      />
                    </div>
                  </div>
                  <h2 className="text-2xl font-bold text-white tracking-tight">Welcome Back</h2>
                  <p className="text-sm text-slate-300 mt-1.5">Sign in to your Oracle workspace</p>

                  {/* Secure badge */}
                  <div
                    className={`inline-flex items-center gap-2 mt-4 rounded-full px-3 py-1.5 text-xs font-semibold border ${
                      isPreview
                        ? 'text-amber-100 border-amber-300/30'
                        : isLocalReadOnly
                          ? 'text-sky-100 border-sky-300/30'
                          : 'text-emerald-200 border-emerald-300/30'
                    }`}
                    style={{
                      background: isPreview
                        ? 'rgba(245,158,11,0.12)'
                        : isLocalReadOnly
                          ? 'rgba(14,165,233,0.14)'
                          : 'rgba(16,185,129,0.12)',
                    }}
                  >
                    <ShieldCheck className="h-3.5 w-3.5" />
                    {isPreview
                      ? 'Local preview · not authenticated'
                      : isLocalReadOnly
                        ? 'Local read-only mode · localhost development'
                        : 'Authorized institutional access'}
                  </div>
                </div>

                {isPreview && <div className="mb-5 rounded-xl border border-amber-300/25 bg-amber-400/[0.08] px-3.5 py-3 text-xs leading-relaxed text-amber-100">
                  Preview sign-in is enabled with illustrative mock data. Enter any valid username and password to explore the UI; this does not verify credentials or access live AuraDB data.
                </div>}

                {isLocalReadOnly && <div className="mb-5 rounded-xl border border-sky-300/30 bg-sky-400/[0.10] px-3.5 py-3 text-xs leading-relaxed text-sky-100">
                  <p className="font-semibold text-white">Local Integration Mode Active</p>
                  <p className="mt-1">Connects read-only to your local FastAPI server and AuraDB knowledge graph without fabricating backend authentication tokens.</p>
                  <button
                    type="button"
                    onClick={() => navigate('/dashboard', { replace: true })}
                    className="mt-2.5 w-full rounded-lg bg-white/15 px-3 py-2 text-xs font-bold text-white transition hover:bg-white/25"
                  >
                    Enter Local Read-Only Workspace →
                  </button>
                </div>}

                {/* Error Banner */}
                {apiError && (
                  <div
                    className="mb-5 p-3.5 rounded-xl flex items-start gap-2.5 text-sm border border-rose-400/25"
                    style={{ background: 'rgba(239,68,68,0.12)' }}
                  >
                    <div className="w-2 h-2 rounded-full bg-rose-400 mt-1.5 flex-shrink-0 shadow-[0_0_6px_rgba(248,113,113,0.8)]"/>
                    <span className="text-rose-300">{apiError}</span>
                  </div>
                )}

                {/* Form */}
                <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>

                  {/* Username */}
                  <div>
                    <label htmlFor="username"                     className="block text-sm font-semibold text-slate-100 mb-1.5">
                      Email or Username
                    </label>
                    <div className="relative">
                      <User className="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400 w-[17px] h-[17px]" />
                      <input
                        id="username" type="text" autoComplete="username"
                        {...register('username')}
                        placeholder="Enter your email or username"
                        className={`w-full pl-10 pr-4 py-3 text-sm rounded-xl border outline-none transition-all text-white placeholder:text-slate-500 font-medium
                          ${errors.username
                            ? 'border-rose-400/50 focus:border-rose-400 focus:ring-2 focus:ring-rose-400/20'
                            : 'border-white/10 focus:border-sky-400/60 focus:ring-2 focus:ring-sky-400/15 hover:border-white/20'
                          }`}
                        style={{ background: 'rgba(255,255,255,0.07)' }}
                      />
                    </div>
                    {errors.username && <p className="mt-1.5 text-xs text-rose-400 font-medium">{errors.username.message}</p>}
                  </div>

                  {/* Password */}
                  <div>
                    <label htmlFor="password"                     className="block text-sm font-semibold text-slate-100 mb-1.5">
                      Password
                    </label>
                    <div className="relative">
                      <Lock className="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400 w-[17px] h-[17px]" />
                      <input
                        id="password" type={showPw?'text':'password'} autoComplete="current-password"
                        {...register('password')}
                        placeholder="Enter your password"
                        className={`w-full pl-10 pr-11 py-3 text-sm rounded-xl border outline-none transition-all text-white placeholder:text-slate-500 font-medium
                          ${errors.password
                            ? 'border-rose-400/50 focus:border-rose-400 focus:ring-2 focus:ring-rose-400/20'
                            : 'border-white/10 focus:border-sky-400/60 focus:ring-2 focus:ring-sky-400/15 hover:border-white/20'
                          }`}
                        style={{ background: 'rgba(255,255,255,0.07)' }}
                      />
                      <button type="button" onClick={()=>setShowPw(!showPw)}
                        className="absolute right-3.5 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-200 transition-colors"
                        aria-label={showPw?'Hide password':'Show password'}>
                        {showPw ? <EyeOff className="w-[18px] h-[18px]"/> : <Eye className="w-[18px] h-[18px]"/>}
                      </button>
                    </div>
                    {errors.password && <p className="mt-1.5 text-xs text-rose-400 font-medium">{errors.password.message}</p>}
                  </div>

                  {/* Remember + Forgot */}
                  <div className="flex items-center justify-between pt-0.5">
                    <label className="flex items-center gap-2 cursor-pointer select-none group">
                      <input type="checkbox" {...register('rememberMe')}
                        className="w-4 h-4 rounded border-white/20 accent-sky-500 cursor-pointer"
                      />
                      <span className="text-sm text-slate-200 group-hover:text-white transition-colors">Remember me</span>
                    </label>
                    <button type="button" onClick={()=>setActiveModal('forgot-password')}
                      className="text-sm font-semibold text-sky-400 hover:text-sky-300 transition-colors underline-offset-2 hover:underline">
                      Forgot password?
                    </button>
                  </div>

                  {/* Sign In Button */}
                  <button
                    type="submit"
                    disabled={isSubmitting}
                    className="w-full py-3.5 mt-1 rounded-xl font-bold text-base text-white flex items-center justify-center gap-2.5 transition-all duration-200 relative overflow-hidden disabled:opacity-60 disabled:cursor-not-allowed focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-sky-400/40 group"
                    style={{
                      background: 'linear-gradient(135deg, #0ea5e9 0%, #2563eb 100%)',
                      boxShadow: '0 8px 28px -6px rgba(14,165,233,0.55), 0 0 0 1px rgba(255,255,255,0.12) inset',
                    }}
                  >
                    {/* Hover shimmer */}
                    <span className="absolute inset-0 bg-white/0 group-hover:bg-white/10 transition-colors duration-200 rounded-xl" />
                    {isSubmitting
                      ? <><Loader2 className="w-5 h-5 animate-spin relative z-10"/><span className="relative z-10">Authenticating...</span></>
                      : <><span className="relative z-10">Sign In</span><ArrowRight className="w-5 h-5 relative z-10 group-hover:translate-x-0.5 transition-transform duration-200"/></>
                    }
                  </button>
                </form>

                {/* Divider */}
                <div className="flex items-center gap-3 my-5">
                  <div className="flex-1 h-px" style={{ background: 'rgba(255,255,255,0.16)' }} />
                  <span className="text-xs text-slate-300 font-medium tracking-wide">secured access</span>
                  <div className="flex-1 h-px" style={{ background: 'rgba(255,255,255,0.16)' }} />
                </div>

                {/* Footer Info */}
                <div
                  className="rounded-xl p-3.5 flex items-center gap-3 border"
                  style={{ background: 'rgba(255,255,255,0.06)', borderColor: 'rgba(255,255,255,0.14)' }}
                >
                  <div
                    className="w-8 h-8 rounded-lg flex items-center justify-center shrink-0"
                    style={{ background: 'rgba(14,165,233,0.18)', border: '1px solid rgba(103,232,249,0.28)' }}
                  >
                    <ShieldCheck className="w-4 h-4 text-sky-400"/>
                  </div>
                  <div>
                    <p className="text-xs font-semibold text-slate-100">Authorized Institutional Access</p>
                    <p className="text-xs text-slate-300 leading-snug mt-0.5">Access restricted to authorized project users.</p>
                  </div>
                </div>

              </div>
            </div>
          </div>

        </div>
      </main>

      {/* ══════════════ MODAL ══════════════ */}
      <Modal
        type={activeModal}
        user={currentUser}
        isPreview={isPreview}
        onClose={()=>setActiveModal(null)}
        onSignOut={()=>{authService.logout();setCurrentUser(null);navigate('/',{replace:true});}}
        onContinue={()=>{setActiveModal(null);navigate('/dashboard',{replace:true});}}
      />
    </div>
  );
};

export default App;
