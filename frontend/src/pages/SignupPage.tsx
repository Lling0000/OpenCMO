import { useState, type FormEvent } from "react";
import { Link, Navigate, useNavigate, useSearchParams } from "react-router";
import {
  AlertCircle,
  ArrowLeft,
  ArrowRight,
  Eye,
  EyeOff,
  Github,
  Lock,
  Mail,
  Sparkles,
  UserRound,
} from "lucide-react";
import { useAuth } from "../components/auth/useAuth";
import { useI18n } from "../i18n";
import { LOCALE_LABELS } from "../i18n/locale";

const EMAIL_PATTERN = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;

export function SignupPage() {
  const { t, locale, setLocale } = useI18n();
  const auth = useAuth();
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [name, setName] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const url = params.get("url") || "";
  const next = params.get("next") || (url ? `/console?url=${encodeURIComponent(url)}` : "/console");

  const signupErrorMessage = (code?: string) => {
    switch (code) {
      case "invalid_email":
        return t("trial.errorInvalidEmail");
      case "password_too_short":
        return t("trial.errorPasswordTooShort");
      case "email_exists":
        return t("trial.errorEmailExists");
      case "rate_limited":
        return t("trial.errorRateLimited");
      case "signup_closed":
      case "invite_required":
        return t("trial.errorSignupClosed");
      default:
        return t("trial.authError");
    }
  };

  if (!auth.isLoading && auth.isAuthenticated) {
    return <Navigate to={next} replace />;
  }

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError("");
    const normalizedEmail = email.trim().toLowerCase();
    const trimmedName = name.trim();
    if (!EMAIL_PATTERN.test(normalizedEmail)) {
      setError(t("trial.errorInvalidEmail"));
      return;
    }
    if (password.length < 8) {
      setError(t("trial.errorPasswordTooShort"));
      return;
    }
    setLoading(true);
    const result = await auth.signup(normalizedEmail, password, trimmedName, locale);
    setLoading(false);
    if (!result.ok) {
      setError(signupErrorMessage(result.error));
      return;
    }
    if (result.needsVerification) {
      const verifyParams = new URLSearchParams({
        user_id: String(result.userId),
        email: result.email,
      });
      if (next && next !== "/console") verifyParams.set("next", next);
      navigate(`/verify-email?${verifyParams.toString()}`, { replace: true });
      return;
    }
    navigate(next, { replace: true });
  };

  return (
    <div className="relative flex min-h-screen flex-col bg-[#07111c] text-white bg-hero-spotlight">
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-0 bg-hero-grid [mask-image:radial-gradient(ellipse_75%_55%_at_50%_20%,#000_20%,transparent_80%)]"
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

      <main className="relative z-10 flex flex-1 items-center px-4 pb-16 pt-4 sm:px-6">
        <div className="mx-auto grid w-full max-w-6xl items-center gap-10 lg:grid-cols-[minmax(0,1fr)_440px]">
          <section className="max-w-xl">
            <div className="inline-flex items-center gap-2 rounded-full border border-white/12 bg-white/[0.05] px-3.5 py-1 text-xs font-semibold text-[#e49b76]">
              <Sparkles size={13} />
              {locale === "zh" ? "OpenCMO 免费试用" : "OpenCMO Free Trial"}
            </div>
            <h1 className="font-display text-balance mt-5 text-4xl font-semibold leading-[1.12] tracking-tight text-white sm:text-5xl">
              {t("trial.signupTitle")}
            </h1>
            <p className="mt-5 text-base leading-7 text-white/66 sm:text-lg sm:leading-8">
              {t("trial.signupSubtitle")}
            </p>
            <div className="mt-8 grid gap-3 sm:grid-cols-3">
              {[
                ["trial.limitDays", "14"],
                ["trial.limitProjects", "3"],
                ["trial.limitScans", "3"],
              ].map(([label, value]) => (
                <div
                  key={label}
                  className="rounded-2xl border border-white/10 bg-white/[0.04] p-4 backdrop-blur"
                >
                  <p className="font-display text-3xl font-semibold text-[#f7ecde] tabular-nums">{value}</p>
                  <p className="mt-1.5 text-xs font-medium text-white/60">{t(label as never)}</p>
                </div>
              ))}
            </div>
            <a
              href="https://github.com/Lling0000/OpenCMO"
              target="_blank"
              rel="noreferrer"
              className="mt-8 inline-flex items-center gap-2 text-sm font-semibold text-white/70 transition-colors hover:text-white"
            >
              <Github size={16} />
              {t("trial.githubLink")}
            </a>
          </section>

          <section className="rounded-3xl border border-white/12 bg-[#0b1826]/90 p-7 shadow-[0_28px_90px_rgba(0,0,0,0.48)] backdrop-blur-xl sm:p-8">
            <h2 className="font-display text-2xl font-semibold text-white">{t("trial.createAccount")}</h2>
            <form onSubmit={handleSubmit} noValidate className="mt-6 space-y-4">
              <label className="block">
                <span className="text-xs font-semibold uppercase tracking-[0.12em] text-white/65">
                  {t("trial.email")}
                </span>
                <span className="mt-1.5 flex items-center gap-2.5 rounded-xl border border-white/12 bg-white/[0.04] px-3.5 py-2.5 transition-all focus-within:border-[#c96f45] focus-within:bg-white/[0.07] focus-within:ring-2 focus-within:ring-[#c96f45]/25">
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
                <span className="mt-1 block text-xs text-white/45">{t("trial.emailHint")}</span>
              </label>

              <label className="block">
                <span className="text-xs font-semibold uppercase tracking-[0.12em] text-white/65">
                  {t("trial.password")}
                </span>
                <span className="mt-1.5 flex items-center gap-2.5 rounded-xl border border-white/12 bg-white/[0.04] px-3.5 py-2.5 transition-all focus-within:border-[#c96f45] focus-within:bg-white/[0.07] focus-within:ring-2 focus-within:ring-[#c96f45]/25">
                  <Lock size={16} className="shrink-0 text-white/40" />
                  <input
                    value={password}
                    onChange={(event) => setPassword(event.target.value)}
                    type={showPassword ? "text" : "password"}
                    autoComplete="new-password"
                    minLength={8}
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
                <span className="mt-1 block text-xs text-white/45">{t("trial.passwordHint")}</span>
              </label>

              <label className="block">
                <span className="text-xs font-semibold uppercase tracking-[0.12em] text-white/65">
                  {t("trial.displayName")}
                </span>
                <span className="mt-1.5 flex items-center gap-2.5 rounded-xl border border-white/12 bg-white/[0.04] px-3.5 py-2.5 transition-all focus-within:border-[#c96f45] focus-within:bg-white/[0.07] focus-within:ring-2 focus-within:ring-[#c96f45]/25">
                  <UserRound size={16} className="shrink-0 text-white/40" />
                  <input
                    value={name}
                    onChange={(event) => setName(event.target.value)}
                    autoComplete="name"
                    className="min-w-0 flex-1 bg-transparent text-sm text-white outline-none placeholder:text-white/30"
                  />
                </span>
                <span className="mt-1 block text-xs text-white/45">{t("trial.displayNameHint")}</span>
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

              <p className="text-xs leading-5 text-white/50">{t("trial.instantAccessHint")}</p>

              <button
                type="submit"
                disabled={loading}
                className="mt-2 inline-flex w-full items-center justify-center gap-2 rounded-xl bg-[#f7ecde] px-4 py-3 text-sm font-semibold text-[#081b2b] shadow-[0_8px_24px_rgba(247,236,222,0.16)] transition-all hover:bg-white active:scale-[0.99] disabled:opacity-60"
              >
                {loading ? t("trial.submitting") : t("trial.startTrial")}
                <ArrowRight size={16} />
              </button>
            </form>

            <p className="mt-6 text-center text-sm text-white/55">
              {t("trial.haveAccount")}{" "}
              <Link
                to={url ? `/login?url=${encodeURIComponent(url)}` : "/login"}
                className="font-semibold text-[#f7ecde] underline-offset-4 hover:text-white hover:underline"
              >
                {t("trial.signIn")}
              </Link>
            </p>
          </section>
        </div>
      </main>
    </div>
  );
}
