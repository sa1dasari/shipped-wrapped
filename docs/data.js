// Fetches one year of a public repo or profile from GitHub's REST API and turns it into numbers.
const API = "https://api.github.com";
const MAX_PAGES = 30; // 3,000 commits; visitors without sign-in get 60 requests an hour
const MAX_COMMITS = MAX_PAGES * 100;

// Optional token from the visitor. Held in memory only and sent only to api.github.com.
let token = "";
export function setToken(value) { token = value.trim(); }

export function parseRepo(input) {
  const m = input.trim().match(/^(?:(?:https?:\/\/)?(?:www\.)?github\.com\/|git@github\.com:)?([A-Za-z0-9-]+)\/([A-Za-z0-9._-]+?)(?:\.git)?(?:[\/?#].*)?$/);
  return m ? { owner: m[1], repo: m[2] } : null;
}

export function parseProfile(input) {
  const m = input.trim().match(/^(?:(?:https?:\/\/)?(?:www\.)?github\.com\/|@)?([A-Za-z0-9][A-Za-z0-9-]{0,38})\/?(?:[?#].*)?$/);
  return m ? { user: m[1] } : null;
}

async function get(path, { missing = "Repository not found. Check the URL. Private repos can't be read.", wait } = {}) {
  const headers = { Accept: "application/vnd.github+json" };
  if (token) headers.Authorization = `Bearer ${token}`;
  const res = await fetch(API + path, { headers });
  if (res.status === 401) throw new Error("GitHub rejected that token. Check it, or remove it and try again.");
  if (res.status === 409) return []; // empty repository
  if (res.status === 404) throw new Error(missing);
  if ((res.status === 403 || res.status === 429) && res.headers.get("x-ratelimit-remaining") === "0") {
    const at = new Date(1000 * Number(res.headers.get("x-ratelimit-reset")));
    const seconds = Math.ceil((at - Date.now()) / 1000) + 1;
    // Search has a per-minute limit, so it is worth waiting out. The hourly limit is not.
    if (wait && seconds <= 90) {
      wait(Math.max(1, seconds));
      await new Promise((done) => setTimeout(done, 1000 * Math.max(1, seconds)));
      return get(path, { missing, wait });
    }
    throw new Error(`GitHub's hourly limit for your ${token ? "token" : "network"} is used up. Try again after ${at.toLocaleTimeString()}.`);
  }
  if (!res.ok) throw new Error(`GitHub returned an error (${res.status}). Try again in a minute.`);
  return res.json();
}

export async function load({ owner, repo }, year, progress = () => {}) {
  const base = `/repos/${owner}/${repo}`;
  progress("Reading the repository");
  const info = await get(base);
  if (info.private) throw new Error("Only public repositories are supported.");
  const commits = [];
  let truncated = false;
  for (let page = 1; ; page++) {
    progress(`Reading commits (${commits.length} so far)`);
    const batch = await get(`${base}/commits?since=${year}-01-01T00:00:00Z&until=${year}-12-31T23:59:59Z&per_page=100&page=${page}`);
    commits.push(...batch);
    if (batch.length < 100) break;
    if (page === MAX_PAGES) { truncated = true; break; }
  }
  if (!commits.length) throw new Error(`No commits on the default branch in ${year}. Try another year.`);
  progress("Reading languages and pull requests");
  const languages = await get(`${base}/languages`);
  let prs = null;
  try {
    prs = (await get(`/search/issues?q=repo:${owner}/${repo}+is:public+is:pr+is:merged+merged:${year}-01-01..${year}-12-31&per_page=1`)).total_count;
  } catch { /* search has its own limit; the video works without it */ }
  return summarize(info, commits, languages, prs, year, truncated);
}

// Commit search covers every public, non-fork repo a user owns. It returns at most 1,000
// results a query, so walk back through the year in date windows.
async function searchCommits(user, year, progress) {
  const found = new Map();
  let until = `${year}-12-31T23:59:59Z`;
  const wait = (s) => progress(`GitHub allows ${token ? 30 : 10} searches a minute. Continuing in ${s} seconds (${found.size} commits so far)`);
  for (;;) {
    const before = found.size;
    let oldest = Infinity;
    for (let page = 1; page <= 10; page++) {
      progress(`Reading commits (${found.size} so far)`);
      const { items } = await get(`/search/commits?q=user:${user}+is:public+committer-date:${year}-01-01T00:00:00Z..${until}&sort=committer-date&order=desc&per_page=100&page=${page}`, { wait });
      for (const c of items) {
        if (c.repository.private) continue;
        found.set(c.repository.full_name + c.sha, c);
        oldest = Math.min(oldest, Date.parse(c.commit.committer.date));
      }
      if (items.length < 100) return { commits: [...found.values()], truncated: false };
      if (found.size >= MAX_COMMITS) return { commits: [...found.values()], truncated: true };
    }
    if (found.size === before) return { commits: [...found.values()], truncated: true };
    until = new Date(oldest).toISOString().replace(/\.\d+Z$/, "Z");
  }
}

export async function loadProfile({ user }, year, progress = () => {}) {
  const missing = "GitHub user not found. Check the URL.";
  progress("Reading the profile");
  const account = await get(`/users/${user}`, { missing });
  const repos = [];
  for (let page = 1; page <= 3; page++) {
    const batch = await get(`/users/${account.login}/repos?type=owner&per_page=100&page=${page}`, { missing });
    repos.push(...batch);
    if (batch.length < 100) break;
  }
  let prs = null;
  try {
    prs = (await get(`/search/issues?q=user:${account.login}+is:public+is:pr+is:merged+merged:${year}-01-01..${year}-12-31&per_page=1`)).total_count;
  } catch { /* the video works without it */ }
  const { commits, truncated } = await searchCommits(account.login, year, progress);
  return summarizeProfile(account.login, repos, commits, prs, year, truncated);
}

export function summarizeProfile(login, repos, found, prs, year, truncated) {
  const commits = found.filter((c) => c.author?.type !== "Bot")
    .sort((a, b) => Date.parse(b.commit.committer.date) - Date.parse(a.commit.committer.date));
  if (!commits.length) throw new Error(`No public commits found for ${login} in ${year}. Try another year.`);
  const known = new Map(repos.map((r) => [r.full_name, r]));
  const perRepo = {}, languages = {};
  for (const c of commits) {
    const { name, full_name } = c.repository;
    perRepo[name] = (perRepo[name] || 0) + 1;
    const language = known.get(full_name)?.language;
    if (language) languages[language] = (languages[language] || 0) + 1;
  }
  const own = repos.filter((r) => !r.fork && !r.private);
  const info = {
    name: login, full_name: `github.com/${login}`, created_at: "",
    stargazers_count: own.reduce((s, r) => s + r.stargazers_count, 0),
    forks_count: own.reduce((s, r) => s + r.forks_count, 0),
  };
  const d = summarize(info, commits, languages, prs, year, truncated);
  const list = top(perRepo), peakShare = d.months[d.peak] / d.total;
  const kind = list.length >= 8 ? ["Everywhere at Once", `${list.length} repos in one year`]
    : d.streak >= 14 ? ["On a Roll", `${d.streak} days in a row`]
    : peakShare >= 0.4 ? ["A Sprint", `${Math.round(100 * peakShare)}% of it in one month`]
    : list.length === 1 ? ["All In", "one repo got everything"]
    : ["A Steady Build", `${d.months.filter(Boolean).length} active months`];
  return { ...d, profile: true, repos: list, born: false, kind };
}

const top = (obj) => Object.entries(obj).sort((a, b) => b[1] - a[1]);

export function summarize(info, commits, languages, prs, year, truncated) {
  const days = {}, authors = {}, months = Array(12).fill(0), weekdays = Array(7).fill(0);
  let claude = 0;
  for (const c of commits) {
    const day = c.commit.committer.date.slice(0, 10);
    days[day] = (days[day] || 0) + 1;
    months[Number(day.slice(5, 7)) - 1]++;
    weekdays[new Date(day + "T00:00:00Z").getUTCDay()]++;
    if (c.author?.type !== "Bot") {
      const who = c.author?.login || c.commit.author.name;
      authors[who] = (authors[who] || 0) + 1;
    }
    if (/co-authored-by:.*(claude|noreply@anthropic\.com)/i.test(c.commit.message)) claude++;
  }
  let streak = 0, run = 0;
  for (let d = Date.UTC(year, 0, 1); d <= Date.UTC(year, 11, 31); d += 864e5) {
    run = days[new Date(d).toISOString().slice(0, 10)] ? run + 1 : 0;
    streak = Math.max(streak, run);
  }
  const first = commits[commits.length - 1];
  const total = commits.length;
  const people = top(authors);
  const peak = months.indexOf(Math.max(...months));
  const kind = people.length >= 10 ? ["A Village", `${people.length} people pitched in`]
    : streak >= 14 ? ["On a Roll", `${streak} days in a row`]
    : months[peak] / total >= 0.4 ? ["A Sprint", `${Math.round(100 * months[peak] / total)}% of it in one month`]
    : people.length === 1 ? ["A Solo Mission", "one person, start to finish"]
    : ["A Steady Build", `${months.filter(Boolean).length} active months`];
  return {
    name: info.name, full: info.full_name, year, total, truncated, days, months, peak, streak, prs, claude,
    active: Object.keys(days).length, people, stars: info.stargazers_count, forks: info.forks_count,
    born: Number(info.created_at.slice(0, 4)) === year, languages: top(languages),
    biggest: top(days)[0], weekday: weekdays.indexOf(Math.max(...weekdays)),
    weekend: Math.round(100 * (weekdays[0] + weekdays[6]) / total),
    firstMessage: truncated ? null : first.commit.message.split("\n")[0], kind,
  };
}

export function sample(year) {
  const commits = [];
  for (let i = 0; i < 320; i++) {
    const d = new Date(Date.UTC(year, 0, 1) + ((i * i * 7 + i * 3) % 365) * 864e5).toISOString();
    const who = ["ada", "ada", "ada", "grace", "linus"][i % 5];
    commits.push({ author: { login: who, type: "User" }, commit: { committer: { date: d }, author: { name: who },
      message: i % 4 ? "Improve things" : "Fix bug\n\nCo-Authored-By: Claude <noreply@anthropic.com>" } });
  }
  commits[commits.length - 1].commit.message = "Initial commit";
  return summarize({ name: "sample-project", full_name: "demo/sample-project", stargazers_count: 128, forks_count: 9, created_at: `${year}-01-02` },
    commits, { TypeScript: 62000, Python: 24000, CSS: 9000, Shell: 2000 }, 47, year, false);
}
