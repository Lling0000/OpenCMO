import { useState, type FormEvent } from "react";
import { Link, Navigate, useNavigate, useSearchParams } from "react-router";
import { AlertCircle, ArrowLeft, ArrowRight, Eye, EyeOff, Lock, Mail, Sparkles } from "lucide-react";
import { useAuth } from "../components/auth/useAuth";
import { useI18n } from "../i18n";
import { LOCALE_LABELS } from "../i18n/locale";
import { resendVerificationCode } from "../api/auth";

export function LoginPage() {
  const { t, locale, setLocale } = useI18n();
  const auth = useAuth();
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const url = params.get("url") || "";
  const next = params.get("next") || (url ? `/console?url=${encodeURIComponent(url)}` : "/console");

  if (!auth.isLoading && auth.isAuthenticated) {
    return <Navigate to={next} replace />;
  }

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError("");
    setLoading(true);
    const result = await auth.login(email, password);
    setLoading(false);
    if (result.ok) {
      navigate(next, { replace: true });
      return;
    }
    if (result.error === "email_not_verified" && result.userId) {
      const verifyParams = new URLSearchParams({
        user_id: String(result.userId),
        email: result.email ?? email,
      });
      if (next && next !== "/console") verifyParams.set("next", next);
      void resendVerificationCode({ user_id: result.userId, locale }).catch(() => undefined);
      navigate(`/verify-email?${verifyParams.toString()}`, { replace: true });
      return;
    }
    setError(t("trial.authError"));
  };

  return (
    <div className="relative flex min-h-screen flex-col bg-[#07111c] text-white bg-hero-spotlight">
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-0 bg-hero-grid [mask-image:radial-gradient(ellipse_70%_55%_at_50%_20%,#000_20%,transparent_80%)]"
      />

      <header className="relative z-10 mx-auto flex w-full max-w-6xl items-center justify-between px-4 py-5 sm:px-6">
        <Link to="/" className="group inline-flex items-center gap-2.5 text-white">
          <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-[#d97c52] to-[#b85a32] text-white shadow-[0_8px_24px_rgba(201,111,69,0.3)] transition-transform group-hover:scale-105">
            <Sparkles size={16} />
          </span>
          <span className="font-display text-base font-semibold tracking-tight">aidCMO</span>
        </Link>

        <div className="flex items-center gap-3">
          <div className="inline-flex items-center rounded-full border border-white/12 bg-white/[0.05] p-0.5 text-xs font-semibold">
            {(["zh", "en"] as const).map((code) => (
              <button
                key={code}
                type="button"
                onClick={() => setLocale(code)}
                className={`rounded-full px-2.5 py-1 transition-colors ${
                  (locale === "zh" ? "zh" : "en") === code
                    ? "bg-white/18 text-white"
                    : "text-white/55 hover:text-white/85"
                }`}
              >
                {LOCALE_LABELS[code]}
              </button>
            ))}
          </div>
          <Link
            to="/"
            className="hidden items-center gap-1.5 text-xs font-medium text-white/60 transition-colors hover:text-white sm:inline-flex"
          >
            <ArrowLeft size={14} />
            aidcmo.com
          </Link>
        </div>
      </header>

      <main className="relative z-10 flex flex-1 items-center justify-center px-4 pb-16 pt-4">
        <section className="w-full max-w-md rounded-3xl border border-white/12 bg-[#0b1826]/90 p-7 shadow-[0_28px_90px_rgba(0,0,0,0.48)] backdrop-blur-xl sm:p-8">
          <div className="inline-flex items-center gap-1.5 rounded-full border border-white/10 bg-white/[0.05] px-3 py-1 text-[11px] font-semibold tracking-wide text-[#e49b76]">
            {locale === "zh" ? "OpenCMO 增长控制台" : "OpenCMO Console"}
          </div>
          <h1 className="font-display mt-4 text-3xl font-semibold tracking-tight text-white">
            {t("trial.loginTitle")}
          </h1>
          <p className="mt-2 text-sm leading-6 text-white/62">{t("trial.loginSubtitle")}</p>

          <form onSubmit={handleSubmit} className="mt-7 space-y-4">
            <label className="block">
              <span className="text-xs font-semibold uppercase tracking-[0.12em] text-white/65">
                {t("trial.email")}
              </span>
              <span className="mt-2 flex items-center gap-2.5 rounded-xl border border-white/12 bg-white/[0.04] px-3.5 py-3 transition-all focus-within:border-[#c96f45] focus-within:bg-white/[0.07] focus-within:ring-2 focus-within:ring-[#c96f45]/25">
                <Mail size={16} className="shrink-0 text-white/40" />
                <input
                  value={email}
                  onChange={(event) => setEmail(event.target.value)}
                  type="email"
                  autoComplete="email"
                  placeholder="name@company.com"
                  required
                  className="min-w-0 flex-1 bg-transparent text-sm text-white outline-none placeholder:text-white/30"
                />
              </span>
            </label>

            <label className="block">
              <span className="text-xs font-semibold uppercase tracking-[0.12em] text-white/65">
                {t("trial.password")}
              </span>
              <span className="mt-2 flex items-center gap-2.5 rounded-xl border border-white/12 bg-white/[0.04] px-3.5 py-3 transition-all focus-within:border-[#c96f45] focus-within:bg-white/[0.07] focus-within:ring-2 focus-within:ring-[#c96f45]/25">
                <Lock size={16} className="shrink-0 text-white/40" />
                <input
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                  type={showPassword ? "text" : "password"}
                  autoComplete="current-password"
                  required
                  className="min-w-0 flex-1 bg-transparent text-sm text-white outline-none placeholder:text-white/30"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((prev) => !prev)}
                  aria-label={showPassword ? "Hide password" : "Show password"}
                  className="shrink-0 text-white/45 transition-colors hover:text-white/80"
                >
                  {showPassword ? <EyeOff size={16} /> : <Eye size={16} />}
                </button>
              </span>
            </label>

            {error ? (
              <div
                role="alert"
                className="flex items-start gap-2 rounded-xl border border-rose-400/25 bg-rose-500/10 px-3.5 py-2.5 text-xs leading-5 text-rose-200"
              >
                <AlertCircle size={15} className="mt-0.5 shrink-0 text-rose-400" />
                <span>{error}</span>
              </div>
            ) : null}

            <button
              type="submit"
              disabled={loading}
              className="mt-2 inline-flex w-full items-center justify-center gap-2 rounded-xl bg-[#f7ecde] px-4 py-3 text-sm font-semibold text-[#081b2b] shadow-[0_8px_24px_rgba(247,236,222,0.16)] transition-all hover:bg-white active:scale-[0.99] disabled:opacity-60"
            >
              {loading ? t("trial.submitting") : t("trial.signIn")}
              <ArrowRight size={16} />
            </button>
          </form>

          <p className="mt-6 text-center text-sm text-white/55">
            {t("trial.needAccount")}{" "}
            <Link
              to={url ? `/signup?url=${encodeURIComponent(url)}` : "/signup"}
              className="font-semibold text-[#f7ecde] underline-offset-4 hover:text-white hover:underline"
            >
              {t("trial.startTrial")}
            </Link>
          </p>
        </section>
      </main>
    </div>
  );
}
