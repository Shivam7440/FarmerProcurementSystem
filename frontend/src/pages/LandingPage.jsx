import { useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Activity,
  ArrowRight,
  BarChart3,
  Bell,
  Building2,
  CalendarCheck2,
  CheckCircle2,
  Clock,
  CreditCard,
  Database,
  FileSpreadsheet,
  Lock,
  MapPin,
  Menu,
  Printer,
  Radio,
  Scale,
  ShieldCheck,
  Sprout,
  Tags,
  Ticket,
  Users,
  Wheat,
  X,
} from 'lucide-react';

import Button from '../components/common/Button';
import { useAuth } from '../hooks/useAuth';
import { usePageTitle } from '../hooks/usePageTitle';
import { ROLE_HOME_ROUTE } from '../utils/constants';

const WORKFLOW_STEPS = [
  {
    step: '01',
    title: 'Book Mandi Slot',
    description:
      'Choose an active procurement centre, inspect remaining capacity, and reserve a time slot with an atomic token like LDH-1201-007.',
    statusLabel: 'Confirmed',
    icon: CalendarCheck2,
  },
  {
    step: '02',
    title: 'Check In & Track Live',
    description:
      'Check in when the window opens and watch your real-time queue position and 30-day average ETA update over WebSockets.',
    statusLabel: 'Waiting',
    icon: Radio,
  },
  {
    step: '03',
    title: 'Counter Call & Service',
    description:
      'Centre staff atomically advance the queue with Call Next, handle No-Show exceptions, and mark active counter service.',
    statusLabel: 'Called → Serving',
    icon: Clock,
  },
  {
    step: '04',
    title: 'Verified Procurement',
    description:
      'Staff record crop, quantity, and MSP-bounded rate with server-side Decimal precision to complete the booking and issue a receipt.',
    statusLabel: 'Completed',
    icon: Scale,
  },
  {
    step: '05',
    title: 'Installments & Receipt',
    description:
      'Track full or partial settlement entries across UPI, Bank Transfer, Cash, or Cheque and print official receipts anytime.',
    statusLabel: 'Pending → Paid',
    icon: Printer,
  },
];

const CORE_FEATURES = [
  {
    icon: Ticket,
    title: 'Atomic Booking & Overlap Guards',
    description:
      'Prevents overbooking and overlapping time slots across centres while enforcing a 2-hour farmer cancellation cutoff.',
  },
  {
    icon: Bell,
    title: 'Live Queue & Instant Alerts',
    description:
      'Django Channels and Redis push queue snapshots, turn-called banners, and notification updates with zero page refresh.',
  },
  {
    icon: Tags,
    title: 'MSP Reference Crop Pricing',
    description:
      'Admins publish effective-dated reference prices per crop and unit while preserving historical pricing on completed records.',
  },
  {
    icon: CreditCard,
    title: 'Installment Payment Ledger',
    description:
      'Record multiple installments per procurement with server-side balance checks, transaction IDs, and idempotency protection.',
  },
  {
    icon: FileSpreadsheet,
    title: 'Analytics & One-Click CSV Exports',
    description:
      'Monitor daily volume, monthly trends, crop distribution, centre performance, and registration growth with instant CSV downloads.',
  },
  {
    icon: ShieldCheck,
    title: 'Role Security & Audit Trail',
    description:
      'Rotating JWT sessions with token blacklisting, centre-scoped staff access, login rate limiting, and immutable audit logs.',
  },
];

const ROLE_PORTALS = [
  {
    role: 'Farmer Portal',
    badge: 'Self-Service Access',
    icon: Users,
    accentClass: 'bg-lime text-forest-dark',
    highlights: [
      'Register once and sign in via email or 10-digit phone number',
      'Browse active centres and book available time slots online',
      'Track live token position, currently serving counter, and ETA',
      'View procurement history, payment installments, and printable receipts',
      'Receive real-time alerts for confirmations, calls, and settlements',
    ],
    ctaLabel: 'Register as Farmer',
    ctaTo: '/register',
  },
  {
    role: 'Staff Portal',
    badge: 'Centre-Scoped Operations',
    icon: Building2,
    accentClass: 'bg-forest text-lime',
    highlights: [
      'Monitor daily slot occupancy, waiting counts, and centre totals',
      'Operate Live Queue Control: Check In All, Call Next, Serve, No-Show',
      'Create overlap-free slots and manage assigned mandi schedules',
      'Record scheduled or walk-in crop procurements with MSP guardrails',
      'Log installment payments, export CSVs, and search Farmer Directory',
    ],
    ctaLabel: 'Staff Sign In',
    ctaTo: '/login',
  },
  {
    role: 'Admin Control Center',
    badge: 'System Oversight',
    icon: BarChart3,
    accentClass: 'bg-forest-dark text-lime',
    highlights: [
      'View cross-centre Recharts analytics and completion rate KPIs',
      'Create staff accounts and assign them to specific mandi centres',
      'Activate or deactivate user accounts with immediate session enforcement',
      'Manage MSP crop price tables with effective dates and full history',
      'Inspect immutable audit logs and export system-wide reports to CSV',
    ],
    ctaLabel: 'Admin Sign In',
    ctaTo: '/login',
  },
];

const MANDI_CENTRES = [
  { code: 'LDH', name: 'Ludhiana Grain Mandi', district: 'Ludhiana', hours: '08:00 – 18:00' },
  { code: 'JLD', name: 'Jalandhar Krishi Kendra', district: 'Jalandhar', hours: '08:00 – 18:00' },
  { code: 'ASR', name: 'Amritsar Bhagtanwala Mandi', district: 'Amritsar', hours: '08:00 – 18:00' },
  { code: 'PTL', name: 'Patiala Anaj Mandi', district: 'Patiala', hours: '08:00 – 18:00' },
];

const SUPPORTED_CROPS = ['Wheat', 'Paddy', 'Mustard', 'Maize', 'Cotton'];

const TECH_STACK = [
  { label: 'Backend API', value: 'Django 6.1 & DRF + Swagger (/api/docs/)' },
  { label: 'Database', value: 'MongoDB Community Server via PyMongo' },
  { label: 'Real-Time Layer', value: 'Django Channels (Daphne ASGI) + Redis' },
  { label: 'Frontend UI', value: 'React 19, Vite, Tailwind CSS v4 & Recharts' },
];

const NAV_LINKS = [
  { href: '#how-it-works', label: 'How It Works' },
  { href: '#features', label: 'Features' },
  { href: '#roles', label: 'Portals' },
  { href: '#mandis', label: 'Mandis & Stack' },
];

const LandingPage = () => {
  usePageTitle('Smart Farmer Procurement & Queue System');
  const { isAuthenticated, role } = useAuth();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const dashboardRoute = ROLE_HOME_ROUTE[role] || '/dashboard';

  return (
    <div className="min-h-screen bg-cream text-ink">
      {/* Top Navbar */}
      <header className="sticky top-0 z-30 border-b border-border bg-surface/95 backdrop-blur">
        <div className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-4 py-3.5 sm:px-6 lg:px-8">
          <Link to="/" className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-forest text-lime">
              <Sprout className="h-5 w-5" />
            </div>
            <div>
              <div className="text-lg font-bold leading-tight tracking-tight text-ink">MandiFlow</div>
              <div className="text-xs text-muted">Smart Farmer Procurement</div>
            </div>
          </Link>

          <nav className="hidden items-center gap-6 md:flex" aria-label="Primary sections">
            {NAV_LINKS.map((item) => (
              <a
                key={item.href}
                href={item.href}
                className="text-sm font-medium text-muted transition-colors hover:text-forest"
              >
                {item.label}
              </a>
            ))}
          </nav>

          <div className="hidden items-center gap-2.5 md:flex">
            {isAuthenticated ? (
              <Link to={dashboardRoute}>
                <Button variant="primary" size="sm">
                  Go to Dashboard
                  <ArrowRight className="h-4 w-4" />
                </Button>
              </Link>
            ) : (
              <>
                <Link to="/login">
                  <Button variant="secondary" size="sm">
                    Sign In
                  </Button>
                </Link>
                <Link to="/register">
                  <Button variant="primary" size="sm">
                    Register Farmer
                    <ArrowRight className="h-4 w-4" />
                  </Button>
                </Link>
              </>
            )}
          </div>

          <button
            type="button"
            onClick={() => setMobileMenuOpen((prev) => !prev)}
            className="inline-flex h-10 w-10 items-center justify-center rounded-xl border border-border bg-surface text-ink md:hidden cursor-pointer"
            aria-label={mobileMenuOpen ? 'Close menu' : 'Open menu'}
          >
            {mobileMenuOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>

        {mobileMenuOpen && (
          <div className="border-t border-border bg-surface px-4 py-4 md:hidden">
            <div className="flex flex-col gap-3">
              {NAV_LINKS.map((item) => (
                <a
                  key={item.href}
                  href={item.href}
                  onClick={() => setMobileMenuOpen(false)}
                  className="rounded-xl px-3 py-2 text-sm font-medium text-ink hover:bg-cream"
                >
                  {item.label}
                </a>
              ))}
              <div className="mt-2 flex flex-col gap-2 border-t border-border pt-3">
                {isAuthenticated ? (
                  <Link to={dashboardRoute} onClick={() => setMobileMenuOpen(false)}>
                    <Button variant="primary" className="w-full">
                      Go to Dashboard
                    </Button>
                  </Link>
                ) : (
                  <>
                    <Link to="/login" onClick={() => setMobileMenuOpen(false)}>
                      <Button variant="secondary" className="w-full">
                        Sign In
                      </Button>
                    </Link>
                    <Link to="/register" onClick={() => setMobileMenuOpen(false)}>
                      <Button variant="primary" className="w-full">
                        Register as Farmer
                      </Button>
                    </Link>
                  </>
                )}
              </div>
            </div>
          </div>
        )}
      </header>

      <main className="mx-auto max-w-7xl space-y-16 px-4 py-8 sm:px-6 sm:py-12 lg:px-8">
        {/* Hero Section */}
        <section className="overflow-hidden rounded-3xl border border-forest-dark bg-forest-dark p-6 text-white shadow-sm sm:p-10 lg:p-12">
          <div className="grid items-center gap-10 lg:grid-cols-12">
            <div className="space-y-6 lg:col-span-7">
              <span className="inline-flex items-center gap-2 rounded-full bg-forest px-3.5 py-1.5 text-xs font-semibold text-lime">
                <ShieldCheck className="h-4 w-4" />
                Real-Time Queue &amp; Digital Mandi Records
              </span>

              <h1 className="text-3xl font-bold leading-tight tracking-tight sm:text-4xl lg:text-5xl">
                Zero-chaos grain procurement, from slot booking to final receipt.
              </h1>

              <p className="max-w-2xl text-base leading-relaxed text-white/80 sm:text-lg">
                MandiFlow replaces unpredictable mandi queues, paper token slips, and opaque weighing ledgers with
                atomic time-slot booking, live WebSocket queue tracking, MSP-verified crop procurement, and
                transparent installment payment tracking.
              </p>

              <div className="flex flex-wrap items-center gap-3 pt-1">
                {isAuthenticated ? (
                  <Link to={dashboardRoute}>
                    <Button variant="lime" size="lg">
                      Open My Dashboard
                      <ArrowRight className="h-4 w-4" />
                    </Button>
                  </Link>
                ) : (
                  <>
                    <Link to="/register">
                      <Button variant="lime" size="lg">
                        Register as Farmer
                        <ArrowRight className="h-4 w-4" />
                      </Button>
                    </Link>
                    <Link to="/login">
                      <Button
                        variant="secondary"
                        size="lg"
                        className="border-white/20 bg-forest text-white hover:bg-forest/80"
                      >
                        Sign In / Staff Portal
                      </Button>
                    </Link>
                  </>
                )}
                <a
                  href="#how-it-works"
                  className="inline-flex min-h-12 items-center gap-1.5 px-3 text-sm font-semibold text-lime hover:text-lime-soft"
                >
                  See how it works
                  <ArrowRight className="h-4 w-4" />
                </a>
              </div>

              <div className="grid grid-cols-2 gap-3 pt-4 sm:grid-cols-4">
                <div className="rounded-2xl border border-white/10 bg-forest/70 p-3.5">
                  <div className="text-xl font-bold text-lime">4</div>
                  <div className="text-xs text-white/75">Punjab Mandi Centres</div>
                </div>
                <div className="rounded-2xl border border-white/10 bg-forest/70 p-3.5">
                  <div className="text-xl font-bold text-lime">5 Crops</div>
                  <div className="text-xs text-white/75">MSP Reference Tracked</div>
                </div>
                <div className="rounded-2xl border border-white/10 bg-forest/70 p-3.5">
                  <div className="text-xl font-bold text-lime">3 Roles</div>
                  <div className="text-xs text-white/75">Farmer, Staff &amp; Admin</div>
                </div>
                <div className="rounded-2xl border border-white/10 bg-forest/70 p-3.5">
                  <div className="text-xl font-bold text-lime">Live WS</div>
                  <div className="text-xs text-white/75">Redis Queue Updates</div>
                </div>
              </div>
            </div>

            {/* Right-hand UI Preview Panel */}
            <div className="lg:col-span-5">
              <div className="rounded-3xl border border-white/15 bg-surface p-5 text-ink shadow-lg sm:p-6">
                <div className="flex items-center justify-between border-b border-border pb-3.5">
                  <div>
                    <div className="text-xs font-semibold uppercase tracking-wide text-muted">
                      Workflow Preview
                    </div>
                    <div className="text-base font-bold text-ink">Ludhiana Grain Mandi (LDH)</div>
                  </div>
                  <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-100 px-3 py-1 text-xs font-semibold text-emerald-900">
                    <span className="h-2 w-2 rounded-full bg-emerald-600" />
                    WebSocket Live
                  </span>
                </div>

                <div className="mt-4 rounded-2xl border border-forest/20 bg-cream/80 p-4">
                  <div className="flex items-center justify-between gap-2">
                    <div>
                      <div className="text-xs font-medium text-muted">Assigned Queue Token</div>
                      <div className="mt-1 inline-flex items-center rounded-xl bg-lime px-3 py-1 font-mono text-base font-bold text-forest-dark">
                        LDH-1201-007
                      </div>
                    </div>
                    <div className="text-right">
                      <div className="text-xs font-medium text-muted">Lifecycle State</div>
                      <div className="mt-1 rounded-full bg-forest px-3 py-1 text-xs font-semibold text-white">
                        Waiting → Called
                      </div>
                    </div>
                  </div>

                  <div className="mt-4 grid grid-cols-2 gap-3 border-t border-border pt-3 text-xs">
                    <div>
                      <div className="text-muted">Queue Position</div>
                      <div className="mt-0.5 text-sm font-bold text-ink">Atomic Sequence #7</div>
                    </div>
                    <div>
                      <div className="text-muted">Receipt Format</div>
                      <div className="mt-0.5 font-mono text-sm font-bold text-forest">RCP-LDH-...</div>
                    </div>
                  </div>
                </div>

                <div className="mt-4 space-y-2.5 text-xs">
                  <div className="flex items-center justify-between rounded-xl border border-border px-3.5 py-2.5">
                    <span className="font-medium text-muted">Crop Weighing &amp; Rate</span>
                    <span className="font-semibold text-ink">Decimal Verified (MSP Guard)</span>
                  </div>
                  <div className="flex items-center justify-between rounded-xl border border-border px-3.5 py-2.5">
                    <span className="font-medium text-muted">Payment Ledger</span>
                    <span className="font-semibold text-forest">Pending → Partial → Paid</span>
                  </div>
                  <div className="flex items-center justify-between rounded-xl border border-border px-3.5 py-2.5">
                    <span className="font-medium text-muted">Audit &amp; Transparency</span>
                    <span className="font-semibold text-ink">Immutable Log + Printable Slip</span>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* How It Works / 5-Step Domain Workflow */}
        <section id="how-it-works" className="scroll-mt-24 space-y-6">
          <div className="max-w-2xl space-y-2">
            <span className="inline-flex items-center gap-1.5 rounded-full bg-lime/50 px-3 py-1 text-xs font-semibold text-forest-dark">
              <Activity className="h-3.5 w-3.5" />
              End-to-End Mandi Lifecycle
            </span>
            <h2 className="text-2xl font-bold tracking-tight text-ink sm:text-3xl">
              How MandiFlow manages every grain delivery
            </h2>
            <p className="text-sm text-muted sm:text-base">
              Every booking follows a strict backend-enforced state machine so queues move fairly and financial records stay accurate.
            </p>
          </div>

          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
            {WORKFLOW_STEPS.map((item) => {
              const Icon = item.icon;
              return (
                <div
                  key={item.step}
                  className="flex flex-col justify-between rounded-2xl border border-border bg-surface p-5"
                >
                  <div>
                    <div className="flex items-center justify-between">
                      <span className="font-mono text-xs font-bold text-forest">STEP {item.step}</span>
                      <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-cream text-forest">
                        <Icon className="h-4 w-4" />
                      </div>
                    </div>
                    <h3 className="mt-3 text-base font-bold text-ink">{item.title}</h3>
                    <p className="mt-1.5 text-sm leading-relaxed text-muted">{item.description}</p>
                  </div>
                  <div className="mt-4 pt-3 border-t border-border">
                    <span className="inline-flex rounded-full bg-lime/40 px-2.5 py-0.5 text-xs font-semibold text-forest-dark">
                      {item.statusLabel}
                    </span>
                  </div>
                </div>
              );
            })}
          </div>
        </section>

        {/* Features Grid */}
        <section id="features" className="scroll-mt-24 space-y-6">
          <div className="max-w-2xl space-y-2">
            <span className="inline-flex items-center gap-1.5 rounded-full bg-forest px-3 py-1 text-xs font-semibold text-lime">
              <CheckCircle2 className="h-3.5 w-3.5" />
              Built-In Capabilities
            </span>
            <h2 className="text-2xl font-bold tracking-tight text-ink sm:text-3xl">
              Everything required for transparent procurement
            </h2>
            <p className="text-sm text-muted sm:text-base">
              Designed for concurrency safety, accurate agricultural accounting, and real-time visibility across every role.
            </p>
          </div>

          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {CORE_FEATURES.map((feature) => {
              const Icon = feature.icon;
              return (
                <div
                  key={feature.title}
                  className="rounded-2xl border border-border bg-surface p-6 transition-colors hover:border-forest/40"
                >
                  <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-forest text-lime">
                    <Icon className="h-5 w-5" />
                  </div>
                  <h3 className="mt-4 text-lg font-bold text-ink">{feature.title}</h3>
                  <p className="mt-2 text-sm leading-relaxed text-muted">{feature.description}</p>
                </div>
              );
            })}
          </div>
        </section>

        {/* Role Portals */}
        <section id="roles" className="scroll-mt-24 space-y-6">
          <div className="max-w-2xl space-y-2">
            <span className="inline-flex items-center gap-1.5 rounded-full bg-lime/50 px-3 py-1 text-xs font-semibold text-forest-dark">
              <Lock className="h-3.5 w-3.5" />
              Role-Based Access Control
            </span>
            <h2 className="text-2xl font-bold tracking-tight text-ink sm:text-3xl">
              Dedicated workspaces for Farmers, Staff, and Administrators
            </h2>
          </div>

          <div className="grid gap-6 lg:grid-cols-3">
            {ROLE_PORTALS.map((portal) => {
              const Icon = portal.icon;
              return (
                <div
                  key={portal.role}
                  className="flex flex-col justify-between rounded-3xl border border-border bg-surface p-6"
                >
                  <div>
                    <div className="flex items-center justify-between gap-3">
                      <div className={`flex h-11 w-11 items-center justify-center rounded-xl ${portal.accentClass}`}>
                        <Icon className="h-5 w-5" />
                      </div>
                      <span className="rounded-full border border-border bg-cream px-3 py-1 text-xs font-semibold text-ink">
                        {portal.badge}
                      </span>
                    </div>

                    <h3 className="mt-4 text-xl font-bold text-ink">{portal.role}</h3>

                    <ul className="mt-4 space-y-2.5">
                      {portal.highlights.map((point) => (
                        <li key={point} className="flex items-start gap-2.5 text-sm text-muted">
                          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-forest" />
                          <span>{point}</span>
                        </li>
                      ))}
                    </ul>
                  </div>

                  <div className="mt-6 pt-4 border-t border-border">
                    <Link to={isAuthenticated ? dashboardRoute : portal.ctaTo}>
                      <Button variant="secondary" className="w-full">
                        {isAuthenticated ? 'Go to My Portal' : portal.ctaLabel}
                        <ArrowRight className="h-4 w-4" />
                      </Button>
                    </Link>
                  </div>
                </div>
              );
            })}
          </div>
        </section>

        {/* Mandis, Crops & Architecture */}
        <section id="mandis" className="scroll-mt-24 grid gap-6 lg:grid-cols-12">
          <div className="rounded-3xl border border-border bg-surface p-6 lg:col-span-7">
            <div className="flex items-center gap-2.5">
              <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-forest text-lime">
                <MapPin className="h-5 w-5" />
              </div>
              <div>
                <h2 className="text-xl font-bold text-ink">Punjab Procurement Centres &amp; Crops</h2>
                <p className="text-xs text-muted">Pre-configured centres and MSP-tracked commodities</p>
              </div>
            </div>

            <div className="mt-5 grid gap-3 sm:grid-cols-2">
              {MANDI_CENTRES.map((centre) => (
                <div key={centre.code} className="rounded-2xl border border-border bg-cream/60 p-4">
                  <div className="flex items-center justify-between gap-2">
                    <span className="rounded-lg bg-forest px-2.5 py-0.5 font-mono text-xs font-bold text-lime">
                      {centre.code}
                    </span>
                    <span className="text-xs text-muted">{centre.hours}</span>
                  </div>
                  <div className="mt-2 font-bold text-ink">{centre.name}</div>
                  <div className="text-xs text-muted">District: {centre.district}</div>
                </div>
              ))}
            </div>

            <div className="mt-5 flex flex-wrap items-center gap-2 border-t border-border pt-4">
              <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-muted mr-1">
                <Wheat className="h-4 w-4 text-forest" />
                Supported Crops (Quintal):
              </span>
              {SUPPORTED_CROPS.map((crop) => (
                <span
                  key={crop}
                  className="rounded-full border border-border bg-cream px-3 py-1 text-xs font-semibold text-ink"
                >
                  {crop}
                </span>
              ))}
            </div>
          </div>

          <div className="rounded-3xl border border-border bg-surface p-6 lg:col-span-5">
            <div className="flex items-center gap-2.5">
              <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-lime text-forest-dark">
                <Database className="h-5 w-5" />
              </div>
              <div>
                <h2 className="text-xl font-bold text-ink">Platform Architecture</h2>
                <p className="text-xs text-muted">Built for speed, atomic safety &amp; real-time sync</p>
              </div>
            </div>

            <div className="mt-5 space-y-3">
              {TECH_STACK.map((item) => (
                <div key={item.label} className="rounded-2xl border border-border bg-cream/50 px-4 py-3">
                  <div className="text-xs font-semibold uppercase tracking-wide text-forest">{item.label}</div>
                  <div className="mt-0.5 text-sm font-semibold text-ink">{item.value}</div>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* Bottom CTA */}
        <section className="rounded-3xl border border-forest-dark bg-forest p-8 text-white sm:p-10">
          <div className="flex flex-col items-start justify-between gap-6 md:flex-row md:items-center">
            <div className="max-w-2xl space-y-2">
              <h2 className="text-2xl font-bold tracking-tight sm:text-3xl">
                Ready to book your slot or manage mandi operations?
              </h2>
              <p className="text-sm text-white/80 sm:text-base">
                Create a farmer account in seconds or sign in to the Staff &amp; Admin portal to manage live queues and procurement records.
              </p>
            </div>

            <div className="flex flex-wrap gap-3">
              {isAuthenticated ? (
                <Link to={dashboardRoute}>
                  <Button variant="lime" size="lg">
                    Go to Dashboard
                    <ArrowRight className="h-4 w-4" />
                  </Button>
                </Link>
              ) : (
                <>
                  <Link to="/register">
                    <Button variant="lime" size="lg">
                      Get Started as Farmer
                      <ArrowRight className="h-4 w-4" />
                    </Button>
                  </Link>
                  <Link to="/login">
                    <Button
                      variant="secondary"
                      size="lg"
                      className="border-white/20 bg-forest-dark text-white hover:bg-forest-dark/80"
                    >
                      Sign In
                    </Button>
                  </Link>
                </>
              )}
            </div>
          </div>
        </section>
      </main>

      {/* Footer */}
      <footer className="border-t border-border bg-surface py-6">
        <div className="mx-auto flex max-w-7xl flex-col items-center justify-between gap-4 px-4 text-xs text-muted sm:flex-row sm:px-6 lg:px-8">
          <div className="flex items-center gap-2 font-medium text-ink">
            <Sprout className="h-4 w-4 text-forest" />
            <span>MandiFlow — Smart Farmer Procurement &amp; Queue Management System</span>
          </div>
          <div className="flex items-center gap-5">
            <Link to="/login" className="hover:text-forest">
              Sign In
            </Link>
            <Link to="/register" className="hover:text-forest">
              Farmer Registration
            </Link>
            <a href="#features" className="hover:text-forest">
              Features
            </a>
          </div>
        </div>
      </footer>
    </div>
  );
};

export default LandingPage;
