import { useState, useEffect, useRef } from "react";
import { createRoot } from "react-dom/client";
import {
  Search,
  Bookmark,
  X,
  Globe2,
  ChevronLeft,
  ChevronRight,
  ArrowUpRight,
  Clock3,
  Sun,
  Moon,
  Monitor,
  Cpu,
  BrainCircuit,
  CodeXml,
  Gamepad2,
  ShieldCheck,
  ChartNoAxesCombined,
  LayoutGrid,
  Zap,
  Check,
  RefreshCw,
} from "lucide-react";
import feeds from "../config/feeds.json";
import "@fontsource-variable/manrope";
import "@fontsource-variable/cairo";
import "./style.css";

const icons = {
  all: LayoutGrid,
  ai: BrainCircuit,
  security: ShieldCheck,
  dev: CodeXml,
  data: ChartNoAxesCombined,
  hardware: Cpu,
  tech: Gamepad2,
};
type Filter = keyof typeof icons;
type Section = Exclude<Filter, "all">;
type Article = {
  id: string;
  category: Section;
  source: string;
  author: string;
  source_url: string;
  published_at: string;
  expires_at: string;
  title_en: string;
  title_ar: string;
  summary_en: string;
  summary_ar: string;
  license: "by" | "by-sa";
  translation: "machine" | "edited";
  relevance_score: number;
};
type Snapshot = { articles: Article[]; updated_at: string | null };
const themes = { system: Monitor, light: Sun, dark: Moon };
type Theme = keyof typeof themes;
const labels = {
  en: {
    all: "All News",
    ai: "Artificial Intelligence",
    security: "Cybersecurity",
    dev: "Programming",
    data: "Data Science",
    hardware: "Hardware",
    tech: "Gaming & Tech",
    search: "Search news",
    saved: "Saved stories",
    save: "Save story",
    remove: "Remove from saved",
    theme: "Theme",
    light: "Light",
    dark: "Dark",
    system: "System",
    feature: "Featured",
    read: "Read Article",
    prev: "Previous story",
    next: "Next story",
    latest: "Latest News",
    update: "Updated",
    results: "Search results",
    empty: "No matching stories",
    none: "No recent stories yet",
    nosave: "No saved stories yet",
    saveHelp: "Use the bookmark on a story to keep it here until it expires.",
    reset: "Show all news",
    clear: "Clear search",
    load: "Loading stories…",
    error: "Unable to load news",
    retry: "Try again",
    now: "just now",
    end: "Back to top",
  },
  ar: {
    all: "كل الأخبار",
    ai: "الذكاء الاصطناعي",
    security: "الأمن السيبراني",
    dev: "البرمجة",
    data: "علم البيانات",
    hardware: "أجهزة الحاسوب",
    tech: "الألعاب والتقنية",
    search: "ابحث في الأخبار",
    saved: "الأخبار المحفوظة",
    save: "حفظ الخبر",
    remove: "إزالة من المحفوظات",
    theme: "المظهر",
    light: "فاتح",
    dark: "داكن",
    system: "النظام",
    feature: "خبر مميز",
    read: "اقرأ المقال",
    prev: "الخبر السابق",
    next: "الخبر التالي",
    latest: "آخر الأخبار",
    update: "آخر تحديث",
    results: "نتائج البحث",
    empty: "لا توجد أخبار مطابقة",
    none: "لا توجد أخبار حديثة حاليًا",
    nosave: "لا توجد أخبار محفوظة",
    saveHelp: "اضغط على رمز الحفظ للاحتفاظ بالخبر هنا حتى تنتهي صلاحيته.",
    reset: "عرض كل الأخبار",
    clear: "مسح البحث",
    load: "جارٍ تحميل الأخبار…",
    error: "تعذّر تحميل الأخبار",
    retry: "أعد المحاولة",
    now: "الآن",
    end: "العودة للأعلى",
  },
};
const system = matchMedia("(prefers-color-scheme: dark)");
function read(k: string) {
  try {
    return localStorage.getItem(k);
  } catch {
    return null;
  }
}
function store(k: string, v: string) {
  try {
    localStorage.setItem(k, v);
  } catch {
    /* private browsing */
  }
}
function initialSaved(): string[] {
  try {
    const v = JSON.parse(read("saved") || "[]");
    return Array.isArray(v) ? v.slice(0, 30) : [];
  } catch {
    return [];
  }
}
function active(rows: Article[], now: number) {
  const counts: Partial<Record<Section, number>> = {};
  const ids = new Set();
  return rows
    .filter((a) => {
      try {
        const u = new URL(a.source_url),
          pub = Date.parse(a.published_at),
          end = Date.parse(a.expires_at);
        if (
          u.protocol !== "https:" ||
          u.username ||
          u.password ||
          !feeds.some((f) => f.name === a.source && u.host === f.host) ||
          !Object.hasOwn(icons, a.category) ||
          String(a.category) === "all" ||
          ids.has(a.id) ||
          !(pub <= now && now < end && end === pub + 604800000)
        )
          return false;
        ids.add(a.id);
        const n = (counts[a.category] = (counts[a.category] || 0) + 1);
        return n <= 5;
      } catch {
        return false;
      }
    })
    .slice(0, 30);
}
function Art({
  category,
  variant = 0,
}: {
  category: Section;
  variant?: number;
}) {
  const Icon = icons[category];
  return (
    <div aria-hidden className={"art " + category + " v" + variant}>
      <Icon size={54} />
      <div className="frame">
        <div />
      </div>
    </div>
  );
}
function App() {
  const [lang, setLang] = useState<"en" | "ar">(() =>
    /^ar\b/i.test(read("lang") || navigator.language) ? "ar" : "en",
  );
  const [theme, setTheme] = useState<Theme>(() => {
    const v = read("theme");
    return v === "light" || v === "dark" ? v : "system";
  });
  const [dark, setDark] = useState(system.matches);
  const [open, setOpen] = useState(false);
  const [saved, setSaved] = useState(initialSaved);
  const [onlySaved, setOnly] = useState(false);
  const [filter, setFilter] = useState<Filter>("all");
  const [q, search] = useState("");
  const [slide, setSlide] = useState(0);
  const [snapshot, setSnap] = useState<Snapshot>();
  const [failed, fail] = useState(false);
  const [attempt, retry] = useState(0);
  const [now, setNow] = useState(Date.now);
  const pop = useRef<HTMLDivElement>(null),
    input = useRef<HTMLInputElement>(null);
  const ar = lang === "ar",
    t = labels[lang],
    ThemeIcon = themes[theme];
  const mode = theme === "system" ? (dark ? "dark" : "light") : theme;
  useEffect(() => {
    const change = () => setDark(system.matches);
    const outside = (e: Event) => {
      if (!pop.current?.contains(e.target as Node)) setOpen(false);
    };
    const key = (e: KeyboardEvent) => {
      if (e.key === "Escape") setOpen(false);
      if (
        e.key === "/" &&
        document.activeElement !== input.current &&
        !e.ctrlKey &&
        !e.metaKey
      ) {
        e.preventDefault();
        input.current?.focus();
      }
    };
    system.addEventListener("change", change);
    document.addEventListener("pointerdown", outside);
    document.addEventListener("keydown", key);
    return () => {
      system.removeEventListener("change", change);
      document.removeEventListener("pointerdown", outside);
      document.removeEventListener("keydown", key);
    };
  }, []);
  useEffect(() => {
    const root = document.documentElement;
    root.lang = lang;
    root.dir = ar ? "rtl" : "ltr";
    root.dataset.theme = mode;
    document
      .querySelector("link[rel=icon]")
      ?.setAttribute("href", "./" + mode + ".png");
  }, [lang, mode, ar]);
  useEffect(() => {
    let live = true;
    async function refresh() {
      try {
        const r = await fetch("./news.json", {
          cache: "no-cache",
          signal: AbortSignal.timeout(12000),
        });
        if (!r.ok) throw Error();
        const data = await r.json();
        if (
          !Array.isArray(data.articles) ||
          active(data.articles, Date.now()).length !==
            data.articles.filter(
              (a: Article) => Date.parse(a.expires_at) > Date.now(),
            ).length
        )
          throw Error();
        if (live) {
          setSnap(data);
          setNow(Date.now());
          fail(false);
        }
      } catch {
        if (live) fail(true);
      }
    }
    const tick = () => setNow(Date.now());
    refresh();
    const timer = setInterval(refresh, 900000),
      clock = setInterval(tick, 30000);
    document.addEventListener("visibilitychange", tick);
    return () => {
      live = false;
      clearInterval(timer);
      clearInterval(clock);
      document.removeEventListener("visibilitychange", tick);
    };
  }, [attempt]);
  const rows = active(snapshot?.articles || [], now);
  const expiry = Math.min(...rows.map((x) => Date.parse(x.expires_at)));
  useEffect(() => {
    if (!isFinite(expiry)) return;
    const timer = setTimeout(
      () => setNow(Date.now()),
      Math.max(0, expiry - Date.now()),
    );
    return () => clearTimeout(timer);
  }, [expiry]);
  useEffect(() => {
    if (snapshot) {
      const current = saved.filter((id) => rows.some((x) => x.id === id));
      if (current.length !== saved.length) {
        setSaved(current);
        store("saved", JSON.stringify(current));
      }
    }
  }, [snapshot, expiry, saved]);
  const query = q.toLowerCase().trim();
  const filtered = rows.filter(
    (a) =>
      (filter === "all" || filter === a.category) &&
      (!onlySaved || saved.includes(a.id)) &&
      [a.title_en, a.title_ar, a.summary_en, a.summary_ar, a.source]
        .join(" ")
        .toLowerCase()
        .includes(query),
  );
  const home = !query && filter === "all" && !onlySaved;
  const featured = (
    ["hardware", "ai", "security", "dev", "data", "tech"] as Section[]
  )
    .map((c) => rows.find((a) => a.category === c))
    .filter((x): x is Article => !!x)
    .slice(0, 5);
  const index = slide % Math.max(featured.length, 1);
  const lead = home ? featured[index] : undefined;
  const cards = filtered.filter((a) => a !== lead);
  function variation(a: Article) {
    if (
      a.category === "tech" &&
      /gaming|steam|xbox|playstation/i.test(a.title_en)
    )
      return 0;
    const n = rows.filter((r) => r.category === a.category).indexOf(a);
    return a.category === "tech" ? (n % 2) + 1 : n % 3;
  }
  function reset() {
    setOnly(false);
    setFilter("all");
    search("");
    setSlide(0);
  }
  function date(s: string) {
    return new Date(s).toLocaleString(ar ? "ar-EG" : "en-US", {
      month: "short",
      day: "numeric",
      hour: "numeric",
      minute: "2-digit",
    });
  }
  function elapsed(s: string) {
    const m = (now - Date.parse(s)) / 60000;
    return m < 1
      ? t.now
      : new Intl.RelativeTimeFormat(lang, { style: "short" }).format(
          -Math.floor(m >= 1440 ? m / 1440 : m >= 60 ? m / 60 : m),
          m >= 1440 ? "day" : m >= 60 ? "hour" : "minute",
        );
  }
  function tag(a: Article) {
    const Icon = icons[a.category];
    return (
      <span className="topic flex items-center gap-2">
        <Icon size={16} />
        {t[a.category]}
      </span>
    );
  }
  function mark(a: Article) {
    const on = saved.includes(a.id),
      name = on ? t.remove : t.save;
    return (
      <button
        className="mark icon"
        title={name}
        aria-label={name}
        aria-pressed={on}
        onClick={() => {
          const next = on
            ? saved.filter((id) => id !== a.id)
            : [...saved, a.id];
          setSaved(next);
          store("saved", JSON.stringify(next));
        }}
      >
        <Bookmark size={18} fill={on ? "currentColor" : "none"} />
      </button>
    );
  }
  function meta(a: Article) {
    return (
      <div className="meta flex items-center flex-wrap">
        <bdi>{a.source}</bdi>
        <i />
        <Clock3 size={14} />
        <time title={date(a.published_at)} dateTime={a.published_at}>
          {elapsed(a.published_at)}
        </time>
      </div>
    );
  }
  const title = (a: Article) => (ar ? a.title_ar : a.title_en),
    summary = (a: Article) => (ar ? a.summary_ar : a.summary_en);
  return (
    <>
      <header id="top">
        <div className="wrap bar flex items-center">
          <button className="brand flex items-center" onClick={reset} dir="ltr">
            <img src={"./" + mode + ".png"} alt="" />
            <span>
              Support Squad <em>News</em>
            </span>
          </button>
          <div className="search flex items-center gap-3">
            <Search size={19} />
            <input
              type="search"
              aria-label={t.search}
              ref={input}
              placeholder={t.search + "…"}
              value={q}
              onChange={(e) => search(e.target.value)}
            />
            {q ? (
              <button aria-label={t.clear} onClick={() => search("")}>
                <X size={18} />
              </button>
            ) : (
              <kbd>/</kbd>
            )}
          </div>
          <div className="actions flex items-center">
            <button
              className="icon"
              title={t.saved}
              aria-label={t.saved}
              aria-pressed={onlySaved}
              onClick={() => {
                reset();
                setOnly(!onlySaved);
              }}
            >
              <Bookmark size={21} fill={onlySaved ? "currentColor" : "none"} />
            </button>
            <div ref={pop} className="relative">
              <button
                className="icon"
                title={t.theme}
                aria-expanded={open}
                aria-label={t.theme}
                onClick={() => setOpen(!open)}
              >
                <ThemeIcon size={21} />
              </button>
              {open && (
                <div className="menu">
                  {(Object.keys(themes) as Theme[]).map((k) => {
                    const Icon = themes[k];
                    return (
                      <button
                        key={k}
                        onClick={() => {
                          setTheme(k);
                          store("theme", k);
                          setOpen(false);
                        }}
                      >
                        <Icon size={17} />
                        {t[k]}
                        {theme === k && <Check size={16} />}
                      </button>
                    );
                  })}
                </div>
              )}
            </div>
            <button
              className="lang flex items-center gap-2"
              onClick={() => {
                const l = ar ? "en" : "ar";
                setLang(l);
                store("lang", l);
              }}
            >
              <Globe2 size={19} />
              {ar ? "English" : "العربية"}
            </button>
          </div>
        </div>
        <nav
          className="wrap flex items-center justify-between"
          aria-label={ar ? "الأقسام" : "Categories"}
        >
          {(Object.keys(icons) as Filter[]).map((k) => {
            const Icon = icons[k];
            return (
              <button
                key={k}
                aria-pressed={filter === k}
                onClick={(e) => {
                  setFilter(k);
                  setSlide(0);
                  e.currentTarget.scrollIntoView({
                    block: "nearest",
                    inline: "nearest",
                  });
                }}
              >
                <Icon size={18} />
                {t[k]}
              </button>
            );
          })}
        </nav>
      </header>
      <main className="wrap">
        {lead && (
          <article className="hero" aria-live="polite">
            <Art category={lead.category} variant={variation(lead)} />
            <div className="shade" />
            <div className="copy relative">
              <div className="flex items-center gap-4">
                <span className="badge">
                  <Zap size={14} fill="currentColor" />
                  {t.feature}
                </span>
                {tag(lead)}
              </div>
              <h1>
                <a href={lead.source_url} target="_blank" rel="noreferrer">
                  {title(lead)}
                </a>
              </h1>
              <p>{summary(lead)}</p>
              {meta(lead)}
              <div className="cta flex items-center gap-3">
                <a
                  className="primary"
                  href={lead.source_url}
                  target="_blank"
                  rel="noreferrer"
                >
                  {t.read}
                  <ArrowUpRight size={19} />
                </a>
                {mark(lead)}
              </div>
            </div>
            {featured.length > 1 && (
              <div className="slides flex items-center">
                <div className="dots flex">
                  {featured.map((x, i) => (
                    <button
                      key={x.id}
                      aria-label={title(x)}
                      aria-pressed={i === index}
                      onClick={() => setSlide(i)}
                    />
                  ))}
                </div>
                <button
                  className="icon"
                  aria-label={t.prev}
                  onClick={() =>
                    setSlide((index + featured.length - 1) % featured.length)
                  }
                >
                  <ChevronLeft />
                </button>
                <button
                  className="icon"
                  aria-label={t.next}
                  onClick={() => setSlide((index + 1) % featured.length)}
                >
                  <ChevronRight />
                </button>
              </div>
            )}
          </article>
        )}
        <div className="section flex items-center justify-between flex-wrap gap-3">
          <h2>
            {onlySaved
              ? t.saved
              : query
                ? t.results
                : filter === "all"
                  ? t.latest
                  : t[filter]}
          </h2>
          {snapshot?.updated_at && (
            <span className="updated flex items-center gap-2">
              <RefreshCw size={14} />
              {t.update}{" "}
              <time dateTime={snapshot.updated_at}>
                {date(snapshot.updated_at)}
              </time>
            </span>
          )}
        </div>
        {failed && (
          <div role="alert">
            {t.error}{" "}
            <button onClick={() => retry(attempt + 1)}>{t.retry}</button>
          </div>
        )}
        <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
          {cards.map((a) => (
            <article className="card flex flex-col" key={a.id}>
              <div className="photo">
                <Art category={a.category} variant={variation(a)} />
                {tag(a)}
                {mark(a)}
              </div>
              <div className="body flex flex-col grow">
                {meta(a)}
                <h3>
                  <a target="_blank" rel="noreferrer" href={a.source_url}>
                    {title(a)}
                    <ArrowUpRight size={19} />
                  </a>
                </h3>
                <p>{summary(a)}</p>
              </div>
            </article>
          ))}
        </div>
        {!filtered.length && !failed && (
          <div className="empty text-center" role="status">
            {!snapshot
              ? t.load
              : onlySaved && !saved.length
                ? t.nosave
                : home
                  ? t.none
                  : t.empty}
            {onlySaved && !saved.length && <p>{t.saveHelp}</p>}
            {!home && <button onClick={reset}>{t.reset}</button>}
          </div>
        )}
      </main>
      <footer>
        <div className="wrap flex flex-wrap justify-between items-center gap-6">
          <strong dir="ltr">Your PC Crew, Always on Duty</strong>
          <a href="#top">{t.end} ↑</a>
        </div>
      </footer>
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
